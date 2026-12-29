"""Save songs, kits and drums from an Amstrad DSK as loose MX files."""
from argparse import ArgumentParser
from pathlib import Path, PureWindowsPath
import sys

from lib import cpc_disc, mx_files, output
from list_disc import mx_names


def main():
    parser = ArgumentParser(description="Extract .MXS, .MXK and .MXD files from a CPC disc")
    parser.add_argument("disc", type=Path, help="DSK disc image")
    parser.add_argument("names", nargs="*", metavar="file", help="Names on disc (default all MX files)")
    parser.add_argument("-o", "--output", type=Path, default=Path("."),
                        help="Output folder (default the current one)")
    parser.add_argument("--replace", action="store_true", help="Replace existing MX files")
    args = parser.parse_args()
    try:
        disc = cpc_disc.Disc(args.disc.read_bytes())
        names = list(dict.fromkeys(name.upper() for name in args.names)) or mx_names(disc)
        if not names:
            raise ValueError("no songs, kits or drums found")
        args.output.mkdir(parents=True, exist_ok=True)
    except (OSError, ValueError) as error:
        sys.exit(f"Error: {error}")

    failed = False
    for name in names:
        try:
            if (any(character in '<>:"/\\|?*' or ord(character) < 32 for character in name)
                    or PureWindowsPath(name).is_reserved()):
                raise ValueError("cannot use this disc filename on the host")
            contents = cpc_disc.amsdos_payload(disc.read_file(name))
            mx_files.validate_file(Path(name).suffix, contents)
            path = args.output / name
            output.write_file(path, contents, args.replace)
            print(f"{path}: {len(contents)} bytes")
        except (OSError, ValueError) as error:
            print(f"Error: {name}: {error}", file=sys.stderr)
            failed = True
    if failed:
        sys.exit(1)


if __name__ == "__main__":
    main()
