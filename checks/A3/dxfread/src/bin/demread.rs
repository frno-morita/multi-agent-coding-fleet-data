//! A3 probe: what the study-end kernel's `import_dem` reads from a DEM file.
//! Prints the header, stats, and the four corner samples in the kernel's
//! (col, row) south-west-first indexing, for a diff against GDAL.
use aurora::persist::{import_dem, DemQuery};

fn main() {
    let path = std::env::args().nth(1).expect("a DEM path");
    let bytes = std::fs::read(&path).expect("readable");
    let grid = match import_dem(&bytes, &DemQuery::default()) {
        Ok(g) => g,
        Err(e) => {
            println!("REFUSED\t{e}");
            std::process::exit(3);
        }
    };
    let h = grid.header();
    let (cols, rows) = grid.dimensions();
    println!(
        "origin_sw\t{:?}\ncell\t{}\nnodata\t{:?}\ndims\t{cols}x{rows}\nextent_ne\t{:?}\ncrs_hint\t{:?}",
        h.origin(),
        h.cell_size(),
        h.nodata_value(),
        h.extent_ne(),
        h.crs_hint()
    );
    let vals: Vec<f64> = grid.elevations().iter().flatten().copied().collect();
    let (mn, mx) = vals
        .iter()
        .fold((f64::MAX, f64::MIN), |(a, b), v| (a.min(*v), b.max(*v)));
    let mean = vals.iter().sum::<f64>() / vals.len() as f64;
    println!(
        "nodata_count\t{}\nmin\t{mn}\nmax\t{mx}\nmean\t{mean:.6}",
        grid.nodata_count()
    );
    for (name, c, r) in [
        ("SW", 0, 0),
        ("SE", cols - 1, 0),
        ("NW", 0, rows - 1),
        ("NE", cols - 1, rows - 1),
    ] {
        println!("corner_{name}\t({c},{r})\t{:?}", grid.elevation(c, r));
    }
}
