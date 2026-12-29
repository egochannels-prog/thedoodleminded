---
name: longform-psychology
description: >-
  Produce a researched 25–30 minute English psychology episode for
  TheDoodleMinded: topic brief, sourced claims, retention map, chapter
  script, fact-check gate, Ahad pencil-sketch visuals, and review packaging.
  Use for long-form scripts, episode outlines, psychology explainers, hooks
  for this channel, or any request to write the next TheDoodleMinded video.
  Channel rules in this skill override generic YouTube skills.
---

# Long-form psychology — TheDoodleMinded

Channel contract for one English episode. Read `config/channel.yaml` and
`data/topics.json` before writing. Use the sibling skills in `.cursor/skills/`
for the jobs they own. When those skills disagree with this file, this file wins.

This skill writes and gates. It does not publish. Human review still happens
before anything goes public. Private YouTube upload stays private until approval.

## Channel

- Name: TheDoodleMinded (`@TheDoodleMinded`)
- Niche: psychology, explanatory, English
- Length: 25–30 minutes spoken. About 3,900–4,400 words at ~150 words per minute.
- Structure: 10–12 chapters in three acts. A visual change every 12–20 seconds.
- Host figure: Ahad. Young adult man, round face, short dark messy hair,
  expressive eyes, simple casual hoodie.
- Look: hand-drawn pencil sketch, soft shading, warm cream paper, clean
  linework, no text, no watermark. Lock this style on every still.
- Voice: calm, specific, second person when it helps, never a lecture and
  never a diagnosis.
- Existing topic list: `data/topics.json`. Rank new ideas against that list.
  Do not copy a previous episode's angle.

Shorts stay on the existing 30–45 second path. This skill is for long-form.

## Hard limits

Psychology here explains research. It does not treat, diagnose, or coach
manipulation.

- No medical, psychiatric, or therapeutic advice. No "you have X". No dosing,
  no "stop your medication", no crisis instructions beyond pointing a viewer
  in distress toward local emergency help.
- No manipulation tactics presented as instructions: pickup lines, dark-triad
  playbooks, gaslighting how-to, guilt scripts, or "tricks" framed as ways to
  control another person. A topic such as charisma can explain what studies
  measured. It cannot teach the viewer how to steer someone.
- No invented studies, sample sizes, quotes, or percentages. If a figure
  cannot be sourced, drop the figure.
- No copyrighted script, lyric, or long quotation. Short attributed quotes
  only when the wording itself is the evidence.
- Claims stay inside the study: population, method, and what later work failed
  to replicate. Popular TED-talk versions of an effect get the midpoint test
  below.

If a draft crosses a limit, rewrite it. Do not ship a disclaimer in place of
the rewrite.

## Sibling skills

| Job | Skill | Channel override |
| --- | --- | --- |
| Rank topics | `topic-scout` | Psychology only. English. Rank against `data/topics.json`. Channel memory is `config/channel.yaml` plus this skill. `CHANNEL_MEMORY.md` is optional. Skip Video Kit; this skill owns the episode after a topic is chosen. No private analytics required. |
| Hooks and spoken draft | `yt-script` | Use `hookscore.py` as a wording check. Then apply the episode shape below. Long-form is 25–30 minutes, not a 15-second Short. |
| Titles | `yt-package` | Honest psychology promise. No diagnosis bait. No "trick to control people". |
| Chapters | `yt-chapters` | Target 10–12 chapters. First stamp `00:00`. Each chapter at least 10 seconds. Retitle drafts as the promise of the section. |
| Description and tags | `yt-seo` | First two lines state the viewer question. Include sources the script named. |
| Claims | `fact-check` | Run before voice or images. Unresolved claims fail the script gate. Prefer papers, replications, and reviews over listicles. |
| Thumbnail | `youtube-thumbnail` | Ahad, pencil sketch, cream paper. Thumbnail text stays short and must not repeat the title. Do not generate a final thumbnail until the concept is approved for the review package. |

`yt-script` looks for `youtube-voice.md`. If that file is missing, use the
voice notes in this skill. Do not block on a voice profile.

## Stage gates

Work one stage at a time. A later stage does not start on a failed gate.
These are workflow rules for this channel, not a copy of another project's
files.

1. **Topic.** Scout or accept a psychology question. Write a one-page brief:
   viewer situation, question, why this channel, what would make the episode
   fail.
