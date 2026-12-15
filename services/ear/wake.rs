//! openWakeWord in Rust: the same three ONNX models and the same streaming steps as the Python library
//! (openwakeword 0.6.0, utils.AudioFeatures and model.Model.predict), so its trained models work unchanged.
//!
//! Per 80 ms chunk (1280 samples of 16 kHz int16):
//! 1. mel model on the last 1280 + 480 samples (as raw f32, not scaled), output x/10 + 2 -> 32-band frames
//! 2. embedding model on the last 76 mel frames -> one 96-value feature
//! 3. wake model on the last 16 features -> score 0..1 (the first 5 scores are forced to 0, as in Python)

use ort::session::Session;
use ort::value::Tensor;
use std::collections::VecDeque;
use std::path::Path;

pub const CHUNK: usize = 1280;
const MEL_CONTEXT: usize = 480; // 3 x 160-sample hops before the chunk
const MEL_BANDS: usize = 32;
const MEL_WINDOW: usize = 76;
const MEL_MAX: usize = 970; // 10 s
const FEATURES: usize = 96;
const FEATURES_MAX: usize = 120; // ~10 s
const RAW_MAX: usize = 16000 * 10;

pub struct Wake {
    mel: Session,
    emb: Session,
    word: Session,
    word_frames: usize,
    raw: VecDeque<i16>,
    mels: VecDeque<[f32; MEL_BANDS]>,
    feats: VecDeque<[f32; FEATURES]>,
    scored: usize,
}

fn session(path: &Path) -> ort::Result<Session> {
    Session::builder()?.with_intra_threads(1)?.commit_from_file(path)
}

impl Wake {
    /// `dir` holds melspectrogram.onnx and embedding_model.onnx; `word` is the wake word model.
    pub fn new(dir: &Path, word: &Path) -> ort::Result<Self> {
        let word_session = session(word)?;
        let word_frames = match word_session.inputs()[0].dtype().tensor_shape() {
            Some(shape) if shape.len() > 1 && shape[1] > 0 => shape[1] as usize,
            _ => 16,
        };
        let mut w = Wake {
            mel: session(&dir.join("melspectrogram.onnx"))?,
            emb: session(&dir.join("embedding_model.onnx"))?,
            word: word_session,
            word_frames,
            raw: VecDeque::with_capacity(RAW_MAX),
            mels: std::iter::repeat([1.0; MEL_BANDS]).take(MEL_WINDOW).collect(),
            feats: VecDeque::with_capacity(FEATURES_MAX),
            scored: 0,
        };
        // Python starts the feature buffer with embeddings of 4 s of random noise (-1000..1000)
        let mut seed: u32 = 12345;
        let noise: Vec<i16> = (0..16000 * 4)
            .map(|_| {
                seed = seed.wrapping_mul(1_103_515_245).wrapping_add(12345);
                ((seed >> 16) % 2001) as i16 - 1000
            })
            .collect();
        let spec = w.melspec(&noise)?;
        let mut i = 0;
        while i + MEL_WINDOW <= spec.len() {
            let f = w.embed(&spec[i..i + MEL_WINDOW])?;
            w.feats.push_back(f);
            i += 8;
        }
        Ok(w)
    }

    fn melspec(&mut self, samples: &[i16]) -> ort::Result<Vec<[f32; MEL_BANDS]>> {
        let x: Vec<f32> = samples.iter().map(|&s| s as f32).collect();
        let input = Tensor::from_array(([1usize, x.len()], x))?;
        let out = self.mel.run(ort::inputs!["input" => input])?;
        let (_, data) = out[0].try_extract_tensor::<f32>()?;
        Ok(data
            .chunks_exact(MEL_BANDS)
            .map(|c| {
                let mut f = [0.0; MEL_BANDS];
                for (o, v) in f.iter_mut().zip(c) {
                    *o = v / 10.0 + 2.0;
                }
                f
            })
            .collect())
    }

    fn embed(&mut self, window: &[[f32; MEL_BANDS]]) -> ort::Result<[f32; FEATURES]> {
        let x: Vec<f32> = window.iter().flatten().copied().collect();
        let input = Tensor::from_array(([1usize, MEL_WINDOW, MEL_BANDS, 1], x))?;
        let out = self.emb.run(ort::inputs!["input_1" => input])?;
        let (_, data) = out[0].try_extract_tensor::<f32>()?;
        let mut f = [0.0; FEATURES];
        f.copy_from_slice(&data[..FEATURES]);
        Ok(f)
    }

    /// Feed one 80 ms chunk; returns the wake word score for it.
    pub fn push(&mut self, chunk: &[i16]) -> ort::Result<f32> {
        assert_eq!(chunk.len(), CHUNK);
        self.raw.extend(chunk);
        while self.raw.len() > RAW_MAX {
            self.raw.pop_front();
        }
        let take = (CHUNK + MEL_CONTEXT).min(self.raw.len());
        let recent: Vec<i16> = self.raw.iter().skip(self.raw.len() - take).copied().collect();
        for f in self.melspec(&recent)? {
            self.mels.push_back(f);
        }
        while self.mels.len() > MEL_MAX {
            self.mels.pop_front();
        }
        let window: Vec<[f32; MEL_BANDS]> = self.mels.iter().skip(self.mels.len() - MEL_WINDOW).copied().collect();
        let f = self.embed(&window)?;
        self.feats.push_back(f);
        while self.feats.len() > FEATURES_MAX {
            self.feats.pop_front();
        }

        let n = self.word_frames;
        let x: Vec<f32> = self.feats.iter().skip(self.feats.len() - n).flatten().copied().collect();
        let input = Tensor::from_array(([1usize, n, FEATURES], x))?;
        let name = self.word.inputs()[0].name().to_string();
        let out = self.word.run(ort::inputs![name => input])?;
        let (_, data) = out[0].try_extract_tensor::<f32>()?;
        self.scored += 1;
        Ok(if self.scored <= 5 { 0.0 } else { data[0] })
    }
}
