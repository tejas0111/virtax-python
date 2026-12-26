"""Compare independent restores with a Fleet Cut of three local services."""

from virtax_flow.testing.transaction_demo import run_transaction_demo


def ledgers(values: dict[str, list[int]]) -> str:
    return " ".join(f"{tier}={orders}" for tier, orders in values.items())


if __name__ == "__main__":
    result = run_transaction_demo()
    print(f"acknowledged orders ({len(result.acknowledged)}): {result.acknowledged}")
    print(f"torn restore: {ledgers(result.torn)} missing={result.missing}")
    consistent = all(ids == result.acknowledged for ids in result.fleet.values())
    print(
        f"fleet cut: {ledgers(result.fleet)} consistent={consistent} resumed order {result.resumed}"
    )
    print("Real host processes, TCP sockets and guest-service barrier shell commands.")
    print("Fake control plane for point bookkeeping; no virtax memory points or real-cluster run.")
