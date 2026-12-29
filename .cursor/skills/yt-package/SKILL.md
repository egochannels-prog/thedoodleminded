---
name: yt-package
description: >-
  Write and lint the title and thumbnail for a YouTube video as one pairing,
  checking truncation, duplication and vagueness before publish. Use for
  "title ideas", "what should I call this", "thumbnail text", "my CTR is
  bad", packaging, or any request to rename or repackage an existing video.
---

# yt-package

The title and the thumbnail are ONE unit. Writing them separately is why most packaging fails: the
thumbnail repeats the title, and half the click surface says the same thing twice.

```bash
python3 "$SKILL_DIR/title.py" --title "..." --thumb "AI RAN IT"
python3 "$SKILL_DIR/title.py" titles.txt            # one per line, ranked
```

Before running the helper, set `SKILL_DIR` to the full path to the directory containing this
`SKILL.md`. Claude Code provides that path as `CLAUDE_SKILL_DIR`; other agents should resolve it from
the loaded skill file. Do not assume the user's working directory is the skill directory.

## Before you write

1. Look for `youtube-voice.md` in the current project, then
   `~/.youtube-agent-skill/voice.md`. If neither is readable, ask for a sample or voice
   preferences. Do not create or update a profile unless the user asks.
2. Never invent a number, a result or a source. If a figure would strengthen it and you do not have
   one, ask for it or write the line without it.

## Rules the tool enforces, and why

- The tool flags titles over **60 characters** for desktop and **40** for mobile as rough display
  cues, not fixed YouTube rules. The documented title limit is **100 characters**; actual
  truncation varies by surface and device. See [YouTube's video settings](https://support.google.com/youtube/answer/57404?hl=en).
- **The thumbnail must not repeat the title.** Different words, same promise.
- **Three words maximum on the thumbnail.** At feed size a fourth word is a grey smear.
- **A number, a name or a date** beats every adjective available to you.
- **Two all-caps words is the ceiling** before a title reads as spam.

## Write ten, keep two

Generate ten titles, run them all through `title.py`, show the user the top three with their scores
and the specific issue on each. For the winner, write the thumbnail brief: the expression, the
framing, the three words, and what the background has to do to hold contrast at feed size.

## The gate

Nothing here publishes. This skill writes and you publish. Every output ends in a block the user
copies, and the last line of every run is the question: **ship it, or change it?**
