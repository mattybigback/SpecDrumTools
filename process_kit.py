""" Converts folders of drum recordings into SpecDrum audio blocks """
import re
import sys
from argparse import ArgumentParser
from pathlib import Path

import soundfile as sf

import audio_processor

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

# <kit name>_<drum number>.wav/.aif/.aiff
DRUM_FILE_NAME = re.compile(r"(?P<kit>.+)_0?(?P<drum>[1-8])\.(wav|aif|aiff)", re.IGNORECASE)


def find_kits(input_dir):
    """Returns {kit name: {drum number: file path}} for the drum files in 'input_dir'."""
    kits = {}
    for path in sorted(input_dir.iterdir()):
        match = DRUM_FILE_NAME.fullmatch(path.name)
        if not match or not path.is_file():
            continue
        drums = kits.setdefault(match["kit"], {})
        drum_number = int(match["drum"])
        if drum_number in drums:
            raise ValueError(f"Two files for drum {drum_number}: "
                             f"{drums[drum_number].name} and {path.name}")
        drums[drum_number] = path
    return kits


def process_kit(kit_name, drum_paths, output_dir, **conversion_settings):
    """Writes the kit's audio block and a raw file for each of its drums."""
    block = bytearray()
    for drum_number, clip_length, peak in BLOCK_LAYOUT:
        if drum_number in drum_paths:
            path = drum_paths[drum_number]
            print(f"  Drum {drum_number}: {path.name}")
            samples = audio_processor.convert_audio(path, clip_length=clip_length, peak=peak,
                                                    **conversion_settings)
        else:
            print(f"  Warning: no file for drum {drum_number}, filling it with silence")
            samples = bytes(clip_length)
        (output_dir / f"{kit_name}_{drum_number}.raw").write_bytes(samples)
        block += samples
    block_path = output_dir / f"{kit_name}.raw"
    block_path.write_bytes(block)
    print(f"  Audio block written to {block_path}")


def main():
    parser = ArgumentParser(description="Converts <name>_1 to <name>_8 WAV/AIFF files "
                                        "into SpecDrum audio blocks")
    parser.add_argument("input_dir", type=Path, help="Folder of drum recordings")
    parser.add_argument("-o", "--output", type=Path, default=Path("output_samples"),
                        help="Output folder (default %(default)s)")
    audio_processor.add_conversion_arguments(parser)
    args = parser.parse_args()

    try:
        kits = find_kits(args.input_dir)
        if not kits:
            sys.exit(f"Error: no <name>_1 to <name>_8 WAV or AIFF files in {args.input_dir}")
        args.output.mkdir(parents=True, exist_ok=True)
        for kit_name, drum_paths in kits.items():
            print(f"Kit {kit_name}")
            process_kit(kit_name, drum_paths, args.output,
                        **audio_processor.conversion_settings_from(args))
    except (OSError, ValueError, sf.SoundFileError) as error:
        sys.exit(f"Error: {error}")


if __name__ == "__main__":
    main()
