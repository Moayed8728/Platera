# Saudi Barakah design-reference audit

Audit date: 20 December 2026. Owner: Omar Qaid. This is a partial public-reference audit, not an installed-app walkthrough. Confirmed identity: [official Barakah site](https://www.barakah.app/), [Saudi Apple listing, app 1616085824](https://apps.apple.com/sa/app/barakah-fresh-food-saved/id1616085824) and [Google Play package com.barakahapp](https://play.google.com/store/apps/details?id=com.barakahapp). Apple names Istidamat Albarakah Information Technology Company, LLC as developer. Avoid unrelated similarly named apps.

The official site describes nearby surplus bags and links the app. Its [phone hero image](https://www.barakah.app/phone-hero.webp) was downloaded to ignored local artifacts and visually inspected. It is a marketing preview, may differ from the installed current version, and shows only part of a home screen. Apple’s extracted page exposed placeholder artwork rather than inspectable screen images; no claim is based on those placeholders. No proprietary image is committed or reused as a PLATERA asset.

| Area | Actually observed | PLATERA interpretation / missing evidence |
|---|---|---|
| Home hierarchy | Location/home dropdown and address at top; prominent search; circular image strip; featured collections row; nearby offers section | Propose location context, search and collection/offer sections using PLATERA content. Strip interaction was not observed |
| Search | Wide outlined rounded field with restaurant/meal prompt and search icon | Search entry visible; result/filter behavior not observed |
| Promotional sections | Horizontally arranged rounded collection tiles with title/artwork; one tile shows a countdown | Use original category/collection cards only for real catalog filters; no invented urgency/countdown |
| Offer cards | Two columns visible; image dominates upper card, small brand overlay, circular plus control, title/distance, prominent discounted price, struck original price and pickup time | Original PLATERA product/store cards with MYR, known pickup data, accessible action labels. Plus behavior is unverified |
| Typography / spacing / radii | Bold section headings, smaller secondary metadata, light surfaces, whitespace and rounded tiles/cards | Hierarchy observed qualitatively; no exact font/spacing/radius measurements or proprietary token values inferred |
| Images | Food photography on cards and collection artwork | Original/licensed product imagery; reference assets stay external |
| Navigation bar | Outside the visible crop | Exact tabs, order and transitions unverified |
| Onboarding/authentication | Not visible | Need authorized screenshots/recording |
| Location discovery/store details | Location context visible, no expanded selector/map/store detail | Need complete flow reference |
| Categories/filters/product detail | Collection labels visible; full filters/detail not visible | Need states/interactions reference |
| Cart/checkout/pickup/order history/profile | No screens inspected | Official descriptions are not evidence of their layouts |
| Loading/empty/error states, sheets/dialogs/transitions | No runtime interaction inspected | Specify original accessible states; obtain recording for reference comparison |

Required follow-up for UI-001: collect authorized full-screen references with source URL or capture ID, date, app version/platform, screen/state, observed pattern and limits. Do not include accounts, precise personal locations or payment details. Compare onboarding through pickup/profile plus state transitions. Mark unavailable references rather than inventing their layout. PLATERA's proposed navigation/tokens are its own design, not verified Barakah specifications.

The reference informs shopping hierarchy and visual quality. Preserve PLATERA name, logo, green palette, wording, icons and licensed assets; no impersonation, proprietary code or source/branding copying. Merchant/admin reuse PLATERA components while keeping task-appropriate layouts. See [shared design specification](UI_UX_DESIGN_SYSTEM.md).


## Phase 2 acceptance

On 20 December the project owner reported completed team review and accepted this limited reference audit and the original PLATERA planning baseline. This does not convert unobserved screens into observed evidence. Additional authorized runtime references remain a UI-002 #22 follow-up before fidelity claims or detailed screen redesign; no proprietary asset is added.
