//! evie-ear: Evie's always-on ear (decisions 9, 13).
//!
//! Now: `evie-ear --file clip.wav` prints the wake word score for every 80 ms chunk, to check this port
//! against the Python openWakeWord library on the same clip. Mic mode comes next.

mod wake;

use std::path::PathBuf;

fn models_dir() -> PathBuf {
    // services/ear/ -> repo root -> models/wakeword (shared with the brain, gitignored)
    PathBuf::from(env!("CARGO_MANIFEST_DIR")).join("..").join("..").join("models").join("wakeword")
}

fn main() {
    let args: Vec<String> = std::env::args().collect();
    let dir = models_dir();
    let word = dir.join("hey_jarvis_v0.1.onnx"); // stand-in until the "Hey Evie" model is trained
    let mut ear = wake::Wake::new(&dir, &word).unwrap_or_else(|e| {
        eprintln!("[ear] cannot load the wake word models from {}: {e}", dir.display());
        std::process::exit(2);
    });
    match args.iter().position(|a| a == "--file").and_then(|i| args.get(i + 1)) {
        Some(path) => {
            let mut reader = hound::WavReader::open(path).expect("cannot open wav");
            let spec = reader.spec();
            assert!(spec.sample_rate == 16000 && spec.channels == 1 && spec.bits_per_sample == 16, "need 16 kHz mono int16");
            let pcm: Vec<i16> = reader.samples::<i16>().map(|s| s.unwrap()).collect();
            for chunk in pcm.chunks_exact(wake::CHUNK) {
                println!("{:.6}", ear.push(chunk).expect("inference failed"));
            }
        }
        None => {
            eprintln!("usage: evie-ear --file clip.wav   (mic mode not built yet)");
            std::process::exit(1);
        }
    }
}
