"""Compare warm exact-file lookup and acoustic search on the archive example."""

import argparse
import platform
from pathlib import Path
from statistics import median
from time import perf_counter_ns

from replay import HERE, POLICY

from echo.artifacts import new_output_directory, sha256_file, write_csv, write_json
from echo.datasets import read_manifest
from echo.index import open_index
from echo.matcher import match_audio, read_policy


def measure(run, out, repeats):
    assets = read_manifest(run / "catalog.csv")
    digests = {asset.sha256: asset.asset_id for asset in assets}
    source = next(asset for asset in assets if asset.asset_id == "ashiel-mystery")
    queries = {
        "identical": HERE / "recordings" / source.path,
        "edited": run / "incoming/untitled.wav",
        "absent": run / "incoming/outside.wav",
    }
    policy = read_policy(POLICY)
    rows = []
    with open_index(run / "index.sqlite") as index:

        def acoustic(path):
            result = match_audio(path, index, policy=policy)
            return result.candidates[0].asset_id if result.status == "matched" else None

        def exact(path):
            return digests.get(sha256_file(path))

        methods = [("sha256", exact), ("echo_python", acoustic)]
        # Round zero warms both methods on every query. Reverse method order each round.
        for repeat in range(repeats + 1):
            for name, method in methods if repeat % 2 == 0 else reversed(methods):
                for query, path in queries.items():
                    start = perf_counter_ns()
                    found = method(path)
                    elapsed = perf_counter_ns() - start
                    expected = (
                        source.asset_id
                        if query == "identical"
                        or (query == "edited" and name == "echo_python")
                        else None
                    )
                    if found != expected:
                        raise ValueError(
                            f"{query}/{name}: expected {expected}, received {found}"
                        )
                    if repeat:
                        rows.append(
                            {
                                "repeat": repeat,
                                "method": name,
                                "query": query,
                                "reference": found or "",
                                "elapsed_ns": elapsed,
                            }
                        )
    with new_output_directory(out):
        write_csv(out / "timings.csv", rows[0].keys(), rows)
        medians = {
            name: {
                q: median(
                    row["elapsed_ns"]
                    for row in rows
                    if row["method"] == name and row["query"] == q
                )
                / 1e6
                for q in queries
            }
            for name, _ in methods
        }
        write_json(
            out / "timings.json",
            {
                "platform": platform.platform(),
                "python": platform.python_version(),
                "repeats": repeats,
                "references": len(assets),
                "warmup_passes": 1,
                "policy_sha256": sha256_file(POLICY),
                "input_sha256": {q: sha256_file(p) for q, p in queries.items()},
                "median_ms": medians,
            },
        )
        print(medians)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", type=Path, required=True, help="output from replay.py")
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--repeats", type=int, default=11)
    args = parser.parse_args()
    if args.repeats < 1:
        parser.error("--repeats must be at least one")
    measure(args.run, args.out, args.repeats)
