//! A2 driver: build shapes through the study-end kernel's public API, dump the
//! kernel's OWN measurements (solid_volume, validate_solid, element_quantities,
//! section loops, contour chains) and the EXPORTED STL/OBJ bytes.
//!
//! Deliberately contains no expected values. The closed forms are in
//! check_mesh.py (authors-written, Python stdlib), which reads these files.
//!
//! Usage: a2-geometry-oracle-driver <out-dir>

use std::fmt::{Debug, Display};
use std::fs;
use std::panic::{catch_unwind, AssertUnwindSafe};

use aurora::command::history::Snapshot;
use aurora::command::tools::mint::mint_extrusion;
use aurora::command::tools::{ElementOptions, FeatureSeq, Workspace};
use aurora::kernel::geom::{Arc, Line3, Plane};
use aurora::kernel::ops::contour::contour_heightfield;
use aurora::kernel::ops::extrude::{extrude, Profile};
use aurora::kernel::ops::section::section_plane;
use aurora::kernel::ops::subtract::subtract;
use aurora::kernel::ops::terrain::build_terrain_solid;
use aurora::kernel::ops::transform::transform_solid;
use aurora::kernel::tol::Tolerance;
use aurora::kernel::topo::id::FeatureId;
use aurora::kernel::topo::{validate_solid, Curve, Heightfield, SolidId, Topology};
use aurora::model::{element_quantities, ElementClass, ElementId};
use aurora::persist::{export_ifc, export_obj, export_stl_element, DocumentId, LayerPolicy};
use glam::{DAffine3, DQuat, DVec2, DVec3};

struct Out {
    dir: String,
    kernel: String,
    sections: String,
    contours: String,
}

impl Out {
    fn row(&mut self, case: &str, metric: &str, value: impl Display) {
        self.kernel.push_str(&format!("{case}\t{metric}\t{value}\n"));
    }
}

fn rect(x0: f64, y0: f64, x1: f64, y1: f64, z: f64) -> Vec<DVec3> {
    vec![
        DVec3::new(x0, y0, z),
        DVec3::new(x1, y0, z),
        DVec3::new(x1, y1, z),
        DVec3::new(x0, y1, z),
    ]
}

fn opts(class: Option<&str>, name: &str) -> ElementOptions {
    let mut o = ElementOptions::default();
    o.set(ElementOptions::NAME, Some(name));
    if let Some(c) = class {
        o.set(ElementOptions::CLASS, Some(c));
    }
    o
}

struct App {
    state: Snapshot,
    features: FeatureSeq,
}

impl App {
    fn new() -> Self {
        Self {
            state: Snapshot::default(),
            features: FeatureSeq::new(),
        }
    }
    fn tol(&self) -> Tolerance {
        *self.state.document.tolerance()
    }
    fn mint(&mut self, ring: &[DVec3], h: f64, class: Option<&str>, name: &str) -> Result<ElementId, String> {
        let tol = self.tol();
        let options = opts(class, name);
        let r = catch_unwind(AssertUnwindSafe(|| {
            mint_extrusion(
                &mut Workspace {
                    state: &mut self.state,
                    features: &mut self.features,
                    tol,
                },
                ring,
                h,
                &options,
            )
        }));
        match r {
            Ok(Ok(id)) => Ok(id),
            Ok(Err(e)) => Err(format!("Err({e:?})")),
            Err(_) => Err("PANIC".to_string()),
        }
    }
    fn solid(&self, id: ElementId) -> SolidId {
        self.state.document.element(id).and_then(|e| e.solid()).expect("element has a solid")
    }
}

