# Taking the unknown-image photos

Task [EVAL-002 #40](https://github.com/Moayed8728/Platera/issues/40). These photos test whether the ingredient CNN says "unknown" when a photo does not show one of its six vegetables: brinjal, carrot, garlic, ginger, potato and tomato.

## Status: web photos, frozen on 26 December 2026

**The current set was not taken by the team.** It has 200 openly licensed photos from Wikimedia Commons, one per scene and 25 per category. Omar Elnamla asked Moayed whether the photos could come from the web, and reports that Moayed agreed in a team meeting and in a chat message on 26 December. Moayed confirms this by accepting the protocol checksum. The rules below still apply to any photo the team takes.

- **Record:** [ood-v1.json](ood-v1.json), SHA-256 `8d1b6f576ec7fbbfca65a2994ad049f1e2bf9e984217878ac63c91cec1f7f21d`. It holds hashes, categories and licences.
- **Sources:** the title, author, licence and link of each photo are in a CSV that Omar Elnamla keeps with the photos. The record holds its checksum. Links would let Moayed see the photos early, so **publish the CSV once the test has been scored**. The licences require attribution wherever a photo is shown.
- **Licences:** 123 of the 200 photos are CC BY-SA, which the [data contract](../DATA_CONTRACTS.md) did not list. The photos are used for testing only and are not published.
- **Replaced before freezing:** 10 photos. Four in `other-produce` showed vegetables the model knows (carrot, potato, tomato and Thai eggplant), so a correct answer would have counted as an error. The other six showed people, screens, an identity document, or raw onion outside `mixed-ingredients`. No model was run on any photo.
- **Known deviation:** about half of the `mixed-ingredients` photos include onion or chilli next to other food. The rule below leaves these out. **Moayed to accept this or ask for replacements.**
- **Checking:** the photos were screened with AI assistance (Claude Code) from reduced copies. Omar Elnamla still has to look through all 200.

## Who

Omar Elnamla, Omar Qaid and Garrah Thabit take the photos, about 67 scenes each. **Moayed does not take, see or receive them** until the final test has been scored, because Moayed develops the model. Nobody runs the model on them before then.

## What to photograph

200 scenes: 25 in each of 8 categories. A scene is one arrangement in one place. Take one or two photos of it, then change the objects **and** the background.

| Category (folder name) | Examples |
|---|---|
| `other-produce` | Banana, apple, cucumber, cabbage, lime. Not the six vegetables, onion or chilli |
| `prepared-food` | Nasi lemak, noodles, soup, bread, kuih |
| `packaged-food` | Rice bag, tins, milk carton, biscuits |
| `mixed-ingredients` | Several different ingredients together. The six vegetables may appear here |
| `kitchen-objects` | Pan, cup, chopping board, spoon |
| `other-objects` | Shoe, book, keyboard, plant pot, bag |
| `empty-surfaces` | Empty table, floor, wall, tray, fridge shelf |
| `unusable-photos` | Very dark, very blurred, or a finger over the lens |

Leave out onion and chilli: they were used to choose the model's threshold.

## Rules for photos the team takes

- Take every photo yourself for this project. Do not download photos or generate them with AI.
- No people, faces, documents, screens, number plates or addresses.
- Use different rooms, lights and times of day. Do not choose photos because they look easy or hard.
- Save as JPEG. On an iPhone, first choose Settings, Camera, Formats, **Most Compatible**.
- Do not edit the photos. The preparation step removes location and camera data.

## Folders

Each collector uses a code (`c1`, `c2` or `c3`), not a name:

```text
ood-raw/c1/other-produce/01/IMG_0001.jpg
ood-raw/c1/other-produce/02/IMG_0002.jpg
ood-raw/c1/empty-surfaces/01/IMG_0003.jpg
```

Give your folder to Omar Elnamla on a USB stick or a private share. Never add photos to Git.

## Freezing the set (Omar Elnamla)

```powershell
uv run --script scripts/ood_data.py prepare --raw C:/Platera-review/ood-raw --out C:/Platera-review/ood-v1
uv run --script scripts/ood_data.py freeze --set C:/Platera-review/ood-v1 --out docs/evaluation/images/ood-v1.json
```

`prepare` lists any file it cannot use. `freeze` refuses a set with too few scenes, more than two photos of a scene, or changed files, and warns about scenes that look alike. Look through every photo yourself against the rules before freezing. The committed file holds hashes and categories only.

## Why 200 scenes

The approved limit is that at most 5% of unknown groups are accepted. With 200 scenes, 10 accepted scenes are exactly 5%, with a 95% interval of about 2.7% to 9.0%. If 4 or fewer are accepted, the whole interval is at or below 5%. Results for a single category rest on 25 scenes, so report them as examples and not as rates.
