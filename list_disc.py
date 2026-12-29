"""List the MX files in an Amstrad disc image."""
from argparse import ArgumentParser
from pathlib import Path
import sys

from lib import cpc_disc, mx_files


def mx_names(disc):
    return [name for name in disc.file_names() if Path(name).suffix.upper() in mx_files.FILE_KINDS]


def main():
    parser = ArgumentParser(description="List the songs, kits and drums on an Amstrad DSK")
    parser.add_argument("disc", type=Path, help="DSK disc image")
    args = parser.parse_args()
    try:
        disc = cpc_disc.Disc(args.disc.read_bytes())
        for name in mx_names(disc):
            print(name)
    except (OSError, ValueError) as error:
        sys.exit(f"Error: {error}")


if __name__ == "__main__":
    main()
