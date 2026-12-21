# 2. Pythonic models that keep the protobuf

Operations return dataclasses (`Machine`, `Disk`, `Point`) with named fields,
and each keeps the protobuf it came from in `.raw`. Callers get readable
Python, and nothing the API offers is hidden.

Trade-off: two representations per answer, kept in one constructor
(`from_proto`) so they cannot disagree.
