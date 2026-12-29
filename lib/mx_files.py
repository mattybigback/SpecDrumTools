"""The files SpecDrum MX and AmDrum MX open: .MXS songs, .MXK kits and .MXD drums."""
from pathlib import Path

SONG_HEADER_BYTES = 10
SONG_MARK, KIT_MARK, DRUM_MARK = b" ", b"c", b"d"
SONG_BYTES_MIN = 7                      # its header and the end of an empty song list
SONG_BYTES_MAX = 2048                   # the longest a 48K or a 464 has room for
DRUM_NAME_LENGTH = 7
KIT_BYTES = 57 + 21504
DRUM_HEADER_BYTES = 10
DRUM_SAMPLE_BYTES = (2048, 3072)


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
    name_block = "".join(name.ljust(DRUM_NAME_LENGTH) for name in names).encode("ascii")
    contents = KIT_MARK + name_block + audio
    if not _kit_is_valid(contents):
        raise ValueError("a kit is eight names of up to 7 characters and 21504 bytes of audio")
    return contents


def _kit_is_valid(contents):
    return len(contents) == KIT_BYTES and contents[:1] == KIT_MARK


def _drum_is_valid(contents):
    sample_bytes = len(contents) - DRUM_HEADER_BYTES
    return (contents[:1] == DRUM_MARK and sample_bytes in DRUM_SAMPLE_BYTES
            and int.from_bytes(contents[8:10], "little") == sample_bytes)


FILE_KINDS = {".MXS": ("song", song_is_valid),
              ".MXK": ("kit", _kit_is_valid),
              ".MXD": ("drum", _drum_is_valid)}


def read_file(path):
    """The contents of a file AmDrum MX can open. Raises ValueError for any other."""
    kind = FILE_KINDS.get(Path(path).suffix.upper())
    if kind is None:
        raise ValueError(f"{path} is not a {', '.join(FILE_KINDS)} file")
    contents = Path(path).read_bytes()
    description, is_valid = kind
    if not is_valid(contents):
        raise ValueError(f"{path} is damaged, or not a {description}")
    return contents


def file_stem(name):
    """A name as both machines' discs take it: up to 8 letters, digits and hyphens."""
    return "".join(character for character in name.upper()
                   if character.isascii() and (character.isalnum() or character == "-"))[:8]
