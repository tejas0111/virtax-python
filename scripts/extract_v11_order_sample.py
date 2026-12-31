"""Rebuild the Proof Lab sample (or pass --check to verify both static copies).

Use measured acknowledgment sets, not integer cutoffs: concurrent requests can
finish out of sequence. Select the lexical endpoints of each cohort, except
for the first pre-capture ID, all four misses and one db-only ID per immediate
pair. Fresh IDs come from a row-set difference, not the new total row count.
The HTML copy allows file:// use without fetch or a local server.
"""

import argparse
import gzip
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE = "docs/demo/concurrent-2026-12-30/concurrent-orders.json.gz"
ASSET = ROOT / "site/assets/v11-orders.json"
PAGE = ROOT / "site/proof-lab.html"


def extract(run):
    spaced, fleet = run["independent"], run["fleet"]
    trials = run["fair"]["trials"]
    snapshots = {
        "independent": spaced,
        "repaired": spaced["recovered"],
        **{f"immediate{i}": trial for i, trial in enumerate(trials, 1)},
        "fleet": fleet,
        "fresh": fleet["fresh"],
    }
    rows = {
        name: {tier: dict(stage["rows"][tier]) for tier in ("web", "cache", "db")}
        for name, stage in snapshots.items()
    }
    samples = []

    def add(category, ids):
        for order in ids:
            # Even a spaced miss has an observed payload on the later original stream.
            payload = rows["fresh"]["db"][order]
            presence = {}
            for name, tiers in rows.items():
                for tier in tiers.values():
                    if order in tier and tier[order] != payload:
                        raise ValueError(f"Payload mismatch for {order} at {name}")
                presence[name] = {key: order in tier for key, tier in tiers.items()}
            samples.append(dict(id=order, payload=payload, category=category, stages=presence))

    def ends(ids):
        return [min(ids), max(ids)]

    window = set(spaced["window_ack_ids"])
    web, cache, db = (set(tier) for tier in rows["independent"].values())
    repaired = set.intersection(*(set(tier) for tier in rows["repaired"].values()))
    if web != cache or not web <= db or repaired != db or len(window - db) != 4:
        raise ValueError("Unexpected spaced restore or repair")
    add("pre", [min(set(spaced["pre_acked_ids"]) & web)])
    add("retained", ends(window & web))
    add("replayed", ends((window & db) - web))
    add("lost", sorted(window - db))
    for i, trial in enumerate(trials, 1):
        pair = rows[f"immediate{i}"]
        db_only = set(trial["window_ack_ids"]).intersection(pair["db"])
        add("immediate", [min(db_only.difference(pair["web"], pair["cache"]))])
    last_trial = set(rows["immediate5"]["db"]).union(trials[-1]["window_ack_ids"])
    add("fleetPre", ends(set(fleet["pre_acked_ids"]) - last_trial))
    add("fleetWindow", ends(fleet["window_ack_ids"]))
    added = set(rows["fresh"]["db"]) - set(rows["fleet"]["db"])
    if len(added) != run["thresholds"]["fresh_count"]:
        raise ValueError("Unexpected fresh row difference")
    add("fresh", ends(added))
    return dict(source=SOURCE, workload="Synthetic SQLite orders", orders=samples)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    with gzip.open(ROOT / SOURCE, "rt", encoding="utf-8") as source:
        sample = extract(json.load(source))
    data = json.dumps(sample, separators=(",", ":")).replace("<", r"\u003c")
    marker = '<script type="application/json" id="order-sample">'
    html = PAGE.read_text()
    before, tail = html.split(marker)
    _, after = tail.split("</script>", 1)
    updated = before + marker + data + "</script>" + after
    if args.check:
        if html != updated or ASSET.read_text() != data + "\n":
            raise SystemExit("Stale order sample; rerun without --check")
    else:
        ASSET.write_text(data + "\n")
        PAGE.write_text(updated)
    print(f"{len(sample['orders'])} v11 orders: {ASSET.name} and {PAGE.name} match {SOURCE}")


if __name__ == "__main__":
    main()
