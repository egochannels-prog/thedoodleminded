# Vendored skills

Skills under `.cursor/skills/` are either copied from MIT sources or written for TheDoodleMinded.
Each copied skill keeps the upstream `LICENSE` file. Copies of those licenses also live in
`_licenses/`.

## Installed from MIT sources

| Skill | Upstream | Commit | License |
| --- | --- | --- | --- |
| `yt-script` | https://github.com/mohammedsadeghi/youtube-agent-skill | `177ac43ec05398c2eaa2613226cf318a2ba78187` | MIT |
| `yt-package` | same | same | MIT |
| `yt-chapters` | same | same | MIT |
| `yt-seo` | same | same | MIT |
| `topic-scout` | https://github.com/ITZSHOAIB/youtube-creator-skills | `b27b683123ea2e5c1e4f6a043afa1898510ea06f` | MIT |
| `fact-check` | same | same | MIT |
| `youtube-thumbnail` | same | same | MIT |

`youtube-agent-skill` copyright: 2026 Jake Schincariol and 2026 Mohammad Sadeghi (adaptations).
`youtube-creator-skills` copyright: 2026 ITZSHOAIB.

Sibling skills from those repos were left out on purpose. This pipeline only runs the seven names above.

## Written for this channel

| Skill | Notes |
| --- | --- |
| `longform-psychology` | Original channel skill. Wins when a vendored skill conflicts with channel rules. |

## Studied, not copied

| Source | License | What we used |
| --- | --- | --- |
| https://github.com/OpenMontageInc/OpenMontage | AGPL-3.0 | Public workflow idea only: staged production with gates (research, proposal, script, scene plan, assets, edit, compose) and human approval before the next stage. No source, manifests, or skills were copied. |
| https://github.com/summitsingh/ai-video-factory | MIT | Public README pattern only: citation checks, ~150 words per minute, duration enforcement, chapters, thumbnail, QC. Code was not vendored; later pipeline workers own implementation. |

## Skipped for vendoring

| Source | Why |
| --- | --- |
| https://github.com/harry0703/MoneyPrinterTurbo | MIT, but built for 15–60 second clips and has no chapter pacing for a 25–30 minute narration. |
| https://github.com/SahilFruitwala/content-skills | GitHub license detection reports `NOASSERTION`. A LICENSE file in the repo is MIT text, but the assignment skips vendoring. Hook ideas were rewritten into `longform-psychology` in original wording. |
| https://github.com/krish9937/claude-video-studio | No repository license. Hook ideas were rewritten into `longform-psychology` in original wording. Bundled third-party folders are out of scope. |
