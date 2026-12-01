"""Draw the real dog-bark alignment and offset votes from a listening-pack replay."""

import argparse
import json
import os
from pathlib import Path

import numpy as np

from echo.audio import load_audio

PACK = Path(__file__).resolve().parents[1] / "examples/audio-audit"
PAPER, INK, GRID, ACCENT = "#f6f5ed", "#192b29", "#d8ded4", "#a7472b"


def draw(evidence, output):
    os.environ.setdefault("MPLCONFIGDIR", str(output.parent / ".matplotlib"))
    import matplotlib as mpl
    from matplotlib.figure import Figure

    sample_rate = evidence["config"]["sample_rate"]
    hop = evidence["config"]["hop_size"] / sample_rate
    center = evidence["config"]["fft_size"] / (2 * sample_rate)
    case = next(item for item in evidence["cases"] if item["id"] == "esc-dog")
    candidate = case["match"]["candidates"][0]
    trace = case["trace"]
    vote = trace["example_votes"][0]
    with mpl.rc_context(
        {"svg.hashsalt": "echo-audio-lab", "font.family": "DejaVu Sans"}
    ):
        figure = Figure(figsize=(9.6, 4.8), facecolor=PAPER)
        figure.text(
            0.07,
            0.92,
            "How the same bark lines up",
            fontsize=22,
            weight="bold",
            color=INK,
        )
        figure.text(
            0.07,
            0.86,
            "Real ESC-50 query and FSD50K reference  ·  Freesound 207124",
            fontsize=11,
            color=INK,
        )

        for bottom, asset, frame, label, color in (
            (0.64, case["id"], vote["query_frame"], "ESC-50 query", "#526d7a"),
            (
                0.43,
                candidate["asset_id"],
                vote["reference_frame"],
                "FSD50K reference",
                "#126751",
            ),
        ):
            axis = figure.add_axes((0.12, bottom, 0.82, 0.128), facecolor=PAPER)
            time = frame * hop + center
            samples = load_audio(
                PACK / evidence["audio"][asset]["path"], target_rate=sample_rate
            ).samples
            start, end = (
                round((time - 0.07) * sample_rate),
                round((time + 0.37) * sample_rate),
            )
            indices = np.arange(start, end)
            clip = samples[start:end]
            axis.plot(
                indices / sample_rate,
                clip / np.max(np.abs(clip)),
                color=color,
                linewidth=0.65,
            )
            axis.axvline(time, color=ACCENT, linestyle="--", linewidth=1)
            axis.set(
                xlim=(start / sample_rate, end / sample_rate),
                ylim=(-1.05, 1.05),
                yticks=[],
            )
            axis.set_title(
                f"{label}  ·  shared anchor at {time:.3f} s",
                loc="left",
                fontsize=10,
                color=INK,
            )

        axis = figure.add_axes((0.12, 0.105, 0.82, 0.19), facecolor=PAPER)
        winner = candidate["offset_frames"]
        bins = [
            (offset, count)
            for offset, count in trace["exact_offset_bins"]
            if abs(offset - winner) <= 11
        ]
        axis.bar(
            [offset * hop for offset, _ in bins],
            [count for _, count in bins],
            width=hop * 0.72,
            color=[ACCENT if offset == winner else "#6a8d82" for offset, _ in bins],
        )
        axis.set_title(
            f"Exact votes near the winning shift  ·  {trace['exact_winning_bin']:,} at {candidate['offset_seconds']:+.3f} s",
            loc="left",
            fontsize=10,
            color=INK,
        )
        axis.set_xlabel(
            "Reference time minus query time (seconds)", fontsize=9, color=INK
        )
        axis.set_axisbelow(True)
        axis.grid(axis="y", color=GRID)
        for axes in figure.axes:
            axes.spines[:].set_visible(False)
            axes.tick_params(length=0, labelsize=8, colors=INK)
        figure.savefig(output, metadata={"Date": None})

    lines = output.read_text(encoding="utf-8").splitlines()
    output.write_text(
        "".join(line.rstrip() + "\n" for line in lines),
        encoding="utf-8",
        newline="\n",
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--evidence", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    draw(json.loads(args.evidence.read_text(encoding="utf-8")), args.out)


if __name__ == "__main__":
    main()
