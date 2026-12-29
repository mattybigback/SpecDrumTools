""" One program for all the SpecDrum tools: the entry point of the released binaries """
import runpy
import sys

# Command: (module it runs, what it does)
COMMANDS = {"build-kit": ("build_kit", "Build a kit tape or .MXK from drum recordings"),
            "process-kit": ("process_kit", "Process drum recordings without making a tape"),
            "process-audio": ("audio_processor", "Process one recording"),
            "make-names": ("make_drum_names", "Make a drum name file"),
            "make-tzx": ("tzx_builder", "Make a tape from raw audio"),
            "check-clips": ("clip_detector", "Check an audio block for clipping"),
            "extract-songs": ("extract_songs", "Save the songs on a tape as .MXS files"),
            "add-to-disc": ("add_to_disc", "Add songs, kits and drums to an Amstrad disc image"),
            "amdrum": ("XORFile", "Convert an audio block for the AmDrum")}


def usage():
    lines = ["usage: specdrum-tools <command> [options]", "", "commands:"]
    lines += [f"  {command:15}{description}" for command, (_, description) in COMMANDS.items()]
    lines += ["", "specdrum-tools <command> --help lists a command's options."]
    return "\n".join(lines)


def main():
    if len(sys.argv) < 2 or sys.argv[1] in ("-h", "--help"):
        print(usage())
        return
    command = sys.argv[1]
    if command not in COMMANDS:
        sys.exit(f"Error: unknown command '{command}'\n\n{usage()}")
    # The tool reads its own arguments, and names itself after the first one
    sys.argv = [f"specdrum-tools {command}", *sys.argv[2:]]
    runpy.run_module(COMMANDS[command][0], run_name="__main__")


if __name__ == "__main__":
    main()
