""" Converts audio files to raw 8-bit SpecDrum samples """
import sys
from argparse import ArgumentParser

import numpy as np
import soundfile as sf
import soxr

SAMPLE_RATE = 20275         # Hz: the original SpecDrum program's rate on a 48K Spectrum
DEFAULT_CLIP_LENGTH = 2048  # samples at the target rate
DEFAULT_FADE_LENGTH = 20    # samples at the target rate
FULL_SCALE_PEAK = 127
FILTER_SLOPES = (6, 12, 24) # dB per octave
DEFAULT_FILTER_SLOPE = 12


def butterworth_sections(filter_type, order, cutoff_hz, sample_rate):
    """
    A Butterworth "highpass" or "lowpass" filter as a list of sections to run one
    after another, each (b0, b1, b2, a1, a2). Made from the analogue filter with
    the bilinear transform, pre-warped so that the cutoff stays where it was asked for.
    """
    warped = np.tan(np.pi * cutoff_hz / sample_rate)
    sections = []
    # One second-order section for each pair of poles
    for pair in range(order // 2):
        damping = 2 * np.sin(np.pi * (2 * pair + 1) / (2 * order))
        scale = 1 + damping * warped + warped**2
        b0, b1 = ((1, -2) if filter_type == "highpass" else (warped**2, 2 * warped**2))
        sections.append((b0 / scale, b1 / scale, b0 / scale,
                         2 * (warped**2 - 1) / scale, (1 - damping * warped + warped**2) / scale))
    # An odd order has one pole left over
    if order % 2:
        scale = 1 + warped
        b0, b1 = ((1, -1) if filter_type == "highpass" else (warped, warped))
        sections.append((b0 / scale, b1 / scale, 0.0, (warped - 1) / scale, 0.0))
    return sections


def run_sections(sections, samples):
    """Filters 'samples' through each section in turn, starting from silence."""
    values = samples.tolist()   # plain floats are much faster to loop over
    for section in sections:
        b0, b1, b2, a1, a2 = map(float, section)
        state1 = state2 = 0.0
        for index, value in enumerate(values):
            output = b0 * value + state1
            state1 = b1 * value - a1 * output + state2
            state2 = b2 * value - a2 * output
            values[index] = output
    return np.array(values)


def filter_band(samples, sample_rate, highpass_hz=None, lowpass_hz=None,
                highpass_slope=DEFAULT_FILTER_SLOPE, lowpass_slope=DEFAULT_FILTER_SLOPE):
    """
    Limits the frequency content with Butterworth filters. Either cutoff may be
    None to leave that side open. Each cutoff is the filter's -3 dB point.

    The filters run forwards only, so they add nothing ahead of a drum's attack.
    """
    nyquist = sample_rate / 2
    for cutoff_hz in (highpass_hz, lowpass_hz):
        if cutoff_hz is not None and cutoff_hz <= 0:
            raise ValueError("Filter cutoffs must be above 0 Hz.")
    for slope in (highpass_slope, lowpass_slope):
        if slope not in FILTER_SLOPES:
            raise ValueError(f"Filter slopes must be one of {FILTER_SLOPES} dB per octave.")
    if highpass_hz is not None and lowpass_hz is not None and highpass_hz >= lowpass_hz:
        raise ValueError("The high-pass cutoff must be below the low-pass cutoff.")
    if highpass_hz is not None and highpass_hz >= nyquist:
        raise ValueError(f"The high-pass cutoff must be below {nyquist:g} Hz for this file.")
    # There is nothing above the Nyquist frequency for a low-pass to remove
    if lowpass_hz is not None and lowpass_hz >= nyquist:
        lowpass_hz = None

    for filter_type, cutoff_hz, slope in (("highpass", highpass_hz, highpass_slope),
                                          ("lowpass", lowpass_hz, lowpass_slope)):
        if cutoff_hz is not None:
            # Each filter order adds 6 dB per octave
            sections = butterworth_sections(filter_type, slope // 6, cutoff_hz, sample_rate)
            samples = run_sections(sections, samples)
    return samples


def resample(samples, source_sr, target_sr, antialias=True):
    """
    Changes the sample rate. Without 'antialias', each output sample is the
    latest source sample at that time: nothing is filtered, so content above half
    the target rate folds back into the audible range.
    """
    length = -(-len(samples) * target_sr // source_sr)  # rounded up
    if antialias:
        resampled = soxr.resample(samples, source_sr, target_sr, quality="HQ")[:length]
        return np.pad(resampled, (0, length - len(resampled)))
    return samples[np.arange(length) * source_sr // target_sr]


def convert_audio(input_path, target_sr=SAMPLE_RATE, start_sample=0,
                  clip_length=DEFAULT_CLIP_LENGTH, fade_out_samples=DEFAULT_FADE_LENGTH,
                  peak=FULL_SCALE_PEAK, antialias=True, **filter_settings):
    """
    1) Loads audio from 'input_path'.
    2) Mixes down to mono.
    3) Applies the optional band limits (see filter_band for 'filter_settings').
    4) Resamples to 'target_sr' (see resample for 'antialias').
    5) Removes any DC offset, taken as the average of the whole recording.
    6) Trims/pads to 'clip_length' samples, starting at 'start_sample'.
    7) Converts to 8-bit signed samples, normalised so the loudest is 'peak'.
    8) Applies a logarithmic fade-out of 'fade_out_samples' at the end.

    Returns the samples as bytes.
    """
    if start_sample < 0:
        raise ValueError("start_sample cannot be negative.")
    if clip_length <= 0:
        raise ValueError("clip_length must be above 0.")
    if fade_out_samples < 0:
        raise ValueError("fade_out_samples cannot be negative.")
    if not 0 < peak <= FULL_SCALE_PEAK:
        raise ValueError(f"peak must be from 1 to {FULL_SCALE_PEAK}.")

    data, source_sr = sf.read(input_path, always_2d=True)
    mono = filter_band(data.mean(axis=1), source_sr, **filter_settings)
    resampled = resample(mono, source_sr, target_sr, antialias)

    resampled = resampled - np.mean(resampled)

    clip = resampled[start_sample : start_sample + clip_length]
    clip = np.pad(clip, (0, clip_length - len(clip)))

    # Normalise before fading, so the fade can't raise the level of a clip
    # whose loudest part is at the end
    loudest = np.max(np.abs(clip))
    if loudest > 1e-9:
        clip = clip * (peak / loudest)

    fade_out_samples = min(fade_out_samples, clip_length)
    if fade_out_samples > 0:
        # From full level down to -80 dB, ending on silence
        envelope = np.logspace(0, -4, fade_out_samples)
        envelope[-1] = 0.0
        clip[-fade_out_samples:] *= envelope

    return np.round(clip).astype(np.int8).tobytes()


def process_audio_raw(input_path, output_path, **conversion_settings):
    """Converts 'input_path' (see convert_audio) and writes a raw (headerless) file."""
    samples = convert_audio(input_path, **conversion_settings)
    with open(output_path, "wb") as output_file:
        output_file.write(samples)


def add_conversion_arguments(parser):
    """Adds the command line options shared by the conversion tools."""
    parser.add_argument("--fade", type=int, default=DEFAULT_FADE_LENGTH,
                        help="Fade-out length in samples (default %(default)s)")
    parser.add_argument("--rate", type=int, default=SAMPLE_RATE,
                        help="Output sample rate in Hz (default %(default)s)")
    parser.add_argument("--no-antialias", dest="antialias", action="store_false",
                        help="Resample without band limiting, letting high frequencies alias")
    parser.add_argument("--highpass", type=float, metavar="HZ",
                        help="Remove content below this frequency")
    parser.add_argument("--lowpass", type=float, metavar="HZ",
                        help="Remove content above this frequency")
    for filter_name in ("highpass", "lowpass"):
        parser.add_argument(f"--{filter_name}-slope", type=int, choices=FILTER_SLOPES,
                            default=DEFAULT_FILTER_SLOPE,
                            help=f"{filter_name.title()} slope in dB per octave "
                                 "(default %(default)s)")


def conversion_settings_from(args):
    """The convert_audio arguments for the options of add_conversion_arguments."""
    return {"target_sr": args.rate,
            "fade_out_samples": args.fade,
            "antialias": args.antialias,
            "highpass_hz": args.highpass,
            "lowpass_hz": args.lowpass,
            "highpass_slope": args.highpass_slope,
            "lowpass_slope": args.lowpass_slope}


def main():
    parser = ArgumentParser(description="Converts an audio file to a raw SpecDrum sample")
    parser.add_argument("input_file", help="Audio file (WAV, AIFF, ...)")
    parser.add_argument("output_file", help="Raw output file")
    parser.add_argument("--length", type=int, default=DEFAULT_CLIP_LENGTH,
                        help="Clip length in samples, usually 2048 or 3072 (default %(default)s)")
    parser.add_argument("--start", type=int, default=0,
                        help="First sample to keep, counted at the output rate (default %(default)s)")
    parser.add_argument("--peak", type=int, default=FULL_SCALE_PEAK,
                        help="Level of the loudest sample, 1-127 (default %(default)s)")
    add_conversion_arguments(parser)
    args = parser.parse_args()

    try:
        process_audio_raw(args.input_file, args.output_file, clip_length=args.length,
                          start_sample=args.start, peak=args.peak,
                          **conversion_settings_from(args))
    except (OSError, ValueError, sf.SoundFileError) as error:
        sys.exit(f"Error: {error}")
    print(f"{args.length} samples written to {args.output_file}")


if __name__ == "__main__":
    main()
