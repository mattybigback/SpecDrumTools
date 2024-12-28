import numpy as np
import soundfile as sf
import librosa

def process_audio_raw(
    input_path,
    output_path,
    target_sr=20231,
    start_sample=0,
    clip_length=2048,
    fade_out_samples=0
):
    """
    1) Loads audio from 'input_path'.
    2) Mixes down to mono.
    3) Resamples to 'target_sr' (e.g., 20,231 Hz).
    4) Trims/pads to 'clip_length' samples.
    5) Optionally applies a fade-out of 'fade_out_samples' at the end.
    6) Converts to 8-bit signed samples (range -128..+127).
    7) Writes those samples as a raw (headerless) file at 'output_path'.
    """
    
    # --- 1. Load Audio ---
    data, sr = sf.read(input_path, always_2d=True)
    
    # --- 2. Convert to mono ---
    data_mono = data.mean(axis=1)  # shape: (num_frames,)

    # --- 3. Resample to target_sr (20,231 Hz) ---
    #     librosa.resample expects shape=(num_frames,) for mono
    resampled = librosa.resample(data_mono, orig_sr=sr, target_sr=target_sr)
    
    # --- 4. Trim to start_sample, then keep clip_length samples ---
    if start_sample < 0:
        raise ValueError("start_sample cannot be negative.")
    if start_sample >= len(resampled):
        # If start is beyond the end of audio, produce silence
        trimmed = np.zeros(clip_length, dtype=np.float32)
    else:
        trimmed = resampled[start_sample : start_sample + clip_length]
    
    # Pad or truncate to exactly clip_length
    if len(trimmed) < clip_length:
        trimmed = np.concatenate([trimmed, np.zeros(clip_length - len(trimmed), dtype=trimmed.dtype)])
    else:
        trimmed = trimmed[:clip_length]
    
    # --- 5. Apply a fade-out if requested ---
    fade_out_samples = min(fade_out_samples, clip_length)
    if fade_out_samples > 0:
        fade_start = clip_length - fade_out_samples
        envelope = np.linspace(1.0, 0.0, fade_out_samples, endpoint=True)
        trimmed[fade_start:] *= envelope
    
    # --- 6. Convert to 8-bit signed ---
    # Normalize so max amplitude maps to ±1.0
    max_val = np.max(np.abs(trimmed)) if trimmed.size > 0 else 1.0
    if max_val < 1e-9:
        max_val = 1.0  # avoid /0 if silent
    normalized = trimmed / max_val  # range ~ -1.0..+1.0

    # Scale & cast: -1.0..+1.0 -> -128..+127
    int8_data = (normalized * 127).astype(np.int8)
    
    # --- 7. Write raw (no header) ---
    with open(output_path, "wb") as f:
        f.write(int8_data.tobytes())
    

if __name__ == "__main__":
    # Example usage:
    process_audio_raw(
        input_path="input_samples/LinnDrum Crash.wav",
        output_path="output_samples/LinnDrum Ride.raw",
        target_sr=20231,
        start_sample=100,
        clip_length=3072,
        fade_out_samples=0
    )
