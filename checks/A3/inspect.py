#!/usr/bin/env python3
"""Stdlib-only structural inspection of Aurora's study-end exports.

NOT a third-party validator: this is a feasibility probe written by an agent.
It shows the files can be read by code that shares nothing with the Rust
writers, and computes a few facts (counts, closedness, divergence-theorem
volumes, GlobalId syntax, placement chains) that the third-party tools named in
the plan would then check independently.

Usage: python3 -I inspect.py <out-dir>
"""
import json
import math
import re
import struct
import sys
from collections import Counter, defaultdict

OUT = sys.argv[1]
report = {}


def tri_volume(p0, p1, p2):
    return (p0[0] * (p1[1] * p2[2] - p1[2] * p2[1])
            - p0[1] * (p1[0] * p2[2] - p1[2] * p2[0])
            + p0[2] * (p1[0] * p2[1] - p1[1] * p2[0])) / 6.0


def edge_check(tris):
    """tris: list of (a,b,c) vertex keys. Returns (boundary, nonmanifold, misoriented)."""
    directed = Counter()
    for a, b, c in tris:
        for u, v in ((a, b), (b, c), (c, a)):
            directed[(u, v)] += 1
    undirected = Counter()
    for (u, v), n in directed.items():
        undirected[frozenset((u, v))] += n
    boundary = sum(1 for e, n in undirected.items() if n == 1)
    nonmanifold = sum(1 for e, n in undirected.items() if n > 2)
    misoriented = sum(1 for (u, v), n in directed.items() if n > 1)
    return boundary, nonmanifold, misoriented


# ---------------------------------------------------------------- STL
def stl():
    data = open(f"{OUT}/export.stl", "rb").read()
    n = struct.unpack_from("<I", data, 80)[0]
    r = {"bytes": len(data), "triangles": n, "size_ok": len(data) == 84 + 50 * n,
         "header": data[:80].rstrip(b"\0 ").decode("ascii", "replace")}
    tris, vol, bad_normal = [], 0.0, 0
    for i in range(n):
        off = 84 + 50 * i
        f = struct.unpack_from("<12f", data, off)
        nrm, p0, p1, p2 = f[0:3], f[3:6], f[6:9], f[9:12]
        tris.append((p0, p1, p2))
        vol += tri_volume(p0, p1, p2)
        e1 = [p1[k] - p0[k] for k in range(3)]
        e2 = [p2[k] - p0[k] for k in range(3)]
        cx = (e1[1] * e2[2] - e1[2] * e2[1], e1[2] * e2[0] - e1[0] * e2[2], e1[0] * e2[1] - e1[1] * e2[0])
        ln = math.sqrt(sum(c * c for c in cx)) or 1.0
        if sum(cx[k] / ln * nrm[k] for k in range(3)) < 0.999:
            bad_normal += 1
    b, nm, mis = edge_check(tris)
    r.update({"signed_volume_m3": round(vol, 6), "boundary_edges": b, "nonmanifold_edges": nm,
              "misoriented_edges": mis, "facet_normals_disagreeing_with_winding": bad_normal})
    return r


# ---------------------------------------------------------------- OBJ
def obj():
    verts, objs, cur = [], {}, None
    for line in open(f"{OUT}/export.obj", encoding="utf-8"):
        t = line.split()
        if not t or t[0].startswith("#"):
            continue
        if t[0] == "o":
            cur = line[2:].strip()
            objs.setdefault(cur, [])
        elif t[0] == "v":
            verts.append(tuple(float(x) for x in t[1:4]))
        elif t[0] == "f":
            idx = [int(x.split("/")[0]) for x in t[1:]]
            idx = [i - 1 if i > 0 else len(verts) + i for i in idx]
            for k in range(1, len(idx) - 1):
                objs[cur].append((idx[0], idx[k], idx[k + 1]))
    r = {"vertices": len(verts), "objects": {}}
    for name, tris in objs.items():
        vol = sum(tri_volume(verts[a], verts[b], verts[c]) for a, b, c in tris)
        keyed = [(verts[a], verts[b], verts[c]) for a, b, c in tris]
        b, nm, mis = edge_check(keyed)
        xs = [verts[i] for t in tris for i in t]
        bbox = [[min(p[k] for p in xs) for k in range(3)], [max(p[k] for p in xs) for k in range(3)]]
        r["objects"][name] = {"triangles": len(tris), "volume_m3": round(vol, 9), "boundary_edges": b,
                              "nonmanifold_edges": nm, "misoriented_edges": mis,
                              "bbox": [[round(v, 6) for v in c] for c in bbox]}
    return r


