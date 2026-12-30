# Production notes — Episode 1

Picture, voice, captions, and the finished cut live under the gitignored
`output/museum-of-almost/episode-01/` folder.

## Deliverable

- Cut: `output/museum-of-almost/episode-01/episode-01.mp4`
- Captions: `episode-01.en.srt`, `episode-01.en.vtt`, `episode-01.en.txt`
- Choice card hold: 18 seconds. No outcome is shown.
- Review package: `output/museum-of-almost/episode-01/review/`
- QC report: `output/museum-of-almost/episode-01/qc/qc-report.json`

## QC

`python3 scripts/qc_episode.py` fails the run if runtime is outside 6–8 minutes, or if there is long silence, black frames, missing captions, a missing choice card, a transcript mismatch, or loudness away from -14 LUFS.

Independent check of this cut:

- Runtime: 372.733 s
- Loudness: -14.0 LUFS, true peak -1.1 dBFS
- No silence of 2 seconds or longer, and no black frames
- Caption files match `narration.txt`
- Choice card starts at 354.78 s and holds 17.95 s, with choices A, B, and C and no outcome
- faster-whisper of the cut and the dry narration recovers the script, including the locked lines the full-file pass dropped

## Music

Ambient bed: John Bartmann, `after-hours-master`.

License: Creative Commons CC0 1.0 Universal.

- Source: https://freemusicarchive.org/music/John_Bartmann/100-ambient-atmospheric-soundtracks-straylight-drones-collection
- Commons: https://commons.wikimedia.org/wiki/File:John_Bartmann_-_after-hours-master.ogg

The bed is looped, ducked under the narration, and normalized near -14 LUFS.

## Rebuild

```bash
python3 scripts/generate_episode_voice.py
python3 scripts/transcribe_episode_chunks.py
python3 scripts/repair_episode_stills.py
python3 scripts/proofread_episode_captions.py
python3 .agents/skills/auto-captions-skill/scripts/captions.py output/museum-of-almost/episode-01/captions/captions.json
python3 scripts/assemble_episode.py
python3 scripts/qc_episode.py
```