2. **Research.** Collect sources before prose. Every study the script will
   name needs a note: citation, URL, what it actually found, limits.
3. **Retention map.** 10–12 chapter promises, open loops (at most two),
   first payoff, midpoint correction, closing return.
4. **Script.** Spoken chapter script plus beat list. Each beat has narration
   and an Ahad visual. Duration check at 150 wpm. Expand thin chapters;
   cut padding.
5. **Script gate.** Fact-check plus the editorial checklist below. Fail
   sends the draft back to script. Voice and images wait.
6. **Scene plan and assets.** One still per beat, style locked. Reject a
   stick-figure placeholder.
7. **Edit and QA.** Captions, chapters, loudness, duration, silence, black
   frames, transcript match. Repair the failed beat, then recheck.
8. **Package and review.** Thumbnail, title options, description, chapters,
   sources, MP4. Local review first. No public publish from this skill.

Checkpoints belong beside the run: brief, sources, retention map, script,
fact-check, scene list. If the script changes, the fact-check is stale.

## Episode shape

Hooks use attention, and the claims stay checkable. Rewrite any outside hook
formula into this channel's voice. Do not paste another skill's examples.

**Open**

- First 3 seconds: a situation the viewer has lived. No greeting, no channel
  name, no "in this video".
- By 20 seconds: name the question and why it matters to them.
- By 45 seconds: promise the payoff, and hint that the obvious answer is
  incomplete.
- First real payoff before 3 minutes, then open the next question.

**Hold**

- One idea per beat. Say what is on screen: Ahad in the lived situation,
  not a floating diagram with no person.
- Re-hook at every chapter start with stakes, a contradiction, or a
  countdown. Skip empty lines such as "moving on".
- Keep at most two open loops, and close them.
- Specific beats vague. A named study or a concrete scene beats "studies
  show" or "unlock your mind".
- The opening can be visual, spoken, and (on the thumbnail only) a few
  words. Scene stills themselves carry no text.
- Write several hook options, score them, keep the two that match the
  title. A hook that the episode does not pay off is a failed hook.
- No throat-clearing, subscribe pitch, or logo beat in the open.

**Turn and close**

- Midpoint: show where the popular version of the effect fails, was
  overstated, or did not replicate. Stay with the evidence.
- End by returning to the opening situation, with one practical takeaway
  the viewer can notice in their own life. No diagnosis language.
- One ask at the close, after the payoff. Not three.

Estimate runtime at 150 words per minute. A 25-minute floor is 3,750 words;
aim inside 3,900–4,400 so pauses and chapter breaths still land inside
25–30 minutes.

## Research notes

For each named study or statistic, record:

- Claim as the script will say it
- Source title, authors or body, year, URL
- What the source supports, in narrower words if needed
- Limits: sample, culture, lab vs life, failed replication
- Status: supported, qualified, or unresolved

Unresolved central claims fail the script gate. A citation URL must be a
real page that was opened, not a guessed link.

## Visuals

Every beat prompt includes Ahad and the locked style from
`config/channel.yaml`. Prefer a readable action: pausing in a doorway,
staring at an unsent text, sitting with a friend in silence. Keep faces
consistent. No photoreal celebrity, no gore, no sexual content, no text in
the image.

## Packaging

- Title: the viewer question or the incomplete obvious answer. Under
  YouTube's length limit. No all-caps shouting, no fake urgency.
- Thumbnail: Ahad plus a short phrase that does not repeat the title.
- Description: viewer question first, then chapters, then sources.
- Chapters: 10–12, starting at `00:00`.

## Editorial checklist (script gate)

Fail the gate if any item is true:

- Runtime estimate outside 25–30 minutes, or word count far from 3,900–4,400
  without a documented pause budget
- Fewer than 10 or more than 12 chapters
- Greeting or channel intro in the first 3 seconds
- No lived situation in the open, or no payoff before 3 minutes
- More than two open loops, or a loop left open
- A named study with no source note
- Medical advice, diagnosis, or manipulation-as-instruction
- Visuals that drop Ahad or the pencil-sketch lock
- Title or thumbnail promises something the script does not deliver

Pass only when the fact-check has no unresolved blocker and the checklist
is clean. Then stop. Later workers own voice, assembly, QC, and the episode
render.
