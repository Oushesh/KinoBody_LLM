use candle_core::{Device, IndexOp, Tensor};
use candle_nn::VarBuilder;
use candle_transformers::models::whisper::{self as m, audio as whisper_audio, Config};
use hf_hub::{api::sync::Api, Repo, RepoType};
use serde::Serialize;
use tokenizers::Tokenizer;

use crate::error::{Result, TranscriberError};

#[derive(Debug, Serialize)]
pub struct TranscriptSegment {
    pub start_sec: f64,
    pub end_sec: f64,
    pub text: String,
}

#[derive(Debug, Serialize)]
pub struct TranscriptOutput {
    pub model: String,
    pub device: String,
    pub segments: Vec<TranscriptSegment>,
}

fn select_device() -> Result<(Device, &'static str)> {
    #[cfg(feature = "metal")]
    {
        if let Ok(dev) = Device::new_metal(0) {
            return Ok((dev, "metal"));
        }
    }
    Ok((Device::Cpu, "cpu"))
}

fn token_id(tokenizer: &Tokenizer, token: &str) -> Result<u32> {
    tokenizer
        .token_to_id(token)
        .ok_or_else(|| TranscriberError::Tokenizer(format!("Missing special token: {token}")))
}

pub fn transcribe_pcm(pcm: &[f32], model_id: &str) -> Result<TranscriptOutput> {
    let (device, device_name) = select_device()?;

    let api = Api::new().map_err(|e| TranscriberError::Hub(e.to_string()))?;
    let repo = api.repo(Repo::with_revision(
        model_id.to_string(),
        RepoType::Model,
        "main".to_string(),
    ));

    let config_path = repo
        .get("config.json")
        .map_err(|e| TranscriberError::Hub(format!("config.json: {e}")))?;
    let tokenizer_path = repo
        .get("tokenizer.json")
        .map_err(|e| TranscriberError::Hub(format!("tokenizer.json: {e}")))?;
    let weights_path = repo
        .get("model.safetensors")
        .map_err(|e| TranscriberError::Hub(format!("model.safetensors: {e}")))?;

    let config: Config = serde_json::from_str(&std::fs::read_to_string(config_path)?)?;
    let tokenizer = Tokenizer::from_file(tokenizer_path)
        .map_err(|e| TranscriberError::Tokenizer(e.to_string()))?;

    let vb = unsafe { VarBuilder::from_mmaped_safetensors(&[weights_path], m::DTYPE, &device)? };
    let mut model = m::model::Whisper::load(&vb, config.clone())?;

    // Compute Slaney-normalized Whisper mel filters dynamically for 80 or 128 mel bins
    let mel_filters = crate::audio::build_mel_filters(
        config.num_mel_bins,
        m::N_FFT,
        m::SAMPLE_RATE as f64,
    );

    let mel = whisper_audio::pcm_to_mel(&config, pcm, &mel_filters);
    let mel_len = mel.len();
    let n_frames = mel_len / config.num_mel_bins;
    if n_frames == 0 {
        return Err(TranscriberError::Inference(
            "Audio produced zero mel spectrogram frames".to_string(),
        ));
    }
    let mel_tensor = Tensor::from_vec(mel, (1, config.num_mel_bins, n_frames), &device)?;

    let sot_token = token_id(&tokenizer, m::SOT_TOKEN)?;
    let transcribe_token = token_id(&tokenizer, m::TRANSCRIBE_TOKEN)?;
    let eot_token = token_id(&tokenizer, m::EOT_TOKEN)?;
    let no_timestamps_token = token_id(&tokenizer, m::NO_TIMESTAMPS_TOKEN)?;

    let mut segments: Vec<TranscriptSegment> = Vec::new();
    let mut seek = 0usize;

    while seek < n_frames {
        let segment_size = usize::min(n_frames - seek, m::N_FRAMES);
        let mel_segment = mel_tensor.narrow(2, seek, segment_size)?;
        let audio_features = model.encoder.forward(&mel_segment, true)?;

        let mut tokens = vec![sot_token, transcribe_token, no_timestamps_token];
        let max_decode_steps = config.max_target_positions / 2;

        for step in 0..max_decode_steps {
            let tokens_t = Tensor::new(tokens.as_slice(), &device)?.unsqueeze(0)?;
            let ys = model.decoder.forward(&tokens_t, &audio_features, step == 0)?;
            let (_, seq_len, _) = ys.dims3()?;
            let logits = model
                .decoder
                .final_linear(&ys.i((..1, seq_len - 1..))?)?
                .i(0)?
                .i(0)?;

            let next_token = logits.argmax(0)?.to_scalar::<u32>()?;
            if next_token == eot_token {
                break;
            }
            tokens.push(next_token);
        }

        let text = tokenizer
            .decode(&tokens[3..], true)
            .map_err(|e| TranscriberError::Tokenizer(e.to_string()))?;
        let trimmed = text.trim();
        if !trimmed.is_empty() {
            let start_sec = (seek * m::HOP_LENGTH) as f64 / m::SAMPLE_RATE as f64;
            let end_sec = ((seek + segment_size) * m::HOP_LENGTH) as f64 / m::SAMPLE_RATE as f64;
            segments.push(TranscriptSegment {
                start_sec,
                end_sec,
                text: trimmed.to_string(),
            });
        }

        seek += segment_size;
    }

    Ok(TranscriptOutput {
        model: model_id.to_string(),
        device: device_name.to_string(),
        segments,
    })
}
