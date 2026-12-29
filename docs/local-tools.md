# Local narration and caption tools

These tools are for later long-form work: Kokoro CPU narration, faster-whisper word timing, burned captions, and loudness checks. The current pipeline still generates voice with Edge TTS. Do not treat this install as a voice-engine switch.

## What gets installed

| Tool | Role | License |
|------|------|---------|
| [Kokoro-82M](https://huggingface.co/hexgrad/Kokoro-82M) via `kokoro==0.9.4` | Local CPU narration | Apache-2.0 |
| `espeak-ng` | Kokoro/misaki fallback for out-of-dictionary English | GPL-3.0 (system package) |
| `faster-whisper==1.2.1` with `av==18.1.1` | CPU word timestamps (`device="cpu"`, `compute_type="int8"`). PyAV 19 breaks 1.2.1 audio decode, so `av` is pinned below 19. | MIT |
| DejaVu Sans, Liberation Sans, Noto Sans | Caption fonts for libass burn-in | Bitstream Vera / OFL-style distro fonts |
| FFmpeg with `subtitles`/`ass`, `loudnorm`, `ebur128` | Caption burn-in and loudness | already required |

Python must be 3.10–3.12. Kokoro 0.9.4 does not support 3.13+.

Model weights download on first use into the Hugging Face cache (`~/.cache/huggingface`). They are not stored in git.

## Fresh checkout

```bash
cd /path/to/thedoodleminded
bash scripts/setup_local_tools.sh
source .venv/bin/activate
python scripts/verify_local_tools.py
```

`scripts/setup_local_tools.sh` installs system packages with apt, creates `.venv`, installs `requirements.txt` (including Edge TTS), installs CPU-only PyTorch, then installs `requirements-local.txt`.

Caption burn-in should use:

- family: `DejaVu Sans`
- file: `/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf`

Later mixing should normalize program loudness to about **-14 LUFS**. This install only confirms that FFmpeg can run `loudnorm` and `ebur128`.

Verification writes short clips under `output/local-tools-verify/`, which is gitignored.
