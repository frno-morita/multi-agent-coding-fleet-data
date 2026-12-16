//! Reviewer probe: oblique-wall sweep. Same params file as the scout's
//! gen_sweep.py; each footprint is rotated about Z by `rot` and translated by
//! (tx, ty) BEFORE minting, so `subtract` sees non-axis-aligned planes.
//! Output: <out>/sweep.tsv (same columns as the scout's) and <out>/sweep/<id>.stl
//!
//! Usage: a2-review-oblique-driver <out-dir> <sweep-params>

use std::fs;
use std::panic::{catch_unwind, AssertUnwindSafe};

use aurora::command::history::Snapshot;
use aurora::command::tools::mint::mint_extrusion;
use aurora::command::tools::{ElementOptions, FeatureSeq, Workspace};
use aurora::kernel::topo::validate_solid;
use aurora::model::{element_quantities, ElementId};
use aurora::persist::export_stl_element;
use glam::DVec3;

fn opts(class: &str, name: &str) -> ElementOptions {
    let mut o = ElementOptions::default();
    o.set(ElementOptions::NAME, Some(name));
    o.set(ElementOptions::CLASS, Some(class));
    o
}

fn fmt(v: Option<f64>) -> String {
    match v {
        Some(x) => format!("{x:.17e}"),
        None => "None".to_string(),
    }
}

fn main() {
    let dir = std::env::args().nth(1).expect("out dir");
    let params = std::env::args().nth(2).expect("params");
    let sdir = format!("{dir}/sweep");
    fs::create_dir_all(&sdir).expect("sweep dir");
    let mut rows = String::new();
    for line in fs::read_to_string(&params).expect("params").lines() {
        let f: Vec<&str> = line.split_whitespace().collect();
        let num = |k: usize| f[k].parse::<f64>().expect("number");
        let id = f[0];
        let (l, t, h, rot, tx, ty) = (num(1), num(2), num(3), num(4), num(5), num(6));
        let nw: usize = f[7].parse().unwrap();
        let (c, s) = (rot.to_radians().cos(), rot.to_radians().sin());
        let place = |x: f64, y: f64, z: f64| DVec3::new(c * x - s * y + tx, s * x + c * y + ty, z);
        let rect = |x0: f64, y0: f64, x1: f64, y1: f64, z: f64| {
            vec![place(x0, y0, z), place(x1, y0, z), place(x1, y1, z), place(x0, y1, z)]
        };
        let mut state = Snapshot::default();
        let mut features = FeatureSeq::new();
        let tol = *state.document.tolerance();
        let mut mint = |ring: Vec<DVec3>, height: f64, class: &str, name: &str| -> Result<ElementId, String> {
            let o = opts(class, name);
            match catch_unwind(AssertUnwindSafe(|| {
                mint_extrusion(&mut Workspace { state: &mut state, features: &mut features, tol }, &ring, height, &o)
            })) {
                Ok(Ok(id)) => Ok(id),
                Ok(Err(e)) => Err(format!("Err({e:?})").replace('\t', " ")),
                Err(_) => Err("PANIC".into()),
            }
        };
        let mut status = String::from("ok");
        let wall = match mint(rect(0.0, 0.0, l, t, 0.0), h, "Wall", "wall") {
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
            if let Err(e) = mint(rect(x0, -0.05, x0 + w, t + 0.05, sill), wh, "Opening", &format!("win{wi}")) {
                status = format!("window{wi}:{e}");
            }
        }
        if f[k] != "-" {
            let (x0, w, dh) = (num(k), num(k + 1), num(k + 2));
            if let Err(e) = mint(rect(x0, -0.05, x0 + w, t + 0.05, 0.0), dh, "Opening", "door") {
                status = format!("door:{e}");
            }
        }
        drop(mint);
        let solid = state.document.element(wall).and_then(|e| e.solid()).expect("wall solid");
        let vol = fmt(state.topology.solid_volume(solid));
        let defects = validate_solid(&state.topology, solid, &tol).len();
        let (mut gross, mut net, mut fp) = ("None".to_string(), "None".to_string(), "None".to_string());
        if let Some(q) = element_quantities(&state.document, &state.topology, wall, solid) {
            fp = fmt(q.footprint_area.magnitude());
            if let Some(w) = q.wall {
                gross = fmt(w.gross_area.magnitude());
                net = fmt(w.net_area.magnitude());
            }
        }
        match export_stl_element(&state, wall) {
            Ok(b) => fs::write(format!("{sdir}/{id}.stl"), b).expect("stl"),
            Err(e) => status = format!("{status};stl:{e:?}"),
        }
        rows.push_str(&format!("{id}\t{status}\t{vol}\t{defects}\t{gross}\t{net}\t{fp}\n"));
    }
    fs::write(format!("{dir}/sweep.tsv"), rows).expect("sweep.tsv");
}
