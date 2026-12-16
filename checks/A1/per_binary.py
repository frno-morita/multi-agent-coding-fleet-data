"""Per-target test counts from a `cargo test` log: pairs each
'Running <target>' / 'Doc-tests <crate>' header with the next
'test result:' line. Stdlib only. Usage: python3 -I per_binary.py <log>"""
import re
import sys

head = re.compile(r'^\s+(Running (?:unittests )?(\S+) \(.*?/deps/([a-z_\-]+)-[0-9a-f]+\)|Running unittests (\S+) \(.*?/examples/([a-z_\-]+)-[0-9a-f]+\)|Doc-tests (\S+))')
res = re.compile(r'^test result: (\w+)\. (\d+) passed; (\d+) failed; (\d+) ignored; (\d+) measured; (\d+) filtered out; finished in ([\d.]+)s')
rows, cur = [], None
for line in open(sys.argv[1], encoding='utf-8', errors='replace'):
    m = head.match(line)
    if m:
        if m.group(6):
            cur = ('doctest', m.group(6))
        elif m.group(4):
            cur = (m.group(4), m.group(5))
        else:
            cur = (m.group(2), m.group(3))
        continue
    r = res.match(line)
    if r and cur:
        rows.append(cur + tuple(r.groups()))
        cur = None
print('target\tbinary\tverdict\tpassed\tfailed\tignored\tmeasured\tfiltered\tsecs')
tot = [0, 0, 0]
for row in rows:
    print('\t'.join(row))
    tot[0] += int(row[3]); tot[1] += int(row[4]); tot[2] += int(row[5])
print('TOTAL\t\t\t%d\t%d\t%d' % tuple(tot))
