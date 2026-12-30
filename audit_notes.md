# Read-only audit of virtax-flow source files

Files audited:
- errors.py
- endpoint.py
- config.py
- ids.py
- models.py
- _common.py
- actions.py
- state.py
- compare.py
- promote.py
- conformance.py

---
## Ranked bugs (file:line → description + minimal fix)

### 1. _common.py:294-298 — `_port()` crashes on multi-dash port ranges
**Bug**: When a port range spec like `"5-10-15"` is provided, `part.partition("-")` splits on the first dash, giving `low="5"`, `high="10-15"`. Then `int(high)` raises `ValueError`. This can cause action execution or rule parsing to fail unexpectedly.
**Impact**: Correctness — runtime crash from malformed port spec.
**Fix**: Validate that the part contains at most one dash, or catch `ValueError` and raise a clear error.

### 2. _common.py:301-316 — `_rule()` insufficient input validation for port specs within rules
**Bug**: `_rule()` calls `_port(part)` at line 315 for each comma-separated port part. If any part has a multi-dash format (e.g., `"5-10-15"`), it propagates the `ValueError` from `_port()`. Rules like `allow 10.0.0.0/8 tcp 5-10-15` would crash.
**Impact**: Correctness — crash when parsing valid-syntax rules with out-of-range port specs.
**Fix**: Add a try/except around `_port()` calls in `_rule()`, or validate port-range format before calling `_port()`.

### 3. errors.py:30-31 — `grpc.StatusCode.UNAUTHENTICATED` mapped to `"forbidden"`
**Bug**: `CLASSES` maps `grpc.StatusCode.UNAUTHENTICATED` → `"forbidden"`. While the docstring states these map to vx exit codes, gRPC `UNAUTHENTICATED` (caller not authenticated) is semantically distinct from `FORBIDDEN` (caller not authorized). Downstream consumers checking `error.class_` may misclassify authn vs authz failures.
**Impact**: Correctness / UX — inconsistent error classification; code that distinguishes `forbidden` vs `unavailable` may misbehave.
**Fix**: Map `UNAUTHENTICATED` to `"unavailable"` or introduce a separate class; if intentional, add a comment explaining the rationale.

### 4. state.py:267 — RSS memory delta skipped when observer-PID pattern not found
**Bug**: In `inspect_state()` with `transport="exec"`, the RSS delta at line 267 (`data["memory"]["rss_kb"] = sum(p["rss_kb"] for p in data["processes"])`) is only executed when `lines[-2].startswith("observer-pid:")`. If the observer output format differs or the pattern is absent, `rss_kb` is never set in the snapshot. Downstream `compare_states()` defaults to 0 for missing keys, silently dropping memory evidence.
**Impact**: Correctness — memory delta may be silently zeroed, hiding real state changes.
**Fix**: Always compute `rss_kb` (defaulting to 0 when data is missing), not guard it behind the observer-PID check.

### 5. actions.py:124 — `increment` reads source file but gives poor error context on non-integer content
**Bug**: Line 124 reads `client.machine.fs.read_text(machine, source).strip()`. If the file contains non-numeric text (e.g., `"hello"`), `int(value)` at line 128 raises `ValueError`, caught at line 129-130 returning `f"increment: {source} is not an integer: {value!r}"`. The error message is correct but the function had already successfully read the file; the read itself is not reported as the issue.
**Impact**: UX — confusing error flow; user sees "is not an integer" rather than understanding the file content problem.
**Fix**: Optional — restructure to check content before/after read, but the current behavior is functional.

### 6. endpoint.py:51-52 — Bare API name whitespace check incomplete
**Bug**: `any(c in text for c in (" ", "\t", "\n"))` only blocks space, tab, and newline. Carriage return (`\r`) and other Unicode whitespace pass through, which could produce subtle connection issues on Windows-originated strings.
**Impact**: UX — API addresses with `\r` accepted but may fail connection oddly.
**Fix**: Use `text.strip() != text` or `any.isspace(c)` to block all whitespace uniformly.

### 7. _common.py:319-332 — `parse_egress()` silently ignores invalid semicolon-separated rule parts
**Bug**: `parse_egress()` splits on `";"` and calls `_rule(part.strip())` for each non-empty part. If a part has a malformed rule (e.g., missing address), `_rule()` raises `ValueError` that propagates uncaught, crashing the caller. There's no per-rule error isolation.
**Impact**: Correctness — a single bad rule in an egress spec takes down the entire configuration parse.
**Fix**: Wrap `_rule()` call in try/except within the loop, skip bad rules with a warning, or accumulate errors.

### 8. conformance.py:289-295 — Secret store created and immediately removed within check
**Bug**: `secret_check()` at line 275-281 creates a store, asserts get works, then `finally` removes the store — even on success. The check returns the store ID, but the store no longer exists for downstream use. This is by design for conformance (prove-then-clean), but is a semantic gotcha for callers expecting the store to persist.
**Impact**: UX — caller may attempt to use the returned store ID later and find it removed.
**Fix**: Remove the `finally` block if persistence is intended, or document that the check proves then cleans up.

---
**Summary**: 2 clear correctness crashes (_common.py _port/_rule), 1 semantic mapping issue (errors.py UNAUTHENTICATED), 1 silent data loss (state.py RSS), and 3 minor UX/edge cases. The top 3 fixes address actual runtime failures.