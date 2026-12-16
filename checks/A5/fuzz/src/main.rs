//! A5 fixed-budget, dependency-free mutation fuzzer for the study-end tag's
//! three byte-level front doors: `import_dxf`, `import_dem`, `decode`.
//! Deterministic: xorshift64* from a printed seed, so iteration N replays.
//! Property under test is the kernel's own stated one ("typed refusal for
//! every input, panics for none"): any panic is a finding.
//!
//! usage: a5-fuzz-probe <dxf|dem|aurora> <seconds> <seed> <tag-root> <out-dir>
use std::collections::BTreeMap;
use std::sync::atomic::{AtomicU64, Ordering};
use std::sync::{Arc, Mutex};
use std::time::{Duration, Instant};

static ITER: AtomicU64 = AtomicU64::new(0);
static IN_TARGET: std::sync::atomic::AtomicBool = std::sync::atomic::AtomicBool::new(false);

struct Rng(u64);
impl Rng {
    fn next(&mut self) -> u64 {
        let mut x = self.0;
        x ^= x >> 12;
        x ^= x << 25;
        x ^= x >> 27;
        self.0 = x;
        x.wrapping_mul(0x2545_f491_4f6c_dd1d)
    }
    fn below(&mut self, n: usize) -> usize {
        if n == 0 { 0 } else { (self.next() % n as u64) as usize }
    }
}

const EXTREMES: &[&str] = &[
    "0", "-1", "1", "-0", "1e308", "-1e308", "1e-320", "nan", "NaN", "inf", "-inf",
    "4294967295", "4294967296", "18446744073709551616", "99999999", "-99999999", "2147483648",
    "0.0000001", "3", "65536",
];

fn mutate(rng: &mut Rng, input: &[u8], text: bool) -> Vec<u8> {
    let mut v = input.to_vec();
    let rounds = 1 + rng.below(4);
    for _ in 0..rounds {
        if v.is_empty() {
            v.push(b'0');
        }
        let op = rng.below(if text { 9 } else { 6 });
        let at = rng.below(v.len());
        match op {
            0 => v[at] ^= 1 << rng.below(8),
            1 => v[at] = rng.next() as u8,
            2 => {
                let len = 1 + rng.below(16.min(v.len() - at));
                v.drain(at..at + len);
            }
            3 => {
                let len = 1 + rng.below(64.min(v.len() - at));
                let chunk: Vec<u8> = v[at..at + len].to_vec();
                let to = rng.below(v.len());
                v.splice(to..to, chunk);
            }
            4 => v.truncate(at),
            5 => { let pool = b"0-.e9\n \r\t,nN+"; v[at] = pool[rng.below(pool.len())]; }
            // text: replace the numeric token around `at` with an extreme
            _ => {
                let is_num = |c: u8| c.is_ascii_digit() || c == b'.' || c == b'-' || c == b'e' || c == b'+';
                let mut s = at;
                while s > 0 && is_num(v[s - 1]) { s -= 1; }
                let mut e = at;
                while e < v.len() && is_num(v[e]) { e += 1; }
                if s == e { continue; }
                let rep = EXTREMES[rng.below(EXTREMES.len())].as_bytes().to_vec();
                v.splice(s..e, rep);
            }
        }
        if v.len() > 256 * 1024 { v.truncate(256 * 1024); }
    }
    v
}

fn seed_dxf() -> Vec<u8> {
    // Written by hand for this probe (not taken from the repo's tests).
    let s = "0\nSECTION\n2\nHEADER\n9\n$INSUNITS\n70\n6\n0\nENDSEC\n\
0\nSECTION\n2\nENTITIES\n\
0\nLINE\n8\nWalls\n10\n0\n20\n0\n30\n0\n11\n6\n21\n0\n31\n0\n\
0\nLWPOLYLINE\n8\nPlan\n90\n4\n70\n1\n10\n0\n20\n0\n42\n0.5\n10\n4\n20\n0\n10\n4\n20\n3\n10\n0\n20\n3\n\
0\nCIRCLE\n8\nTanks\n10\n2\n20\n3\n30\n0\n40\n1.5\n\
0\nARC\n8\nArcs\n10\n1\n20\n1\n30\n0\n40\n2\n50\n0\n51\n90\n\
0\nPOLYLINE\n8\nOld\n66\n1\n70\n1\n0\nVERTEX\n8\nOld\n10\n0\n20\n0\n30\n0\n0\nVERTEX\n8\nOld\n10\n5\n20\n0\n30\n0\n\
0\nVERTEX\n8\nOld\n10\n5\n20\n5\n30\n0\n0\nSEQEND\n\
0\nENDSEC\n0\nEOF\n";
    s.as_bytes().to_vec()
}

