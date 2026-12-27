# Judgments that people must make

For Omar Elnamla (custodian), Omar Qaid, Garrah Thabit and Moayed Mohamed. Task [EVAL-001 #42](https://github.com/Moayed8728/Platera/issues/42). Prepared on 28 December 2026 with AI assistance (Claude Code). **No sentence has been written and nothing has been judged.**

**The team uses Moayed's packet:** 40 new requests and 38 existing cases, each judged by Qaid and Garrah. Its instructions are in `docs/evaluation/phase5/review` on `feature/phase5-independent-acceptance` (`2291785`, not merged yet). This page adds the steps after both sheets are back, and the answers that Qaid asked for.

## Steps

| # | Who | Action |
|---|---|---|
| 1 | Moayed | Merge the packet branch and answer the three questions below |
| 2 | Omar Elnamla | Write 40 different requests in `inputs-to-author.json` and complete `custodian.json`. The blank files are in `C:/Platera-review/phase5-acceptance-ec8ee6b` |
| 3 | Omar Elnamla | Run `distribute`, then send Qaid only `qaid` and Garrah only `garrah`, privately |
| 4 | Qaid, Garrah | Judge all 78 cases alone and return the folder privately to Omar Elnamla. Qaid's [form](../handovers/qaid-phase5-review/review-form.html) can be used |
| 5 | Omar Elnamla | Run `validate`, `compare` and then `decide` (below) |
| 6 | A person who is not Qaid, Garrah or Moayed | Decide every case on which the two differ |
| 7 | Omar Elnamla | Run `freeze` and enter the hash |
| 8 | Omar Elnamla, Moayed | Accept the checksum. Moayed authorises the run. **Moayed accepts a hash and does not see the answers** |
| 9 | Omar Elnamla | Run `score` once |

Finished folders never go into Git, GitHub, the group chat or an AI tool: the repository is public.

## Writing the 40 requests

Write as a shopper in Johor Bahru would type, without looking at earlier test sentences or results. **Do not use an AI tool.**

- About 32 with a budget in ringgit and a number of people. Spread wishes, unwanted foods, allergies, cooking time and diets over them.
- About 8 with something missing, unclear or contradictory.
- Take ingredients from the list below, in your own words. Unknown foods belong in the unclear group.
- Use no real names or health details.

This mix is a proposal. The packet only asks for variety.

## Answers for the reviewers

Proposed by Omar Elnamla's side. Omar Elnamla confirms them before sending the folders.

| Question from Qaid | Answer |
|---|---|
| Which codes? | Ingredients and allergies: `chicken breast`, `broccoli`, `cauliflower`, `peanut`, `egg`, `milk`, `tofu`, `rice`, `prawn`. Diets: `halal`, `vegan`, `vegetarian`, `gluten-free`, `dairy-free`. The tool also accepts the listed aliases, such as `peanuts`, and does not count them as a difference |
| A restriction outside the list? | Leave it out of the fields, choose `NEEDS_CLARIFICATION` and name it in the notes |
| `discountOverrides` | The product's price in this case, instead of the listed price. It matters only while the offer has not expired |
| `substitution` | A reviewed replacement for this recipe: the same weight of cauliflower instead of broccoli. Decide from the sentence whether the customer agreed |
| E07 | Follow the packet. It is reported apart, because its answer is given |
| The shared laptop | Do not keep a finished sheet on it. Use your own USB stick or Windows account, and delete the copy after Omar Elnamla confirms receipt |

## Decisions for Moayed

1. **Exposure.** Omar Elnamla has seen how the parser answered earlier sentences, and Qaid has tested which wordings the app accepts. Qaid has also run 37 of the 38 cases. Recommended: keep both, record it in their declarations and publish it with the result. The alternative is a writer from outside the team.
2. **What the figures mean.** Following your instructions, the main figure counts details that the parser read, even when it then asked a question. What the customer actually receives is reported beside it. The 38 cases have one recipe and public answers, so they cannot show general suitability.
3. **A better meal test?** See the last section.

## Commands

On Windows, switch on UTF-8 first. Without it, `phase5_review_packets.py` rejects a correct packet when a sentence contains a character such as `é` or a curly quote. This was reproduced on 28 December.

```powershell
$env:PYTHONUTF8 = "1"
$packet = "C:/Platera-review/phase5-acceptance-ec8ee6b"
# Moayed's tool: steps 3 and 5
py -3.12 scripts/phase5_review_packets.py distribute $packet
py -3.12 scripts/phase5_review_packets.py validate $packet/qaid      # and garrah
py -3.12 scripts/phase5_review_packets.py compare $packet/qaid $packet/garrah --out $packet/agreement.json
# Steps 5 to 9
uv --directory ai-service run --locked python ../scripts/human_judgments.py decide $packet --out $packet/decisions.json
uv --directory ai-service run --locked python ../scripts/human_judgments.py freeze $packet --decisions $packet/decisions.json --out $packet/frozen.json
uv --directory ai-service run --locked python ../scripts/human_judgments.py gate
uv --directory ai-service run --locked python ../scripts/human_judgments.py score packet --frozen $packet/frozen.json
```

In `decisions.json`, set `decision` to `qaid`, `garrah` or a complete answer of the same form, give a `reason`, and complete `decider`. After `freeze`, put the printed hash in [human-judgments-protocol.json](human-judgments-protocol.json) as `frozenSha256` of `packet`. A change to the parser, the ranking or the scoring code closes the gate.

## Proposed, not agreed: a test with a real choice of meals

The app and the 38 cases have one recipe, so the ranking never has to choose. The `meals` commands contain 40 invented customers with four meals each. Two people would mark which meals they would offer, 160 ratings each, and the result would be compared with a keyword recipe search, the baseline in the proposal.

At 80%, 40 cases give a 95% interval of about 65% to 90%. **Nobody should start this unless Moayed approves the scope.** If Moayed says no, the commands can be removed.
