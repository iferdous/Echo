"""Build two seekable HyperFrames compositions from live Echo audit rows and real audio."""

import argparse
import csv
import json
import shutil
from pathlib import Path

import numpy as np
import soundfile as sf

from echo.artifacts import new_output_directory
from echo.audio import load_audio

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "docs/demo/films"
ENV = ROOT / "examples/audio-audit/audio"
BOOK = ROOT / "examples/speech-archive/recordings"
RATE = 44100


def read_rows(path):
    with path.open(newline="", encoding="utf-8") as stream:
        return list(csv.DictReader(stream))


def level_envelope(samples):
    # Each bar covers an equal interval. Normalize each track for visual comparison.
    peaks = np.array([np.max(np.abs(chunk)) for chunk in np.array_split(samples, 256)])
    return np.round(peaks / max(peaks.max(), 1e-9), 3).tolist()


def prepare(name, audit, query_path, reference_path, query_id, control_id, gsap, out):
    rows = read_rows(audit / "queries.csv")
    query = next(r for r in rows if r["query_id"] == query_id)
    control = next(r for r in rows if r["query_id"] == control_id)
    winner = next(
        r
        for r in read_rows(audit / "candidates.csv")
        if r["query_id"] == query_id and r["accepted"] == "True"
    )
    if query["decision"] != "matched" or control["decision"] != "no_match":
        raise ValueError(
            "Film receipts require one match and one absent-source control"
        )
    offset = float(winner["offset_seconds"])
    dog = name == "dataset"
    excerpt = load_audio(query_path, target_rate=RATE).samples
    reference = load_audio(reference_path, target_rate=RATE).samples
    narration = load_audio(ASSETS / f"{name}-narration.mp3", target_rate=RATE).samples

    # Insert two listening windows into an actual pause in the narration.
    cut, listen, sample_at = (9.64, 2.6, 1.1) if dog else (6.7, 3.0, 0.0)
    lead, gap = 0.45, 0.42
    begin = lead + cut + gap
    second = begin + listen + gap
    resume = second + listen + gap
    end = resume + len(narration) / RATE - cut + 0.9
    duration = np.ceil(end * 24) / 24
    mix = np.zeros(round(duration * RATE), dtype=np.float32)

    def place(audio, start, gain=1.0):
        i = round(start * RATE)
        mix[i : i + len(audio)] = audio * gain

    def sample(audio, start):
        i = round(start * RATE)
        part = audio[i : i + round(listen * RATE)].copy()
        # Very short fades suppress pops at the cut boundaries.
        edge = round(0.008 * RATE)
        part[:edge] *= np.linspace(0, 1, edge)
        part[-edge:] *= np.linspace(1, 0, edge)
        return part

    place(narration[: round(cut * RATE)], lead)
    place(sample(excerpt, sample_at), begin)
    place(sample(reference, offset + sample_at), second)
    place(narration[round(cut * RATE) :], resume)
    out.mkdir()
    sf.write(out / "soundtrack.wav", mix, RATE)
    shutil.copyfile(gsap, out / "gsap.min.js")
    shutil.copyfile(ASSETS / f"{name}-review.png", out / "review.png")
    data = {
        "name": name,
        "offset": offset,
        "score": int(winner["score"]),
        "winner": winner["reference_id"],
        "control": control["decision"],
        "begin": begin,
        "second": second,
        "listen": listen,
        "sampleAt": sample_at,
        "starts": [
            0,
            begin - 0.45,
            resume + (6.8 if dog else 2.5),
            resume + (20.7 if dog else 13.0),
        ],
        "query": level_envelope(excerpt),
        "reference": level_envelope(reference),
        "queryLength": len(excerpt) / RATE,
        "refLength": len(reference) / RATE,
    }
    template = (ASSETS / "template.html").read_text(encoding="utf-8")
    (out / "index.html").write_text(
        template.replace("__DATA__", json.dumps(data)).replace(
            "__DURATION__", str(duration)
        ),
        encoding="utf-8",
    )
    print(
        f"{name}: duration {duration:.3f}s, A {begin:.2f}s, B {second:.2f}s, voice resumes {resume:.2f}s"
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ["environment", "speech", "gsap", "out"]:
        parser.add_argument(f"--{name}", type=Path, required=True)
    args = parser.parse_args()
    with new_output_directory(args.out):
        prepare(
            "dataset",
            args.environment / "audit",
            ENV / "esc-dog.wav",
            ENV / "catalog-dog.wav",
            "esc-dog",
            "other-dog",
            args.gsap,
            args.out / "dataset",
        )
        prepare(
            "archive",
            args.speech / "audit",
            args.speech / "incoming/untitled.wav",
            BOOK / "5703-47212-0000.ogg",
            "inbox:untitled.wav",
            "inbox:outside.wav",
            args.gsap,
            args.out / "archive",
        )


if __name__ == "__main__":
    main()