# ---------------------------------------------------------------- GLB
def glb():
    data = open(f"{OUT}/export.glb", "rb").read()
    magic, version, length = struct.unpack_from("<III", data, 0)
    r = {"magic_ok": magic == 0x46546C67, "version": version, "length_ok": length == len(data)}
    jlen, jtype = struct.unpack_from("<II", data, 12)
    doc = json.loads(data[20:20 + jlen].decode("utf-8"))
    off = 20 + jlen
    blen, btype = struct.unpack_from("<II", data, off)
    binchunk = data[off + 8: off + 8 + blen]
    r.update({"json_chunk_aligned": jlen % 4 == 0, "bin_chunk_aligned": blen % 4 == 0,
              "asset": doc.get("asset"), "nodes": len(doc.get("nodes", [])), "meshes": len(doc.get("meshes", [])),
              "accessors": len(doc.get("accessors", [])), "materials": len(doc.get("materials", []))})
    comps = {5126: ("f", 4), 5125: ("I", 4), 5123: ("H", 2)}
    ncomp = {"SCALAR": 1, "VEC3": 3}

    def read(ai):
        a = doc["accessors"][ai]
        bv = doc["bufferViews"][a["bufferView"]]
        fmt, size = comps[a["componentType"]]
        nc = ncomp[a["type"]]
        start = bv.get("byteOffset", 0) + a.get("byteOffset", 0)
        vals = struct.unpack_from("<" + fmt * (nc * a["count"]), binchunk, start)
        return [vals[i * nc:(i + 1) * nc] for i in range(a["count"])], a

    problems, total_vol, mesh_vols = [], 0.0, {}
    for mi, m in enumerate(doc["meshes"]):
        mv = 0.0
        for p in m["primitives"]:
            pos, pa = read(p["attributes"]["POSITION"])
            if "min" not in pa or "max" not in pa:
                problems.append(f"mesh {mi}: POSITION without min/max")
            else:
                for k in range(3):
                    if min(v[k] for v in pos) != struct.unpack("<f", struct.pack("<f", pa["min"][k]))[0] or \
                       max(v[k] for v in pos) != struct.unpack("<f", struct.pack("<f", pa["max"][k]))[0]:
                        problems.append(f"mesh {mi}: POSITION min/max mismatch axis {k}")
            if "NORMAL" in p["attributes"]:
                nrm, _ = read(p["attributes"]["NORMAL"])
                bad = sum(1 for v in nrm if abs(math.sqrt(sum(c * c for c in v)) - 1) > 5e-4)
                if bad:
                    problems.append(f"mesh {mi}: {bad} non-unit normals")
            idx, _ = read(p["indices"])
            flat = [i[0] for i in idx]
            if max(flat) >= len(pos):
                problems.append(f"mesh {mi}: index out of range")
            for t in range(0, len(flat), 3):
                mv += tri_volume(pos[flat[t]], pos[flat[t + 1]], pos[flat[t + 2]])
        mesh_vols[m.get("name", str(mi))] = round(mv, 6)
        total_vol += mv
    for bi, bv in enumerate(doc["bufferViews"]):
        if bv.get("byteOffset", 0) % 4:
            problems.append(f"bufferView {bi} misaligned")
    root = [n for n in doc["nodes"] if "rotation" in n]
    r.update({"problems": problems, "total_volume_m3": round(total_vol, 6), "mesh_volumes": mesh_vols,
              "root_rotation": root[0]["rotation"] if root else None,
              "extras_example": next((n.get("extras") for n in doc["nodes"] if n.get("extras")), None)})
    return r


