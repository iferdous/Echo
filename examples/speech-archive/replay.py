"""Resolve an untitled speech excerpt using Echo's production batch and review CLI."""

import argparse
import csv
import subprocess
import sys
from pathlib import Path

import soundfile as sf

from echo.artifacts import new_output_directory, sha256_file
from echo.datasets import Asset, write_manifest

HERE = Path(__file__).resolve().parent
POLICY = HERE.parents[1] / "docs/results/stage-3-policy.json"
REVISION = "librosa-data-5285c94"
# Keys name the upstream utterance. Values pin the distributed Ogg bytes.
SOURCES = {
    "5703-47212-0000": "a284612b46af0535f7e1873758c4387bb8369f6dbbe192ffdec1f171108f98dd",
    "3436-172162-0000": "780e482b52f2c8a500356babf60178ce005449cc171a8537eb3ef2961eb3e855",
    "198-209-0000": "0473ba9613befa1026db5e254546f105aeffba8366b5468fc5e8d474d844ca1d",
}


def echo(*args):
    subprocess.run([sys.executable, "-m", "echo", *args], check=True)


def replay(out):
    recordings = HERE / "recordings"
    for stem, expected in SOURCES.items():
        if sha256_file(recordings / f"{stem}.ogg") != expected:
            raise ValueError(f"Original recording changed: {stem}")

    with new_output_directory(out):
        assets = [
            Asset(
                title,
                "LibriSpeech",
                REVISION,
                f"{stem}.ogg",
                "reference",
                sha256=SOURCES[stem],
            )
            for stem, title in [
                ("5703-47212-0000", "ashiel-mystery"),
                ("3436-172162-0000", "age-of-chivalry"),
            ]
        ]
        write_manifest(out / "catalog.csv", assets)
        echo(
            "index",
            out / "catalog.csv",
            "--root",
            recordings,
            "--out",
            out / "index.sqlite",
        )

        incoming = out / "incoming"
        incoming.mkdir()
        for stem, name in [
            ("5703-47212-0000", "untitled"),
            ("198-209-0000", "outside"),
        ]:
            with sf.SoundFile(recordings / f"{stem}.ogg") as audio:
                audio.seek(4 * audio.samplerate)
                samples = audio.read(3 * audio.samplerate, dtype="float32")
                sf.write(
                    incoming / f"{name}.wav",
                    samples * 0.5,
                    audio.samplerate,
                    subtype="PCM_16",
                )
        echo(
            "data",
            "manifest",
            incoming,
            "--dataset",
            "inbox",
            "--role",
            "query",
            "--revision",
            "v1",
            "--out",
            out / "queries.csv",
        )
        audit = out / "audit"
        echo(
            "audit",
            out / "queries.csv",
            "--root",
            incoming,
            "--index",
            out / "index.sqlite",
            "--policy",
            POLICY,
            "--out",
            audit,
        )
        echo("review", audit, "--out", audit / "review.html")
        with (audit / "queries.csv").open(encoding="utf-8", newline="") as stream:
            rows = {row["query_id"]: row for row in csv.DictReader(stream)}
        excerpt = rows["inbox:untitled.wav"]
        if (
            excerpt["decision"] != "matched"
            or excerpt["best_reference"] != "ashiel-mystery"
            or abs(float(excerpt["offset_seconds"]) - 4.0) > 0.008
            or rows["inbox:outside.wav"]["decision"] != "no_match"
        ):
            raise ValueError(
                f"Decisions disagree with the known edit and control: {rows}"
            )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    replay(parser.parse_args().out)
