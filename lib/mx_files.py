"""The files SpecDrum MX and AmDrum MX open: .MXS songs, .MXK kits and .MXD drums."""
import glob
from pathlib import Path

SONG_HEADER_BYTES = 10
SONG_MARK, KIT_MARK, DRUM_MARK = b" ", b"c", b"d"
SONG_BYTES_MIN = 7                      # its header and the end of an empty song list
SONG_BYTES_MAX = 2048                   # the longest a 48K or a 464 has room for
DRUM_NAME_LENGTH = 7
KIT_HEADER_BYTES = 1 + 8 * DRUM_NAME_LENGTH
KIT_AUDIO_BYTES = 21504
KIT_BYTES = KIT_HEADER_BYTES + KIT_AUDIO_BYTES
DRUM_HEADER_BYTES = 10
VOICE_SAMPLE_BYTES = {0x81: 2048, 0x82: 3072, 0x83: 2048, 0x84: 3072}
VOICE_GROUPS = (0x81, 0x82, 0x82, 0x82, 0x83, 0x83, 0x84, 0x84)
KIT_VOICE_ORDER = (2, 3, 4, 5, 6, 7, 8, 1)


def is_song_header(contents):
    return len(contents) == SONG_HEADER_BYTES and contents[:1] == SONG_MARK


def song_name(contents):
    """The name inside a song file."""
    return contents[5:SONG_HEADER_BYTES].decode("latin-1").strip()


def song_bytes(contents):
    """The length a song's header gives, without the header."""
    return int.from_bytes(contents[3:5], "little")


def song_is_valid(contents):
    """Whether a song file's header agrees with what follows it."""
    song = contents[SONG_HEADER_BYTES:]
    if (not is_song_header(contents[:SONG_HEADER_BYTES]) or len(song) < SONG_BYTES_MIN
            or len(song) != song_bytes(contents) or song[-1] != 0):
        return False
    address = int.from_bytes(contents[1:3], "little")
    directory = int.from_bytes(song[:2], "little") - address
    return 6 <= directory < len(song)


def kit_file(names, audio):
    """An .MXK's contents, from the names of drums 1 to 8 and the 21504-byte audio block."""
    names = list(names)
    if len(names) != 8 or any(len(name) > DRUM_NAME_LENGTH for name in names):
        raise ValueError("a kit needs eight names of up to 7 characters")
    name_block = "".join(name.ljust(DRUM_NAME_LENGTH) for name in names).encode("ascii")
    contents = KIT_MARK + name_block + audio
    if not _kit_is_valid(contents):
        raise ValueError("a kit is eight names of up to 7 characters and 21504 bytes of audio")
    return contents


def _kit_is_valid(contents):
    return len(contents) == KIT_BYTES and contents[:1] == KIT_MARK


def _drum_is_valid(contents):
    sample_bytes = len(contents) - DRUM_HEADER_BYTES
    return (contents[:1] == DRUM_MARK and sample_bytes in VOICE_SAMPLE_BYTES.values()
            and int.from_bytes(contents[8:10], "little") == sample_bytes)


def drum_file(name, samples):
    """Make an .MXD from a drum's seven name bytes and signed sample bytes."""
    if len(name) != DRUM_NAME_LENGTH or len(samples) not in VOICE_SAMPLE_BYTES.values():
        raise ValueError("a drum needs seven name bytes and 2048 or 3072 samples")
    return DRUM_MARK + name + len(samples).to_bytes(2, "little") + samples


def kit_drums(contents):
    """Return (name bytes, sample bytes) for each drum, in slot order."""
    validate_file(".MXK", contents)
    drums = {}
    offset = KIT_HEADER_BYTES
    for number in KIT_VOICE_ORDER:
        name_offset = 1 + (number - 1) * DRUM_NAME_LENGTH
        name = contents[name_offset:name_offset + DRUM_NAME_LENGTH]
        end = offset + VOICE_SAMPLE_BYTES[VOICE_GROUPS[number - 1]]
        drums[number] = (name, contents[offset:end])
        offset = end
    return [drums[number] for number in range(1, 9)]


FILE_KINDS = {".MXS": ("song", song_is_valid),
              ".MXK": ("kit", _kit_is_valid),
              ".MXD": ("drum", _drum_is_valid)}


def validate_file(extension, contents):
    """Raise ValueError if these bytes do not match the MX file type."""
    kind = FILE_KINDS.get(extension.upper())
    if kind is None:
        raise ValueError(f"expected a {', '.join(FILE_KINDS)} file")
    description, is_valid = kind
    if not is_valid(contents):
        raise ValueError(f"damaged or invalid {description}")


def read_file(path):
    """The contents of a file AmDrum MX can open. Raises ValueError for any other."""
    path = Path(path)
    contents = path.read_bytes()
    try:
        validate_file(path.suffix, contents)
    except ValueError as error:
        raise ValueError(f"{path}: {error}") from error
    return contents


def file_stem(name):
    """A name as both machines' discs take it: up to 8 letters, digits and hyphens."""
    return "".join(character for character in name.upper()
                   if character.isascii() and (character.isalnum() or character == "-"))[:8]


def expand_patterns(paths):
    """Expand file arguments such as *.MXS when the shell leaves them alone."""
    expanded = []
    for path in paths:
        matches = [] if Path(path).exists() else sorted(glob.glob(path))
        expanded += matches or [path]
    return expanded
