# Taking the unknown-image photos

Task [EVAL-002 #40](https://github.com/Moayed8728/Platera/issues/40). **No photo has been collected yet.** These photos test whether the ingredient CNN says "unknown" when a photo does not show one of its six vegetables: brinjal, carrot, garlic, ginger, potato and tomato.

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

## Rules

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