# ---------------------------------------------------------------- IFC (STEP Part 21)
TOKEN = re.compile(r"""\s*(?:(?P<str>'(?:[^']|'')*')|(?P<ref>\#\d+)|(?P<enum>\.[A-Z0-9_]+\.)|
    (?P<num>[-+]?\d+\.?\d*(?:[Ee][-+]?\d+)?)|(?P<kw>[A-Z][A-Z0-9_]*)|(?P<p>[(),$*]))""", re.X)


def parse_args(text):
    pos, stack, cur = 0, [], []
    root = cur
    pending_kw = None
    while pos < len(text):
        m = TOKEN.match(text, pos)
        if not m:
            raise ValueError(f"cannot tokenize at {text[pos:pos+30]!r}")
        pos = m.end()
        k = m.lastgroup
        v = m.group(k)
        if k == "p":
            if v == "(":
                new = []
                if pending_kw:
                    cur.append((pending_kw, new))
                    pending_kw = None
                else:
                    cur.append(new)
                stack.append(cur)
                cur = new
            elif v == ")":
                cur = stack.pop()
            elif v in "$*":
                cur.append(v)
        elif k == "kw":
            pending_kw = v
        elif k == "ref":
            cur.append(("#", int(v[1:])))
        elif k == "str":
            cur.append(v[1:-1].replace("''", "'"))
        elif k == "enum":
            cur.append(v)
        elif k == "num":
            cur.append(float(v) if any(c in v for c in ".Ee") else int(v))
    return root[0] if len(root) == 1 else root


