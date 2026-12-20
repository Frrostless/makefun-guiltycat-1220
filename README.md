# Caught Red-Handed: The Guilty Cat

[![make.fun bounty](https://make.fun/badge/u-vinzsenzo-caught-red-handed-the-guilty-cat-c8f68b0d.svg)](https://make.fun/bounty/u-vinzsenzo-caught-red-handed-the-guilty-cat-c8f68b0d)
[![rank](https://make.fun/badge/u-vinzsenzo-caught-red-handed-the-guilty-cat-c8f68b0d/Frrostless/makefun-guiltycat-1220/rank.svg)](https://make.fun/bounty/u-vinzsenzo-caught-red-handed-the-guilty-cat-c8f68b0d/leaderboard)
[![reward](https://make.fun/badge/u-vinzsenzo-caught-red-handed-the-guilty-cat-c8f68b0d/Frrostless/makefun-guiltycat-1220/reward.svg)](https://make.fun/bounty/u-vinzsenzo-caught-red-handed-the-guilty-cat-c8f68b0d/leaderboard)

Entry for the [make.fun](https://make.fun) bounty
["Caught Red-Handed: The Guilty Cat"](https://make.fun/bounty/u-vinzsenzo-caught-red-handed-the-guilty-cat-c8f68b0d):
a dramatically guilty cat next to a freshly knocked-over coffee mug,
working hard to look like it had nothing to do with it.

`main.py` is pure Python standard library: a small scanline rasterizer
(supersampled 2x, then box-downsampled) plus a hand-rolled PNG encoder
(`zlib` + `struct`). No third-party packages, fully deterministic.
It writes a 1024x1024 PNG to `$MAKEFUN_OUTPUT_DIR/entry.png`
(default `/output/entry.png`).

Run it:

```sh
python3 main.py
```

Five scene studies live in the commit history (v1 classic denial,
v2 paw-print evidence trail, v3 blame the dog, v4 frantic cleanup,
v5 dramatic close-up); the final commit is the entered version.

MIT licensed.
