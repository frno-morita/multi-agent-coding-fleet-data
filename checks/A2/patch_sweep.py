import sys
p = sys.argv[1]
s = open(p).read()
sweep = r'''
/// Execute the authors' generated sweep (gen_sweep.py). Each case in a fresh
/// document: wall, then windows (then door), then a rotation about Z + translation
/// applied the way Move/Rotate do it. No expected values here.
fn run_sweep(params: &str, dir: &str) {
    let sdir = format!("{dir}/sweep");
    fs::create_dir_all(&sdir).expect("sweep dir");
    let mut rows = String::new();
    for line in fs::read_to_string(params).expect("params").lines() {
        let f: Vec<&str> = line.split_whitespace().collect();
        let num = |k: usize| f[k].parse::<f64>().expect("number");
        let id = f[0];
        let (l, t, h, rot, tx, ty) = (num(1), num(2), num(3), num(4), num(5), num(6));
        let nw: usize = f[7].parse().unwrap();
        let mut app = App::new();
        let tol = app.tol();
        let mut status = String::from("ok");
        let wall = match app.mint(&rect(0.0, 0.0, l, t, 0.0), h, Some("Wall"), "wall") {
            Ok(w) => w,
            Err(e) => {
                rows.push_str(&format!("{id}\tmint_wall:{e}\n"));
                continue;
            }
        };
        let mut k = 8;
        for wi in 0..nw {
            let (x0, w, sill, wh) = (num(k), num(k + 1), num(k + 2), num(k + 3));
            k += 4;
            if let Err(e) = app.mint(&rect(x0, -0.05, x0 + w, t + 0.05, sill), wh, Some("Opening"), &format!("win{wi}")) {
                status = format!("window{wi}:{e}");
            }
        }
        if f[k] != "-" {
            let (x0, w, dh) = (num(k), num(k + 1), num(k + 2));
            if let Err(e) = app.mint(&rect(x0, -0.05, x0 + w, t + 0.05, 0.0), dh, Some("Opening"), "door") {
                status = format!("door:{e}");
            }
        }
        let s = app.solid(wall);
        let xf = DAffine3::from_rotation_translation(DQuat::from_rotation_z(rot.to_radians()), DVec3::new(tx, ty, 0.0));
        match catch_unwind(AssertUnwindSafe(|| transform_solid(&mut app.state.topology, s, xf, &tol))) {
            Ok(Ok(m)) => {
                app.state.document.element_mut(wall).unwrap().set_solid(Some(m)).unwrap();
            }
            other => status = format!("transform:{}", outcome(other)),
        }
        let s = app.solid(wall);
        let topo = &app.state.topology;
        let vol = fmt(topo.solid_volume(s));
        let defects = validate_solid(topo, s, &tol).len();
        let (mut gross, mut net, mut fp) = ("None".to_string(), "None".to_string(), "None".to_string());
        if let Some(q) = element_quantities(&app.state.document, topo, wall, s) {
            fp = fmt(q.footprint_area.magnitude());
            if let Some(w) = q.wall {
                gross = fmt(w.gross_area.magnitude());
                net = fmt(w.net_area.magnitude());
            }
        }
        match export_stl_element(&app.state, wall) {
            Ok(b) => fs::write(format!("{sdir}/{id}.stl"), b).expect("stl"),
            Err(e) => status = format!("{status};stl:{e:?}"),
        }
        rows.push_str(&format!("{id}\t{status}\t{vol}\t{defects}\t{gross}\t{net}\t{fp}\n"));
    }
    fs::write(format!("{dir}/sweep.tsv"), rows).expect("sweep.tsv");
}

fn main() {
    let dir = std::env::args().nth(1).expect("usage: driver <out-dir> [sweep-params]");
    if let Some(params) = std::env::args().nth(2) {
        run_sweep(&params, &dir);
        return;
    }
'''
old = '''
fn main() {
    let dir = std::env::args().nth(1).expect("usage: driver <out-dir>");'''
assert old in s
s = s.replace(old, sweep, 1)
open(p, 'w').write(s)
print("patched")