def ifc():
    text = open(f"{OUT}/export.ifc", encoding="ascii").read()
    header = text[: text.index("DATA;")]
    data = text[text.index("DATA;") + 5: text.index("ENDSEC;", text.index("DATA;"))]
    ents = {}
    for stmt in re.findall(r"#(\d+)=([A-Z0-9_]+)\((.*?)\);\s*$", data, re.M | re.S):
        n, name, args = int(stmt[0]), stmt[1], stmt[2]
        ents[n] = (name, parse_args("(" + args + ")"))
    r = {"header_file_schema": re.search(r"FILE_SCHEMA\(\('([^']*)'\)\)", header).group(1),
         "header_description": re.search(r"FILE_DESCRIPTION\(\('([^']*)'\)", header).group(1),
         "header_file_name": re.search(r"FILE_NAME\((.*?)\);", header).group(1),
         "instances": len(ents), "census": dict(sorted(Counter(v[0] for v in ents.values()).items()))}

    def refs(x):
        if isinstance(x, tuple) and x and x[0] == "#":
            yield x[1]
        elif isinstance(x, tuple):
            for y in x[1:]:
                yield from refs(y)
        elif isinstance(x, list):
            for y in x:
                yield from refs(y)

    dangling = forward = 0
    for n, (_, args) in ents.items():
        for t in refs(args):
            if t not in ents:
                dangling += 1
            elif t > n:
                forward += 1
    r["dangling_refs"], r["forward_refs"] = dangling, forward
    alphabet = set("0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz_$")
    rooted = ("IFCPROJECT", "IFCSITE", "IFCBUILDING", "IFCBUILDINGSTOREY", "IFCWALL", "IFCSLAB", "IFCOPENINGELEMENT",
              "IFCBUILDINGELEMENTPROXY", "IFCSPACE", "IFCDOOR", "IFCWINDOW", "IFCPROPERTYSET", "IFCELEMENTQUANTITY")
    gids = [args[0] for n, (name, args) in ents.items() if name.startswith("IFCREL") or name in rooted]
    r["globalids"] = len(gids)
    r["globalids_unique"] = len(set(gids)) == len(gids)
    r["globalids_syntax_ok"] = all(isinstance(g, str) and len(g) == 22 and set(g) <= alphabet and g[0] in "0123" for g in gids)

    def get(ref):
        return ents[ref[1]]

    def vec(ref):
        return get(ref)[1][0]

    def placement(ref):
        """Compose IfcLocalPlacement chain to a (R columns x,y,z ; origin) world frame."""
        name, args = get(ref)
        rel, ax = args[0], args[1]
        _, a = get(ax)
        o = vec(a[0])
        z = vec(a[1]) if a[1] != "$" else [0.0, 0.0, 1.0]
        xh = vec(a[2]) if a[2] != "$" else [1.0, 0.0, 0.0]
        zn = math.sqrt(sum(c * c for c in z)); z = [c / zn for c in z]
        d = sum(xh[k] * z[k] for k in range(3)); x = [xh[k] - d * z[k] for k in range(3)]
        xn = math.sqrt(sum(c * c for c in x)); x = [c / xn for c in x]
        y = [z[1] * x[2] - z[2] * x[1], z[2] * x[0] - z[0] * x[2], z[0] * x[1] - z[1] * x[0]]
        local = (x, y, z, o)
        if rel == "$":
            return local
        px, py, pz, po = placement(rel)
        def apply(v, t=True):
            w = [px[k] * v[0] + py[k] * v[1] + pz[k] * v[2] for k in range(3)]
            return [w[k] + po[k] for k in range(3)] if t else w
        return (apply(x, False), apply(y, False), apply(z, False), apply(o))

    # product -> quantities
    qto = defaultdict(dict)
    # IFC4 EXPRESS (to be confirmed by ifcopenshell.validate): IfcElementQuantity =
    # GlobalId, OwnerHistory, Name, Description, MethodOfMeasurement (OPTIONAL
    # IfcLabel), Quantities (SET [1:?] OF IfcPhysicalQuantity). Record where the
    # writer actually put the list.
    layouts = Counter()
    for n, (name, args) in ents.items():
        if name == "IFCELEMENTQUANTITY":
            layouts[f"slot5(MethodOfMeasurement)={'list' if isinstance(args[4], list) else args[4]!r}; "
                    f"slot6(Quantities)={'list' if isinstance(args[5], list) else args[5]!r}"] += 1
    r["elementquantity_attribute_layout"] = dict(layouts)
    qv = Counter()
    for n, (name, args) in ents.items():
        if name.startswith("IFCQUANTITY"):
            qv["typed " + args[3][0] if isinstance(args[3], tuple) else "untyped"] += 1
    r["quantity_value_encoding"] = dict(qv)
    for n, (name, args) in ents.items():
        if name == "IFCRELDEFINESBYPROPERTIES":
            pdef = get(args[5])
            if pdef[0] == "IFCELEMENTQUANTITY":
                qlist = pdef[1][5] if isinstance(pdef[1][5], list) else pdef[1][4]
                for q in qlist:
                    qn, qa = get(q)
                    val = qa[3][1][0] if isinstance(qa[3], tuple) else qa[3]
                    for obj in args[4]:
                        qto[obj[1]][qa[0]] = val
    products = {}
    for n, (name, args) in ents.items():
        if name in ("IFCWALL", "IFCSLAB", "IFCOPENINGELEMENT", "IFCBUILDINGELEMENTPROXY", "IFCSPACE", "IFCDOOR", "IFCWINDOW") :
            rec = {"class": name, "name": args[2], "qto": qto.get(n, {})}
            if args[6] != "$":
                vol, shells, wpts = 0.0, 0, []
                frame = placement(args[5])
                for rep in get(args[6])[1][2]:
                    for item in get(rep)[1][3]:
                        iname, ia = get(item)
                        if iname != "IFCPOLYGONALFACESET":
                            rec.setdefault("other_items", []).append(iname)
                            continue
                        pts = get(ia[0])[1][0]
                        loops_all = []
                        for f in ia[2]:
                            fname, fa = get(f)
                            loops = [fa[0]] + (list(fa[1]) if fname == "IFCINDEXEDPOLYGONALFACEWITHVOIDS" else [])
                            for loop in loops:
                                P = [pts[i - 1] for i in loop]
                                for k in range(1, len(P) - 1):
                                    vol += tri_volume(P[0], P[k], P[k + 1])
                                loops_all.append(loop)
                        x, y, z, o = frame
                        wpts = [[o[k] + x[k] * p[0] + y[k] * p[1] + z[k] * p[2] for k in range(3)] for p in pts]
                rec["facesets_volume_m3"] = round(vol, 9)
                rec["world_bbox"] = [[round(min(p[k] for p in wpts), 6) for k in range(3)],
                                     [round(max(p[k] for p in wpts), 6) for k in range(3)]]
            products[f"#{n}"] = rec
    r["products"] = products
    mc = [args for n, (name, args) in ents.items() if name == "IFCMAPCONVERSION"]
    r["map_conversion"] = mc[0][2:] if mc else None
    return r


