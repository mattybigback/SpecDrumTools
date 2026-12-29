"""Write loose MX files to a Spectrum TZX or Amstrad CDT image."""
from argparse import ArgumentParser, ArgumentTypeError
from pathlib import Path
import sys

from lib import mx_files, output, tape_files


def voice_assignment(text):
    source, separator, number = text.rpartition("=")
    if not separator or not source or len(number) != 1 or number not in "12345678":
        raise ArgumentTypeError("expected DRUM.MXD=NUMBER with a voice from 1 to 8")
    return Path(source).resolve(), int(number)


def main():
    parser = ArgumentParser(description="Write .MXS, .MXK and .MXD files to a TZX or CDT")
    parser.add_argument("image", type=Path, help="Output .tzx or .cdt image")
    parser.add_argument("files", nargs="+", metavar="file", help="Song, kit or drum file")
    parser.add_argument("--replace", action="store_true", help="Replace an existing tape image")
    parser.add_argument("--voice", type=voice_assignment, action="append", default=[],
                        metavar="DRUM.MXD=NUMBER",
                        help="Target voice for a TZX drum. Defaults to voice 1 for 2048 "
                             "samples and voice 2 for 3072 samples.")
    args = parser.parse_args()
    try:
        paths = [Path(path) for path in mx_files.expand_patterns(args.files)]
        voice_paths = {path.resolve(): path for path in paths if path.suffix.upper() == ".MXD"}
        voices = dict(args.voice)
        if voices.keys() - voice_paths or len(voices) != len(args.voice):
            raise ValueError("each --voice must name a different input .MXD file")
        files = [(path, mx_files.read_file(path)) for path in paths]
        image = tape_files.write_image(args.image, files,
                                       {voice_paths[path]: voice for path, voice in voices.items()})
        output.write_file(args.image, image, args.replace)
    except (OSError, ValueError) as error:
        sys.exit(f"Error: {error}")
    print(f"{args.image}: {len(files)} files")
    if args.image.suffix.lower() == ".cdt":
        for path, contents in files:
            if path.suffix.upper() == ".MXS" and mx_files.song_bytes(contents) > mx_files.SONG_BYTES_MAX:
                print(f"Warning: {path.name} exceeds AmDrum MX's {mx_files.SONG_BYTES_MAX}-byte song limit.")


if __name__ == "__main__":
    main()
