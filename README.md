# astral-age-star-catcher

[![make.fun · u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c](https://make.fun/badge/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c.svg)](https://make.fun/bounty/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c?utm_source=github&utm_medium=readme&utm_campaign=u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c)
[![rank](https://make.fun/badge/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c/airdropmenn-max/astral-age-star-catcher/rank.svg)](https://make.fun/bounty/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c)
[![reward](https://make.fun/badge/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c/airdropmenn-max/astral-age-star-catcher/reward.svg)](https://make.fun/bounty/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c?utm_source=github&utm_medium=readme&utm_campaign=u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c)

A 60-second vertical (1080×1920) 80s New Age space-magic fantasy video,
100% procedural and original — no borrowed clips, music, or artwork.

The Star-Catcher: a hooded traveller whose robe is sewn with living stars
and who carries a crescent staff. Her robe is graded from shadow to
warm light with a thin gold rim light, and starlight glints inside her
hood, so she reads as a designed character, not a flat silhouette. She
opens the video by catching a
falling star in her bare hand under a teal-gold nebula, then crosses a
chrome bridge toward a magenta sigil, stands beneath a comet piercing a
ringed planet, kneels as a giant crystal blooms open, dissolves the hem
of her robe into a golden nebula of star particles, wakes a violet
spiral galaxy and constellation map that sets the stars spiralling,
steps through a chrome gate of cyan light — and ends radiant, holding the
star aloft beneath a sigil halo. The soundtrack is a self-synthesised pad
(slow Am–F–C–G chords with sparse bell arpeggios).

## Run it

```sh
python3 render.py   # renders video.mp4 (60 s, 1080x1920, 24 fps) + audio
```

`render.py` uses only PIL + numpy and pipes raw frames to ffmpeg
(`libx264` + AAC). `keyframes.jpg` is the judging sheet, made from
`video.mp4` with the exact commands from the kit's `RULES.txt`
(8 stills at equal spacing, tiled 4×2).

`main.py` (Python 3.13, stdlib only) is the graded entry point: it copies
`keyframes.jpg` to `/output/entry.png` (or `$MAKEFUN_OUTPUT_DIR/entry.png`)
and prints that path.
