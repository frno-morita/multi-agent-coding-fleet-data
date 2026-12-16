//! A4 probe: rebuild the browser seat's command registry on the host and dump
//! every command, its aliases and its `Key=` options as TSV.
//!
//! Tools: the 22 `runner.register::<T>` calls in
//! crate-wasm/src/wasm_api/commands.rs (study-end tag), in that order, using the
//! kernel's compiled `T::spec()` -- so names/aliases/options come from compiled
//! code, not a text scan.
//! Performed commands: the 13 `CommandSpec`s inserted after the tools in the
//! same function, transcribed (the consts resolve to these strings at
//! commands.rs:439-632). A separate text scan (scan.py) cross-checks the
//! transcription.
//! Then `apply_alias_plan_and_reservations` (the same pure function the seat
//! calls) attaches the alias plan and reserves `x` / `Param`.
//! Also reports, per command, whether `Session::script_runnable` allows it
//! headless, and whether aurora-service's own table would contain it (computed
//! from the service's list, also transcribed from crate-service/src/run.rs:698).

use aurora::command::registry::{CommandSpec, Registry, Resolution};
use aurora::command::session::{CommandEvent, Session};
use aurora::command::tools::{
    apply_alias_plan_and_reservations, BoxTool, CPlaneTool, Circle, ContourLabelTool, CopyTool,
    Distance, Door, Drape, Extend, ExtrudeCrv, LevelTool, Line, MoveTool, Offset, Polyline,
    RecipeEditTool, Rectangle, RotateTool, SetPropertyTool, ToolRunner, Trim, WallTool, Window,
};

fn main() {
    let mut registry = Registry::new();
    let mut runner = ToolRunner::new();
    let tool_results = [
        runner.register::<Line>(&mut registry),
        runner.register::<Polyline>(&mut registry),
        runner.register::<Rectangle>(&mut registry),
        runner.register::<Circle>(&mut registry),
        runner.register::<BoxTool>(&mut registry),
        runner.register::<ExtrudeCrv>(&mut registry),
        runner.register::<MoveTool>(&mut registry),
        runner.register::<CopyTool>(&mut registry),
        runner.register::<RotateTool>(&mut registry),
        runner.register::<CPlaneTool>(&mut registry),
        runner.register::<Offset>(&mut registry),
        runner.register::<Drape>(&mut registry),
        runner.register::<ContourLabelTool>(&mut registry),
        runner.register::<WallTool>(&mut registry),
        runner.register::<Door>(&mut registry),
        runner.register::<Window>(&mut registry),
        runner.register::<LevelTool>(&mut registry),
        runner.register::<Distance>(&mut registry),
        runner.register::<Trim>(&mut registry),
        runner.register::<Extend>(&mut registry),
        runner.register::<SetPropertyTool>(&mut registry),
        runner.register::<RecipeEditTool>(&mut registry),
    ];
    let n_tools = tool_results.len();
    for r in tool_results {
        r.expect("tool registers");
    }
    for spec in [
        CommandSpec::new("ZoomExtents").alias("ze"),
        CommandSpec::new("Delete"),
        CommandSpec::new("Hide"),
        CommandSpec::new("Show"),
        CommandSpec::new("SelAll"),
        CommandSpec::new("SelNone"),
        CommandSpec::new("Undo").alias("u"),
        CommandSpec::new("Redo"),
        CommandSpec::new("Units"),
        CommandSpec::new("Level").option("Name"),
        CommandSpec::new("SiteLocation").option("Crs").option("Datum"),
        CommandSpec::new("ImportTerrain")
            .option("Datum")
            .option("Base")
            .option("Fill")
            .option("Stride")
            .option("Window"),
        CommandSpec::new("Contour").option("Base").option("Index"),
        CommandSpec::new("Section").option("Name"),
        CommandSpec::new("Commands"),
    ] {
        registry.insert(spec).expect("performed spec inserts");
    }
    let mut refusals = Vec::new();
    apply_alias_plan_and_reservations(&mut registry, &mut |r| refusals.push(format!("{r}")));

    // aurora-service run.rs command_table registers these 20 tools (no
    // SetProperty, no RecipeEdit) plus the same 15 performed specs.
    let service_tools = [
        "Line", "Polyline", "Rectangle", "Circle", "Box", "ExtrudeCrv", "Move", "Copy", "Rotate",
        "CPlane", "Offset", "Drape", "ContourLabel", "Wall", "Door", "Window", "Levels",
        "Distance", "Trim", "Extend",
    ];

    let session = Session::new(registry.clone());
    println!("# commands: {} ({} tools, {} performed)", registry.len(), n_tools, registry.len() - n_tools);
    println!("# alias-plan refusals: {}", refusals.len());
    for r in &refusals {
        println!("#   {r}");
    }
    println!("index\tname\tkind\taliases\toptions\tscript_runnable\tin_service_table\tservice_headless");
    for (i, (id, spec)) in registry.iter().enumerate() {
        let kind = if i < n_tools { "tool" } else { "performed" };
        let runnable = session.script_runnable(id);
        let in_service = kind == "performed" || service_tools.contains(&spec.name());
        println!(
            "{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}",
            i + 1,
            spec.name(),
            kind,
            spec.aliases().join(","),
            spec.options().join(","),
            runnable,
            in_service,
            runnable && in_service
        );
    }
    // Resolution check for every alias-plan token and reserved tokens.
    println!("\n# alias plan resolution");
    for (token, name, kind) in Registry::alias_plan() {
        let got = match registry.resolve(token) {
            Resolution::Unique(id) => registry.get(id).map(|s| s.name().to_string()).unwrap_or_default(),
            Resolution::Ambiguous(ids) => format!("AMBIGUOUS({})", ids.len()),
            Resolution::Unknown => "UNKNOWN".to_string(),
        };
        println!("{token}\t{name}\t{kind:?}\t{got}");
    }
    for (token, reason) in aurora::command::registry::RESERVED_TOKENS {
        println!("reserved\t{token}\t{reason}\t{:?}", registry.reserved_reason(token));
    }

    // Option-reachability spot checks: every option the seat's code reads via
    // `session.option(X)` should be declared on the spec, or typing `X=` is
    // refused. `Tile` is read by ImportTerrain (commands.rs:2671) but not
    // declared (commands.rs:819-824).
    println!("\n# option reachability (session replies)");
    for (cmd, opt) in [
        ("ImportTerrain", "Tile=2000"),
        ("ImportTerrain", "Stride=2"),
        ("Wall", "Width=0.3"),
        ("Box", "Parametric=Yes"),
    ] {
        let mut s = Session::new(registry.clone());
        let started = s.handle(CommandEvent::Input(cmd.to_string()));
        let reply = s.handle(CommandEvent::Input(opt.to_string()));
        println!("{cmd}\t{opt}\tstart={started:?}\treply={reply:?}");
    }
}