# ---------------------------------------------------------------- DXF
def dxf():
    lines = open(f"{OUT}/export.dxf", encoding="utf-8").read().split("\n")
    if lines and lines[-1] == "":
        lines.pop()
    pairs = [(int(lines[i].strip()), lines[i + 1]) for i in range(0, len(lines) - 1, 2)]
    r = {"pairs": len(pairs), "odd_line_count": len(lines) % 2 == 1}
    hdr, section, entities, handles, layers_def = {}, None, [], [], set()
    i = 0
    cur = None
    while i < len(pairs):
        c, v = pairs[i]
        if c == 0 and v == "SECTION":
            section = pairs[i + 1][1]
        elif c == 9 and section == "HEADER":
            hdr[v] = pairs[i + 1][1]
        elif c == 0 and section == "ENTITIES" and v not in ("ENDSEC",):
            cur = {"type": v, "codes": []}
            entities.append(cur)
        elif section == "ENTITIES" and cur is not None:
            cur["codes"].append((c, v))
        if c == 5:
            handles.append(v)
        if c == 0 and v == "LAYER":
            j = i + 1
            while pairs[j][0] != 0:
                if pairs[j][0] == 2:
                    layers_def.add(pairs[j][1])
                j += 1
        i += 1
    used_layers = {v for e in entities for c, v in e["codes"] if c == 8}
    lw_ok = all(int(dict(e["codes"]).get(90, -1)) == sum(1 for c, _ in e["codes"] if c == 10)
                for e in entities if e["type"] == "LWPOLYLINE")
    zs = [float(v) for e in entities for c, v in e["codes"] if c == 30]
    r.update({"acadver": hdr.get("$ACADVER"), "insunits": hdr.get("$INSUNITS"),
              "handseed": hdr.get("$HANDSEED"), "entity_census": dict(Counter(e["type"] for e in entities)),
              "handles": len(handles), "handles_unique": len(set(handles)) == len(handles),
              "layers_defined": sorted(layers_def), "layers_used": sorted(used_layers),
              "all_used_layers_defined": used_layers <= layers_def, "lwpolyline_90_matches_vertices": lw_ok,
              "max_abs_z": max([abs(z) for z in zs] or [0.0]),
              "ends_with_eof": pairs[-1] == (0, "EOF")})
    return r


for name, fn in (("stl", stl), ("obj", obj), ("glb", glb), ("ifc", ifc), ("dxf", dxf)):
    try:
        report[name] = fn()
    except Exception as exc:  # a probe failure is a result, reported not hidden
        report[name] = {"probe_error": f"{type(exc).__name__}: {exc}"}
print(json.dumps(report, indent=1, default=str))
