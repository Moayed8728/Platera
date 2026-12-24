# Shared Flutter design system and navigation specification

Status: **Phase 2 planning baseline accepted on 20 December 2026 through the project owner’s report of completed team review.** UI-002 shared components and gallery are delivered on `feature/ui-UI-002` pending lead review and integration. Parallel screen redesign remains gated on UI-002 integration. Owner: Omar Qaid. Moayed reviews cognitive integration; Garrah and Elnamla review operational reuse; Elnamla approves role/session behavior. [Reference audit](BARAKAH_DESIGN_REFERENCE.md) separates observed Barakah patterns from this original PLATERA design. Existing auth and role routes remain intact; no feature API or backend contract is introduced by the shared component work.

## Existing foundation and proposed tokens

Existing `app_theme.dart` uses Material 3, a seed `0xFF216346`, spacing 8/16/24, card radius 16, input radius 12 and minimum 48×48 buttons. `shared_widgets.dart` supplies LoadingState, EmptyState, ErrorState and a text-based ProductCard. Riverpod, Dio, GoRouter and secure storage already exist. These are reusable foundations, not a finished Barakah-quality design system.

| Foundation | Shared specification for UI-002 (proposed) |
|---|---|
| Colors | Keep PLATERA green seed; semantic primary/onPrimary, surface/onSurface, success, warning, error and disabled tokens. Measure text/background contrast, never communicate stock/safety only by color |
| Typography | Use one Material text hierarchy: headline for page, title for section/card, body for content, label for controls; scale with system text size. No Barakah font copying or new font dependency without review |
| Spacing | Retain 8/16/24 names; add 4/12/32 through shared tokens only. Screen padding 16 on compact devices; sections 24; responsive maximum content width reviewed in component gallery |
| Radius/elevation | Retain card 16 and input 12; shared small radius 8 and pill for badges; standard Material elevations 0/1/3. No per-screen shadow/radius variants |
| Layout | Compact <600 logical px: stacked content, offer grid only when minimum card width/readability allows; wider: constrained content/two panes where useful. Test large text and narrow widths; no clipped price/pickup metadata |
| Accessibility/motion | 48 logical px minimum targets, semantic image/action labels, keyboard/focus order, reduced motion; standard short Material transitions, no mandatory animation dependency |

## Component contract

### UI-002 branch implementation candidate

The scoped shared Flutter branch adds spacing/radius tokens, responsive store and offer cards, exact-text price presentation and validated discount badges, labelled search/filter controls, image placeholders/loading/error handling, retry/empty/busy/skeleton states, a customer navigation shell with a labelled cart action, confirmation dialog helper and a runnable synthetic component gallery. The gallery is available with `cd mobile; flutter run -d chrome -t tool/shared_component_gallery.dart`; its store/product content is explicitly synthetic and it has no API dependency. An actual 1280×2200 Chrome capture is saved at [docs/evidence/ui002-component-gallery.png](evidence/ui002-component-gallery.png). Existing `ProductCard` constructor calls remain supported. Components are presentation-only: feature owners provide validated values and callbacks. The shell is reusable but not wired into customer routes until the MKT-003 redesign follows the UI-002 integration gate. No screen fidelity claim is made for Barakah states absent from the reference audit.

All shared implementations live in `mobile/lib/core/theme/` or `core/widgets/`; Qaid alone coordinates them. Feature widgets compose these components and own domain state. Pass typed values/callbacks; shared presentation does not fetch Java/Python, mutate stock or implement recommendations.

| Component | Inputs / required states | Validation |
|---|---|---|
| Buttons and inputs | primary/secondary/destructive, enabled/busy; labelled field, helper/error, secure input | Prevent repeat submissions; text scaling and field error semantics |
| Search/filter field | query, clear/submit, filter count, validation and busy state | Keep current exact-money normalization and deterministic search semantics |
| Product/offer card | name, licensed image/placeholder, package, current/original MYR price, stock/pickup metadata, open/add callbacks | Clear whole-package quantity; no inferred distance, discount, urgency or live availability |
| Store card | store identity, name, location label, optional image and eligible offers summary | Unknown distance omitted; preserve store/listing ID distinction |
| Discount badge | exact original/current price or approved derived percentage | Invalid/no discount omits badge; original price remains readable |
| Navigation shell | approved destinations, selected tab, role/session, badges/back behavior | One GoRouter registration; preserve deep links, logout and restoration |
| Sheets/dialogs | title, explanation, confirm/cancel, busy/error; accessible focus | Explicit substitution, ingredient, consumption and changed-plan confirmation |
| Loading/skeleton/empty/error | request state, contextual message and retry action | Distinguish no results, infeasible plan, clarification and outage; no fixture fallback |
| Images | original/licensed source, aspect ratio, semantic label, placeholder/error | Proposed 4:3 offer image and square thumbnail; loading/crop consistent; no leaked local paths |
| Cognitive evidence panel | result status, hard constraints, totals, evidence, uncertainty and proposed changes | Explain actual result; never generate authoritative totals or safety claims in UI |