fn main() {
    let a: Vec<String> = std::env::args().collect();
    let (target, secs, seed, root, out) = (a[1].clone(), a[2].parse::<u64>().unwrap(),
        u64::from_str_radix(a[3].trim_start_matches("0x"), 16).unwrap(), a[4].clone(), a[5].clone());
    std::fs::create_dir_all(&out).unwrap();
    let mut corpus: Vec<Vec<u8>> = match target.as_str() {
        "dxf" | "selftest" => vec![seed_dxf()],
        "dem" => vec![std::fs::read(format!("{root}/src/lib/aurora/sample-site.asc")).unwrap()],
        "aurora" => (1..=6)
            .map(|i| std::fs::read(format!("{root}/crate/src/persist/fixtures/v{i}.aurora")).unwrap())
            .collect(),
        _ => panic!("target"),
    };
    let text = target != "aurora";  // selftest mutates as text
    let tol = aurora::kernel::tol::Tolerance::default();

    // Panic hook records the location only; no printing per panic.
    let last: Arc<Mutex<Option<String>>> = Arc::new(Mutex::new(None));
    {
        let last = last.clone();
        std::panic::set_hook(Box::new(move |info| {
            let loc = info.location().map(|l| format!("{}:{}", l.file(), l.line())).unwrap_or_default();
            let msg = info.payload().downcast_ref::<&str>().map(|s| s.to_string())
                .or_else(|| info.payload().downcast_ref::<String>().cloned()).unwrap_or_default();
            if !IN_TARGET.load(Ordering::Relaxed) {
                eprintln!("HARNESS PANIC {loc} :: {msg}");
            }
            *last.lock().unwrap() = Some(format!("{loc} :: {}", msg.chars().take(160).collect::<String>()));
        }));
    }
    // Watchdog: no progress for 20 s => record the hang and exit 3.
    let current: Arc<Mutex<Vec<u8>>> = Arc::new(Mutex::new(Vec::new()));
    {
        let (current, out, target) = (current.clone(), out.clone(), target.clone());
        std::thread::spawn(move || {
            let mut seen = u64::MAX;
            let mut still = 0;
            loop {
                std::thread::sleep(Duration::from_secs(1));
                let now = ITER.load(Ordering::Relaxed);
                if now == seen { still += 1 } else { still = 0; seen = now }
                if still >= 20 {
                    let p = format!("{out}/hang-{target}-iter{now}.bin");
                    std::fs::write(&p, &*current.lock().unwrap()).ok();
                    println!("HANG target={target} iter={now} input={p}");
                    std::process::exit(3);
                }
            }
        });
    }

    let mut rng = Rng(seed | 1);
    let (mut ok, mut refused) = (0u64, 0u64);
    let mut panics: BTreeMap<String, (u64, u64, String)> = BTreeMap::new();
    let start = Instant::now();
    let mut iter = 0u64;
    while start.elapsed() < Duration::from_secs(secs) {
        iter += 1;
        ITER.store(iter, Ordering::Relaxed);
        let parent = corpus[rng.below(corpus.len())].clone();
        let input = mutate(&mut rng, &parent, text);
        *current.lock().unwrap() = input.clone();
        IN_TARGET.store(true, Ordering::Relaxed);
        let r = std::panic::catch_unwind(|| match target.as_str() {
            "dxf" => aurora::persist::import_dxf(&input, &tol).is_ok(),
            "dem" => aurora::persist::import_dem(&input, &aurora::persist::DemQuery::default()).is_ok(),
            "selftest" => { if input.first() == Some(&b'\n') { panic!("planted") } aurora::persist::import_dxf(&input, &tol).is_ok() }
            _ => aurora::persist::decode(&input).is_ok(),
        });
        IN_TARGET.store(false, Ordering::Relaxed);
        match r {
            Ok(true) => {
                ok += 1;
                if corpus.len() < 256 { corpus.push(input); }
            }
            Ok(false) => refused += 1,
            Err(_) => {
                let key = last.lock().unwrap().take().unwrap_or_else(|| "?".into());
                let loc = key.split(" :: ").next().unwrap_or("?").to_string();
                let e = panics.entry(loc.clone()).or_insert((0, iter, key.clone()));
                e.0 += 1;
                if e.0 == 1 {
                    std::fs::write(format!("{out}/panic-{target}-iter{iter}.bin"), &input).ok();
                }
            }
        }
    }
    println!("target={target} seed=0x{seed:x} secs={secs} iterations={iter} accepted={ok} refused={refused} \
              panicking_inputs={} unique_panic_sites={}",
             panics.values().map(|v| v.0).sum::<u64>(), panics.len());
    for (loc, (n, first, msg)) in &panics {
        println!("  PANIC {n:>6}x first@iter{first}  {loc}\n         {msg}");
    }
}
