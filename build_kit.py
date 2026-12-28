""" Builds a SpecDrum kit TZX from a folder of drum recordings """
import runpy
import sys
import tempfile
from argparse import ArgumentParser
from pathlib import Path

import soundfile as sf

import audio_processor
import make_drum_names
import process_kit


def main():
    parser = ArgumentParser(description="Builds a SpecDrum kit TZX from <drum name>_1 to "
                                        "<drum name>_8 WAV/AIFF files")
    parser.add_argument("input_dir", type=Path, nargs="?", default=Path("input_samples"),
                        help="Folder of drum recordings (default %(default)s)")
    parser.add_argument("-o", "--output", type=Path,
                        help="TZX file (default output_samples/<folder name>/<folder name>.tzx)")
    process_kit.add_trim_argument(parser)
    audio_processor.add_conversion_arguments(parser)
    args = parser.parse_args()

    try:
        drum_paths = process_kit.find_recordings(args.input_dir)
        kit_name = args.input_dir.resolve().name
        output_dir = Path("output_samples") / kit_name
        tzx_path = args.output or output_dir / f"{kit_name}.tzx"
        tzx_path.parent.mkdir(parents=True, exist_ok=True)

        # The processed audio and name file are only needed to build the tape
        with tempfile.TemporaryDirectory() as work_dir:
            name_path = Path(work_dir) / "names.txt"
            print(f"Kit {kit_name}")
            process_kit.process_kit(kit_name, drum_paths, Path(work_dir), dict(args.trim),
                                    **audio_processor.conversion_settings_from(args))
            make_drum_names.write_name_file(name_path, make_drum_names.drum_names(drum_paths))

            # Run in this process: a packaged program has no Python to start another with
            sys.argv = ["tzx_builder", str(name_path),
                        str(Path(work_dir) / f"{kit_name}.raw"), "-o", str(tzx_path)]
            runpy.run_module("tzx_builder", run_name="__main__")
    except (OSError, ValueError, sf.SoundFileError) as error:
        sys.exit(f"Error: {error}")


if __name__ == "__main__":
    main()
