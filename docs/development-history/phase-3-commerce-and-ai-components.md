# Phase 3: Commerce and the separate AI components

**Dates:** 21–26 December 2026 (planned: 22–31 December) · **State:** merged; formal acceptance qualified · Previous: [Phase 2](phase-2-marketplace-foundation.md) · [Index](MASTER-INDEX.md) · Next: [Phase 4](phase-4-live-ai-integration.md)

## 1. Objectives

Two goals at once: make real buying and selling work, and build each AI part alone so it could be tested before customers saw it.

## 2. Implemented features

| Module | Delivered |
|---|---|
| Marketplace | Saved cart, checkout, pickup choice, orders, cancellation, new Flutter design, shared components |
| Merchant | Own stores, products, listings, pickup times; stock reservation; collection; stock history; merchant app |
| Administration | Sign-in limit, account list, enable and disable, password change that ends old sessions, display name, order counts |
| Cognitive | Request reading, ANN and DNN name matching, photo model, rules, basket search, fuzzy ranking. **None was live for customers** |
| Evaluation | Labelled name dataset, simple comparison methods, safety scenarios, 200 unknown photos, one-time test protocol |

## 3. Technologies and concepts introduced

PyTorch, scikit-learn, RapidFuzz and Pillow, in separate environments so the live service stays small.