UI-002 delivers a shared component gallery, focused widget/golden checks for states/narrow/wide/large text and route/session regression tests before owners redesign screens. ProductCard call-site compatibility is retained or migrated in that shared PR. Do not add duplicate theme classes, app shells, global providers or API clients in feature branches.

## Screen inventory and ownership

Java API guest browsing is implemented; Flutter currently routes signed-out users to sign-in. Preserve this distinction until an explicit session/navigation decision changes it.

| Screens / route area | Current implementation | Phase 3+ owner and proposal |
|---|---|---|
| `/loading`, `/connection`; `/sign-in`, `/create-account` | Implemented restore/connection and auth | Shared router Qaid; auth screens/session Elnamla. Onboarding proposed, not observed in reference |
| `/customer`; `/customer/stores/:storeId/listings`; `/customer/listings/:listingId` | Implemented browse/filter/list/detail | Qaid redesigns against shared components; retain URLs and paging behavior |
| Customer search/location/categories/store details | Search/filter within current browse; separate screens proposed | Qaid; use synthetic Johor Bahru context, permission only when necessary |
| Customer cart/checkout/pickup/orders/detail/profile | Existing profile/logout in browse; cart/order models, no persisted checkout UI | Qaid; Garrah supplies pickup/fulfillment interfaces, Elnamla identity |
| `/customer/meals` and children (proposed) | Existing cognitive DTO/result widget, no registered production assistant flow | Qaid: request, results/detail, explanations/substitution, two/three-day plan, repair/what-if and basket |
| `/customer/pantry` and `/customer/meals/camera` (proposed) | Not implemented | Qaid: manual pantry, capture, confirm identity/quantity, consent, consumption confirmation |
| Customer feedback/personalization | Not implemented | Qaid UI with Elnamla privacy review; Moayed Java/engine state |
| `/merchant` and feature children | Role/approval shell; catalog DTO/view foundation | Garrah: store/listings/inventory/discounts/expiry/capacity/incoming orders/fulfillment |
| `/admin` and feature children | Admin overview/merchant decisions/listing moderation/audit tabs implemented | Elnamla preserves them; later users/order analytics depend on Java data |

## Proposed navigation map

Customer destinations: **Discover, Meals, Orders, Profile**. Pantry and camera are prominent entry points within Meals; pantry may also be reached from profile. Cart is a persistent labelled action in the customer shell, with single-store guard before checkout. These destinations are original PLATERA proposals, not observed Barakah tabs. Merchants/admins retain operational navigation rather than adopting customer shopping tabs.

```mermaid
flowchart LR
  Restore[Restore session] --> Auth[Sign in or create account]
  Restore --> Role[Verified Java profile]
  Auth --> Role
  Role --> Discover[Customer Discover]
  Role --> Merchant[Merchant workspace]
  Role --> Admin[Admin workspace]
  Discover --> Store[Store and listing detail]
  Discover --> Meals[Meal request and discovery]
  Meals --> Pantry[Pantry or camera then confirmation]
  Pantry --> Meals
  Meals --> Plan[Single or multi-day plan and evidence]
  Plan --> Changes[Substitution or repair or what-if confirmation]
  Changes --> Plan
  Plan --> Cart[Revalidated one-store cart]
  Store --> Cart
  Cart --> Checkout[Checkout and pickup]
  Checkout --> Orders[Order status and history]
  Orders --> Profile[Profile and personalization]
```

Back returns to the parent within the same role; switching tabs should preserve that tab's state once the shared shell is implemented. Deep-link IDs are validated and unavailable resources get retry/back, not crashes. Sign-out clears session and customer state. Expired sessions return to sign-in; no Python URL is accessible from Flutter. Camera denial offers manual entry. Repair and basket price changes require confirmation; a confirmed purchase is never silently modified.

## Approval and implementation order

UI-001 reference audit/full navigation and tokens reviewed by all affected owners → UI-002 shared foundations/gallery and route registration conventions → small owner-specific screen PRs (MKT-003/MER-003/ADM-003) → COG-003/MKT-004 live integration. No parallel shared-infrastructure rewrite. Missing Barakah references block claims of reference fidelity, not independent backend/model work. UI-001 planning approval is recorded by the project lead in the Phase 2 acceptance; new route registrations/component implementations still require the reviewed UI-002 PR and role/session regressions. UI-002 must merge before substantial screen redesign begins.
