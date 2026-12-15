use serde::Serialize;
use thiserror::Error;

#[derive(Debug, Error)]
pub enum TranscriberError {
    #[error("I/O error: {0}")]
    Io(#[from] std::io::Error),

    #[error("WAV audio decode error: {0}")]
    AudioDecode(String),

    #[error("Unsupported audio format: expected 16kHz mono WAV, got {sample_rate}Hz / {channels}ch")]
    UnsupportedFormat { sample_rate: u32, channels: u16 },

    #[error("Hugging Face Hub download error: {0}")]
    Hub(String),

    #[error("Candle tensor/device error: {0}")]
    Candle(#[from] candle_core::Error),

    #[error("Tokenizer error: {0}")]
    Tokenizer(String),

    #[error("Config/JSON serialization error: {0}")]
    Json(#[from] serde_json::Error),

    #[error("Inference failed: {0}")]
    Inference(String),
}

#[derive(Debug, Serialize)]
pub struct ErrorPayload<'a> {
    pub error_code: &'a str,
    pub message: String,
}

impl TranscriberError {
    pub fn error_code(&self) -> &'static str {
        match self {
            Self::Io(_) => "IO_ERROR",
            Self::AudioDecode(_) => "AUDIO_DECODE",
            Self::UnsupportedFormat { .. } => "UNSUPPORTED_AUDIO_FORMAT",
            Self::Hub(_) => "MODEL_DOWNLOAD_FAILED",
            Self::Candle(_) => "CANDLE_ENGINE_ERROR",
            Self::Tokenizer(_) => "TOKENIZER_ERROR",
            Self::Json(_) => "JSON_ERROR",
            Self::Inference(_) => "INFERENCE_ERROR",
        }
    }

    pub fn to_json_string(&self) -> String {
        let payload = ErrorPayload {
            error_code: self.error_code(),
            message: self.to_string(),
        };
        serde_json::to_string(&payload).unwrap_or_else(|_| {
            format!(
                "{{\"error_code\":\"{}\",\"message\":\"{}\"}}",
                self.error_code(),
                self
            )
        })
    }
}

pub type Result<T> = std::result::Result<T, TranscriberError>;
