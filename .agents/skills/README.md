# Episode skills

Project skills for The Museum of Almost live in `.agents/skills/` and are
mirrored at `.cursor/skills/`.

| Skill | Role | License evidence |
| --- | --- | --- |
| `clay-choice-story` | Write a 6–8 minute clay choice episode package | Original to this repo. No third-party license claimed. |
| `youtube-skill` | Package a finished video: title, description, chapters, tags, thumbnail, local review pack | MIT. Copied from `social-media-skills/youtube-skill` at commit `0ea92bf1ecd0096ac1bcfcb8afad5a0d25aa7748`. See `youtube-skill/LICENSE`. |
| `auto-captions-skill` | Transcribe, proofread, write SRT/VTT, optional burn-in | MIT. Copied from `social-media-skills/auto-captions-skill` at commit `ee1c465277e74797f5268d5a0f678665c32756fe`. See `auto-captions-skill/LICENSE`. |

The skills installer copies a skill folder. Those two upstream folders do not
contain the repo-root MIT `LICENSE`, so the license file was copied in beside
each `SKILL.md`. Font files in both skills ship with SIL Open Font License
1.1 notices (`fonts/OFL-*.txt`). The YouTube skill's YuNet model ships with
`models/LICENSE-YuNet.txt` (MIT, Copyright 2020 Shiqi Yu).

This production writes a local review package. `youtube-skill` can upload
through WoopSocial after a yes. Do not upload unless YouTube credentials are
present and the user approves.

`skills-lock.json` records the install source, commit, and content hash.
