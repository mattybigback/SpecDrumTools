"""Build a TZX tape, CDT tape or MXK kit from a folder of drum recordings."""
import sys
import tempfile
from argparse import ArgumentParser
from pathlib import Path

import soundfile as sf

import audio_processor
import make_drum_names
import make_image
import process_kit
from lib import mx_files


def main():
    parser = ArgumentParser(description="Builds a SpecDrum kit from <drum name>_1 to "
                                        "<drum name>_8 WAV/AIFF files")
    parser.add_argument("input_dir", type=Path, nargs="?", default=Path("input_samples"),
                        help="Folder of drum recordings (default %(default)s)")
    parser.add_argument("-o", "--output", type=Path,
                        help="Output .tzx, .cdt or .MXK (default "
                             "output_samples/<folder name>/<folder name>.tzx)")
    parser.add_argument("--mxk", action="store_true",
                        help="Make an .MXK file for SpecDrum MX and AmDrum MX instead of a tape")
    process_kit.add_trim_argument(parser)
    audio_processor.add_conversion_arguments(parser)
    args = parser.parse_args()

    try:
        drum_paths = process_kit.find_recordings(args.input_dir)
        kit_name = args.input_dir.resolve().name
        output_dir = Path("output_samples") / kit_name
        kit_path = args.output or output_dir / (kit_name + (".MXK" if args.mxk else ".tzx"))
        extension = kit_path.suffix.upper()
        if extension not in (".TZX", ".CDT", ".MXK"):
            raise ValueError(f"{kit_path}: expected .tzx, .cdt, or .MXK")
        if args.mxk and extension != ".MXK":
            raise ValueError("--mxk requires a .MXK output filename")

        # The intermediate audio files are only needed while building the kit.
        with tempfile.TemporaryDirectory() as work_dir:
            audio_path = Path(work_dir) / f"{kit_name}.raw"
            print(f"Kit {kit_name}")
            process_kit.process_kit(kit_name, drum_paths, Path(work_dir), dict(args.trim),
                                    **audio_processor.conversion_settings_from(args))
            drum_names = make_drum_names.drum_names(drum_paths)
            kit_path.parent.mkdir(parents=True, exist_ok=True)
            make_image.write_kit(kit_path, mx_files.kit_file(drum_names, audio_path.read_bytes()),
                                 replace=True)
    except (OSError, ValueError, sf.SoundFileError) as error:
        sys.exit(f"Error: {error}")


if __name__ == "__main__":
    main()
