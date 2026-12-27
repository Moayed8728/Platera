# Judgments that people must make

For Garrah Thabit, Omar Qaid, Omar Elnamla and Moayed Mohamed. Task [EVAL-001 #42](https://github.com/Moayed8728/Platera/issues/42). **Status: proposed on 28 December 2026. Nobody has accepted a role, and no judgment has been made.** Prepared with AI assistance (Claude Code).

Two targets cannot be measured without you:

- **Request reading:** does the assistant understand sentences that its developer has never seen? Target: 80% of the details, on at least 40 requests.
- **Meal choice:** is the meal it puts first one that people would offer? Target: 80% of 40 cases.

## Who does what

| Task | Person | Amount | Why this person |
|---|---|---|---|
| 1. Write the requests | Garrah | 52 sentences | Has seen the least of how the assistant reads a sentence |
| 2. Label the requests, sheet A | Garrah | 52 rows | Knows what each sentence means |
| 3. Label the requests, sheet B | Omar Qaid | 52 rows | May label but **not write**: Qaid tested which sentences the assistant accepts |
| 4. Rate the meals, sheet A | Garrah | 160 meals (40 customers) | Did not build the ranking |
| 5. Rate the meals, sheet B | Omar Qaid | 160 meals (40 customers) | Did not build the ranking |
| 6. Decide the differences | Omar Elnamla | Only the rows that differ or are unsure | Not a labeller and not the developer |
| 7. Accept the frozen files and authorise the run | Moayed and Omar Elnamla | Two checksums each | Moayed built both parts, so **Moayed must not write, label, decide or see the answers** before the run |

Tasks 1, 4 and 5 can start now. Task 3 needs Garrah's finished sentences. If you cannot do your task, tell Omar Elnamla. Someone outside the team may replace you, but must not have used the assistant.

## Rules for everyone

- Work alone. Do not discuss an answer until both sheets are finished.
- **Do not use an AI tool** to write a sentence or choose an answer.
- Do not try a sentence or a meal in the app, and do not open the code or results of the assistant.
- Do not use Moayed's computer for this. Garrah: use your own computer or Omar Elnamla's.
- Use no real names, phone numbers or health details.
- **Send your folder privately to Omar Elnamla only.** Do not use Git, GitHub or the group chat: the repository is public, and Moayed would see the answers.

Your folder has `sheet.csv`, this page and, for the requests, `ingredients.txt`. Fill in only the empty columns. In Excel, save as **CSV UTF-8 (Comma delimited)**.

## Task 1: write the requests

Fill in `text` with one sentence, or two short ones, that a shopper in Johor Bahru might type. `topic` says what to include.

- **N01 to N44:** always give a budget in ringgit and the number of people. Take ingredients from `ingredients.txt`, in your own words ("eggs" is fine).
- **N45 to N52:** leave something out, or make it unclear or contradictory. You may name a food that is not in the list, or use Malay.
- Vary the order and the wording. Write as you would type, not as you think a computer wants it.

## Tasks 2 and 3: label the requests

Read only the sentence. Write what the customer said and leave a column empty if they did not say it.

| Column | Write |
|---|---|
| `clear` | `yes` if you could shop for this customer without asking anything. `no` if the budget or number of people is missing, two parts disagree, or the customer avoids or is allergic to a food outside `ingredients.txt` |
| `budget` | The amount only: `20` or `15.50` |
| `people`, `minutes` | Whole numbers. One hour is `60` |
| `wants`, `avoids`, `allergies` | Names exactly as in `ingredients.txt`, separated by `;` |
| `diet` | `halal`, `vegan`, `vegetarian`, `gluten-free` or `dairy-free` |
| `unsure` | `yes` or `no`. If `yes`, say why in `notes` |

An allergy goes in `allergies` only, not also in `avoids`.

## Tasks 4 and 5: rate the meals

Each customer has four meals. For each meal, ask: **would I offer this meal to this customer?** Write `yes` or `no` in `suitable`. All four can be `yes`, and all four can be `no`.

- Write `no` if the meal breaks something the customer said: it costs more than the budget, takes too long, or contains an unwanted food.
- "Would like" is a wish, not a rule. Decide whether you would still offer the meal.
- Judge only what is on the row. Your own taste does not count.
- Write `yes` or `no` in `unsure`. If `yes`, say why in `notes`.

## Task 6: decide the differences

For each row of `decisions.csv`, fill in the answer columns from the rules above, then `rationale`, `adjudicator` and `date` (YYYY-MM-DD). Do not run the assistant first. Omar Elnamla has seen how the parser answered earlier sentences, and the result must say so.

Garrah, Qaid and Omar Elnamla then each complete their own part of `attestation.json`.

## Commands for Omar Elnamla

Keep every folder in `C:/Platera-review/phase5`. Each command starts with `uv --directory ai-service run --locked python ../scripts/human_judgments.py`.

```sh
gate                                                      # what is still open
prepare requests --out C:/Platera-review/phase5/requests-writer
prepare suitability --out C:/Platera-review/phase5/suitability-A        # and suitability-B
status C:/Platera-review/phase5/requests-writer                         # any folder: unfinished rows
labels C:/Platera-review/phase5/requests-writer --out C:/Platera-review/phase5/requests-A   # and requests-B
compare requests C:/Platera-review/phase5/requests-A C:/Platera-review/phase5/requests-B --out C:/Platera-review/phase5/requests-review
freeze requests --review C:/Platera-review/phase5/requests-review --out C:/Platera-review/phase5/requests-frozen.json
score requests --frozen C:/Platera-review/phase5/requests-frozen.json   # once, when the gate is open
```

Use `suitability` in the same way. After `freeze`, put the printed hash in [human-judgments-protocol.json](human-judgments-protocol.json) as `frozenSha256`. Then Moayed and Omar Elnamla each accept the checksum that `gate` prints, and Moayed authorises the run. Moayed accepts a hash, not the answers.

## What this will and will not show

- **A request that the assistant questions counts as wrong** in the main figure, because the customer gets no answer. What it read anyway is reported separately. Moayed should object to this rule now, not after the result.
- **40 cases give a rough figure.** At 80%, the 95% interval is about 65% to 90%.
- **The meal test uses twelve invented meals.** The app's own catalog has one recipe, so it offers no real choice yet.
- **The keyword recipe search** that the proposal asks for is the baseline in the meal test. It looks only at the wanted ingredients.
- The meal cases are public, but the answers are not. A change to the ranking code closes the gate.