/// Kernel's own numbers for one element, plus its STL bytes.
fn report(out: &mut Out, app: &App, case: &str, id: ElementId) {
    let tol = app.tol();
    let solid = app.solid(id);
    let topo = &app.state.topology;
    out.row(case, "kernel_solid_volume", fmt(topo.solid_volume(solid)));
    let defects = validate_solid(topo, solid, &tol);
    out.row(case, "kernel_validate_defects", defects.len());
    if !defects.is_empty() {
        out.row(case, "kernel_validate_detail", format!("{defects:?}").replace('\t', " "));
    }
    let shells = topo.solid(solid).map(|s| s.shells().count()).unwrap_or(0);
    out.row(case, "kernel_shells", shells);
    if let Some(q) = element_quantities(&app.state.document, topo, id, solid) {
        out.row(case, "kernel_q_class", format!("{:?}", q.class));
        out.row(case, "kernel_q_volume", fmt(q.volume.magnitude()));
        out.row(case, "kernel_q_footprint", fmt(q.footprint_area.magnitude()));
        if let Some(w) = &q.wall {
            out.row(case, "kernel_q_wall_gross_side_area", fmt(w.gross_area.magnitude()));
            out.row(case, "kernel_q_wall_net_side_area", fmt(w.net_area.magnitude()));
        }
        for n in &q.named {
            out.row(case, &format!("kernel_qto_{}", n.name), fmt(n.value.magnitude()));
        }
    } else {
        out.row(case, "kernel_q", "None");
    }
    match export_stl_element(&app.state, id) {
        Ok(bytes) => {
            let path = format!("{}/{case}.stl", out.dir);
            fs::write(&path, &bytes).expect("write stl");
            out.row(case, "stl_file", format!("{case}.stl"));
        }
        Err(e) => out.row(case, "stl_export", format!("Err({e:?})")),
    }
}

fn fmt(v: Option<f64>) -> String {
    match v {
        Some(x) => format!("{x:.17e}"),
        None => "None".to_string(),
    }
}

fn outcome<T: Debug, E: Debug>(r: std::thread::Result<Result<T, E>>) -> String {
    match r {
        Ok(Ok(v)) => format!("Ok({v:?})"),
        Ok(Err(e)) => format!("Err({e:?})"),
        Err(_) => "PANIC".to_string(),
    }
}

fn dump_sections(out: &mut Out, case: &str, topo: &Topology, solid: SolidId, plane: &Plane, tol: &Tolerance) {
    match section_plane(topo, solid, plane, tol) {
        Ok(loops) => {
            out.row(case, "kernel_section_loops", loops.len());
            for (i, l) in loops.iter().enumerate() {
                for p in &l.polygon {
                    out.sections.push_str(&format!("{case}\t{i}\t{:.17e}\t{:.17e}\n", p.x, p.y));
                }
            }
        }
        Err(e) => out.row(case, "kernel_section", format!("Err({e:?})")),
    }
}

/// Analytic surfaces sampled onto grids. The SAME formulas are in
/// check_mesh.py; they are inputs, not expectations.
fn surf(kind: &str, x: f64, y: f64) -> f64 {
    match kind {
        "plane" => 1.0 + 0.1 * x + 0.2 * y,
        "hypar" => 0.05 * x * y,
        "parab" => 0.02 * ((x - 5.0).powi(2) + (y - 5.0).powi(2)) + 0.01 * (x - 5.0) * (y - 5.0),
        _ => unreachable!(),
    }
}

fn grid(kind: &str, n: usize, d: f64) -> Heightfield {
    let mut z = Vec::with_capacity(n * n);
    for j in 0..n {
        for i in 0..n {
            z.push(surf(kind, i as f64 * d, j as f64 * d));
        }
    }
    Heightfield::new(DVec3::ZERO, d, d, n, n, z).expect("valid grid")
}

