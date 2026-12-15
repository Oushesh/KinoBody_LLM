mod audio;
mod error;
mod whisper;

use std::path::PathBuf;
use std::process::ExitCode;

use clap::Parser;

use crate::error::Result;

#[derive(Debug, Parser)]
#[command(name = "candle-transcriber", about = "Pure-Rust Whisper CLI using candle")]
struct Cli {
    /// Path to 16kHz mono WAV audio file
    #[arg(long)]
    input: PathBuf,

    /// Hugging Face Whisper model repo ID (e.g. openai/whisper-tiny.en or openai/whisper-large-v3-turbo)
    #[arg(long, default_value = "openai/whisper-tiny.en")]
    model: String,
}

fn run(cli: Cli) -> Result<String> {
    let pcm = audio::load_wav_16k_mono(&cli.input)?;
    let output = whisper::transcribe_pcm(&pcm, &cli.model)?;
    Ok(serde_json::to_string(&output)?)
}

fn main() -> ExitCode {
    let cli = Cli::parse();
    match run(cli) {
        Ok(json) => {
            println!("{json}");
            ExitCode::SUCCESS
        }
        Err(err) => {
            eprintln!("{}", err.to_json_string());
            ExitCode::FAILURE
        }
    }
}
