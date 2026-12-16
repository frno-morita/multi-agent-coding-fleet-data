"""A4-review feasibility probe: seeded random typed-command scripts replayed by
`aurora-service run` over a blank document, biased towards degenerate
geometry (repeated points, zero/negative/huge/tiny numbers). Oracle is
agent-independent: exit 0 (ran) or 5 (typed script refusal) is acceptable;
exit 101 (panic), a signal, a timeout, or any other code is a failure. When a
run exits 0, the output is fed back to `validate` (exit 0 expected) and to
`convert --to obj`; a saved file that will not validate is a failure too.
Stdlib only; run with python3 -I.
usage: script_fuzz.py <aurora-service> <blank.aurora> <workdir> <seed> <n>
"""
import collections
import os
import random
import subprocess
import sys

svc, blank, work, seed, n = sys.argv[1], sys.argv[2], sys.argv[3], int(sys.argv[4]), int(sys.argv[5])
rng = random.Random(seed)
os.makedirs(work, exist_ok=True)

NUMS = ["0", "1", "-1", "3", "0.3", "2.8", "1e-12", "1e9", "-0", "1e300", "0.0000001", "12345678.9"]


def num():
    return rng.choice(NUMS) if rng.random() < 0.6 else f"{rng.uniform(-50, 50):.3f}"


POINT_POOL = []


def pt():
    if POINT_POOL and rng.random() < 0.35:
        return rng.choice(POINT_POOL)  # repeat a point: degenerate segment
    p = ",".join(num() for _ in range(rng.choice([2, 2, 3])))
    POINT_POOL.append(p)
    return p


def line_for(cmd):
    if cmd == "Box":
        opts = rng.choice(["", "Parametric=No "])
        return f"Box {opts}{pt()} {pt()} {num()}"
    if cmd == "Wall":
        opts = " ".join(rng.sample([f"Width={num()}", f"Height={num()}", "Justify=Left", "Justify=Right"], rng.randint(0, 2)))
        return f"Wall {opts} " + " ".join(pt() for _ in range(rng.randint(1, 5))) + ' ""'
    if cmd == "Polyline":
        tail = rng.choice(['""', "Close", "Undo"])
        return "Polyline " + " ".join(pt() for _ in range(rng.randint(1, 6))) + f" {tail}"
    if cmd == "Circle":
        return f"Circle {rng.choice(['', 'Diameter ', 'ThreePoint '])}{pt()} {num()}"
    if cmd == "Rectangle":
        return f"Rectangle {rng.choice(['', 'Center ', 'ThreePoint '])}{pt()} {pt()}"
    if cmd == "CPlane":
        return rng.choice(["CPlane World", f"CPlane Elevation {num()}", f"CPlane ThreePoint {pt()} {pt()} {pt()}"])
    if cmd == "Levels":
        return 'Levels ""'
    return f"{cmd} {pt()} {pt()}"


CMDS = ["Line", "Polyline", "Rectangle", "Circle", "Box", "Wall", "CPlane", "Distance", "Levels"]
tally = collections.Counter()
examples = collections.OrderedDict()
for i in range(n):
    POINT_POOL.clear()
    lines = [line_for(rng.choice(CMDS)) for _ in range(rng.randint(1, 6))]
    script = os.path.join(work, "s.txt")
    with open(script, "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")
    try:
        p = subprocess.run([svc, "run", blank, script], capture_output=True, timeout=20)
        rc = p.returncode
    except subprocess.TimeoutExpired:
        rc, p = "timeout", None
    verdict = f"run={rc}"
    if rc == 0:
        q = subprocess.run([svc, "validate"], input=p.stdout, capture_output=True, timeout=20)
        r = subprocess.run([svc, "convert", "--to", "obj"], input=p.stdout, capture_output=True, timeout=20)
        verdict += f" validate={q.returncode} obj={r.returncode}"
        if r.returncode == 0:
            with open(os.path.join(work, f"case-{i:04d}.obj"), "wb") as fh:
                fh.write(r.stdout)
            with open(os.path.join(work, f"case-{i:04d}.txt"), "w", encoding="utf-8") as fh:
                fh.write("\n".join(lines) + "\n")
    tally[verdict] += 1
    bad = rc not in (0, 5) or (rc == 0 and (q.returncode != 0 or r.returncode not in (0, 4)))
    if bad and verdict not in examples:
        err = (p.stderr[-400:].decode("utf-8", "replace") if p else "")
        if rc == 0:
            err += " | validate: " + q.stdout[-400:].decode("utf-8", "replace")
            err += " | obj: " + r.stderr[-200:].decode("utf-8", "replace")
        examples[verdict] = (i, lines, err)
for k, v in sorted(tally.items()):
    print(f"{k}\t{v}")
print("## failure examples (first per verdict)")
for k, (i, lines, err) in examples.items():
    print(f"[{k}] case {i}: {lines}\n    {err}")
