# Concepts

Short explanations of the ideas in PLATERA, with the code that shows each one. [Index](MASTER-INDEX.md)

## Architecture

### Modular monolith
One application, divided into modules with clear borders. PLATERA's Java backend has administration, merchant, marketplace and cognitive modules that share one database. See [the packages](../../backend/src/main/java/com/platera).

### Contract first
The shape of requests and answers is agreed before the code. App and backend can then be built at the same time. See [contracts](../API_CONTRACTS.md).

### Port and adapter
A module states what it needs (port). Another piece supplies it (adapter). Marketplace asks [CatalogReadPort](../../backend/src/main/java/com/platera/marketplace/catalog/CatalogReadPort.java); [MerchantMarketplaceAdapter](../../backend/src/main/java/com/platera/integration/MerchantMarketplaceAdapter.java) answers.

### Database migration
A numbered file that changes the database. Files run in order and are never edited later; a mistake is corrected with a new file. See [V1 to V15](../../backend/src/main/resources/db/migration).

### Snapshot
A checked copy of the facts at one moment. Java sends Python a snapshot, so Python never reads the database. See [snapshot.py](../../ai-service/app/snapshot.py).

### Fail closed
When something is missing or broken, refuse instead of guessing. Python down means "not available"; an unknown allergen means no meal.

## Shopping

### Idempotency
Sending the same request twice has the effect of sending it once. Checkout carries a key; the same key returns the same order.

### Reservation
Stock is held for an order before it is collected. Available = on hand − reserved. Cancelling frees it; collecting removes it. See [JdbcReservationOperations](../../backend/src/main/java/com/platera/merchant/reservation/JdbcReservationOperations.java).

### Row locks and deadlock
A lock makes others wait while a row changes. A deadlock is two transactions waiting for each other. Taking locks in the same order prevents most deadlocks. Phase 3 found one that needed a weaker lock.

### Revision check
The cart has a revision that changes with every edit. A change made with an old revision is refused, so one screen cannot overwrite another unnoticed.

### Quote
A short-lived offer from a recommendation or plan. It belongs to one customer, lasts at most 10 minutes and is checked again before it reaches the cart. See [RecommendationQuotes](../../backend/src/main/java/com/platera/cognitive/RecommendationQuotes.java).

## Security

### JWT and token version
A JWT is a signed pass that shows who is signed in. PLATERA stores a version number per account; changing the password or disabling the account raises it, and old passes stop working.

### Audit log
A list of administrator decisions that can only grow. The database refuses changes and deletions.

### Rate limit
A maximum number of requests in a time. It protects sign-in from guessing and keeps one customer from using all capacity. See [LoginThrottle](../../backend/src/main/java/com/platera/administration/auth/LoginThrottle.java) and [RequestLimits](../../backend/src/main/java/com/platera/cognitive/RequestLimits.java).

## AI without training

### Symbolic rules
Written rules that answer PASS, BLOCK or UNKNOWN with a reason. PLATERA is "neuro-symbolic": a network may propose, but the rules decide. See [knowledge.py](../../ai-service/app/knowledge.py).

### Basket search
Finding whole packages that cover a recipe within budget, stock and one store. See [search.py](../../ai-service/app/search.py).

| Method | Idea | Cheapest guaranteed? |
|---|---|---|
| Exhaustive | Try everything | Yes, if it finishes |
| Greedy | Take the best-looking next step | No |
| Branch-and-bound | Skip branches that already cost more than the best basket found | Yes, if it finishes |
| A* with h = 0 | Always continue the cheapest partial basket. Without an estimate (h) this is uniform-cost search | Yes, if it finishes |

Example of greedy going wrong: it picks the lowest price per gram, a large pack, although a small pack would have been enough and cheaper.

### Fuzzy ranking
Instead of "cheap: yes or no", a basket is cheap to a degree from 0 to 1. Rules combine such degrees and give a score. It orders baskets that already passed all hard rules. See [ranking.py](../../ai-service/app/ranking.py).

1. Six inputs: price, time, preference, pantry use, convenience, little waste.
2. Each is low, medium or high to a degree.
3. 21 rules; a rule is as strong as its weakest condition (min), and the strongest rule counts (max).
4. The centre of the resulting shape is the score (centroid).
5. Equal scores are ordered by a plain weighted sum.

### Multi-day planning
All days share one basket, so half a pack from day 1 can be used on day 2. Planning each day alone counted stock twice or bought too much in 20 of 24 test cases. See [planning.py](../../ai-service/app/planning.py).

### Plan repair
When a price or stock changes, find a new plan close to the old one. Order of importance: changed meals, changed packages, price. That is why a repair may not be the cheapest plan.

### What-if (counterfactual)
"What would happen if I had RM5 more?" One fact is changed, everything is worked out again, and nothing is saved until the customer agrees.

### Preference learning
Each ingredient has a counter from −5 to +5. Accepting a meal adds 1, rejecting subtracts 1. It needs consent and changes only the order of safe meals. See [adaptation.py](../../ai-service/app/adaptation.py).

### Workflow graph
A map of steps and the paths between them. PLATERA uses LangGraph only to route a request to the right algorithm. No language model is involved. See [workflow.py](../../ai-service/app/workflow.py).

## AI with training

### ANN and DNN
Networks that learn weights from examples. In PLATERA "ANN" has one hidden layer and "DNN" has three. More layers do not help when the input lacks the needed information.

### CNN
A network for pictures. Small filters look for edges and textures, later layers combine them. See [cnn.py](../../ai-service/training/cnn.py).

### Unknown inputs and rejection
A classifier trained on six vegetables will name one of them for any picture, also for a chair. It needs a separate way to say "I don't know". High confidence is not enough.

### Train, validation and test data
Training data teaches, validation data helps to choose settings, and test data is used once at the end. Tuning on the test data makes its score worthless.

## Measuring

### Precision, recall and F1
Precision: how many proposed matches are right. Recall: how many true matches were found. F1 combines both. In Phase 5 the ANN never proposed a wrong pair (precision 1.0) but found fewer than half (recall 0.45).

### Confidence interval
The range in which the true value plausibly lies. 26 of 43 is 60%, but the interval is 46–74%. With small tests, close scores show no real difference.

### Annotator agreement
Two people label alone, then compare. Kappa corrects for agreement by chance; 1 is perfect. PLATERA's two sheets reached 0.949.

### Oracle
An independent way to compute the right answer, such as trying every basket. It must not share code with the method being tested.

### Ablation
Switch one part off and measure again to see what it adds. Without rules, forbidden matches got through; with rules, none did.

### Frozen protocol and hash
Rules, data and code are fixed before a test. A hash is a fingerprint of a file: any change gives another one.

### Invariant testing
Check that something is always true, such as "never over budget", in many random cases.

## App

### Debounce
Wait until typing pauses before searching. Four quick letters make one request instead of four.
