# Echo

Echo finds the **same recording in different audio files** and tells you where the shared sound starts. An ML engineer can use it to check a test set before trusting a model score. An archive editor can use the same tool to trace an unlabeled clip back to a credited recording.

[Watch the two demos](#watch-echo-work) · [Matching accuracy](#how-well-does-echo-find-edited-recordings) · [Speed and memory](docs/results/stage-6.md) · [Engineering decisions](#engineering-decisions-behind-the-cli)

## Why build this?

Suppose you train a model to recognize a barking dog. You give it thousands of labeled recordings, then test it on clips you believe are new. But two public datasets can draw from the same sound library. Someone may have cut five seconds from a recording, renamed it, and saved it in a different format. The files have different checksums. The dog, room, microphone, and sequence of barks can all be identical.

If that recording appears on both sides, you cannot tell from a correct prediction whether the model learned to recognize dogs or simply recognized that recording. In Echo’s controlled experiment, giving a classifier excerpts from selected test recordings raised its average score from **47.4% to 57.0%** on the **same 400 test clips**. Echo gives the reviewer a timestamp to listen to and preserves the evidence behind the split decision. [Experiment and individual runs](docs/results/stage-5.md)

## Watch Echo work

| Audit a model’s test audio · 44 seconds | Recover an audiobook credit · 39 seconds |
| --- | --- |
| [![Watch the real dataset audit. A five-second test bark is found inside a longer recording.](examples/audio-audit/films/dataset-poster.jpg)](https://iferdous.github.io/Echo/#dataset-film) | [![Watch the archive search. An editor traces an untitled excerpt back to its original reading.](examples/audio-audit/films/archive-poster.jpg)](https://iferdous.github.io/Echo/#archive-film) |
| [Play the dataset demo](https://iferdous.github.io/Echo/#dataset-film) · [Captions](examples/audio-audit/films/dataset.vtt). Hear the test clip and the aligned part of the original. See why a different dog gets declined. | [Play the speech demo](https://iferdous.github.io/Echo/#archive-film) · [Captions](examples/audio-audit/films/archive.vtt). Hear a three-second edit and its source. See what the offline reviewer returns when the source is missing. |

Both videos play actual recordings and show decisions from the command-line tool. To change the query yourself, open the listening lab and switch from the dog to the rain, MP3, or noisy crop. The listening lab displays a saved run. The examples below rebuild the indexes and run the matcher locally. [Open the interactive listening lab](https://iferdous.github.io/Echo/#inspect-title)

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
3. **Decide and return evidence.** That exact offset has **959** votes. Counting unique query fingerprints across the winning bin and its two neighbors gives **1,396**. Echo checks support, time coverage, and the lead over the runner-up before accepting the match. An engineer can listen at the returned timestamp and keep all clips from a confirmed source on one side of the split.

The CLI decodes, fingerprints, indexes, and scores the files. The browser plays the audio, plots saved traces, and reapplies review thresholds to the recorded candidates. The pack includes two ESC-10 excerpts with verified matches in FSD50K, a second indexed dog as a distractor, a separate dog outside the index, and crop, MP3, and noise variants. The ESC-10 excerpts are CC BY 3.0 and the four original FSD50K recordings have CC0 source licenses. [Selection, licenses, and math trace](examples/audio-audit/README.md) · [Dataset manifest](examples/audio-audit/dataset.json)

### Change the input and follow the decision

The same three reference recordings stay in the index for every row. The offset and vote count belong to the best candidate even when Echo declines it. A vote counts a query fingerprint that supports a time shift.

| Input to the same matcher | Best candidate and votes | What a reviewer learns |
| --- | --- | --- |
| Five-second ESC-50 rain clip | Rain at **+0.504 s**, 3,791 votes | A different sound and a second dataset pair align with the same method. |
| Two seconds cut from the dog clip | Dog at **+2.208 s**, 676 votes | Trimming moves the start point in the source. |
| The same two seconds encoded as MP3 | Dog at **+2.208 s**, 578 votes | Compression removed some usable fingerprints. Enough agreed on the same time. |
| The crop with heavy added noise (−5 dB SNR) | Rain ranks first, **17 votes** | The known dog source is missed. Support falls below the 18-vote floor, so the wrong candidate is declined. |
| Bark from a different dog recording | Rain ranks first, **33 votes** | Even the wrong sound class can collect chance votes. This candidate fails the full policy. |

To run any row, replace `esc-dog.wav` in the match command with `esc-rain.wav`, `dog-trim.wav`, `dog-mp3.mp3`, `dog-noisy.wav`, or `other-dog.wav`. All six inputs ship in the repository. [Exact inputs, transformations, and frozen thresholds](examples/audio-audit/README.md)

## Recover the source of an untitled reading

An audio editor receives `untitled.wav` without a book title or credit. In this example the catalog contains two LibriSpeech audiobook readings. The incoming file is a three-second excerpt exported as a quieter WAV. Its name carries no hint about the source.

```bash
uv run --no-sync python examples/speech-archive/replay.py --out .local/speech-archive
```

Echo puts **Garth Comira’s reading of *The Ashiel Mystery*** first at **+4.000 s**, exactly where the edit began. **2,687** fingerprints support the alignment, compared with **7** for the other reading. Open `.local/speech-archive/audit/review.html` to see the supported interval, then compare the incoming audio with seconds 4–7 of the original. A second excerpt from *Sense and Sensibility* gets **no accepted match** because its source was withheld.

The example script prepares anonymous files and knows the answer for verification. Echo receives only the query audio, a reference index, and its match policy. The editor gets a candidate recording to verify and a credit to recover. The two-query example demonstrates the workflow. The larger accuracy benchmark below uses environmental sound. [Run it, inspect four ranked candidates, and see CC BY 4.0 attribution](examples/speech-archive/README.md)

**How much does that extra search cost?** On an Apple M3, a byte-identical audiobook took **0.106 ms** to find by SHA-256 versus **133.05 ms** with Echo. For the edited three-second excerpt, the hash check finished in **0.131 ms** and found nothing. Echo recovered the correct source and offset in **20.20 ms**. These are warm medians over 11 paired passes per file, timed from reading the query to returning a decision against the same two references. [Raw measurements and exact benchmark command](examples/speech-archive/README.md#what-does-acoustic-search-cost)

## Use Echo before releasing a test set

In a release exercise on real audio, we queried **267 ESC-50 clips** against **290 official FSD50K eval recordings** used as the reference catalog. The cohort deliberately includes known shared sources. Exact file hashes found zero overlaps. Waveform review confirmed **140** overlaps, and Echo accepted the right file at the supported offset for **137 of 140**.

The reviewer also caught a repetitive ticking clock that Echo declined. Four independent waveform windows supported keeping that source out of the split. In the other direction, Echo flagged an alarm from a different source ID, but the waveform check could not confirm it. That case stayed open. [Inspect the two exception cases](docs/results/stage-4.md#results)

Using both acoustic evidence and provenance, the review quarantined **145** clips from confirmed source groups, held **27** for further review, and retained **95**. Echo accepted zero matches on the retained set when re-audited against the same index. The retained set covered **44 of 50** classes, so a team that needs all classes would source replacements and audit again. [Full case, decisions, and recheck](docs/real-world-case.md) · [Audit your own data](docs/demo/ENGINEER-GUIDE.md)

Replay the published 267-row release decision without downloading either full dataset. This command checks the saved audit, reconstructs the proposed split, and verifies the recorded recheck. For a new acoustic pass on all retained files, use the full audio replay. [Audio replay commands](docs/real-world-case.md#reproduce)

```bash
uv sync --locked --group demo
uv run --no-sync python scripts/run_stage9_case.py --check --out .local/release-check
```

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

## How well does Echo find edited recordings?

The held-out test asked two questions. Would Echo accept the correct source after editing? Would it accidentally accept a similar recording when the source was missing? The test used **120 indexed recordings**, **40 known-source queries** and **40 absent-source queries**, each in nine forms. Each absent source had a different recording from the same sound class in the index. The decision thresholds were frozen on a separate set of recordings before this test.

| Method or condition | Measured result | What it can establish |
| --- | --- | --- |
| SHA-256 file comparison | **40 / 360** positive trials found | Caught all 40 byte-identical controls. Edited copies had different bytes. |
| Join on a known source ID | **180 / 180** visible-ID positives found | Excellent when provenance survives. The ID was intentionally hidden for the other 180 positives. An ID alone supplies no timestamp. |
| Echo, sound only | **333 / 360** positives accepted correctly (**92.5%**), **0 / 360** absent-source trials accepted | Works across several edits without needing a shared ID. Twenty-seven positive trials were declined. |
| Echo, by edit | **38 / 40** two-second clean crops, **38 / 40** at 64 kbps MP3, **27 / 40** with added 10 dB noise | Noise was the weakest tested condition. |

For the 350 positive trials where the correct source ranked first, the **median timestamp error was 0 ms** and the **95th percentile was 4 ms**. The 360 absent-source trials reuse 40 underlying recordings. Zero false accepts here still leaves an approximate 95% Wilson upper bound of **8.8%** for the fraction of similar absent-source recordings with any false accept under these test conditions. [Full table, uncertainty, and exact reproduction](docs/results/stage-3.md) · [Per-query raw decisions](docs/results/stage-3-test-queries.csv)

## Where Rust helps

Python and Rust use the same fingerprints, SQLite postings, and decision policy. Rust replaces offset vote accumulation through PyO3. On an **8-core Apple M3 with 16 GiB RAM and an external SSD**, the larger workload used the same **32 ESC-50 queries and 290 FSD50K references** for both engines.

| Measured boundary on the larger workload | Tuned Python p50 | Rust p50 |
| --- | ---: | ---: |
| Vote, rank, and decide, including the Rust call boundary | 285.0 ms | 41.9 ms |
| Warm query, decode through decision | 429.6 ms | 188.8 ms |
| Separate batch audit pass, per query with input verification | 609.1 ms | 300.4 ms |

The warm profile reused one SQLite connection for 96 timed queries per engine. The separate audit pass timed 32 rows per engine and excluded process startup and report writing. Both engines agreed on every result in the full 267-query audit. SQLite lookup is the largest remaining cost in the Rust profile. [Raw Python timings](docs/results/stage-6/tuned-stage4.csv) · [Raw Rust timings](docs/results/stage-6/rust-stage4.csv) · [Batch timings](docs/results/stage-6/cli-parity.json) · [Reproduction commands](docs/results/stage-6.md#reproduce)

The two fresh builds of the 290-recording index took **53.8 s and 71.9 s** including checksums, decoding, fingerprinting, and SQLite writes. The resulting **111.6 MiB** database held **7,042,993** fingerprint occurrences. On the warm profile, p95 fell from **1,032.4 ms to 456.5 ms**. A batch can reuse the built index across many test splits. [Index build rows](docs/results/stage-6/build-stage4.csv) · [Timing protocol and memory use](docs/results/stage-6.md)

![Warm query latency for two workloads. On environmental crops Python took 175 ms and Rust 102 ms. On the cross-dataset workload Python took 430 ms and Rust 189 ms.](docs/results/stage-8-timing.svg)

*Each bar times an entire warm query. Only the voting step moves into Rust, so a faster voting loop translates into a smaller improvement in the whole command.*

The **three-reference listening pack** was close in both runs. Warm p50 was **24.0 ms in Python and 23.4 ms in Rust** in the first run, then **26.8 ms in Python and 27.3 ms in Rust** in the repeat. The p95 lead also changed between runs. Python is the default and Rust is opt-in. [Both timing runs and reproduction](examples/audio-audit/README.md#what-the-measured-run-says)

## What overlap can do to a model score

For this experiment, a small PyTorch classifier learned to label environmental sounds. Each pair of models used the same starting weights, class labels, training budget, and 400 test clips. What changed was the source of 164 three-second training excerpts. One model saw independently recorded examples of the same classes. Its partner saw excerpts taken from 164 of the test recordings.

![Mean accuracy rose from 47.4% to 57.0% on the same test clips after deliberate exposure](docs/demo/leakage-accuracy.svg)

*Average accuracy across five pairs of training runs. Each pair was tested on exactly the same audio. Gains on the full test set ranged from 0.50 to 21.25 percentage points across seeds.*

The increase was largest on the 164 directly exposed clips (**+19.27 points**). On the other 236 clips it was **+2.88 points**, with a source-group interval that includes zero. The result shows one way leakage can inflate a score. It applies to this classifier, split, and exposure rate. The separate 267-clip release audit measured overlap and review outcomes. [All 2,000 paired predictions](docs/results/stage-5-predictions.csv) · [Training recipe and exact reproduction](docs/results/stage-5.md#reproduce)

## Engineering decisions behind the CLI

| Part | What the implementation does | Why an engineer cares |
| --- | --- | --- |
| Signal processing | A Hann window, real FFT, and local peaks turn audio into compact integer keys. Each key combines two frequency bins with their relative delay. | A crop can keep local patterns even when its filename, file hash, and position change. [Fingerprint extraction](src/echo/fingerprint.py) |
| Search and storage | A SQLite index maps each key to recordings and frame positions. Echo skips extremely common keys and counts consistent offsets per candidate. | The index is reusable. Limiting common keys bounds work and can discard evidence on repetitive sounds. [Index](src/echo/index.py) · [Matcher](src/echo/matcher.py) |
| Performance boundary | The optional Rust extension accelerates offset voting through PyO3. Python handles decoding, fingerprints, and the decision policy. | The two engines agreed on all 267 decisions and 1,335 ranked rows in the full replay. [Rust implementation](native/src/lib.rs) · [Parity receipt](docs/results/stage-6/full-parity.json) |
| Review and reproducibility | Checksummed inputs, versioned policy, per-query decisions, ranked intervals, and a standalone HTML reviewer travel with a batch. | An engineer can investigate a rejected candidate or a changed input and reconstruct which evidence led to a split decision. [Use your own folders](docs/demo/ENGINEER-GUIDE.md) |

<details>
<summary>Published evidence index</summary>

<!-- echo-evidence:start -->
| Measured result | Scope | Run |
| --- | --- | --- |
| **333 of 360** matching trials accepted correctly | Held-out trials across 40 positive recordings. 0 of 360 absent-source trials were accepted on this benchmark. | [Stage 3](docs/results/stage-3.md) |
| **137 of 140** confirmed pairs found at the supported offset | Independent waveform checks within the 267-query ESC-50/FSD50K eval audit. | [Stage 4](docs/results/stage-4.md) |
| **+9.60 percentage points** from deliberate training exposure | Mean accuracy rose from 47.4% to 57.0% on the same 400 test files across 5 paired runs. | [Stage 5](docs/results/stage-5.md) |
| **56% less** warm median query time | Rust voting versus tuned Python on the measured ESC-50/FSD50K sample on Apple M3. | [Stage 6](docs/results/stage-6.md) |
<!-- echo-evidence:end -->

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
