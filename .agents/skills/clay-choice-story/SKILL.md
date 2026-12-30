---
name: clay-choice-story
description: >-
  Write a short clay-figure choice episode: 6–8 minutes, clay-figure stills,
  one locked character bible, and an ending that stops on a viewer choice with
  no outcome shown. Use when writing The Museum of Almost or any clay choice
  story, beats, boards, scene list, or story package. Do not use this skill to
  generate narration audio, stills, captions, or the finished video.
---

# Clay choice story

Use this skill to write the story package for a short clay choice episode.
Another worker or later pipeline step owns voice, stills, assembly, captions,
and packaging. This skill stops at the written story, the locked bible, and
the scene boards.

## Format

- Runtime: **6–8 minutes** of finished video, including the choice card.
- Spoken narration: **900–1,150 words**. Count the words. If the count is
  outside that range, rewrite before handing the package on.
- Picture: **clay-figure stills**. One still per beat or scene. Camera motion
  is added later. Do not plan stick figures, pencil sketches, or live action.
- Cast and places stay consistent because every visual prompt copies the
  **locked character bible**. Write the bible before the scene list.
- The last spoken beat sets up a choice. The last **15–20 seconds** are a
  readable choice card. Hold the card. Show **no outcome**.

Psychology explainers, topic lists, and long 8–12 minute lecture scripts are
out of scope.

## Locked character bible

Write `character-bible.md` and treat it as locked for the rest of the episode.

For each recurring figure or place, record:

- name and role
- age band, face, hair, body, clothes, colors, and materials
- clay look: handmade figures, visible fingerprints or tool marks, matte
  surfaces, miniature set, practical light
- what must never change between stills

Episode 1 needs Nell, the clerk, the father, the museum, and the station.
Include the coat she almost bought if that beat is in the episode.

Every scene visual must repeat the locked names and the locked look. If a
still would need a new face, costume, or set that the bible does not name,
add it to the bible first, then lock it. Failed consistency later means
regenerate the still. Do not quietly rewrite the bible to match a bad still.

Do not invent a second art style. The current repo's pencil-sketch character
is not this episode's look.

## Story shape

Write original fiction. No copyrighted plot, lyric, or character.

A clay choice episode:

1. Opens on a specific almost: a missed moment, an unsaid sentence, a thing
   left undone.
2. Introduces a rule the viewer can repeat in one sentence.
3. Lets the protagonist test the rule once, cheaply, so the cost is felt.
4. Brings the real almost back, and names the price of a second return.
5. Stops on the choice. The story does not pick for the viewer.

Keep the tone close and quiet. Show objects, rooms, and faces. Do not lecture.

## Ending: viewer choice, no outcome

The episode ends on a question the viewer can answer in the comments.

- Put the question and every option on the choice card, and again in the
  description.
- Each option must be a real next action, written so a later episode can
  follow it.
- Do not hint which option is safe, kind, or correct.
- Do not show, narrate, or board what happens after the pick.
- Do not add a stinger, moral, or "we'll see next time what she chose."
- The choice card is picture and text. If the question is also spoken, speak
  it before the card, then hold the card in silence or under the music bed
  only. Leave room for the 15–20 second hold inside the 6–8 minute runtime.

## Episode 1 of The Museum of Almost

When the episode is The Museum of Almost, episode 1, use these locked facts.
Do not replace them with a different plot.

Nell misses her father's last bus. That night she finds a museum that was not
on the street yesterday. The clerk returns things people almost did. The first
return is free. After that, the museum charges a memory Nell has not lived yet.

Beats, in order:

1. Nell on the empty platform, holding the sentence she never said.
2. The museum door, and the rule: one almost, returned once, for free.
3. She returns a coat she almost bought, feels the warmth, then loses it.
4. She asks to return the sentence. The clerk says it is filed under her
   name, in the future room, because she still has not said it.
5. The clerk offers the second return, and names the price: tomorrow's memory.
6. The episode stops on the choice card. No outcome is shown.

On screen and in the description:

**What should Nell do?**

- **A.** Return the sentence, and pay with tomorrow.
- **B.** Leave the sentence in the museum, and try to say it herself.
- **C.** Ask the clerk what he once returned, and what it cost him.

Each option gets its own consequence episode later. Episode 2 stays unmade
until a choice is selected. This run may outline the three consequences. It
does not write or board those episodes as finished stories, and it does not
hint which choice is safe.

The clerk has no personal name in the plan. Call him the clerk unless a later
locked bible gives him a name. Do not invent a fourth choice.

## Story package

Write these files into the episode output folder. Do not generate the video
from this skill.

| File | What it holds |
| --- | --- |
| `character-bible.md` | Locked looks for every recurring figure and place |
| `script.md` | Beat-level narration, 900–1,150 spoken words |
| `scenes.json` | One entry per still: beat number, narration, clay visual |
| `choices.json` | The question, options A/B/C, card hold of 15–20 seconds, `outcome_shown: false` |
| `consequence-outlines.md` | Three short outlines, one per choice, unmade |

`script.md` is the narration the voice step will speak, split by beat.
`scenes.json` is the board list the stills step will draw. Each visual names
the locked figures and places and describes a clay still, not a camera move
list and not on-image text except the final choice card.

`choices.json` shape:

```json
{
  "question": "What should Nell do?",
  "options": [
    {"id": "A", "text": "Return the sentence, and pay with tomorrow."},
    {"id": "B", "text": "Leave the sentence in the museum, and try to say it herself."},
    {"id": "C", "text": "Ask the clerk what he once returned, and what it cost him."}
  ],
  "card_hold_seconds": [15, 20],
  "outcome_shown": false
}
```

## Check before handing off

- Spoken words are between 900 and 1,150.
- Beats follow the locked order for this episode.
- Every scene visual uses the locked bible.
- The last beat is the choice. No outcome is shown or implied.
- The three options match the locked wording.
- The package does not include a finished MP4, captions, or an upload.

## What later steps need from this package

Narration reads `script.md` beat by beat. It does not rewrite the story.

Stills read `scenes.json` and `character-bible.md`. They draw clay figures.
They do not use the old pencil-sketch prompt.

Captions use the spoken script and these spellings: Nell, Museum of Almost.
Proofread the transcript against `script.md`. For a 16:9 episode, write SRT
and VTT. Burned-in captions are optional for a long YouTube video. Use
`.agents/skills/auto-captions-skill/`. Keep the MIT `LICENSE` with that skill.

Packaging uses `.agents/skills/youtube-skill/` for title, description,
chapters, tags, thumbnail options, and a local review pack. Put the question
and the three choices in the description. Do not upload unless YouTube
credentials are present and the user approves. Keep the MIT `LICENSE` with
that skill.

Assembly holds the choice card for 15–20 seconds. QC fails the run if the
card is missing, runtime is outside 6–8 minutes, captions are missing, or
the transcript does not match the script.
