//! A4 probe: the "wall with a door and a window" step a headless script
//! cannot reach (Door/Window need a pick), driven through the SAME public
//! Tool trait the seat's runner drives, with the pick supplied the way the
//! seat's acquisition loop supplies it (`Tool::set_pick`). Then: export OBJ,
//! IFC, STL and the native file, and write them to argv[1] for an
//! independent oracle (obj_check.py) to inspect.
//!
//! Not a Session/ToolRunner replay: this is one level lower (the tools'
//! own API, as crate/src/command/tools/opening.rs's tests use it).
use aurora::command::history::Snapshot;
use aurora::command::session::Answer;
use aurora::command::tools::{Door, FeatureSeq, Pick, Tool, WallTool, Window, Workspace};
use aurora::cplane::CPlane;
use aurora::persist::{
    encode, export_ifc, export_obj, export_stl, DocumentFile, DocumentId, Head, LayerPolicy,
    Timestamp,
};
use glam::DVec3;

fn workspace<'a>(state: &'a mut Snapshot, features: &'a mut FeatureSeq) -> Workspace<'a> {
    let tol = *state.document.tolerance();
    Workspace { state, features, tol }
}

fn main() {
    let out = std::env::args().nth(1).expect("output dir");
    let mut state = Snapshot::default();
    let mut features = FeatureSeq::default();

    // Wall: 5 m along +X, 3 m tall, default width.
    let mut wall = WallTool::default();
    wall.set_context(CPlane::world());
    wall.set_option("Height", Some("3"));
    wall.advance(&Answer::Point(DVec3::ZERO));
    wall.advance(&Answer::Point(DVec3::new(5.0, 0.0, 0.0)));
    println!("wall commit: {:?}", wall.commit(&mut workspace(&mut state, &mut features)));
    let host = state.document.elements().next().map(|(id, _)| id).expect("wall");
    let vol = |s: &Snapshot| -> Vec<(String, f64)> {
        s.document
            .elements()
            .map(|(_, e)| {
                let v = e
                    .solid()
                    .and_then(|sid| s.topology.solid_volume(sid))
                    .unwrap_or(f64::NAN);
                (format!("{:?}", e.class()), v)
            })
            .collect()
    };
    println!("after wall: {:?}", vol(&state));

    // Door at 1.5 m along, defaults.
    let mut door = Door::default();
    door.set_context(CPlane::world());
    door.set_pick(Pick::Element { element: host, at: DVec3::new(1.5, 0.0, 0.0) });
    door.advance(&Answer::Point(DVec3::new(1.5, 0.0, 0.0)));
    door.advance(&Answer::Number(1.5));
    println!("door commit: {:?}", door.commit(&mut workspace(&mut state, &mut features)));
    println!("after door: {:?}", vol(&state));

    // Window at 3.8 m along, clicked at 0.9 m (sill), defaults.
    let host = state
        .document
        .elements()
        .find(|(_, e)| format!("{:?}", e.class()) == "Wall")
        .map(|(id, _)| id)
        .expect("wall still there");
    let mut window = Window::default();
    window.set_context(CPlane::world());
    window.set_pick(Pick::Element { element: host, at: DVec3::new(3.8, 0.0, 0.9) });
    window.advance(&Answer::Point(DVec3::new(3.8, 0.0, 0.9)));
    window.advance(&Answer::Number(3.8));
    println!("window commit: {:?}", window.commit(&mut workspace(&mut state, &mut features)));
    println!("after window: {:?}", vol(&state));
    println!("document.validate: {:?}", state.document.validate());

    std::fs::write(format!("{out}/wall-door.obj"), export_obj(&state).expect("obj")).unwrap();
    std::fs::write(format!("{out}/wall-door.stl"), export_stl(&state).expect("stl")).unwrap();
    let id = DocumentId::from_bytes([7; 16]);
    match export_ifc(&state, id, LayerPolicy::default()) {
        Ok(s) => std::fs::write(format!("{out}/wall-door.ifc"), s).unwrap(),
        Err(e) => println!("ifc export refused: {e:?}"),
    }
    let head = Head::new(id, Timestamp::from_millis(1_700_000_000_000));
    let mut head = head;
    head.next_feature = features.peek();
    match encode(&DocumentFile::new(head, state.clone())) {
        Ok(bytes) => std::fs::write(format!("{out}/wall-door.aurora"), bytes).unwrap(),
        Err(e) => println!("encode refused: {e:?}"),
    }
    println!("wrote {out}/wall-door.{{obj,stl,ifc,aurora}}");

    // Parametric slice: Box Parametric=Yes through the tool API, then the
    // native save and re-open (encode -> decode), as the seat's Save/Open do.
    let mut pstate = Snapshot::default();
    let mut pfeatures = FeatureSeq::default();
    let mut boxt = aurora::command::tools::BoxTool::default();
    boxt.set_context(CPlane::world());
    boxt.set_option("Parametric", Some("Yes"));
    boxt.advance(&Answer::Point(DVec3::ZERO));
    boxt.advance(&Answer::Point(DVec3::new(4.0, 3.0, 0.0)));
    boxt.advance(&Answer::Number(3.0));
    println!(
        "parametric box commit: {:?}",
        boxt.commit(&mut workspace(&mut pstate, &mut pfeatures))
    );
    println!("parametric box volumes: {:?}", vol(&pstate));
    let mut phead = Head::new(id, Timestamp::from_millis(1_700_000_000_000));
    phead.next_feature = pfeatures.peek();
    match encode(&DocumentFile::new(phead, pstate)) {
        Ok(bytes) => {
            std::fs::write(format!("{out}/parametric.aurora"), &bytes).unwrap();
            match aurora::persist::decode(&bytes) {
                Ok(_) => println!("parametric save -> reopen: OK"),
                Err(e) => println!("parametric save -> reopen: REFUSED {e:?}"),
            }
        }
        Err(e) => println!("parametric encode refused: {e:?}"),
    }
}
