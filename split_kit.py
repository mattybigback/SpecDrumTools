"""Save the eight drums in one MX kit as separate .MXD files."""
from argparse import ArgumentParser
from pathlib import Path
import sys

from lib import mx_files, output


def main():
    parser = ArgumentParser(description="Extract the eight drums from an .MXK as .MXD files")
    parser.add_argument("kit", type=Path, help="Input .MXK kit")
    parser.add_argument("-o", "--output", type=Path, default=Path("."),
                        help="Output folder (default the current one)")
    parser.add_argument("--replace", action="store_true", help="Replace existing drum files")
    args = parser.parse_args()
    try:
        if args.kit.suffix.upper() != ".MXK":
            raise ValueError(f"{args.kit}: expected a .MXK file")
        drums = mx_files.kit_drums(mx_files.read_file(args.kit))
        args.output.mkdir(parents=True, exist_ok=True)
    except (OSError, ValueError) as error:
        sys.exit(f"Error: {error}")
    failed = False
    for number, (name, samples) in enumerate(drums, 1):
        stem = mx_files.file_stem(name.decode("latin-1"))[:6] or "DRUM"
        path = args.output / f"{number}-{stem}.MXD"
        try:
            output.write_file(path, mx_files.drum_file(name, samples), args.replace)
            print(f"{path}: {len(samples)} samples")
        except (OSError, ValueError) as error:
            print(f"Error: {error}", file=sys.stderr)
            failed = True
    if failed:
        sys.exit(1)


if __name__ == "__main__":
    main()
