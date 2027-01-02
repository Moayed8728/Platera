# Phase 7: Release

**Dates:** from 3 January 2027 · **State:** in progress · Previous: [Phase 6](phase-6-quality-and-refinement.md) · [Index](MASTER-INDEX.md)

Covers only the customer part so far. Other members' Phase 7 work is added when it is merged.

## 1. Objectives

Prepare the release, the assessed report, the demo and the contribution evidence ([#44](https://github.com/Moayed8728/Platera/issues/44)).

## 2. Implemented features

No new features. Customer fixes: a meal plan repaired after a price change can reach the cart again, a very low budget gets a useful answer, the cart shows the new total when prices change, and the plan message mentions the pickup rule.

## 3. Technologies and concepts introduced

None.

## 4. Algorithms and architectural decisions

The app reads product offers again whenever Java has just checked a plan, and when a basket review opens. Java stays responsible for prices.

## 5. Relevant source files

`mobile/lib/features/cognitive/data/cognitive_providers.dart` and its tests in `mobile/test/features/cognitive/cognitive_flow_test.dart`.

## 6. Dataset and model development

None. The Phase 6 candidates stay frozen and switched off.

## 7. Training and evaluation results

No training. 161 of 164 scripted customer journeys gave the original expected result, on synthetic development data. Not a final test.

## 8. Problems and solutions

| Problem | Solution |
|---|---|
| A repaired plan showed the old price and could not be added to the cart | Read the offers again |
| A very low budget was answered with "not enough checked information" | The app now says there is no match and offers a higher budget. The server's reason code is unchanged |
| A meal plan failed in the demo setup | It needs a pickup that ends within 6 hours. Recorded for Moayed; the demo guide works around it |

## 9. Failed approaches

Not recorded.

## 10. Commits, pull requests and issues

[#172](https://github.com/Moayed8728/Platera/pull/172) (`7050267`, `c9e702e`), [#173](https://github.com/Moayed8728/Platera/pull/173) (`f5131cf`), and branch `fix/marketplace-phase7-finish`. Issues [#44](https://github.com/Moayed8728/Platera/issues/44) and [#43](https://github.com/Moayed8728/Platera/issues/43), both open.

## 11. Team contributions

Omar Qaid: customer audit, fix, demo and report material, with AI assistance. Others: not recorded yet.

## 12. Testing and acceptance evidence

Automated checks and one scripted pass in Chrome: [audit](../phase7/customer/AUDIT.md). No human review or acceptance is recorded.

## 13. Outstanding limitations

Physical Android devices, a signed release, an HTTPS address and independent reviews.
