---
name: youtube-description-maker
description: Asks for a doc name, reads documentary-content/inputs/<docName>/horizontal/narrative.txt and writes description.md next to it with a YouTube description written for search, clicks and engagement, ending with the Wikimedia image attributions made from real_images_suggestions.md. Use when the user asks for a YouTube description, video description or description.md for a documentary.
---

# YouTube Description Maker

**Folders:** every `<docName>` folder has a `horizontal/` and a `vertical/` subfolder. Use `vertical/` for the vertical 9:16 mobile version (file names ending in `-mobile`), otherwise `horizontal/`.

## Steps

1. Ask the user for the doc name, unless they already gave it. Wait for the answer.
2. Work from the `documentary-content` folder. Read `inputs/<docName>/horizontal/narrative.txt`. If it does not exist, tell the user and list the folders in `inputs/`.
3. If `inputs/<docName>/horizontal/titles.json` exists, read it and use its `video_title` and `scene_titles`.
4. Read every Script in the narrative and write the description in the format below.
5. Make the attribution part by running this from the `documentary-content` folder:

```bash
python ~/.claude/skills/youtube-description-maker/description_attribution_generator.py <docName>
```

   It prints the `Image Attribution:` section. Paste its output, unchanged, at the end of the description. If `real_images_suggestions.md` does not exist, or the output lists no images, leave the section out and tell the user.
6. Write the whole description to `inputs/<docName>/horizontal/description.md`. If it already exists, ask before replacing it.
7. Show the user the description and point out anything they should check, like facts or images the script could not read.

## Output format

The file has three parts in this order: title suggestions, the description, and tags. It is a markdown file. Only the description part gets pasted into YouTube's description box, so it sits inside a `text` code block that keeps its line breaks and copies exactly.

````markdown
## Title suggestions

1. <Best title> (recommended)
2. <Alternative title>
3. <Alternative title>

## Description

```text
<Hook: 1-2 lines>

<Summary: 2-4 short paragraphs>

New videos twice a week. Subscribe so you don't miss the next one.

<Engagement question about this story>
Got a topic you've always been curious about? Comment your suggestions for future videos.

Chapters:
0:00 <Opening name>
<m:ss> <Section name>
...

#<Tag1> #<Tag2> #<Tag3>

Image Attribution:
<output of the script>

```

## Tags

<tag 1>, <tag 2>, <tag 3>, ...
````

## Rules for title suggestions

- Write 3 titles, best one first. Each is a different angle: a curiosity gap ("The Song That Almost Ended Taylor Swift"), a big number or stake from the scripts ("13 Years, One Game"), and a question ("How Did One Man Survive Space First?").
- Keep each under 60 characters so it isn't cut off on phones, and put the main name or keyword in the first few words.
- Make people need the answer, but the video must deliver it. No fake claims or facts that aren't in the scripts.
- Use Title Case. At most one word in all caps, no emojis, no more than one "?" or "!".
- If titles.json has a `video_title`, it can be one of the three, or a stronger version of it.

## Rules for tags

- 15 to 25 tags, comma separated on one line, under 500 characters in total (YouTube's limit).
- Order: the exact main topic first, then specific phrases people search ("taylor swift reputation era", "gta 6 trailer"), then broader ones ("music documentary", "space history").
- Include common misspellings and alternate names (e.g. "gargarin", "gta vi", "swifties").
- Lowercase, no # symbols, no tags unrelated to the video.

## Vertical (mobile) tags

For the vertical version only, write the tags as hashtags instead of a comma separated list: each one starts with `#`, has no spaces inside it, and they are separated by a single space (e.g. `#collegefootballhistory #nicksaban #ncaafootball`). The same applies to every hashtag in the description part.

## Rules for virality

- **Hook first.** Only the first 1-2 lines show before "...more", in search and under the video. Make them a curiosity gap or a surprising fact from the scripts, and put the main search keyword (the person, event or thing) in the first sentence.
- **Keywords naturally.** Use the main topic name and 3-5 related search phrases people actually type (e.g. "Taylor Swift Eras Tour", "Reputation era", "how Taylor Swift came back"). Work them into normal sentences, never as a keyword list.
- **Summary teases, doesn't spoil.** Lay out the stakes and the turning points, and end on an open question so people watch to the end.
- **Engagement question.** Ask one specific, opinion-based question tied to the story (e.g. "Was the 13 year wait worth it?") so people comment. Then ask for video suggestions.
- **Chapters.** One line per `scene_titles` section (or per natural section if there is no titles.json). The first must be `0:00`. YouTube needs at least 3 chapters, each 10+ seconds long. Get the other times from the subtitle file `videos/<docName>/horizontal/final_video.en_US.srt` (inside `documentary-content`):
  - For each section, take the first few words of the Script of its first scene and find the subtitle entry that starts with them. Its start time is when that line is spoken.
  - Subtract 4 seconds, because each section opens with a 3.5 second title card before the narration (`SECTION_CARD_SECONDS` in `src/final_video_generator.py`). Write the result as `m:ss`.
  - If `final_video.en_US.srt` does not exist, write `?:??` for every chapter except the first and tell the user to fill them in.
  - Tell the user to check two or three of the times by scrubbing the video.
- **Hashtags.** Exactly 3, the first three show above the video title. Most specific topic first, then a broader one, then `#Documentary`.
- **Length.** About 150-300 words before Chapters. The description part (not the titles or tags) must stay under YouTube's 5000 character limit; if the attributions push it over, shorten the summary.
- **Facts.** Only use facts, numbers and names that appear in the scripts. No clickbait that the video doesn't deliver.
- No emojis anywhere. No links other than the attribution links.
