""" Saves the songs on SpecDrum tapes (TZX) as SpecDrum MX's .MXS song files """
import sys
from argparse import ArgumentParser
from pathlib import Path

from lib import mx_files, tzx


def tape_songs(blocks):
    """
    The .MXS contents of each song in a tape's blocks, leaving out repeats, and
    a message for each song that is damaged.
    """
    songs, problems = [], []
    for block, following in zip(blocks, [*blocks[1:], None]):
        if not (block.flag == 0xFF and mx_files.is_song_header(block.contents)):
            continue
        contents = block.contents + (following.contents if following else b"")
        if not (block.intact and following and following.flag == 0xFF and following.intact
                and mx_files.song_is_valid(contents)):
            problems.append(f"the song {mx_files.song_name(contents)} is damaged")
        elif contents not in songs:
            songs.append(contents)
    return songs, problems


def song_file_names(tape_stem, songs):
    """
    A file name for each song. The only song on a tape is named after the
    tape, and others by their own names.
    """
    names = []
    for song in songs:
        wanted = tape_stem if len(songs) == 1 else mx_files.song_name(song)
        stem = mx_files.file_stem(wanted) or "SONG"
        name, copy_number = stem, 1
        while name in names:
            copy_number += 1
            name = f"{stem[:8 - len(str(copy_number))]}{copy_number}"
        names.append(name)
    return [f"{name}.MXS" for name in names]


def main():
    parser = ArgumentParser(description="Saves the songs on SpecDrum tapes as .MXS files")
    parser.add_argument("tapes", nargs="+", metavar="tape", help="TZX file")
    parser.add_argument("-o", "--output", default=".",
                        help="Folder for the songs (default the current one)")
    parser.add_argument("--replace", action="store_true",
                        help="Replace song files that are already there")
    args = parser.parse_args()
    folder = Path(args.output)
    failed = False
    written = set()
    for tape in args.tapes:
        try:
            songs, problems = tape_songs(tzx.read_blocks(Path(tape).read_bytes()))
            if not songs and not problems:
                problems = ["no songs found"]
            folder.mkdir(parents=True, exist_ok=True)
            for name, song in zip(song_file_names(Path(tape).stem, songs), songs):
                if name in written:
                    problems.append(f"{folder / name} is a song from another of these tapes")
                    continue
                try:
                    with open(folder / name, "wb" if args.replace else "xb") as song_file:
                        song_file.write(song)
                except FileExistsError:
                    problems.append(f"{folder / name} already exists (--replace overwrites it)")
                    continue
                written.add(name)
                length = mx_files.song_bytes(song)
                print(f"{folder / name}: {mx_files.song_name(song)}, {length} bytes")
        except (OSError, ValueError) as error:
            problems = [str(error)]
        for problem in problems:
            print(f"Error: {tape}: {problem}", file=sys.stderr)
            failed = True
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
