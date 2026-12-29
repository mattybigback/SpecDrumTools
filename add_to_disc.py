""" Adds SpecDrum MX's song, kit and drum files to an Amstrad CPC disc image, for AmDrum MX """
import glob
import os
import sys
from argparse import ArgumentParser
from pathlib import Path

from lib import cpc_disc, mx_files


def expand_patterns(paths):
    """The paths, with any that Windows left as a pattern (*.MXS) expanded."""
    expanded = []
    for path in paths:
        matches = [] if os.path.exists(path) else sorted(glob.glob(path))
        expanded += matches or [path]
    return expanded


def disc_file_name(path):
    """The name a file gets on the disc."""
    path = Path(path)
    stem = mx_files.file_stem(path.stem)
    if not stem:
        raise ValueError(f"{path}: the name has no letters or digits to use on the disc")
    return stem + path.suffix.upper()


def add_files(disc, paths, replace=False):
    """
    Adds the files to a cpc_disc.Disc with AMSDOS headers. Returns (path, name
    on the disc, contents) for each.
    """
    added = []
    for path in paths:
        contents = mx_files.read_file(path)
        name = disc_file_name(path)
        same_name = [other for other, other_name, _ in added if other_name == name]
        if same_name:
            raise ValueError(f"{same_name[0]} and {path} would both be {name} on the disc")
        if replace:
            disc.delete_file(name)
        elif disc.has_file(name):
            raise ValueError(f"{name} is already on the disc (--replace overwrites it)")
        disc.add_file(name, cpc_disc.amsdos_binary(name, contents))
        added.append((path, name, contents))
    return added


def write_image(path, image):
    """Writes the whole image beside ``path`` first, so a failure can't damage the disc."""
    path = Path(path).resolve()         # a link keeps pointing at the disc
    unfinished = path.with_name(path.name + ".part")
    try:
        unfinished.write_bytes(image)
        os.replace(unfinished, path)
    finally:
        unfinished.unlink(missing_ok=True)


def main():
    parser = ArgumentParser(description="Adds .MXS, .MXK and .MXD files to an Amstrad disc image")
    parser.add_argument("disc", help="DSK disc image")
    parser.add_argument("files", nargs="+", metavar="file", help="Song, kit or drum file")
    parser.add_argument("--create", action="store_true", help="Make the disc image, blank, first")
    parser.add_argument("--replace", action="store_true",
                        help="Replace files of the same name on the disc")
    args = parser.parse_args()
    try:
        if args.create and os.path.exists(args.disc):
            raise ValueError(f"{args.disc} already exists: leave out --create to add to it")
        if not args.create and not os.path.exists(args.disc):
            raise ValueError(f"{args.disc} doesn't exist: --create makes it")
        disc = cpc_disc.Disc(cpc_disc.blank_image() if args.create
                             else Path(args.disc).read_bytes())
        added = add_files(disc, expand_patterns(args.files), args.replace)
        write_image(args.disc, disc.image)
    except (OSError, ValueError) as error:
        sys.exit(f"Error: {error}\nNothing was changed.")
    for path, name, contents in added:
        print(f"{path}: added as {name}")
        if name.endswith(".MXS") and mx_files.song_bytes(contents) > mx_files.SONG_BYTES_MAX:
            print(f"Warning: {name} is {mx_files.song_bytes(contents)} bytes. "
                  f"AmDrum MX loads songs of up to {mx_files.SONG_BYTES_MAX}.")
    print(f"{args.disc}: {disc.free_bytes() // 1024}K free")


if __name__ == "__main__":
    main()
