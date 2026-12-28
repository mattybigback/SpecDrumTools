""" Converts a folder of drum recordings into a SpecDrum audio block """
import sys
from argparse import ArgumentParser, ArgumentTypeError
from pathlib import Path

import soundfile as sf

import audio_processor
from lib import specdrum

# (drum number, length, peak) in the order the drums are stored in the audio block.
# A mix is at most drum 1, one of drums 2-4 and one of drums 5-8, so these peaks
# add up to no more than 125 and can't overflow the SpecDrum's 8-bit mixing.
BLOCK_LAYOUT = ((2, 3072, 31),
                (3, 3072, 31),
                (4, 3072, 31),
                (5, 2048, 31),
                (6, 2048, 31),
                (7, 3072, 31),
                (8, 3072, 31),
                (1, 2048, 63))

# dB, by drum number. Hi-hats sound much louder than their peaks suggest: their
# energy is where hearing is most sensitive
DEFAULT_TRIMS = {6: -5.0, 7: -6.0}

AUDIO_EXTENSIONS = (".wav", ".aif", ".aiff")


def drum_trim(text):
    """Reads DRUM=DB, such as 6=-4, as (drum number, change in level in dB)."""
    drum, _, decibels = text.partition("=")
    try:
        trim = (int(drum), float(decibels))
    except ValueError:
        trim = None
    # Only downwards: louder drums could overflow when mixed
    if trim is None or not 1 <= trim[0] <= 8 or not trim[1] <= 0:
        raise ArgumentTypeError(f"'{text}' is not DRUM=DB with a drum from 1 to 8 "
                                "and 0 dB or less")
    return trim


def add_trim_argument(parser):
    parser.add_argument("--trim", type=drum_trim, action="append", default=[], metavar="DRUM=DB",
                        help="Turn one drum down, such as 8=-3. Repeat for more drums. "
                             "The hi-hats start at 6=-5 and 7=-6; 6=0 turns a trim off")


def process_kit(kit_name, drum_paths, output_dir, trims=None, **conversion_settings):
    """Writes the kit's audio block and a raw file for each drum recording."""
    block = bytearray()
    trims = {**DEFAULT_TRIMS, **(trims or {})}
    for drum_number, clip_length, peak in BLOCK_LAYOUT:
        peak *= 10 ** (trims.get(drum_number, 0) / 20)
        if drum_number in drum_paths:
            path = drum_paths[drum_number]
            print(f"  Drum {drum_number}: {path.name}")
            samples = audio_processor.convert_audio(path, clip_length=clip_length, peak=peak,
                                                    **conversion_settings)
            (output_dir / f"{path.stem}.raw").write_bytes(samples)
        else:
            print(f"  Warning: no file for drum {drum_number}, filling it with silence")
            samples = bytes(clip_length)
        block += samples
    block_path = output_dir / f"{kit_name}.raw"
    block_path.write_bytes(block)
    print(f"  Audio block written to {block_path}")


def find_recordings(input_dir):
    """Returns {drum number: path} for the recordings in 'input_dir'."""
    drum_paths = specdrum.find_drum_files(input_dir, AUDIO_EXTENSIONS)
    if not drum_paths:
        raise ValueError(f"No <name>_1 to <name>_8 WAV or AIFF files in {input_dir}")
    return {number: Path(path) for number, path in drum_paths.items()}


def main():
    parser = ArgumentParser(description="Converts <drum name>_1 to <drum name>_8 WAV/AIFF "
                                        "files into a SpecDrum audio block")
    parser.add_argument("input_dir", type=Path, help="Folder of drum recordings, named after the kit")
    parser.add_argument("-o", "--output", type=Path,
                        help="Output folder (default output_samples/<kit name>)")
    add_trim_argument(parser)
    audio_processor.add_conversion_arguments(parser)
    args = parser.parse_args()

    try:
        drum_paths = find_recordings(args.input_dir)
        kit_name = args.input_dir.resolve().name
        output_dir = args.output or Path("output_samples") / kit_name
        output_dir.mkdir(parents=True, exist_ok=True)
        print(f"Kit {kit_name}")
        process_kit(kit_name, drum_paths, output_dir, dict(args.trim),
                    **audio_processor.conversion_settings_from(args))
    except (OSError, ValueError, sf.SoundFileError) as error:
        sys.exit(f"Error: {error}")


if __name__ == "__main__":
    main()
