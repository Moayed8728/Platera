# Phase 5: Omar Qaid's independent review

For Moayed Mohamed and Omar Elnamla. 28 December 2026, on `main` `6a097ac`. Refs #42.

**State: prepared, not completed.** No request or suitability case has been judged, because the frozen packet has not arrived. The verdicts below on the published evidence are an AI-assisted check that Omar Qaid still has to confirm. No experiment was repeated, and no protected data was opened.

| Responsibility | State | Waiting for |
|---|---|---|
| Annotate 40 new requests: budget, people, minutes, ingredients, diets, allergies | Not started | Omar Elnamla writes and freezes them |
| Judge 38 meal suitability cases | Not started | The same packet, and a decision on earlier exposure |
| Check that published recommendations meet the request | Sheet ready | Omar Qaid |
| Check the consolidated customer evidence | Numbers checked; 3 corrections proposed | Omar Qaid confirms, Moayed edits |

The roles and packet format come from Moayed's `feature/phase5-independent-acceptance` (`2291785`), which is not merged. Omar Elnamla has not yet confirmed them as the approved protocol.

## Consolidated report: result of the check

`python3 docs/handovers/qaid-phase5-review/verify_published.py` recounts `results.json`. All six customer rates and the zero infrastructure failures in the [report](../evaluation/phase5/REPORT.md) match. Three statements need a correction:

1. **The search comparison is missing, and it changes a conclusion.** The report says the more expensive search gave no cost advantage. That is true for its own 14 feasible cases. In the published [40 random shops](../evaluation/customer-journeys/REPORT.md#search-comparison-for-moayed), 27 were solvable: A*, branch-and-bound and exhaustive found the cheapest basket in all 27, greedy in 18. Greedy missed one basket completely and cost up to RM3.90 more. The last paragraph ("equal search costs provide no evidence to prefer complexity") should say that the two sets disagree.
2. **"Independent expected journeys" is too strong.** The expected results for plans and journeys were worked out by the same AI assistant that wrote the scripts. The random shops use a separate calculation, but no record shows that a second person checked either.
3. **Two observations were left out:** repair prefers few changes over the lowest price (X02, X11), and plans are withheld when store label dates or allergen facts are missing (P08, P09).

## Questions about the packet

**Omar Elnamla, before freezing:**

1. **Earlier exposure.** The 38 suitability cases are public. Omar Qaid's own merged report ran 37 of them and publishes the expected and actual results, and a reworded run of the other one. Does Omar Qaid still count as a reviewer for these, or should another person judge them? Omar Qaid has also seen which wordings the live assistant accepts. Is that acceptable for the 40 new requests?
2. **Codes.** The packet has no list of diet or allergy codes. Its vocabulary says `peanut`, while the service's allergy code is `peanuts`. The comparison is exact, so two reviewers who agree could be counted as disagreeing. Please add the list.
3. **Meaning of two catalog facts.** Please define how a reviewer should read `discountOverrides` and `substitution`.
4. **E07.** The instructions already give its answer, so it is not a judgment. Please report it separately from the other 37.
5. **Shared computer.** This laptop is used by more than one team member. Where should finished sheets be kept so that Garrah cannot see them?

**Moayed, before the tool is used on Windows:** `scripts/phase5_review_packets.py` reads files without `encoding='utf-8'`. With Windows' usual encoding, one accented letter or curly quote garbles the request text, and `validate` then rejects the untouched packet as "changed frozen inputs". This was reproduced by simulating that encoding on Linux. Adding the encoding to every `read_text()` should fix it; setting `PYTHONUTF8=1` first should avoid it.

## What Omar Qaid does

1. **Post the role message** on #42 from your own account, in your own words: that you accept or decline, and what you had already seen (question 1).
2. **Wait for the private folder** `qaid` from Omar Elnamla, with `inputs.json`, `labels.json` and the input hash. Never open Garrah's.
3. **Until it is returned, do not open** `docs/evaluation/scenarios.json`, `docs/evaluation/requests/`, `docs/evaluation/phase5/`, or the journey results again, and do not discuss cases with Garrah.
4. **Open [review-form.html](qaid-phase5-review/review-form.html)** by double-clicking it, and choose the two files. For each request, enter only what the customer actually said. For each suitability case, check budget, whole packages, stock, dates and restrictions, then decide. If something is unclear, choose the outcome you believe and explain it in the notes.
5. **Tick "I judged this case myself"** only when you have. Use "Download labels.json" at every break: the form keeps nothing. The browser may name the file `labels (1).json`; put the newest one in your folder as `labels.json`.
6. **Fill in the declaration** with what really happened, including any AI use.
7. **Validate**, then send the folder only to Omar Elnamla. Keep it out of Git and do not paste cases or answers into an AI assistant:

   ```sh
   python3 scripts/phase5_review_packets.py validate <your private qaid folder>
   ```

8. **Post on #42** only that you finished, your exposure statement and the input hash.
9. **Then complete the [personal evidence sheet](qaid-phase5-review/PERSONAL-REVIEW.md)** and send your corrections to Moayed.

## Checks

- The form was tested in Google Chrome with made-up answers. Its file passed Moayed's validator, nothing was prefilled, no network request was made and nothing was stored in the browser. It refuses Garrah's sheet and files with extra fields.
- The 5 tests of the packet tool pass on Linux.
- Java, Python service and Flutter tests were not run: no application code changed.

AI assistance (Claude Code) wrote the form, the checker and this page. It made no annotation.
