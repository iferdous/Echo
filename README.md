# Echo

Echo is a CLI for ML teams to find shared recordings across training and test audio. Index an earlier catalog, query a proposed test clip, and get the candidate recording, its timestamp, and the fingerprint evidence to review it. This helps catch leakage when clips have different names, lengths, or encodings.

## One dog bark, two dataset files

Run Echo against three included FSD50K references, then query a five-second ESC-50 dog clip. The two files have different SHA-256 hashes.

```bash
uv sync --locked
uv run --no-sync python scripts/run_audio_lab.py --check --out .local/audio-example
uv run --no-sync echo-audit match examples/audio-audit/audio/esc-dog.wav \
  --index .local/audio-example/index.sqlite \
  --policy docs/results/stage-3-policy.json --json
```

Echo returns `matched`, with `catalog-dog` first at **+0.616 s** and **1,396 aligned votes**. Query time zero lands about 0.616 seconds into the reference. A two-second excerpt starting at 1.600 s in the query still matches at **+2.208 s** after encoding it as a 64 kbps MP3. [Listen to both files in the browser](https://iferdous.github.io/Echo/)

![Two actual waveforms with matching anchors 616 ms apart, and a histogram with its strongest exact bin at +0.616 s](examples/audio-audit/dog-trace.svg)

*Follow the orange marker from 1.208 s in the query to 1.824 s in the reference. The bottom chart shows the exact votes near that same offset. Each waveform is normalized for display.*

1. **Fingerprint the sound.** Downmix to mono at 16 kHz, then find local spectral peaks in 32 ms windows spaced 8 ms apart. Echo packs two frequency bins and their separation into an integer key.
2. **Look up and align.** SQLite returns reference positions for matching keys. For one shared key, query frame 149 and reference frame 226 vote for `(226 − 149) × 8 ms = 616 ms`.
3. **Decide and return evidence.** That exact offset has **959** votes. Counting unique query fingerprints across the winning bin and its two neighbors gives **1,396**. Echo checks support, time coverage, and the lead over the runner-up before accepting the match. An engineer can check the returned timestamp and quarantine a confirmed source group.

The CLI decodes, fingerprints, indexes, and scores the files. The browser plays the audio, plots saved traces, and reapplies review thresholds to the recorded candidates. The pack includes two ESC-10 excerpts with verified matches in FSD50K, a second indexed dog as a distractor, a separate dog outside the index, and crop, MP3, and noise variants. The ESC-10 excerpts are CC BY 3.0 and the four original FSD50K recordings have CC0 source licenses. [Selection, licenses, and math trace](examples/audio-audit/README.md) · [Dataset manifest](examples/audio-audit/dataset.json)

## Use Echo before releasing a test set

In a release exercise on real audio, we queried **267 ESC-50 clips** against **290 official FSD50K eval recordings** used as the reference catalog. The cohort deliberately includes known shared sources. Exact file hashes found zero overlaps. Waveform review confirmed **140** overlaps, and Echo accepted the right file at the supported offset for **137 of 140**.

Using both acoustic evidence and provenance, the review quarantined **145** clips from confirmed source groups, held **27** for further review, and retained **95**. Echo accepted zero matches on the retained set when re-audited against the same index. The retained set covered **44 of 50** classes, so a team that needs all classes would source replacements and audit again. [Full case, decisions, and recheck](docs/real-world-case.md) · [Audit your own data](docs/demo/ENGINEER-GUIDE.md)

<details>
<summary>Run the six-query batch and inspect a miss</summary>

Run the setup above, then use its checksummed query manifest with the production audit and review commands.

```bash
lab=.local/audio-example
uv run --no-sync echo-audit audit "$lab/queries.csv" \
  --root examples/audio-audit --index "$lab/index.sqlite" \
  --policy docs/results/stage-3-policy.json --out "$lab/audit"
uv run --no-sync echo-audit review "$lab/audit" --out "$lab/audit/review.html"
```

Open `$lab/audit/review.html` and expand `dog-noisy`. The true dog crop was mixed with heavy noise. Echo ranks the rain file first with **17 votes**, below the **18-vote** minimum, and returns `no_match`. The separate dog recording also returns `no_match`. The batch preserves ranked candidates for both rows, which lets a reviewer distinguish the recorded decisions from the known source identities. Four of five known-overlap queries match in this small pack. [Input variants and thresholds](examples/audio-audit/README.md) · [Batch output fields](src/echo/batch.py)

</details>

## Where Rust helps

Python and Rust use the same fingerprints, SQLite postings, and decision policy. Rust replaces offset vote accumulation through PyO3. On an **Apple M3**, the larger workload used the same **32 ESC-50 queries and 290 FSD50K references** for both engines.

| Measured boundary on the larger workload | Tuned Python p50 | Rust p50 |
| --- | ---: | ---: |
| Vote, rank, and decide, including the Rust call boundary | 285.0 ms | 41.9 ms |
| Warm query, decode through decision | 429.6 ms | 188.8 ms |
| Separate batch audit pass, per query with input verification | 609.1 ms | 300.4 ms |

The warm profile reused one SQLite connection for 96 timed queries per engine. The separate audit pass timed 32 rows per engine and excluded process startup and report writing. Both engines agreed on every result in the full 267-query audit. SQLite lookup is the largest remaining cost in the Rust profile. [Raw Python timings](docs/results/stage-6/tuned-stage4.csv) · [Raw Rust timings](docs/results/stage-6/rust-stage4.csv) · [Batch timings](docs/results/stage-6/cli-parity.json) · [Reproduction commands](docs/results/stage-6.md#reproduce)

On the **three-reference listening pack**, the warm p50 was **24.0 ms in Python and 23.4 ms in Rust** in this run. Python recorded the lower p95 (**164.3 ms versus 168.0 ms**). Keep Python as the default and measure your own catalog before adding the optional native extension. [Mini audit timing rows](examples/audio-audit/timings.csv) · [Timing protocol and commands](examples/audio-audit/README.md#what-the-measured-run-says)

<details>
<summary>Held-out results and the controlled model experiment</summary>

<!-- echo-evidence:start -->
| Measured result | Scope | Run |
| --- | --- | --- |
| **333 of 360** matching trials accepted correctly | Held-out trials across 40 positive recordings. 0 of 360 absent-source trials were accepted on this benchmark. | [Stage 3](docs/results/stage-3.md) |
| **137 of 140** confirmed pairs found at the supported offset | Independent waveform checks within the 267-query ESC-50/FSD50K eval audit. | [Stage 4](docs/results/stage-4.md) |
| **+9.60 percentage points** from deliberate training exposure | Mean accuracy rose from 47.4% to 57.0% on the same 400 test files across 5 paired runs. | [Stage 5](docs/results/stage-5.md) |
| **56% less** warm median query time | Rust voting versus tuned Python on the measured ESC-50/FSD50K sample on Apple M3. | [Stage 6](docs/results/stage-6.md) |
<!-- echo-evidence:end -->

The controlled experiment kept the same 400 test clips and training budget in each paired run. It measured how deliberate exposure changes a score while the evaluation set stays fixed.

![Mean accuracy rose from 47.4% to 57.0% on the same test clips after deliberate exposure](docs/demo/leakage-accuracy.svg)

*Compare the means across five paired seeds. The chart also reports the range of per-seed gains.*

</details>

<details>
<summary>Replay the visual, benchmarks, and development checks</summary>

Use a fresh output directory for each run. Python 3.12 is pinned through the project’s uv lockfile.

```bash
uv sync --locked --group demo
uv run --no-sync python scripts/run_audio_lab.py --check --out .local/audio-figure
uv run --no-sync python scripts/plot_audio_lab.py \
  --evidence .local/audio-figure/evidence.json --out .local/audio-figure/dog-trace.svg
uv run --no-sync echo-audit report . --check
```

```bash
uv sync --locked --group benchmark --group experiment --group demo
uv run --no-sync pytest
uv run --no-sync echo-audit fixture --out .local/fixture
```

[Audio acquisition and attribution](docs/data-sources.md) · [Evidence reproduction](docs/reproduce-evidence.md) · [Checksummed evidence bundle](docs/results/echo-evidence.zip) · [Generated-audio walkthrough](docs/demo/README.md)

</details>

## Scope and project links

Echo matches shared acoustic content under the tested transforms. Short, noisy, or repetitive clips can be missed, and a plausible offset can still be wrong. The held-out evaluation covers crops, MP3, resampling, noise, and gain changes. Pitch and speed changes are outside that evaluation. [Failure cases](docs/results/stage-4.md#results) · [Held-out protocol](docs/results/stage-3.md)

[Preview release](https://github.com/iferdous/Echo/releases/tag/v0.1.0-preview.1) · [Architecture and build plan](docs/build-plan.md) · [Evaluation protocol](docs/evaluation-protocol.md) · [Implementation stages](docs/stages/README.md) · [Interview notes](docs/resume-bullets.md)
