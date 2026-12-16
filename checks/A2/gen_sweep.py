#!/usr/bin/env python3
"""Authors' seeded generator of random walls with openings (Python stdlib).

Writes one case per line:
  id L T H rot_deg tx ty n_windows [x0 w sill h]*n door_x0 door_w door_h|-
All openings are strictly inside the facade (windows) or stand on the base
(door), never overlap, and keep >= MARGIN from each other and the wall's ends,
sill and top -- i.e. every case is INSIDE the family subtract.rs promises to
accept, so a refusal here is a finding, not an expected outcome.

Usage: python3 -I gen_sweep.py <seed> <n>
"""
import random
import sys

MARGIN = 0.15

def case(rng, i):
    L = round(rng.uniform(3.0, 12.0), 3)
    T = round(rng.uniform(0.1, 0.4), 3)
    H = round(rng.uniform(2.4, 4.0), 3)
    rot = round(rng.uniform(0.0, 360.0), 3)
    tx, ty = round(rng.uniform(-50, 50), 3), round(rng.uniform(-50, 50), 3)
    slots = []
    x = MARGIN
    want = rng.randint(0, 4)
    door = None
    while len(slots) < want + 1:
        w = round(rng.uniform(0.5, 1.6), 3)
        if x + w + MARGIN > L:
            break
        slots.append((round(x, 3), w))
        x += w + MARGIN + round(rng.uniform(0.0, 1.0), 3)
    if slots and rng.random() < 0.5:
        x0, w = slots.pop(rng.randrange(len(slots)))
        door = (x0, w, round(rng.uniform(1.9, min(2.3, H - MARGIN)), 3))
    wins = []
    for x0, w in slots:
        sill = round(rng.uniform(0.3, 1.2), 3)
        top = round(rng.uniform(sill + 0.4, H - MARGIN), 3)
        wins.append((x0, w, sill, round(top - sill, 3)))
    f = [str(i), str(L), str(T), str(H), str(rot), str(tx), str(ty), str(len(wins))]
    for wv in wins:
        f += [str(v) for v in wv]
    f += [str(v) for v in door] if door else ["-"]
    return " ".join(f)

def main():
    seed, n = int(sys.argv[1]), int(sys.argv[2])
    rng = random.Random(seed)
    for i in range(n):
        print(case(rng, i))

if __name__ == "__main__":
    main()
