""" Makes a tzx_builder name file from the file names of a kit's processed samples """
import os
import sys
from argparse import ArgumentParser

from lib import specdrum


def drum_names(drum_paths):
    """
    The names of drums 1 to 8, from {drum number: file path}. A drum with no
    file is named after its number.
    """
    names = []
    for drum_number in range(1, 9):
        name = str(drum_number)
        if drum_number in drum_paths:
            file_name = specdrum.split_drum_file_name(drum_paths[drum_number])[0]
            # Uppercases, removes special characters and trims to 7 characters
            name = specdrum.format_drum_names(file_name.replace("_", " "), drum_number)
        names.append(name.rstrip())
    return names


def write_name_file(output_path, names):
    with open(output_path, "w", encoding="UTF-8") as name_file:
        name_file.write("".join(f"{name}\n" for name in names))


def main():
    parser = ArgumentParser(description="Makes a drum name file from processed sample names")
    parser.add_argument("sample_dir", help="Folder of processed samples (<name>_1.raw and so on)")
    parser.add_argument("-o", "--output", help="Name file (default names.txt in the sample folder)")
    args = parser.parse_args()
    output_path = args.output or os.path.join(args.sample_dir, "names.txt")

    try:
        drum_paths = specdrum.find_drum_files(args.sample_dir, (".raw",))
        if not drum_paths:
            sys.exit(f"Error: no <name>_1.raw to <name>_8.raw files in {args.sample_dir}")
        names = drum_names(drum_paths)
        write_name_file(output_path, names)
    except (OSError, ValueError) as error:
        sys.exit(f"Error: {error}")
    for drum_number, name in enumerate(names, 1):
        print(f"Drum {drum_number}: {name}")
    print(f"Name file written to {output_path}")


if __name__ == "__main__":
    main()
