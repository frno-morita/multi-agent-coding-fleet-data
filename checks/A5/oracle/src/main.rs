//! A5 probe against the study-end tag's kernel, public API only.
//! (1) Does export_ifc panic on a Space that carries a solid? (TOOL-454's
//!     post-study finding: quantities.rs arms Space, ifc.rs's qto_set_name
//!     does not, and the call site is `unreachable!`.)
//! (2) Wall GrossSideArea/NetSideArea vs the closed-form elevation area
//!     L*H (IFC4 Qto_WallBaseQuantities: area of the wall as seen in elevation).
use aurora::command::history::Snapshot;
use aurora::kernel::ops::extrude::{extrude, Profile};
use aurora::kernel::topo::id::FeatureId;
use aurora::model::{element_quantities, ElementClass};
use aurora::persist::{export_ifc, DocumentId, LayerPolicy};
use glam::DVec3;

fn rect(snapshot: &mut Snapshot, lx: f64, ly: f64, h: f64, class: ElementClass, f: u32)
    -> (aurora::model::ElementId, aurora::kernel::topo::SolidId) {
    let ring = [
        DVec3::ZERO,
        DVec3::new(lx, 0.0, 0.0),
        DVec3::new(lx, ly, 0.0),
        DVec3::new(0.0, ly, 0.0),
    ];
    let tol = *snapshot.document.tolerance();
    let solid = extrude(&mut snapshot.topology, &Profile::polygon(&ring, &[]), DVec3::Z * h,
                        FeatureId::new(f), &tol).expect("a closed rectangle sweeps");
    let id = snapshot.document.add_element(class);
    snapshot.document.element_mut(id).expect("added").set_solid(Some(solid)).expect("authored");
    (id, solid)
}

fn main() {
    // (2) wall area oracle: L = 6, T = 0.3, H = 3 (the kernel's own test fixture size)
    let mut s = Snapshot::default();
    let (wall, solid) = rect(&mut s, 6.0, 0.3, 3.0, ElementClass::Wall, 1);
    let q = element_quantities(&s.document, &s.topology, wall, solid).expect("measured");
    let w = q.wall.expect("wall arm");
    let vol = q.volume.magnitude().unwrap();
    println!("wall 6x0.3x3: volume {vol:.6} (closed form 5.4)");
    println!("wall 6x0.3x3: GrossSideArea {:.6} (closed form L*H = 18.0)",
             w.gross_area.magnitude().unwrap());
    println!("wall 6x0.3x3: NetSideArea   {:.6} (no openings; closed form 18.0)",
             w.net_area.magnitude().unwrap());
    let (wall2, solid2) = rect(&mut s, 10.0, 0.2, 2.5, ElementClass::Wall, 2);
    let w2 = element_quantities(&s.document, &s.topology, wall2, solid2).unwrap().wall.unwrap();
    println!("wall 10x0.2x2.5: GrossSideArea {:.6} (closed form 25.0)",
             w2.gross_area.magnitude().unwrap());

    // (1) solid Space export
    let mut s = Snapshot::default();
    let _ = rect(&mut s, 4.0, 5.0, 2.7, ElementClass::Space, 3);
    let r = std::panic::catch_unwind(|| {
        export_ifc(&s, DocumentId::from_bytes([7; 16]), LayerPolicy::PerLevel).map(|t| t.len())
    });
    match r {
        Ok(Ok(n)) => println!("space export: OK, {n} bytes"),
        Ok(Err(e)) => println!("space export: typed refusal: {e:?}"),
        Err(_) => println!("space export: PANICKED"),
    }
}
