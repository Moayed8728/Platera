# MER-003 ingredient picker: contract choice for Moayed

**PROPOSAL, NOT APPROVED.** Owner of the decision: Moayed (contracts, canonical ingredients). Consumer: Garrah (product form). Refs #38, #47.

## Why the picker is blocked

`product.ingredientId` is accepted and validated by the merchant product routes (`UNKNOWN_INGREDIENT` for anything not canonical; `null` means unknown). No accepted route lists canonical ingredients, so the app has nothing safe to offer. The only ingredient path in the business contract is `/api/v1/ingredients/{ingredientId}/substitutions`.

The 43 names Garrah confirmed for EVAL-002 are matching-vocabulary labels, not canonical ingredient rows (decision D09), so they must not be used as picker values.

## Smallest choice

Accept one read-only route:

`GET /api/v1/ingredients?page=0&size=100` → `200 {items: [{id, name}], page, size, total}`

- Source: `KnowledgeRepository.ingredients()`, ordered by name, then ID. `name` is the canonical name.
- Access: any signed-in ACTIVE account. The list has no personal or store data.
- Leave out aliases, dietary facts and allergens. No matching from product names.
- No migration and no change to product routes, snapshots or stored values.

**Decision needed:** accept this route as written, or name another source. Moayed's module would provide it. Adding more canonical ingredients is a separate Cognitive data decision.

## What the form does until then

- A product with no ingredient shows "Unknown", in the form and in the product list, and is saved as `null`.
- A product with an ingredient shows that it is matched, and saving keeps the stored ID unchanged.
- Once the route is accepted, the read-only field becomes a picker with "Unknown" as an explicit choice. It stays locked while the product is listed, as Java already requires.