- Commerce: [idempotency](CONCEPTS.md#idempotency), [row locks and deadlock](CONCEPTS.md#row-locks-and-deadlock), [reservation](CONCEPTS.md#reservation), [optimistic revision](CONCEPTS.md#revision-check)
- AI: [ANN and DNN](CONCEPTS.md#ann-and-dnn), [CNN](CONCEPTS.md#cnn), [symbolic rules](CONCEPTS.md#symbolic-rules), [search](CONCEPTS.md#basket-search), [fuzzy ranking](CONCEPTS.md#fuzzy-ranking)
- Evaluation: [data splits](CONCEPTS.md#train-validation-and-test-data), [unknown inputs](CONCEPTS.md#unknown-inputs-and-rejection), [agreement](CONCEPTS.md#annotator-agreement)

## 4. Algorithms and architectural decisions

**Commerce**
- Order, stock and pickup place are written in one database transaction. All succeed or none does ([contract](../contracts/COMMERCE.md)).
- Locks are taken in a fixed order to avoid deadlocks.
- A checkout sent twice with the same key returns the first order.
- A disabled account or changed password raises a version number, so old tokens stop working ([ADR 0004](../decisions/0004-administration-security-and-privacy.md)).

**AI**

| Part | Method | Record |
|---|---|---|
| Request reading | Fixed English patterns; unclear facts lead to a question, not a guess | [COG-001](../handovers/COG-001.md) |
| Name matching | ANN 523→32→1; DNN 523→64→32→16→1 | [COG-005](../handovers/COG-005.md) |
| Photos | Three convolution layers, own design, trained from zero | [COG-006](../handovers/COG-006-MENDELEY.md) |
| Rules | Answers PASS, BLOCK or UNKNOWN; UNKNOWN never counts as safe | [COG-007](../handovers/COG-007.md) |
| Basket search | Exhaustive, greedy, A* with h = 0, branch-and-bound | [COG-008](../handovers/COG-008.md) |
| Ranking | Mamdani fuzzy logic: six inputs, 21 rules, centroid | [COG-009](../handovers/COG-009.md) |

A* with h = 0 is the same as uniform-cost search. The team states this and claims no stronger estimate.

## 5. Relevant source files

- Checkout: [MarketplaceCheckoutService.java](../../backend/src/main/java/com/platera/marketplace/order/MarketplaceCheckoutService.java), [JdbcReservationOperations.java](../../backend/src/main/java/com/platera/merchant/reservation/JdbcReservationOperations.java), [V10](../../backend/src/main/resources/db/migration/V10__marketplace_cart_checkout_and_orders.sql), [V11](../../backend/src/main/resources/db/migration/V11__merchant_order_reservations_and_pickup_bookings.sql)
- Accounts: [LoginThrottle.java](../../backend/src/main/java/com/platera/administration/auth/LoginThrottle.java), [AccountStatusService.java](../../backend/src/main/java/com/platera/administration/users/AccountStatusService.java), [V7](../../backend/src/main/resources/db/migration/V7__administration_account_controls_and_token_version.sql)
- AI: [understanding.py](../../ai-service/app/understanding.py), [matching.py](../../ai-service/app/matching.py), [knowledge.py](../../ai-service/app/knowledge.py), [search.py](../../ai-service/app/search.py), [ranking.py](../../ai-service/app/ranking.py)
- Training: [train_matching.py](../../ai-service/training/train_matching.py), [cnn.py](../../ai-service/training/cnn.py), [train_cnn.py](../../ai-service/training/train_cnn.py), [ood_gate.py](../../ai-service/training/ood_gate.py)
- App: [marketplace](../../mobile/lib/features/marketplace), [merchant](../../mobile/lib/features/merchant), [shared widgets](../../mobile/lib/core/widgets)

## 6. Dataset and model development

Full history in [Models and data](MODELS-AND-DATA.md). In short:

- **Names:** v0.1, then v0.2 with misleading look-alikes: 212 invented names for 48 ingredients, English and Malay. Related ingredients stay in one split. v0.3 has labels from Garrah and Qaid, who agreed on 202 of 212 (kappa 0.949). Moayed settled 40 open items with AI suggestions.
- **Photos:** a public vegetable dataset (CC BY 4.0), six classes. After removing duplicates: 3,559 training, 1,190 validation and 1,189 test photos.
- **Unknown photos:** 200 web photos without any of the six vegetables, kept closed for the final test.

## 7. Training and evaluation results

These are **validation** results, used while developing. The final tests came in [Phase 5](phase-5-scientific-evaluation.md).

| Name matching, validation | F1 |
|---|---|
| Logistic regression | 0.632 |
| RapidFuzz | 0.630 |
| ANN | 0.612 |
| DNN | 0.582 |

After the labels were corrected, both networks were trained again: ANN 0.537, DNN 0.566. No method matched any of the eight Malay names ([limitations](../evaluation/LIMITATIONS.md)).

| Photo rejection | Known photos answered | Of these, correct | Onion/chilli groups wrongly accepted |
|---|---|---|---|
| v1: confidence only | 360 of 1,190 | 360 | 66 of 1,333 |
| v2: extra check and fixed floor | 783 of 1,190 | 781 | **214 of 1,333** |
| v3: extra check and calibrated floor | 497 of 1,190 | 497 | 66 of 1,333 |

Without rejection, the photo model was right on 98.0% of validation photos. v3 was chosen, but its limit was set on the same onion and chilli photos, so 4.95% is optimistic.

Search on 20 invented cases: the three exact methods always agreed; greedy was dearer in 2, by up to RM2.00.

## 8. Problems and solutions

| Problem | Solution |
|---|---|
| Ten buyers at once caused a **deadlock** at the pickup time | A weaker lock (`FOR NO KEY UPDATE`) that does not clash with foreign keys ([MER-002](../handovers/MER-002-RESERVATIONS.md)) |
| A disabled customer could finish a waiting checkout | The account is checked again under the lock ([`bd0f74c`](https://github.com/Moayed8728/Platera/commit/bd0f74c)) |
| Two sign-ups at once wrote the email to the log | Log detail switched off, with a test ([hardening](../handovers/ADM-003-HARDENING.md)) |
| "RM20 for two, peanut allergy" was read as **wanting** peanuts | Parser fixed; 24 new restriction sentences and 4 plain requests then passed ([results](../evaluation/responsible-ai/RESULTS.md)) |
| Maven downloads failed in CI | Limited retries with clear messages (PR [#51](https://github.com/Moayed8728/Platera/pull/51)). The original cause was never found |
| A test on GitHub failed at random | Fixed in PR [#84](https://github.com/Moayed8728/Platera/pull/84) |

## 9. Failed approaches

| Approach | Why it failed |
|---|---|
| Confidence alone to reject unknown photos | The model called all 100 random-noise images a potato, almost always with high confidence. It accepted 275 of 600 generated images |
| Rejection gate v1 ([`18a25ec`](https://github.com/Moayed8728/Platera/commit/18a25ec)) | Correct on 98.2% of accepted photos; the rule asked for 99% |
| Rejection gate v2 ([`c6baf43`](https://github.com/Moayed8728/Platera/commit/c6baf43)) | Accepted 16% of onion and chilli groups; the limit was 5% |
| A deeper network for names | The DNN was not better than the ANN or logistic regression on this small dataset |
| Adjusting the networks (18 runs) | No run beat logistic regression ([ablation](../handovers/PHASE3-MATCHING-ABLATION.md)) |
| Training photos from the publisher's download link | Refused with HTTP 403; approved local files were used |

## 10. Commits, pull requests and issues

PRs [#49](https://github.com/Moayed8728/Platera/pull/49), [#51](https://github.com/Moayed8728/Platera/pull/51)–[#99](https://github.com/Moayed8728/Platera/pull/99). Issues [#22](https://github.com/Moayed8728/Platera/issues/22)–[#28](https://github.com/Moayed8728/Platera/issues/28), [#34](https://github.com/Moayed8728/Platera/issues/34)–[#36](https://github.com/Moayed8728/Platera/issues/36), [#38](https://github.com/Moayed8728/Platera/issues/38)–[#40](https://github.com/Moayed8728/Platera/issues/40), [#47](https://github.com/Moayed8728/Platera/issues/47), [#48](https://github.com/Moayed8728/Platera/issues/48), [#50](https://github.com/Moayed8728/Platera/issues/50). [Full list](COMMITS-AND-PULL-REQUESTS.md#phase-3).

**Issue dates are not proof.** [#39](https://github.com/Moayed8728/Platera/issues/39) and [#40](https://github.com/Moayed8728/Platera/issues/40) were closed on 21 December and [#35](https://github.com/Moayed8728/Platera/issues/35) and [#38](https://github.com/Moayed8728/Platera/issues/38) on 24 December, before most of their work was merged.

## 11. Team contributions

| Person | Work | Commits |
|---|---|---|
| Moayed Mohamed | All AI components, contracts, marketplace demo data and experience redesign (PR [#99](https://github.com/Moayed8728/Platera/pull/99)) | 56 |
| Omar Elnamla | Accounts, security, evaluation data and protocol | 28 |
| Garrah Thabit | Merchant rules, reservations and screens; labels | 19 |
| Omar Qaid | Shared components, redesigned browsing, saved cart and checkout; labels | 3 |

[`d317f0c`](https://github.com/Moayed8728/Platera/commit/d317f0c) (cart, checkout and order screens, MKT-003) is in Omar Qaid's area and its handover names Omar Qaid as owner, but Git shows Garrah as author. This record cannot settle who wrote it.

## 12. Testing and acceptance evidence

- Final delivery: Java 216, Python and scripts 310, Flutter 106 tests passed ([report](../handovers/PHASE3-FINAL-DELIVERY.md)). The marketplace redesign ended with Java 219 and Flutter 107 ([record](../handovers/PHASE3-PREMIUM-MARKETPLACE.md)).
- Ten buyers for three packages made exactly three orders.
- Screens: [checkout](../evidence/mkt003-live-checkout.jpg), [merchant orders](../evidence/mer003-live-orders.jpg), [accounts](../evidence/adm003-live-account-activity.png).
- GitHub shows **no review** on any Phase 3 pull request. Approvals appear in documents as reported by the owners.

## 13. Outstanding limitations at the end of the phase

- AI parts not connected to the app; photo recognition off.
- The photo source does not record sessions, so similar photos may be in training and test data.
- Only 11 of 198 ginger photos got an answer from v3.
- An independent human security review of ADM-003 is not recorded.
