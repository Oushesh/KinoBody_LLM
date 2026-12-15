use std::path::Path;

use crate::error::{Result, TranscriberError};

pub const EXPECTED_SAMPLE_RATE: u32 = 16_000;

/// Loads a 16kHz mono PCM WAV file into normalized f32 samples in [-1.0, 1.0].
pub fn load_wav_16k_mono(path: &Path) -> Result<Vec<f32>> {
    let reader = hound::WavReader::open(path)
        .map_err(|e| TranscriberError::AudioDecode(format!("Failed to open WAV: {e}")))?;

    let spec = reader.spec();
    if spec.sample_rate != EXPECTED_SAMPLE_RATE || spec.channels != 1 {
        return Err(TranscriberError::UnsupportedFormat {
            sample_rate: spec.sample_rate,
            channels: spec.channels,
        });
    }

    let samples: Vec<f32> = match spec.sample_format {
        hound::SampleFormat::Int => {
            let max_val = (1i64 << (spec.bits_per_sample - 1)) as f32;
            reader
                .into_samples::<i32>()
                .map(|s| {
                    s.map(|v| v as f32 / max_val)
                        .map_err(|e| TranscriberError::AudioDecode(e.to_string()))
                })
                .collect::<Result<Vec<f32>>>()?
        }
        hound::SampleFormat::Float => reader
            .into_samples::<f32>()
            .map(|s| s.map_err(|e| TranscriberError::AudioDecode(e.to_string())))
            .collect::<Result<Vec<f32>>>()?,
    };

    if samples.is_empty() {
        return Err(TranscriberError::AudioDecode(
            "WAV file contains zero audio samples".to_string(),
        ));
    }

    Ok(samples)
}

/// Computes Slaney-normalized Whisper mel filterbank matrix (n_mels x (n_fft/2 + 1)) in pure Rust.
pub fn build_mel_filters(n_mels: usize, n_fft: usize, sample_rate: f64) -> Vec<f32> {
    let n_freqs = n_fft / 2 + 1;
    let hz_to_mel = |hz: f64| -> f64 {
        let f_sp = 200.0 / 3.0;
        let min_log_hz = 1000.0;
        let min_log_mel = min_log_hz / f_sp;
        let logstep = (6.4f64).ln() / 27.0;
        if hz >= min_log_hz {
            min_log_mel + (hz / min_log_hz).ln() / logstep
        } else {
            hz / f_sp
        }
    };
    let mel_to_hz = |mel: f64| -> f64 {
        let f_sp = 200.0 / 3.0;
        let min_log_hz = 1000.0;
        let min_log_mel = min_log_hz / f_sp;
        let logstep = (6.4f64).ln() / 27.0;
        if mel >= min_log_mel {
            min_log_hz * (logstep * (mel - min_log_mel)).exp()
        } else {
            f_sp * mel
        }
    };

    let min_mel = hz_to_mel(0.0);
    let max_mel = hz_to_mel(sample_rate / 2.0);
    let mel_pts: Vec<f64> = (0..=(n_mels + 1))
        .map(|i| min_mel + (max_mel - min_mel) * (i as f64) / ((n_mels + 1) as f64))
        .collect();
    let hz_pts: Vec<f64> = mel_pts.into_iter().map(mel_to_hz).collect();
    let fft_freqs: Vec<f64> = (0..n_freqs)
        .map(|i| (i as f64) * (sample_rate / 2.0) / ((n_freqs - 1) as f64))
        .collect();

    let mut weights = vec![0f32; n_mels * n_freqs];
    for m in 0..n_mels {
        let f_left = hz_pts[m];
        let f_center = hz_pts[m + 1];
        let f_right = hz_pts[m + 2];
        let enorm = 2.0 / (f_right - f_left).max(1e-12);
        for (k, &freq) in fft_freqs.iter().enumerate() {
            let lower = (freq - f_left) / (f_center - f_left).max(1e-12);
            let upper = (f_right - freq) / (f_right - f_center).max(1e-12);
            let w = lower.min(upper).max(0.0) * enorm;
            weights[m * n_freqs + k] = w as f32;
        }
    }
    weights
}
