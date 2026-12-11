---
name: video-idea-suggester
description: Searches the past week's trending stories on Twitter/X, sports, news, pop culture, science and tech, and suggests fun ideas for ~10 minute explainer documentaries. Use when the user asks for video ideas, documentary topics, what is trending, or what to make next.
---

# Video Idea Suggester

Find what people are talking about this week and turn it into ideas for ~10 minute explainer documentaries.

## The main idea

The news is only the hook. The video is the fun backstory behind it.

Example: a new James Bond is in the news -> "How every James Bond actor got picked".

Good examples of the kind of video wanted:
- Yuri Gagarin and the first human flight into space
- Ferdinand von Zeppelin and his giant airships
- The history of the James Bond actors and how they were picked

## Steps

1. Work out today's date. Only use stories from the past 7 days.
2. List the folders in `documentary-content/inputs/` (or `inputs/` if already inside documentary-content). These topics are already made, so do not suggest them again.
3. Search the web (WebSearch) for each category below, using the current month and year in the queries:
   - **Twitter/X:** "trending on Twitter this week", "viral on X this week"
   - **Sports:** "biggest sports stories this week"
   - **News:** "top news stories this week", "weird news this week"
   - **Pop culture:** "pop culture news this week" (movies, TV, music, games, celebrities)
   - **Science:** "science discoveries this week", "space news this week"
   - **Tech:** "tech news this week"
4. Open the pages for the most promising stories and check the date of each one. Drop anything older than 7 days.
5. For each good story, find the backstory video hiding inside it: a person, a first, an invention, a rivalry, a mystery or a "how did this start?".
6. Pick the best 12 ideas, with at least 1 from each category.
7. Write the results to `documentary-content/ideas/video-ideas-<YYYY-MM-DD>.md` using the format below.

## What makes a good idea

- Fun, surprising or exciting. A viewer should want to tell a friend about it.
- Has a real story: a main character, a struggle, a turning point and a payoff.
- Has enough material to fill 10 minutes (about 1,500 words).
- Mostly history or backstory, so it is still worth watching months later.
- Has things to show: people, places, machines or events that likely have photos on Wikimedia Commons.

## Skip these

- Tragedies with recent victims, violent crimes and disasters.
- Heated politics and elections.
- Rumors, unconfirmed leaks and celebrity gossip about private lives.
- Stories that are only a quick update with no backstory.

## Rules

- Never make up a story, trend, date or link. Every idea needs a real page that was actually read.
- Twitter/X trends cannot be read directly with web search. Only say a story trended on X if a page you read says so.
- If a category has nothing fun this week, say so instead of forcing a weak idea.

## Output format

```
# Video Ideas: <start date> to <end date>

## Top 3 picks
1. <video title> - <one line on why it should be made first>
2. ...
3. ...

## All ideas

### 1. <catchy video title>
- Category: <Twitter/X, Sports, News, Pop culture, Science or Tech>
- Trending now: <what happened this week and the date>
- The video: <2 to 3 sentences on the backstory the video explains>
- Opening hook: <the first line of narration>
- Key beats: <4 to 6 short story beats>
- Fun score: <1 to 10>
- Doc name: <short folder name like yuri_gagarin>
- Source: <page title and full link>
```

## After writing the file

Show the top 3 picks in chat with the file path. Ask which idea to turn into a script with the documentary-storyboard skill.
