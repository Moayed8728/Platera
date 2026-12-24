# CNN dataset candidates — review required

Prepared 25 December 2026 by Moayed's authorized Cognitive implementation agent. The lead asked
for openly licensed candidates **for review**, not automatic acquisition/training. Only source
descriptions/licences were inspected; **no external image dataset was downloaded or approved**.
Independent image labels/splits remain Elnamla-owned; Garrah reviews class/catalog semantics;
Moayed coordinates protocol and Qaid the eventual confirmation UI. No personal images are used.

## Preferred candidate for inspection

[Vegetable Recognition Dataset, Mendeley V1](https://data.mendeley.com/datasets/chv7dmvtfm/1),
DOI 10.17632/chv7dmvtfm.1, published 16 April 2024. Contributors AKSHAT karwal, Avantika Som,
Aryan Singh Patel and Divesh Sisodia. The publisher lists **CC BY 4.0**, more than 8,000 images,
and eight vegetable categories including potato, tomato, ginger, garlic, chili, brinjal, carrot and
onion. Authors describe original photography across varied settings and lighting. These are
publisher claims, not a completed image/provenance/session/privacy audit.

This fits an eight-class experiment and the allowed attribution licence, but not the currently
proposed eight labels exactly. In particular, onion/chili require subtype review; broccoli,
cauliflower and egg are absent from its stated categories. Do not relabel ordinary onions as
red onions, peppers as chili, or replace classes silently. Approve a revised class set and
baseline mapping with Elnamla/Garrah/Qaid first, or acquire permitted examples for missing classes.
Confirm specimen/capture-session identifiers, original-image versus derivative status, near-
duplicates, single-primary-ingredient scope, attribution and any people/household/private content
before selecting a small subset. Obtain the file manifest/size before a large download.

## Alternatives and limits

- [A Dataset for Vegetable Identification, Mendeley V1](https://data.mendeley.com/datasets/dc5r4jhbd3/1),
  DOI 10.17632/dc5r4jhbd3.1, Junayed Ahamed, Sushanto kumar roy and Mayen Uddin Mojumdar,
  13 November 2024: publisher lists CC BY 4.0 and 4,800 images across six vegetables. Could
  support the lower bound of six classes after agreed labels/session/rights audit; its reported
  archive size is about 2.26 GB, so do not download the whole archive blindly. Class overlap
  with the current proposal is limited; no actual byte/privacy/session inspection is claimed.
- [Fruits-360 100×100](https://github.com/fruits-360/fruits-360-100x100) and
  [original-size](https://github.com/fruits-360/fruits-360-original-size) by Mihai Oltean:
  publisher lists **CC BY-SA 4.0**, a licence outside the current image-tool allow-list.
  The [licence](https://creativecommons.org/licenses/by-sa/4.0/) requires attribution and
  share-alike for adaptations; owner review of distribution/derived artifacts is required before
  use. Background-controlled rotating-object images need specimen-group review rather than
  treating adjacent frames as independent. The original-size README describes frame-index
  splitting within objects, which does not satisfy this project's independent capture/session
  protocol without regrouping. This is a conditional research option, not the first choice.

## Concrete review/import checklist

1. Lead/Elnamla choose source and freeze 6–10 canonical labels; Garrah confirms meanings and
   Qaid confirms supported camera confirmation states. No camera-derived quantity/safety claim.
2. Acquire only permitted originals to a local/connected folder outside Git. Keep attribution,
   DOI/release/version, source author, licence, source URL, file SHA-256 and capture/specimen
   identifier per original. Exclude private/person/document images and ambiguous multi-item frames.
3. Elnamla creates `manifest.jsonl` and frozen capture-session splits with existing `image_data.py`;
   perceptual near-duplicates may not cross splits. Augment only on demand in train. Reserve
   known validation/test and separate unknown validation/OOD. Do not invent session metadata
   when source grouping cannot be established; use team originals if necessary.
4. Run the CNN and Elnamla's existing image baselines on the same fixed partitions. Select stopping
   and unknown threshold from validation only. Freeze configuration before independent test/OOD.
5. Publish actual dataset limitations/results and any changed labels/licence decisions in the
   contract approval table; no current row is silently changed by this proposal.

The implemented CNN pipeline already accepts the current EVAL-002 manifest and audits its frozen
splits. Revising source/classes/licence is a coordinated data-contract update, not a reason to block
the architecture/training/inference/checkpoint tests. AI assistance: Codex source research/drafting;
Moayed remains responsible for review and course disclosures.
