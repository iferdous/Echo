# Two real-audio films

[Watch the dataset audit](https://iferdous.github.io/Echo/#dataset-film) · [Watch the audiobook search](https://iferdous.github.io/Echo/#archive-film)

The audio comparisons use actual files from the two runnable examples. The first film plays 2.6 s starting at 1.100 s in the ESC-50 query, then the same duration starting at 1.716 s in the candidate. The second plays the entire three-second anonymous speech query and seconds 4–7 of the catalog recording. The waveforms are peak envelopes, normalized independently for display. The playback windows follow the offset in the CLI output.

The edit includes an ElevenLabs narration track for each film (Alice, Multilingual v2). The narrator explains the example. All barks and audiobook speech in the listening comparisons come from the credited source recordings. The bark is from ahill86’s Freesound recording (CC0) and Karol J. Piczak’s ESC-10 excerpt (CC BY 3.0). The audiobook is Marion Bryce’s *The Ashiel Mystery*, read by Garth Comira, from LibriSpeech (CC BY 4.0). The archive example trims the recording and halves its amplitude for the incoming clip. Both films trim the listening windows and apply short edge fades. [Dog recording, credits and license links](../../../examples/audio-audit/README.md#sources-and-redistribution) · [Speech recordings, credits and license links](../../../examples/speech-archive/README.md#data-and-attribution)

## Rebuild from a fresh checkout

Production Echo uses only its usual Python dependencies. The optional render setup needs Node 22+, HyperFrames 0.9.82, GSAP 3.14.2, a supported Chrome installation and FFmpeg with FFprobe. The narration takes and the two review screenshots used by the edit are included. The dataset screenshot is the listening lab’s decision strip with the separate dog selected. The archive screenshot shows the expanded `outside.wav` row in the generated HTML report.

```bash
uv sync --locked
films=.local/film-build
uv run --no-sync python scripts/run_audio_lab.py --check --out "$films/environment"
uv run --no-sync echo-audit audit "$films/environment/queries.csv" \
  --root examples/audio-audit --index "$films/environment/index.sqlite" \
  --policy docs/results/stage-3-policy.json --out "$films/environment/audit"
uv run --no-sync python examples/speech-archive/replay.py --out "$films/speech"

npm install --prefix "$films/tools" --no-audit --no-fund --save-exact gsap@3.14.2
uv run --no-sync python scripts/prepare_showcase_films.py \
  --environment "$films/environment" --speech "$films/speech" \
  --gsap "$films/tools/node_modules/gsap/dist/gsap.min.js" --out "$films/compositions"
npx --yes hyperframes@0.9.82 browser ensure
for film in dataset archive; do
  npx --yes hyperframes@0.9.82 lint "$films/compositions/$film"
  npx --yes hyperframes@0.9.82 render "$films/compositions/$film" \
    --fps 24 --quality standard --workers 1 --output "$PWD/$films/$film-render.mp4"
  ffmpeg -i "$films/$film-render.mp4" -i "examples/audio-audit/films/$film.vtt" \
    -map 0:v:0 -map 0:a:0 -map 1:s:0 -c copy -c:s mov_text \
    -metadata:s:s:0 language=eng -disposition:s:0 0 -movflags +faststart "$films/$film.mp4"
done
```

The materializer reads the winning ID, offset, and aligned vote count from the new audit’s candidate CSV. It mixes each source excerpt into a measured pause in the narration and builds a seekable HTML composition. Pages serves H.264/AAC MP4s and English WebVTT. The downloadable MP4s also carry an English subtitle track. [Composition source](template.html) · [Published videos, posters and captions](../../../examples/audio-audit/films)
