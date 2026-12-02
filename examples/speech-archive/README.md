# Recover a missing audiobook credit

An editor has a three-second speech file called `untitled.wav`. The catalog has two audiobook readings with known credits. Can Echo place the excerpt in one of them? A second incoming clip comes from a reading deliberately left out of the catalog.

## Run the example

From the repository root, use a fresh output directory.

```bash
uv sync --locked
uv run --no-sync python examples/speech-archive/replay.py --out .local/speech-archive
```

Open `.local/speech-archive/audit/review.html` and expand the two rows. To inspect the same material one file at a time, run the regular matcher.

```bash
uv run --no-sync echo-audit match .local/speech-archive/incoming/untitled.wav \
  --index .local/speech-archive/index.sqlite --policy docs/results/stage-3-policy.json --json
```

| Incoming file | Best catalog candidate | Aligned votes | Decision |
| --- | --- | ---: | --- |
| `untitled.wav` | *The Ashiel Mystery* at +4.000 s | 2,687 | Matched. Listen four seconds into Garth Comira’s reading to confirm the credit. |
| `outside.wav` | *The Age of Chivalry* | 8 | No match accepted. Leave the credit unresolved. |

The script decodes the three checked-in Ogg files with the project's existing SoundFile dependency. It indexes two complete readings and exports seconds 4–7 of the first and third readings as 16-bit WAV files at half amplitude. Both incoming files receive anonymous names and the same edit. This gives us a known time and an absent-source control. The matching command receives the audio, the index, and the frozen policy. The editor supplies the credit from the catalog after reviewing the candidate.

The wrapper calls the standard `index`, `data manifest`, `audit`, and `review` commands. It checks the returned ID, the time within one fingerprint frame (8 ms), and the absent-source decision. The two references produced 38,356 indexed landmarks. The top match covered 96.5% of the query's duration between supporting anchors. Compare the runner-up’s seven votes with the winner's 2,687. The held-out reading still gets ranked candidates, which the reviewer marks as declined. [Audit receipt](results/audit.json) · [Both decisions](results/queries.csv) · [All four candidates](results/candidates.csv)

## What does acoustic search cost?

We compared hashing the complete incoming file and looking up its SHA-256 with running the default Python acoustic matcher on that same file. On an eight-core Apple M3 with 16 GiB RAM and an external SSD, each method queried two indexed recordings. One unmeasured pass warmed both methods. Eleven paired passes then alternated method order, producing 66 measurements across three query files. Both indexes were already in memory or open. Each timer starts before reading the query and ends when its result is available. Index construction, process startup, and report writing are excluded.

| Measured query | SHA-256 lookup, median | Echo, median | Outcome |
| --- | ---: | ---: | --- |
| Original *Ashiel Mystery* Ogg, byte-identical control | 0.106 ms | 133.05 ms | Both identified the source. |
| Three-second quieter WAV excerpt | 0.131 ms | 20.20 ms | Only Echo identified the source. |
| Three-second excerpt from a withheld reading | 0.125 ms | 31.28 ms | Both declined. |

The identical control is longer than either excerpt. Compare methods within each row. A checksum is enough for an exact file copy. Acoustic search earns its extra work on the edited file. Two references and three queries show the difference in capabilities and cost for this archive. They do not estimate archive-scale throughput. [Raw per-call timings](results/timings.csv) · [Input digests and machine-readable medians](results/timings.json)

After running the example above:

```bash
uv run --no-sync python examples/speech-archive/benchmark.py \
  --run .local/speech-archive --out .local/speech-archive-benchmark
```

## Data and attribution

We selected the three LibriSpeech audiobook examples distributed in librosa’s public audio collection. This is a controlled edit on actual human speech. These two queries demonstrate source recovery and an abstention. They are too few to estimate accuracy on speech archives.

| Upstream utterance | Work, author and reader | Role |
| --- | --- | --- |
| [5703-47212-0000](https://github.com/librosa/data/blob/5285c94e33c74bbe97501f5c9fa95e5e2ce55d48/audio/5703-47212-0000.toml) | *The Ashiel Mystery*, Marion Bryce, read by Garth Comira | Indexed and excerpted |
| [3436-172162-0000](https://github.com/librosa/data/blob/5285c94e33c74bbe97501f5c9fa95e5e2ce55d48/audio/3436-172162-0000.toml) | *The Age of Chivalry*, Thomas Bulfinch, read by Anders Lankford | Indexed distractor |
| [198-209-0000](https://github.com/librosa/data/blob/5285c94e33c74bbe97501f5c9fa95e5e2ce55d48/audio/198-209-0000.toml) | *Sense and Sensibility*, Jane Austen, read by Heather Barnett | Excerpted, withheld from index |

LibriSpeech was prepared by Vassil Panayotov and collaborators from LibriVox readings. All three distributed Ogg recordings and the example edits are available under CC BY 4.0. Echo ships the Ogg files unmodified and checks their SHA-256 values before running. The film plays the edited excerpt. [LibriSpeech SLR12 and license](https://www.openslr.org/12/) · [CC BY 4.0 terms](https://creativecommons.org/licenses/by/4.0/) · [Upstream audio collection](https://github.com/librosa/data/tree/5285c94e33c74bbe97501f5c9fa95e5e2ce55d48/audio)
