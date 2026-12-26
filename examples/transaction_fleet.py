"""Compare independent restores with a Fleet Cut of three local services."""

from virtax_flow.testing.transaction_demo import run_transaction_demo


def ledgers(values: dict[str, list[int]]) -> str:
    return " ".join(f"{tier}={orders}" for tier, orders in values.items())


if __name__ == "__main__":
    result = run_transaction_demo()
    print(f"acknowledged: {len(result.acknowledged)} orders")
    print(f"torn restore: {ledgers(result.torn)} missing={result.missing}")
    restored = result.fleet["web"]
    equal = all(ids == restored for ids in result.fleet.values())
    preserved = result.pre_cut == restored[: len(result.pre_cut)]
    print(
        f"fleet cut under load: restored={restored} equal={equal} pre_cut_preserved={preserved} "
        f"busy_refusals={result.busy} resumed_to order {result.resumed}"
    )
    print(
        f"torn restored stack: next order {result.torn['web'][-1] + 1} rejected (inconsistent ledgers)"
    )
    print(f"fleet restored stack: next order {result.fleet_next_order} accepted on all three tiers")
    print("Real host processes, TCP sockets and guest-service barrier shell commands.")
    print(
        "Fake control plane restores ledger bytes only; no VM memory, sockets or real-cluster run."
    )
