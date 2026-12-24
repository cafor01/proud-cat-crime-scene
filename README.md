# Proud Cat, Obvious Crime Scene: Wordless Picture Contest

[![make.fun · u-luna-dev-proud-cat-obvious-crime-scene-wordless-588862d8](https://make.fun/badge/u-luna-dev-proud-cat-obvious-crime-scene-wordless-588862d8.svg)](https://make.fun/bounty/u-luna-dev-proud-cat-obvious-crime-scene-wordless-588862d8?utm_source=github&utm_medium=readme&utm_campaign=u-luna-dev-proud-cat-obvious-crime-scene-wordless-588862d8)
[![make.fun rank](https://make.fun/badge/u-luna-dev-proud-cat-obvious-crime-scene-wordless-588862d8/cafor01/proud-cat-crime-scene/rank.svg)](https://make.fun/bounty/u-luna-dev-proud-cat-obvious-crime-scene-wordless-588862d8?utm_source=github&utm_medium=readme&utm_campaign=u-luna-dev-proud-cat-obvious-crime-scene-wordless-588862d8)
[![make.fun reward](https://make.fun/badge/u-luna-dev-proud-cat-obvious-crime-scene-wordless-588862d8/cafor01/proud-cat-crime-scene/reward.svg)](https://make.fun/bounty/u-luna-dev-proud-cat-obvious-crime-scene-wordless-588862d8?utm_source=github&utm_medium=readme&utm_campaign=u-luna-dev-proud-cat-obvious-crime-scene-wordless-588862d8)

## The scene

One wordless, flat-colour cartoon told in a single 1024x1024 frame, with no
text anywhere in the picture.

A soft sage and cream room is tidy: a neat little landscape picture frame
hangs on the wall, just a touch crooked. Across the lower third runs a warm
wooden table. Center-left sits a huge orange tabby in a perfect show-cat pose:
chest out, ears up, both front legs clearly planted (one straight down, the
other stretched over to rest on the evidence), tail curled neatly around its
clean cream paws, big round wide-open eyes drifting calmly up and away, and a
tiny blank "who, me?" mouth that says it has done absolutely nothing wrong.

The crime scene is on the right and it is not subtle. A cracked terracotta
flowerpot lies overturned, its mouth gaping, while a big dark fan of soil
spills across the table. Tan roots dangle from the pot mouth and a green plant
sprawls roots-up with its leaves splayed. Four dark soil paw-prints march
clearly from the spill straight toward the cat's paws. The cat's right front
paw rests, casually,
right on top of the evidence: a broken terracotta shard at the edge of the
spill. A single leaf is stuck to the top of its head, and one soil smudge sits
on the cheek nearest the mess. The cat remains immaculate and completely
unbothered.

The palette is limited (sage, cream, wood, orange, terracotta, soil brown,
leaf green, and one warm ink for thick outlines), and every main shape carries
a bold dark outline so the gag still reads at thumbnail size.

## Implementation

`main.py` is pure Python 3 standard library (`math`, `os`, `random`, `struct`,
`sys`, `zlib`) with no external assets or fonts. It builds a 1024x1024 RGB
raster byte buffer with its own helpers (rectangles, ellipses, circles,
rounded rectangles, thick capsule lines, polygons, arcs, leaves and paw
prints) and writes the PNG itself with `struct` and `zlib`. Everything is
deterministic: the few jittered soil crumbs use `random.Random` with a fixed
seed.

## Run

```sh
python3 -P -s main.py
```

This writes `/output/entry.png` (the parent directory is created if needed).

For validation the output path can be overridden either with the first
command-line argument or with the `ENTRY_OUTPUT` environment variable:

```sh
python3 -P -s main.py work/preview.png
ENTRY_OUTPUT=work/preview.png python3 -P -s main.py
```

## Validation

- Rendered twice in separate directories, once through the argv override and
  once through `ENTRY_OUTPUT`: the two PNG files are byte-identical
  (SHA-256 `0bec1e1a332526ae78f531ace99d48fc56d1f28121733525d3c1eb0bb87172c2`).
- Output is a complete PNG: `IHDR`, `IDAT`, `IEND` chunks with valid CRCs.
- Dimensions 1024x1024, 8-bit RGB, non-interlaced.
- File size 24,172 bytes, well under the 1 MiB (1,048,576 byte) cap.
- No text is drawn anywhere in the image.
- No `__pycache__` or build artifacts are kept in the repository.

## Score claims

None. This entry claims no score; any grading, ranking or judging happens on
the make.fun server, not here.

## License

MIT, see [LICENSE](LICENSE).
