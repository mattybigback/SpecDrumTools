"""Build a tape from a name file and a processed kit audio block."""
from argparse import ArgumentParser
from pathlib import Path
import sys

from lib import mx_files, output, specdrum, tape_files


def read_names(path):
    names = path.read_text(encoding="utf-8").splitlines()
    if len(names) < 8:
        raise ValueError(f"{path}: expected eight drum names")
    return [specdrum.format_drum_names(name, number)
            for number, name in enumerate(names[:8], 1)]


def write_kit(path, contents, replace):
    extension = path.suffix.upper()
    if extension not in (".TZX", ".CDT", ".MXK"):
        raise ValueError(f"{path}: expected .tzx, .cdt, or .MXK")
    drums = [(bytearray(samples), name.decode("latin-1"))
             for name, samples in mx_files.kit_drums(contents)]
    specdrum.check_kit_clips(drums)
    if extension != ".MXK":
        contents = tape_files.write_image(path, [(path.with_suffix(".MXK"), contents)])
    output.write_file(path, contents, replace)
    print(f"{extension[1:]} file successfully written to {path}")


def main(legacy=False):
    parser = ArgumentParser(description="Build a kit tape from drum names and a raw audio block")
    parser.add_argument("name_file", type=Path, help="Text file with eight drum names")
    parser.add_argument("audio_file", type=Path, help="Headerless 21504-byte audio block")
    parser.add_argument("-o", "--output", type=Path, default=Path("kit.tzx"),
                        help="Output tape image (default kit.tzx)")
    if legacy:
        parser.set_defaults(replace=True)
    else:
        parser.add_argument("--replace", action="store_true", help="Replace an existing tape image")
    args = parser.parse_args()
    try:
        extension = tape_files.tape_extension(args.output)
        if legacy and extension != ".tzx":
            raise ValueError("make-tzx writes .tzx images. Use make-image for .cdt")
        contents = mx_files.kit_file(read_names(args.name_file), args.audio_file.read_bytes())
        write_kit(args.output, contents, replace=args.replace)
    except (OSError, ValueError) as error:
        sys.exit(f"Error: {error}")


if __name__ == "__main__":
    main()
