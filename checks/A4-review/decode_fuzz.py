"""A4-review feasibility probe: seeded mutation smoke-fuzz of aurora-service's
decoder. Oracle is agent-independent: a typed refusal (exit 3/4) or success
(exit 0) is acceptable; a panic (exit 101 / negative signal), a hang
(timeout) or any other exit code is a robustness failure. Stdlib only;
run with python3 -I.
usage: decode_fuzz.py <aurora-service> <seed> <n> <file.aurora>...
"""
import collections
import hashlib
import random
import subprocess
import sys

svc, seed, n, files = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), sys.argv[4:]
rng = random.Random(seed)
seeds = [open(f, "rb").read() for f in files]
tally = collections.Counter()
examples = {}
for i in range(n):
    src = bytearray(rng.choice(seeds))
    op = rng.choice(["flip", "flip", "trunc", "dup", "zero"])
    if op == "flip":
        for _ in range(rng.randint(1, 8)):
            k = rng.randrange(len(src))
            src[k] ^= 1 << rng.randrange(8)
    elif op == "trunc":
        src = src[: rng.randrange(len(src))]
    elif op == "dup":
        a = rng.randrange(len(src))
        b = min(len(src), a + rng.randint(1, 64))
        src = src[:b] + src[a:b] + src[b:]
    else:
        a = rng.randrange(len(src))
        m = min(rng.randint(1, 16), len(src) - a)
        src[a:a + m] = bytes(m)
    for verb in (["validate"], ["convert", "--to", "obj"]):
        try:
            p = subprocess.run([svc] + verb, input=bytes(src), capture_output=True, timeout=10)
            rc = p.returncode
            err = p.stderr[-300:].decode("utf-8", "replace")
        except subprocess.TimeoutExpired:
            rc, err = "timeout", ""
        key = (verb[0], op, rc)
        tally[key] += 1
        if rc not in (0, 3, 4) and key not in examples:
            examples[key] = (i, hashlib.sha256(bytes(src)).hexdigest()[:16], err)
for k in sorted(tally, key=str):
    print("\t".join(map(str, k)), tally[k], sep="\t")
print("## non-{0,3,4} examples")
for k, v in examples.items():
    print(k, v)
