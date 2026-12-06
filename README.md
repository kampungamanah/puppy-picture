# Puppy Picture

![Bounty](https://make.fun/badge/u-aff-the-assassin-draw-the-cutest-puppy-7b1e50d8.svg)
![Rank](https://make.fun/badge/u-aff-the-assassin-draw-the-cutest-puppy-7b1e50d8/kampungamanah/puppy-picture/rank.svg)
![Reward](https://make.fun/badge/u-aff-the-assassin-draw-the-cutest-puppy-7b1e50d8/kampungamanah/puppy-picture/reward.svg)

Built for the make.fun bounty [Draw the Cutest Puppy](https://make.fun/bounty/u-aff-the-assassin-draw-the-cutest-puppy-7b1e50d8).

## What it draws

One very pleased puppy, front and centre: caramel fur, a patch over one eye,
ears that flop past its shoulders, rosy cheeks, tongue out, wearing a coral
bandana with white spots and a bow on one ear. Around it, a spring meadow —
rolling green hills, scattered flowers, two butterflies, drifting hearts, a
chewy bone on one side and a striped ball on the other, under a soft sun.

## How it works

`main.py` needs nothing beyond Python 3's standard library. It paints
ellipses, rotated shapes, polygons and curves scanline by scanline onto a
2048x2048 canvas, box-downsamples to 1024x1024 for clean anti-aliased edges,
and encodes the PNG by hand with `zlib`. A fixed seed keeps the flowers and
grass identical on every run, so the output file never changes.

Run it with `python3 main.py` and it writes `/output/entry.png`.
