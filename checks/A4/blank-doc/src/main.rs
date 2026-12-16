//! A4 probe: write a blank .aurora document to stdout, the same way
//! crate-service/src/run.rs's test helper `blank()` does (fixed id and clock,
//! so the bytes are deterministic). Optional argv[1] = "levels" adds two
//! levels (Level 1 at 0 m, Level 2 at 3 m) like the `with_level()` helper.
use aurora::command::history::Snapshot;
use aurora::model::Level;
use aurora::persist::{encode, DocumentFile, DocumentId, Head, Timestamp};
use std::io::Write;

fn main() {
    let mut snapshot = Snapshot::default();
    if std::env::args().nth(1).as_deref() == Some("levels") {
        snapshot
            .document
            .add_level(Level::new("Level 1", 0.0).expect("finite"));
        snapshot
            .document
            .add_level(Level::new("Level 2", 3.0).expect("finite"));
    }
    let head = Head::new(
        DocumentId::from_bytes([3; 16]),
        Timestamp::from_millis(1_700_000_000_000),
    );
    let bytes = encode(&DocumentFile::new(head, snapshot)).expect("a blank document encodes");
    std::io::stdout().write_all(&bytes).expect("stdout");
}
