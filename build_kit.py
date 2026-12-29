""" Builds a SpecDrum kit, as a TZX tape or an .MXK file, from a folder of drum recordings """
import runpy
import sys
import tempfile
from argparse import ArgumentParser
from pathlib import Path

import soundfile as sf

import audio_processor
import make_drum_names
import process_kit
from lib import mx_files


def main():
    parser = ArgumentParser(description="Builds a SpecDrum kit from <drum name>_1 to "
                                        "<drum name>_8 WAV/AIFF files")
    parser.add_argument("input_dir", type=Path, nargs="?", default=Path("input_samples"),
                        help="Folder of drum recordings (default %(default)s)")
    parser.add_argument("-o", "--output", type=Path,
                        help="Kit file (default output_samples/<folder name>/<folder name>.tzx, "
                             "or .MXK with --mxk)")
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
        kit_path.parent.mkdir(parents=True, exist_ok=True)

        # The processed audio and name file are only needed to build the kit
        with tempfile.TemporaryDirectory() as work_dir:
            name_path = Path(work_dir) / "names.txt"
            audio_path = Path(work_dir) / f"{kit_name}.raw"
            print(f"Kit {kit_name}")
            process_kit.process_kit(kit_name, drum_paths, Path(work_dir), dict(args.trim),
                                    **audio_processor.conversion_settings_from(args))
            drum_names = make_drum_names.drum_names(drum_paths)

            # Run in this process: a packaged program has no Python to start another with
            if args.mxk:
                sys.argv = ["clip_detector", str(audio_path)]
                runpy.run_module("clip_detector", run_name="__main__")
                kit_path.write_bytes(mx_files.kit_file(drum_names, audio_path.read_bytes()))
                print(f"MXK file successfully written to {kit_path}")
            else:
                make_drum_names.write_name_file(name_path, drum_names)
                sys.argv = ["tzx_builder", str(name_path), str(audio_path), "-o", str(kit_path)]
                runpy.run_module("tzx_builder", run_name="__main__")
    except (OSError, ValueError, sf.SoundFileError) as error:
        sys.exit(f"Error: {error}")


if __name__ == "__main__":
    main()
