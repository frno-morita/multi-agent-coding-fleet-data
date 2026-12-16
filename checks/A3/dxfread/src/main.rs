//! A3 probe: print what the study-end kernel's `import_dxf` reads from a DXF,
//! one line per entity, so an independent reader's view (ezdxf) can be diffed
//! against it. Usage: a3-dxfread <file.dxf>
use aurora::kernel::tess::ChordBudget;
use aurora::kernel::tol::Tolerance;
use aurora::persist::{import_dxf, DxfGeometry};

fn main() {
    let path = std::env::args().nth(1).expect("a DXF path");
    let bytes = std::fs::read(&path).expect("readable");
    let tol = Tolerance::default();
    let drawing = match import_dxf(&bytes, &tol) {
        Ok(d) => d,
        Err(e) => {
            println!("REFUSED\t{e}");
            std::process::exit(3);
        }
    };
    println!("unit\t{:?}", drawing.declared_unit());
    for (i, e) in drawing.entities().iter().enumerate() {
        match e.geometry() {
            DxfGeometry::Segment { from, to } => println!(
                "{i}\tLINE\t{}\t{:.9},{:.9},{:.9}\t{:.9},{:.9},{:.9}",
                e.layer(), from.x, from.y, from.z, to.x, to.y, to.z
            ),
            DxfGeometry::Arc(a) => println!("{i}\tARC\t{}\t{a:?}", e.layer()),
            DxfGeometry::Circle(a) => println!("{i}\tCIRCLE\t{}\t{a:?}", e.layer()),
            DxfGeometry::Chain { vertices, closed, normal } => {
                let pts: Vec<String> = vertices
                    .iter()
                    .map(|v| format!("{:.9},{:.9},{:.9}/b{:.9}", v.point().x, v.point().y, v.point().z, v.bulge()))
                    .collect();
                println!(
                    "{i}\tCHAIN\t{}\tclosed={closed}\tn={:.3},{:.3},{:.3}\tverts={}\t{}",
                    e.layer(), normal.x, normal.y, normal.z, vertices.len(), pts.join(" ")
                );
            }
        }
    }
    for s in drawing.skipped() {
        println!("skipped\t{}\t{}\tfirst line {}", s.kind(), s.count(), s.first_line());
    }
    let polylines = drawing.polylines(&tol, ChordBudget::DEFAULT);
    let ok = polylines.iter().filter(|p| p.is_ok()).count();
    println!("polylines\t{ok} ok of {}", polylines.len());
    match drawing.footprints(&tol, ChordBudget::DEFAULT) {
        Ok(f) => println!("footprints\t{}", f.len()),
        Err(e) => println!("footprints\tREFUSED {e}"),
    }
}
