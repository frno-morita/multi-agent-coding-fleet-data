//! Does the display mesh of a terrain face survive an outline that lies outside
//! the terrain's grid? Written for this kit on 16 December 2026, against the
//! public interface of the kernel at the study-end commit. The defect was found by
//! the operator on 3 September 2026; this program replaces the fleet's own test.
//!
//! Two outlines over the same flat grid of 5 x 5 samples, 1 m apart (0 to 4 m):
//! one inside the grid, as a control, and one wholly south of it.
use aurora::kernel::geom::{Line2, Line3};
use aurora::kernel::tess::{heightfield_boundary_mesh, DisplayStride, RenderOrigin};
use aurora::kernel::tol::Tolerance;
use aurora::kernel::topo::carrier::{Curve, Heightfield, PCurve, Surface};
use aurora::kernel::topo::entity::{EdgeUse, Orientation};
use aurora::kernel::topo::id::{CapEnd, FaceRole, FeatureId, NameRole, PersistentName};
use aurora::kernel::topo::Topology;
use glam::DVec3;
use std::panic::{catch_unwind, AssertUnwindSafe};

fn mesh(outline: [(f64, f64); 4]) -> String {
    let grid = Heightfield::new(DVec3::ZERO, 1.0, 1.0, 5, 5, vec![0.0; 25]).expect("flat");
    let mut topo = Topology::new();
    let name = PersistentName::new(FeatureId::new(1), NameRole::Face(FaceRole::Cap(CapEnd::End)));
    let p: Vec<DVec3> = outline.iter().map(|&(x, y)| DVec3::new(x, y, 0.0)).collect();
    let v: Vec<_> = p.iter().map(|&q| topo.add_vertex(q, name)).collect();
    let uses = (0..4)
        .map(|i| {
            let j = (i + 1) % 4;
            let e = topo.add_edge(v[i], v[j], Curve::Line(Line3::new(p[i], p[j])), name).expect("live");
            EdgeUse::with_pcurve(e, Orientation::Forward, PCurve::Line(Line2::new(p[i].truncate(), p[j].truncate())))
        })
        .collect();
    let ring = topo.add_loop(uses).expect("live");
    let face = topo
        .add_face(Surface::Heightfield(grid), Orientation::Forward, ring, vec![], name)
        .expect("live");
    let tol = Tolerance::default();
    match catch_unwind(AssertUnwindSafe(|| {
        heightfield_boundary_mesh(&topo, face, DisplayStride::EXACT, false, RenderOrigin::ZERO, &tol)
    })) {
        Ok(Ok((_, indices))) => format!("{} triangles", indices.len() / 3),
        Ok(Err(e)) => format!("refused: {e:?}"),
        Err(_) => "PANICKED".into(),
    }
}

fn main() {
    println!("outline inside the grid: {}", mesh([(0.5, 0.5), (3.5, 0.5), (3.5, 3.5), (0.5, 3.5)]));
    println!("outline south of the grid: {}", mesh([(0.5, -2.5), (3.5, -2.5), (3.5, -1.5), (0.5, -1.5)]));
}
