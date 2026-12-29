# Amendment 2: looking up unknown foods, and a plan if no Malay speaker is found

For Moayed Mohamed and Omar Elnamla, who both decide. 30 December 2026. Refs #43. Prepared for Omar Elnamla with AI assistance (Claude Code).

**Status: PROPOSED. Nothing here applies until both accept it, and only before the test concerned is opened.** The two parts are decided separately.

The models, the pass rules M1 to N3 and the scoring code stay the same. No AI gives or checks an answer.

## Why

- The names contain many Malay and regional foods. The team has no cook and no Malay speaker, and guessing would make the answers wrong.
- On 30 December an AI tool filled in the 308 names on a copy of the page. **That file is refused and not used.** The answers must come from people, otherwise the test measures whether one AI agrees with another.

## Part A: a person may look a food up

1. **Allowed:** a dictionary, a recipe, a shop page or pictures of the food.
2. **Not allowed:** AI answers, AI summaries above search results, translation apps, other people, and online encyclopedias or food databases. The source's own vote may come from such a database, so using one would count the same vote twice.
3. The page gets a button **"I looked, but I still don't know"**. That is no vote. Such a name always goes to the second person, and without two equal votes it is left out and counted.
4. Everyone who answers names ticks one more statement: that they looked foods up only in this way.
5. The first person must not have read the AI-filled answers. Someone who has read them cannot answer the names. The first person may then be another team member who develops no model or parser.
6. Amendment 1 stays as it is otherwise: blind page, second person, 10% limit, minimum of 400 names.

**What gets weaker:** a person who looks a word up knows less than a cook, and may misread a page. Names that nobody can find drop out, so the test may become slightly easier. The report states how many names were not known and left out. If fewer than 400 remain, or too few of one kind, the test stays closed.

## Part B: only if no Malay speaker is found by 10 January 2027

An AI assistant wrote the 23 Malay and mixed sentence patterns. Nobody in the team can confirm that they are natural and mean what the answer says. Looking words up cannot replace that.

1. The request test then uses **English sentences only**. New English patterns bring it back to at least 200 sentences, written and frozen before the test opens.
2. The rules N1, N2 and N3 stay the same.
3. The report says **"Malay and mixed requests: not independently evaluated"**. A passed test then accepts the parser for English only, and nobody may claim measured Malay quality.

**A Malay speaker stays the better choice.** It is ten minutes of work for any fluent classmate or staff member who does not work on the models or the parser.

## Photos: no change, but the first check failed

Omar Elnamla finished the photo page on 30 December and missed **5 of 89 hidden control photos (5.6%)**. The limit of Amendment 1 is 5%, so another person does the page again. The limit is not changed. The second person's part follows after that. These photos show ordinary vegetables, so nobody needs special food knowledge.

## Tool

[phase6_checks.py](../../../scripts/phase6_checks.py) has the option `--lookup` for Part A. It was tried in a browser with invented names. Part B needs a change of the language minimums in [protocol.json](protocol.json), which is made only after both accept it.

## Decision

| Person | Part A: look up foods | Part B: English only, if needed |
|---|---|---|
| Omar Elnamla | Open | Open |
| Moayed Mohamed | Open | Open |
