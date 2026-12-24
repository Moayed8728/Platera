# Lead coordination packet for Administration and evaluation

Moayed Mohamed, project lead/contract coordinator/migration allocator, 25 December 2026.
Prepared under his explicit request to address Elnamla's blocker list. Branch
`docs/core-CORE-005-adm-coordination`, main `5f94a4c`. Related #47 (partial) and historical
#39/#40 (already closed, remaining criteria retained here; no issue state changed).

## Actual branch/CI status

Elnamla's `feature/administration-ADM-003-ui` has **already merged** as
[PR #61](https://github.com/Moayed8728/Platera/pull/61), merge `5f94a4c4bd2fd6185f4e89d824f4ad4e6a2361e5`.
Its head `bf74c37` passed all four Foundation jobs in
[51649295027](https://github.com/Moayed8728/Platera/actions/runs/51649295027). There is no
open/unmerged copy of that branch to review/create/merge again. Source inspection here is
technical integration review, **not independent human security approval** of prior merges.

## Concrete migration reservations

The allocator inspected current main, published feature heads and open PRs (none open at the
audit): migrations stop at V6, no competing schema/reservation. The ledger in this branch reserves:

- **V7**, Omar Elnamla: `V7__administration_account_controls_and_token_version.sql`.
  Expand audit actions with ACCOUNT_DISABLED/ACCOUNT_ENABLED and subject ACCOUNT while
  preserving valid legacy action/subject pairings and the append-only trigger. Add a nonnegative
  default-zero monotonic `app_user.token_version` (bigint) for immediate old-token rejection.
  Do not edit V6 or clear migration history. No SQL is authored by this coordination packet.
- **V8**, Omar Elnamla: `V8__administration_profile_display_name.sql`, reserved for the minimal
  profile decision below; do not write SQL until the field/consumer agreement is accepted.

**Reservations take effect after this ledger branch is merged.** Elnamla can prepare non-SQL
unit/service work meanwhile, but must not race unmerged SQL allocation. V7 must merge/apply
before V8. The lead owns reservation merge and security review/CI acceptance; numbers are
not asserted to be present in main yet. This is the concrete reviewable allocation requested,
not an arbitrary migration added inside the Cognitive implementation branch.

V7 implementation/review requirements for Elnamla:

1. Account state update and append-only audit insert commit in one transaction. Recheck actor
   capability under lock; reject self-disable and leaving zero active administrators. Serialize
   competing admin-status mutations (e.g. lock the relevant admin rows in stable order) so two
   concurrent operations cannot both pass a stale last-admin count. An ordinary target-row lock
   alone is not evidence that this invariant holds.
2. Prefer monotonic token version to timestamp/skew revocation. JWT issuance includes the
   current version; each authenticated request compares with the authoritative account version.
   Password change and disable increment it transactionally; re-enable does not revive old tokens.
   Preserve signature/issuer/audience/expiry validation. Elnamla must review the exact implementation.
   Treat missing-version legacy tokens as invalid at the coordinated rollout and require sign-in;
   do not silently exempt them or admit old tokens through a clock-skew window. Keep returned
   password-change/session behavior explicit for Qaid/Garrah's links and session UI.
3. No public admin-creation/promotion endpoint. Apply the existing reviewed manual provisioning
   process; no secrets in Git/logs/handover. Status/auth changes require Elnamla plus an independent
   human reviewer. No new role/owner fields become writable through profile/password requests.
4. Run fresh V1→head, previous-main V6→V7 upgrade, duplicate-version/constraint/append-only
   checks, repeatability and application schema validation. Test rollback on audit failure,
   concurrent last-admin changes, immediate old-token rejection, new-token acceptance and
   non-revival after re-enable. Do not claim these tests ran from this documentation branch.

## Profile fields — minimal proposal for team acceptance

Proposed mutable field: **optional `displayName`**, null or trimmed 1–80 Unicode characters.
Omitted PATCH retains the value; explicit null clears it; unknown/privileged fields are rejected
by the future profile writer. Email and role remain current read-only identity fields; email changes
need a separately reviewed verification/recovery flow. Do not add phone, address, birthday,
government ID, images or arbitrary personal notes for this prototype without a demonstrated need.
Administration implements owned update/read and concurrency behavior; Qaid/Garrah consume it.
No profile API/schema/table is activated by this proposal; V8 remains conditional on explicit
Elnamla/Qaid/Garrah acceptance and lead decision. Keep the existing Profile payload compatible
through an optional additive field/consumer rollout, with no bypass of server-derived identity.

## API reconciliation prepared now

Updated the existing business OpenAPI, reusing paths rather than creating a second service:

- login 429/Retry-After, current-password change and its 204/400/401/403/429 outcomes;
- admin user list filters, literal q behavior, exact summary/page and detail DTOs;
- `AdminOverview.storesActive` and `.listingsAvailable`, nonnegative integers from existing
  Merchant projections. They are optional for legacy payload compatibility; current merged
  provider emits them. Missing means unknown, not fabricated zero. Neither is orders, completed
  purchases, customer savings or environmental impact.

The prior admin-list draft referenced generic ProfilePage; actual merged DTOs have status and
creation data. Reconciliation follows the implemented shape without replacing the public Profile
used by auth. Detail responses explicitly exclude unknown properties such as password hashes
or tokens. New-password character/UTF-8-byte bounds and ignored legacy extra request fields are
documented as implemented, not falsely described as stricter server behavior.

This packet is ready for contract/security/consumer review and merge; no independent approval is
invented. Garrah confirms the report-count semantics; Elnamla reviews security and omission/null
behavior; Qaid checks consuming UI. Final exact checks and branch/PR are in delivery.

## Dataset/annotation decisions and responsibilities

- Matching: retain the existing same-ingredient/ordinary-recipe definition, misleading/unknown
  negatives, 11 relational + 512 hashed-token features and fixed v0.2 family split. Moayed
  explicitly approved **preliminary** ANN/DNN use; final label/assessment approval remains
  separate. No test labels, negative-type metadata or IDs enter training features. Fit on train,
  choose config/thresholds on validation, score independently held-out data only after freeze.
- Image development scope: retain the proposed eight labels (broccoli, cauliflower, tomato,
  potato, red-onion, garlic, chicken-egg, fresh-red-chili) for compatible pipeline/team collection.
  This does not approve external images, subtype assumptions, source-class changes or final
  evaluation splits. The Cognitive dataset-review packet supplies licensed candidates; Elnamla/
  Garrah/Qaid still review actual source/class mapping and independent sessions before training.
- **Nominate Omar Qaid as second blinded ingredient-match annotator**, subject to his availability
  and explicit acceptance. Elnamla supplies the annotation form without gold labels, model outputs
  or other annotators' answers. Qaid labels independently; Elnamla and Qaid record agreement;
  Moayed adjudicates unresolved cases using the frozen guidelines. Existing public labels mean
  the team must explicitly record whether blindness was actually maintained; do not claim it by
  appointment alone. No message/invitation or invented acceptance has been sent by the agent.
- Garrah confirms/replaces the 43 non-catalog synthetic ingredients; until reviewed they remain
  experimental vocabulary rather than Merchant inventory facts. Do not silently alter v0.2:
  disagreements produce a new dataset version/hashes, with baseline/model reruns as declared.

## Exact remaining teammate work

Elnamla: V7/V8 implementation after reservation/field acceptance, independent labels/image
manifests, security/privacy rollout. Garrah: metadata review, real stock reservation/fulfillment and
Merchant change-password link. Qaid: annotation acceptance, saved orders/checkout and customer
change-password link. Counts/savings from completed orders remain blocked until Qaid/Garrah
writers exist. Cognitive model/algorithm branches are developed independently; nothing here
duplicates another owner's production code.

AI assistance: Codex inspected source/GitHub, drafted the lead's concrete allocation/contract/profile/
review packet and tests under Moayed's request. Human owners retain accountability, independent
review and course disclosures. No merge, security approval, reviewer request or issue closure is
performed. This branch changes documentation/contracts/tests only, and can be reverted without
a database rollback because no SQL or runtime writer was added.