fn perimeter(n: usize, d: f64) -> Vec<DVec2> {
    let mut ring = Vec::new();
    for i in 0..n {
        ring.push(DVec2::new(i as f64 * d, 0.0));
    }
    for j in 1..n {
        ring.push(DVec2::new((n - 1) as f64 * d, j as f64 * d));
    }
    for i in (0..n - 1).rev() {
        ring.push(DVec2::new(i as f64 * d, (n - 1) as f64 * d));
    }
    for j in (1..n - 1).rev() {
        ring.push(DVec2::new(0.0, j as f64 * d));
    }
    ring
}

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

    fs::create_dir_all(&dir).expect("out dir");
    let mut out = Out {
        dir: dir.clone(),
        kernel: String::new(),
        sections: String::new(),
        contours: String::new(),
    };
    let mut app = App::new();
    let tol = app.tol();

    // ---------- Positive cases through the app's one minting path ----------
    let cases: Vec<(&str, Vec<DVec3>, f64, Option<&str>)> = vec![
        ("box_4x3x2.5", rect(0.0, 0.0, 4.0, 3.0, 0.0), 2.5, None),
        (
            "lplan_prism",
            vec![
                DVec3::new(20.0, 0.0, 0.0),
                DVec3::new(26.0, 0.0, 0.0),
                DVec3::new(26.0, 2.0, 0.0),
                DVec3::new(22.0, 2.0, 0.0),
                DVec3::new(22.0, 5.0, 0.0),
                DVec3::new(20.0, 5.0, 0.0),
            ],
            3.0,
            None,
        ),
        (
            "ngon32_prism",
            (0..32)
                .map(|k| {
                    let t = 2.0 * std::f64::consts::PI * k as f64 / 32.0;
                    DVec3::new(40.0 + 1.5 * t.cos(), 10.0 + 1.5 * t.sin(), 0.0)
                })
                .collect(),
            2.0,
            None,
        ),
        (
            "star7_prism",
            (0..14)
                .map(|k| {
                    let t = 2.0 * std::f64::consts::PI * k as f64 / 14.0;
                    let r = if k % 2 == 0 { 2.0 } else { 1.0 };
                    DVec3::new(60.0 + r * t.cos(), 10.0 + r * t.sin(), 0.5)
                })
                .collect(),
            1.7,
            None,
        ),
        ("far_box_at_5km", rect(5000.0, 5000.0, 5001.0, 5001.0, 0.0), 1.0, None),
    ];
    for (case, ring, h, class) in cases {
        match app.mint(&ring, h, class, case) {
            Ok(id) => report(&mut out, &app, case, id),
            Err(e) => out.row(case, "mint", e),
        }
    }

    // ---------- Walls with openings (Class=Wall host, Class=Opening voids) ----------
    // wall_door: 6 x 0.3 x 3 wall, one door 1.0 wide x 2.0 high at the base.
    let wall1 = app.mint(&rect(0.0, 20.0, 6.0, 20.3, 0.0), 3.0, Some("Wall"), "wall_door");
    let door1 = app.mint(&rect(2.0, 19.95, 3.0, 20.35, 0.0), 2.0, Some("Opening"), "door_void");
    out.row("wall_door", "mint_opening", match &door1 { Ok(_) => "Ok".into(), Err(e) => e.clone() });
    if let Ok(w) = wall1 {
        report(&mut out, &app, "wall_door", w);
        let s = app.solid(w);
        for (tag, z) in [("z1.0", 1.0), ("z2.5", 2.5)] {
            let p = Plane::new(DVec3::new(0.0, 0.0, z), DVec3::X, DVec3::Y, &tol).unwrap();
            dump_sections(&mut out, &format!("section_wall_door_{tag}"), &app.state.topology, s, &p, &tol);
        }
    }
    // wall_multi: 10 x 0.2 x 3 wall, two windows 1.2 x 1.0 (sill 0.9), one door 0.9 x 2.1.
    let wall2 = app.mint(&rect(0.0, 30.0, 10.0, 30.2, 0.0), 3.0, Some("Wall"), "wall_multi");
    for (name, ring, h) in [
        ("win_a", rect(1.0, 29.95, 2.2, 30.25, 0.9), 1.0),
        ("win_b", rect(4.0, 29.95, 5.2, 30.25, 0.9), 1.0),
        ("door_c", rect(7.0, 29.95, 7.9, 30.25, 0.0), 2.1),
    ] {
        let r = app.mint(&ring, h, Some("Opening"), name);
        out.row("wall_multi", &format!("mint_opening_{name}"), match &r { Ok(_) => "Ok".into(), Err(e) => e.clone() });
    }
    if let Ok(w) = wall2 {
        report(&mut out, &app, "wall_multi", w);
        let s = app.solid(w);
        let p = Plane::new(DVec3::new(0.0, 0.0, 1.5), DVec3::X, DVec3::Y, &tol).unwrap();
        dump_sections(&mut out, "section_wall_multi_z1.5", &app.state.topology, s, &p, &tol);
        // Vertical section along the wall's middle plane (y = 30.1): the elevation.
        let p = Plane::new(DVec3::new(0.0, 30.1, 0.0), DVec3::X, DVec3::Z, &tol).unwrap();
        dump_sections(&mut out, "section_wall_multi_elev", &app.state.topology, s, &p, &tol);
    }
    // A wall with no openings, for the GrossSideArea definition alone.
    if let Ok(w) = app.mint(&rect(0.0, 40.0, 6.0, 40.3, 0.0), 3.0, Some("Wall"), "wall_plain") {
        report(&mut out, &app, "wall_plain", w);
    }

    // ---------- Sections of the box ----------
    {
        let id = app
            .state
            .document
            .elements()
            .find(|(_, e)| e.name() == Some("box_4x3x2.5"))
            .map(|(id, _)| id)
            .unwrap();
        let s = app.solid(id);
        let p = Plane::new(DVec3::new(0.0, 0.0, 1.25), DVec3::X, DVec3::Y, &tol).unwrap();
        dump_sections(&mut out, "section_box_z1.25", &app.state.topology, s, &p, &tol);
        let p = Plane::new(DVec3::new(2.0, 0.0, 0.0), DVec3::Y, DVec3::Z, &tol).unwrap();
        dump_sections(&mut out, "section_box_x2", &app.state.topology, s, &p, &tol);
        let p = Plane::new(DVec3::new(0.0, 0.0, 0.0), DVec3::X, DVec3::Y, &tol).unwrap();
        dump_sections(&mut out, "section_box_z0_on_face", &app.state.topology, s, &p, &tol);
    }

    // ---------- Transforms applied as Move/Rotate do: replace the element's solid ----------
    let transforms: Vec<(&str, DAffine3)> = vec![
        (
            "xf_rotate37_translate",
            DAffine3::from_scale_rotation_translation(
                DVec3::ONE,
                DQuat::from_axis_angle(DVec3::new(1.0, 2.0, 3.0).normalize(), 37f64.to_radians()),
                DVec3::new(5.0, -7.0, 2.0),
            ),
        ),
        ("xf_scale_2_0.5_3", DAffine3::from_scale(DVec3::new(2.0, 0.5, 3.0))),
        ("xf_mirror_x", DAffine3::from_scale(DVec3::new(-1.0, 1.0, 1.0))),
        ("xf_flatten_z", DAffine3::from_scale(DVec3::new(1.0, 1.0, 0.0))),
    ];
    for (case, t) in transforms {
        let id = match app.mint(&rect(100.0, 0.0, 104.0, 3.0, 0.0), 2.5, None, case) {
            Ok(id) => id,
            Err(e) => {
                out.row(case, "mint", e);
                continue;
            }
        };
        let s = app.solid(id);
        let r = catch_unwind(AssertUnwindSafe(|| transform_solid(&mut app.state.topology, s, t, &tol)));
        match r {
            Ok(Ok(moved)) => {
                app.state.document.element_mut(id).unwrap().set_solid(Some(moved)).unwrap();
                out.row(case, "outcome", "Ok");
                report(&mut out, &app, case, id);
            }
            other => {
                out.row(case, "outcome", outcome(other));
                // Leave the element pointing at nothing it cannot resolve: drop it.
                app.state.document.remove_element(id);
            }
        }
    }
    // Rotate the holed wall too (genus 2 + notch) — volume must be invariant.
    if let Ok(w) = app.mint(&rect(500.0, 500.0, 510.0, 500.2, 0.0), 3.0, Some("Wall"), "xf_wall_rot") {
        let a = app.mint(&rect(501.0, 499.95, 502.2, 500.25, 0.9), 1.0, Some("Opening"), "xf_win_a");
        let b = app.mint(&rect(504.0, 499.95, 505.2, 500.25, 0.9), 1.0, Some("Opening"), "xf_win_b");
        out.row("xf_wall_rot", "mint_opening_a", match a { Ok(_) => "Ok".into(), Err(e) => e });
        out.row("xf_wall_rot", "mint_opening_b", match b { Ok(_) => "Ok".into(), Err(e) => e });
        let s = app.solid(w);
        let t = DAffine3::from_rotation_translation(
            DQuat::from_axis_angle(DVec3::Z, 30f64.to_radians()),
            DVec3::new(0.0, 50.0, 0.0),
        );
        match transform_solid(&mut app.state.topology, s, t, &tol) {
            Ok(m) => {
                app.state.document.element_mut(w).unwrap().set_solid(Some(m)).unwrap();
                report(&mut out, &app, "xf_wall_rot", w);
            }
            Err(e) => out.row("xf_wall_rot", "outcome", format!("Err({e:?})")),
        }
    }

    // ---------- Terrain from analytic surfaces ----------
    for (kind, n, d) in [("plane", 11usize, 1.0f64), ("hypar", 11, 1.0), ("parab", 21, 0.5)] {
        let case = format!("terrain_{kind}");
        let g = grid(kind, n, d);
        let ring = perimeter(n, d);
        let fid = app.features.issue();
        let r = catch_unwind(AssertUnwindSafe(|| {
            build_terrain_solid(&mut app.state.topology, &g, &ring, Some(-1.0), fid, &tol)
        }));
        match r {
            Ok(Ok(solid)) => {
                let id = app.state.document.add_element(ElementClass::Site);
                app.state.document.element_mut(id).unwrap().set_solid(Some(solid)).unwrap();
                report(&mut out, &app, &case, id);
            }
            other => out.row(&case, "outcome", outcome(other)),
        }
        // Contours of the same grid.
        let interval = if kind == "plane" { 0.25 } else { 0.5 };
        match contour_heightfield(&g, interval, None, &tol) {
            Ok(c) => {
                out.row(&format!("contour_{kind}"), "kernel_chains", c.chains.len());
                out.row(&format!("contour_{kind}"), "kernel_levels", c.levels.len());
                for (i, ch) in c.chains.iter().enumerate() {
                    for p in &ch.points {
                        out.contours.push_str(&format!(
                            "contour_{kind}\t{i}\t{:.17e}\t{}\t{:.17e}\t{:.17e}\t{:.17e}\n",
                            ch.level, ch.closed, p.x, p.y, p.z
                        ));
                    }
                }
            }
            Err(e) => out.row(&format!("contour_{kind}"), "outcome", format!("Err({e:?})")),
        }
    }

    // ---------- Negative set: inputs that must be refused with a typed error ----------
    let neg = |name: &str, ring: Vec<Curve>, holes: Vec<Vec<Curve>>, sweep: DVec3, out: &mut Out| {
        let mut topo = Topology::new();
        let r = catch_unwind(AssertUnwindSafe(|| {
            extrude(&mut topo, &Profile::new(ring, holes), sweep, FeatureId::new(1), &tol)
                .map(|s| topo.solid_volume(s))
        }));
        out.row(name, "outcome", outcome(r));
    };
    let poly = |pts: &[(f64, f64, f64)]| -> Vec<Curve> {
        (0..pts.len())
            .map(|j| {
                let a = pts[j];
                let b = pts[(j + 1) % pts.len()];
                Curve::Line(Line3::new(DVec3::new(a.0, a.1, a.2), DVec3::new(b.0, b.1, b.2)))
            })
            .collect()
    };
    neg("neg_bowtie", poly(&[(0., 0., 0.), (4., 0., 0.), (0., 3., 0.), (4., 3., 0.)]), vec![], DVec3::Z, &mut out);
    neg("neg_bowtie_asym", poly(&[(0., 0., 0.), (4., 0., 0.), (0., 3., 0.), (5., 3., 0.)]), vec![], DVec3::Z, &mut out);
    neg("neg_zero_height", poly(&[(0., 0., 0.), (1., 0., 0.), (1., 1., 0.), (0., 1., 0.)]), vec![], DVec3::ZERO, &mut out);
    neg("neg_sweep_in_plane", poly(&[(0., 0., 0.), (1., 0., 0.), (1., 1., 0.), (0., 1., 0.)]), vec![], DVec3::X, &mut out);
    neg("neg_collinear_ring", poly(&[(0., 0., 0.), (1., 0., 0.), (2., 0., 0.)]), vec![], DVec3::Z, &mut out);
    neg("neg_repeated_corner", poly(&[(0., 0., 0.), (1., 0., 0.), (1., 1., 0.), (1., 0., 0.), (0., 1., 0.)]), vec![], DVec3::Z, &mut out);
    neg("neg_nonplanar_ring", poly(&[(0., 0., 0.), (1., 0., 0.), (1., 1., 0.3), (0., 1., 0.)]), vec![], DVec3::Z, &mut out);
    neg("neg_two_point_ring", poly(&[(0., 0., 0.), (1., 0., 0.)]), vec![], DVec3::Z, &mut out);
    neg("neg_nan_corner", poly(&[(0., 0., 0.), (f64::NAN, 0., 0.), (1., 1., 0.), (0., 1., 0.)]), vec![], DVec3::Z, &mut out);
    neg(
        "neg_hole_outside",
        poly(&[(0., 0., 0.), (4., 0., 0.), (4., 4., 0.), (0., 4., 0.)]),
        vec![poly(&[(5., 5., 0.), (6., 5., 0.), (6., 6., 0.), (5., 6., 0.)])],
        DVec3::Z,
        &mut out,
    );
    neg(
        "neg_crossing_holes",
        poly(&[(0., 0., 0.), (10., 0., 0.), (10., 10., 0.), (0., 10., 0.)]),
        vec![
            poly(&[(2., 4.5, 0.), (8., 4.5, 0.), (8., 5.5, 0.), (2., 5.5, 0.)]),
            poly(&[(4.5, 2., 0.), (5.5, 2., 0.), (5.5, 8., 0.), (4.5, 8., 0.)]),
        ],
        DVec3::Z,
        &mut out,
    );
    // A curved (arc) profile edge: README says curved surfaces get typed refusals.
    {
        let a = Arc::from_three_points(DVec3::new(1.0, 0.0, 0.0), DVec3::new(0.0, 1.0, 0.0), DVec3::new(-1.0, 0.0, 0.0), &tol);
        match a {
            Some(arc) => {
                let ring = vec![
                    Curve::Arc(arc),
                    Curve::Line(Line3::new(DVec3::new(-1.0, 0.0, 0.0), DVec3::new(0.0, -1.0, 0.0))),
                    Curve::Line(Line3::new(DVec3::new(0.0, -1.0, 0.0), DVec3::new(1.0, 0.0, 0.0))),
                ];
                neg("neg_arc_profile_edge", ring, vec![], DVec3::Z, &mut out);
            }
            None => out.row("neg_arc_profile_edge", "outcome", "could-not-build-arc"),
        }
    }
    // Boolean refusals, on bare kernel solids.
    let bool_case = |name: &str, host: Vec<DVec3>, hh: f64, tool: Vec<DVec3>, th: f64, out: &mut Out| {
        let mut topo = Topology::new();
        let h = extrude(&mut topo, &Profile::polygon(&host, &[]), DVec3::Z * hh, FeatureId::new(1), &tol).unwrap();
        let t = extrude(&mut topo, &Profile::polygon(&tool, &[]), DVec3::Z * th, FeatureId::new(2), &tol).unwrap();
        let r = catch_unwind(AssertUnwindSafe(|| {
            subtract(&mut topo, h, t, FeatureId::new(3), &tol).map(|s| (topo.solid_volume(s), validate_solid(&topo, s, &tol).len()))
        }));
        out.row(name, "outcome", outcome(r));
    };
    let wall = rect(0.0, 0.0, 6.0, 0.3, 0.0);
    bool_case("neg_opening_larger_than_wall", wall.clone(), 3.0, rect(-1.0, -0.05, 7.0, 0.35, -1.0), 5.0, &mut out);
    bool_case("neg_opening_through_wall_top", wall.clone(), 3.0, rect(2.0, -0.05, 3.0, 0.35, 2.5), 1.0, &mut out);
    bool_case("neg_opening_flush_faces", wall.clone(), 3.0, rect(2.0, 0.0, 3.0, 0.3, 1.0), 1.0, &mut out);
    bool_case("neg_opening_disjoint", wall.clone(), 3.0, rect(20.0, -0.05, 21.0, 0.35, 1.0), 1.0, &mut out);
    bool_case("neg_opening_blind_pocket", wall.clone(), 3.0, rect(2.0, -0.05, 3.0, 0.15, 1.0), 1.0, &mut out);
    bool_case("pos_opening_internal_void", wall.clone(), 3.0, rect(2.0, 0.1, 3.0, 0.2, 1.0), 1.0, &mut out);
    // Two overlapping windows through the app path.
    if let Ok(w) = app.mint(&rect(300.0, 0.0, 306.0, 0.3, 0.0), 3.0, Some("Wall"), "neg_overlap_wall") {
        let a = app.mint(&rect(301.0, -0.05, 302.2, 0.35, 1.0), 1.0, Some("Opening"), "ov_a");
        let b = app.mint(&rect(301.8, -0.05, 303.0, 0.35, 1.0), 1.0, Some("Opening"), "ov_b");
        out.row("neg_overlapping_openings", "first", match a { Ok(_) => "Ok".into(), Err(e) => e });
        out.row("neg_overlapping_openings", "second", match b { Ok(_) => "Ok".into(), Err(e) => e });
        report(&mut out, &app, "neg_overlap_wall", w);
    }
    // Terrain whose base is above the ground.
    {
        let g = grid("plane", 5, 1.0);
        let ring = perimeter(5, 1.0);
        let mut topo = Topology::new();
        let r = catch_unwind(AssertUnwindSafe(|| build_terrain_solid(&mut topo, &g, &ring, Some(5.0), FeatureId::new(1), &tol)));
        out.row("neg_terrain_base_above", "outcome", outcome(r));
        // Boundary chord that cuts across cells (not resampled) on a curved grid.
        let g = grid("parab", 21, 0.5);
        let ring = vec![DVec2::new(0.0, 0.0), DVec2::new(10.0, 0.0), DVec2::new(10.0, 10.0), DVec2::new(0.0, 10.0)];
        let r = catch_unwind(AssertUnwindSafe(|| build_terrain_solid(&mut topo, &g, &ring, Some(-1.0), FeatureId::new(2), &tol)));
        out.row("neg_terrain_coarse_boundary_parab", "outcome", outcome(r));
    }

    // ---------- Whole-document OBJ, for a second exporter path ----------
    match export_obj(&app.state) {
        Ok(s) => {
            fs::write(format!("{dir}/document.obj"), s).expect("write obj");
            out.row("document", "obj_file", "document.obj");
        }
        Err(e) => out.row("document", "obj_export", format!("Err({e:?})")),
    }

    match export_ifc(&app.state, DocumentId::from_bytes(*b"A2-oracle-probe!"), LayerPolicy::default()) {
        Ok(s) => {
            fs::write(format!("{dir}/document.ifc"), s).expect("write ifc");
            out.row("document", "ifc_file", "document.ifc");
        }
        Err(e) => out.row("document", "ifc_export", format!("Err({e:?})")),
    }
    fs::write(format!("{dir}/kernel.tsv"), &out.kernel).unwrap();
    fs::write(format!("{dir}/sections.tsv"), &out.sections).unwrap();
    fs::write(format!("{dir}/contours.tsv"), &out.contours).unwrap();
    println!("wrote {dir}/kernel.tsv ({} rows)", out.kernel.lines().count());
}
