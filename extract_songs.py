"""Save songs from TZX or CDT as loose .MXS files."""
import sys
from argparse import ArgumentParser
from pathlib import Path

from lib import mx_files, output, tape_files


def tape_songs(blocks):
    """
    The .MXS contents of each song in a tape's blocks, leaving out repeats, and
    a message for each song that is damaged.
    """
    files, problems = tape_files.spectrum_files(blocks, songs_only=True)
    return [item.contents for item in files], problems


def song_file_names(tape_stem, songs):
    """
    A file name for each song. The only song on a tape is named after the
    tape, and others by their own names.
    """
    files = [tape_files.TapeFile(mx_files.song_name(song), ".MXS", song) for song in songs]
    return list(tape_files.output_names(files, tape_stem, spectrum=True))


def extract(songs_only):
    description = ("Save the songs from TZX or CDT as .MXS files" if songs_only
                   else "Save songs, kits and drums from TZX or CDT as MX files")
    parser = ArgumentParser(description=description)
    parser.add_argument("tapes", nargs="+", type=Path, metavar="tape", help="TZX or CDT file")
    parser.add_argument("-o", "--output", type=Path, default=Path("."),
                        help="Output folder (default the current one)")
    parser.add_argument("--replace", action="store_true",
                        help="Replace files that are already there")
    args = parser.parse_args()
    failed = False
    written = set()
    for tape in args.tapes:
        try:
            files, problems = tape_files.read_image(tape, songs_only)
            if not files and not problems:
                problems = ["no songs found" if songs_only else "no songs, kits or drums found"]
            args.output.mkdir(parents=True, exist_ok=True)
            names = tape_files.output_names(files, tape.stem, tape.suffix.lower() == ".tzx")
            for name, item in zip(names, files):
                path = args.output / name
                if name in written:
                    problems.append(f"{path} is a file from another of these tapes")
                    continue
                try:
                    output.write_file(path, item.contents, args.replace)
                except (OSError, ValueError) as error:
                    problems.append(str(error))
                    continue
                written.add(name)
                if item.extension == ".MXS":
                    length = mx_files.song_bytes(item.contents)
                    print(f"{path}: {mx_files.song_name(item.contents)}, {length} bytes")
                else:
                    print(f"{path}: {len(item.contents)} bytes")
        except (OSError, ValueError) as error:
            problems = [str(error)]
        for problem in problems:
            print(f"Error: {tape}: {problem}", file=sys.stderr)
            failed = True
    sys.exit(1 if failed else 0)


def main():
    extract(songs_only=True)


if __name__ == "__main__":
    main()
