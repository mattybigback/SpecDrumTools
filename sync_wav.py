"""Write a song's SYNCRO pulses, as SpecDrum MX sends them on MIC, to a WAV file."""
import io
import sys
import wave
from argparse import ArgumentParser, ArgumentTypeError
from pathlib import Path

from lib import mx_files, output, tape_files

CLOCK_48K, CLOCK_128K = 3_500_000, 3_546_900     # T-states a second
PASS_T_STATES = 1381                            # SpecDrum MX's sequencer runs once a pass
PULSE_PASSES = 2                                # the pass before a division, and its own
FOLLOWER_MINIMUM_PASSES = 7                     # a 48K following MX drops closer pulses
PASSES_PER_MINUTE = 150000                      # BPM = 150000 / (stored passes x divisions per beat)
TEMPO_MINIMUM_BPM, TEMPO_MAXIMUM_BPM = 1, 999
SAMPLE_RATE = 44100
PULSE_LEVEL = 30000                             # of 32767
WAV_DATA_MAXIMUM_BYTES = 0xFFFFFFFF - 36


def stored_passes_for_bpm(bpm, divisions_per_beat):
    """The tempo MX stores for a typed BPM, rounded halves up."""
    divisor = bpm * divisions_per_beat
    return min((2 * PASSES_PER_MINUTE + divisor) // (2 * divisor), 0xFFFF)


def song_timing(contents):
    """(stored passes, divisions per beat, divisions played) of an .MXS file's contents."""
    address = int.from_bytes(contents[1:3], "little")
    song = contents[mx_files.SONG_HEADER_BYTES:]

    def word(offset):
        return int.from_bytes(song[offset:offset + 2], "little")

    try:
        passes, divisions_per_beat, pattern_count = word(2), song[4], song[5]
        step = word(0) - address + 3 * pattern_count
        division_count = 0
        while song[step]:
            position = word(step + 1) - address
            if position < 0:
                raise ValueError("damaged song data")
            length = 0
            while not song[position + length] & 0x80:
                length += 1
            division_count += song[step] * length
            step += 3
    except IndexError as error:
        raise ValueError("damaged song data") from error
    if not divisions_per_beat:
        raise ValueError("damaged song data")
    return passes, divisions_per_beat, division_count


def sync_wav(division_count, stored_passes, clock=CLOCK_48K):
    """The WAV file's bytes: one pulse a division, the first at the very start."""
    passes = stored_passes + 1                  # length as played
    if passes <= PULSE_PASSES:
        raise ValueError("the tempo is too fast: the pulses would run together")

    def sample_at(pass_number):
        # From the start each time, so that rounding doesn't build up
        return (2 * pass_number * PASS_T_STATES * SAMPLE_RATE + clock) // (2 * clock)

    # A pulse leads its division by a pass, so the last division ends a pass later
    sample_count = sample_at(division_count * passes + 1)
    if sample_count * 2 > WAV_DATA_MAXIMUM_BYTES:
        raise ValueError("the song is too long for a WAV file")
    samples = bytearray(sample_count * 2)
    level = PULSE_LEVEL.to_bytes(2, "little", signed=True)
    for division in range(division_count):
        start = sample_at(division * passes)
        end = sample_at(division * passes + PULSE_PASSES)
        samples[start * 2:end * 2] = level * (end - start)

    image = io.BytesIO()
    with wave.open(image, "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(SAMPLE_RATE)
        wav.writeframes(samples)
    return image.getvalue()


def read_songs(path):
    """(default output name, .MXS contents) of each song in a file, and damage reports."""
    if path.suffix.upper() == ".MXS":
        return [(path.stem, mx_files.read_file(path))], []
    if path.suffix.lower() not in (".tzx", ".cdt"):
        raise ValueError(f"{path}: expected a .MXS, .tzx or .cdt file")
    files, problems = tape_files.read_image(path, songs_only=True)
    names = tape_files.output_names(files, path.stem, path.suffix.lower() == ".tzx")
    return [(Path(name).stem, item.contents) for name, item in zip(names, files)], problems


def choose_song(songs, wanted):
    """The song named or numbered ``wanted``, which may be None if there is only one."""
    names = [mx_files.song_name(contents) for _, contents in songs]
    listing = "".join(f"\n  {number}: {name}" for number, name in enumerate(names, 1))
    if wanted is None:
        if len(songs) == 1:
            return songs[0]
        raise ValueError(f"choose a song with --song NAME or NUMBER:{listing}")
    matches = [song for song, name in zip(songs, names) if name.upper() == wanted.upper()]
    if not matches and wanted.isdecimal() and 1 <= int(wanted) <= len(songs):
        matches = [songs[int(wanted) - 1]]
    if len(matches) != 1:
        problem = "more than one song is called" if matches else "there is no song"
        raise ValueError(f"{problem} {wanted!r}:{listing}")
    return matches[0]


def tempo(text):
    if not text.isdecimal() or not TEMPO_MINIMUM_BPM <= int(text) <= TEMPO_MAXIMUM_BPM:
        raise ArgumentTypeError(f"the tempo is a whole number of BPM, "
                                f"{TEMPO_MINIMUM_BPM} to {TEMPO_MAXIMUM_BPM}")
    return int(text)


def main():
    parser = ArgumentParser(description="Write a song's SYNCRO pulses to a WAV file")
    parser.add_argument("song_file", type=Path, help=".MXS song, or .tzx or .cdt tape")
    parser.add_argument("--song", help="Name or number of the song on a tape that has several")
    parser.add_argument("--tempo", type=tempo, metavar="BPM",
                        help=f"{TEMPO_MINIMUM_BPM} to {TEMPO_MAXIMUM_BPM} (default the song's)")
    parser.add_argument("--128k", dest="clock", action="store_const",
                        const=CLOCK_128K, default=CLOCK_48K,
                        help="Time the pulses as a 128K sends them (default 48K)")
    parser.add_argument("-o", "--output", type=Path,
                        help="Output WAV file (default named after the song, here)")
    parser.add_argument("--replace", action="store_true", help="Replace an existing file")
    args = parser.parse_args()
    try:
        songs, problems = read_songs(args.song_file)
        for problem in problems:
            print(f"Warning: {args.song_file}: {problem}", file=sys.stderr)
        if not songs:
            raise ValueError(f"{args.song_file}: no songs found")
        default_name, contents = choose_song(songs, args.song)
        stored_passes, divisions_per_beat, division_count = song_timing(contents)
        if not division_count:
            raise ValueError("the song has no steps to play")
        if args.tempo is not None:
            stored_passes = stored_passes_for_bpm(args.tempo, divisions_per_beat)
        image = sync_wav(division_count, stored_passes, args.clock)
        path = args.output or Path(default_name + ".wav")
        output.write_file(path, image, args.replace)
    except (OSError, ValueError) as error:
        sys.exit(f"Error: {error}")

    if (stored_passes + 1) * CLOCK_48K < FOLLOWER_MINIMUM_PASSES * args.clock:
        print("Warning: these pulses are too close together for SpecDrum MX to follow them all",
              file=sys.stderr)
    bpm = args.tempo
    if bpm is None:
        divisor = max(stored_passes, 1) * divisions_per_beat
        bpm = (2 * PASSES_PER_MINUTE + divisor) // (2 * divisor)
    seconds = (len(image) - 44) / 2 / SAMPLE_RATE
    print(f"{path}: {mx_files.song_name(contents)}, {bpm} BPM, "
          f"{division_count} pulses, {seconds:.1f} seconds")


if __name__ == "__main__":
    main()
