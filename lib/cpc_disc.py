"""Amstrad CPC disc images (DSK): the files on them, and AMSDOS's file header.

Reads standard and extended images of AMSDOS's DATA and SYSTEM formats, and
uses side 0's first 40 tracks, as AMSDOS does.
"""
from typing import NamedTuple

TRACKS, SECTORS_A_TRACK, SECTOR_BYTES = 40, 9, 512
SECTOR_SIZE_CODE = 2                    # 128 << 2 = 512
TRACK_HEADER_BYTES = IMAGE_HEADER_BYTES = 256
STANDARD_SIGNATURE, EXTENDED_SIGNATURE = b"MV - CPC", b"EXTENDED"
TRACK_SIGNATURE = b"Track-Info"
DATA_FIRST_SECTOR, SYSTEM_FIRST_SECTOR = 0xC1, 0x41
RESERVED_TRACKS = {DATA_FIRST_SECTOR: 0, SYSTEM_FIRST_SECTOR: 2}
SECTOR_ORDER = (0, 5, 1, 6, 2, 7, 3, 8, 4)      # on the track, as AMSDOS formats
SECTOR_GAP, EMPTY_BYTE = 0x4E, 0xE5

BLOCK_BYTES, RECORD_BYTES = 1024, 128
DIRECTORY_BLOCKS, ENTRY_BYTES = 2, 32
BLOCKS_AN_ENTRY = 16
RECORDS_AN_ENTRY = BLOCKS_AN_ENTRY * BLOCK_BYTES // RECORD_BYTES
FREE_ENTRY = 0xE5

AMSDOS_HEADER_BYTES = 128
BINARY_FILE_TYPE = 2                    # unprotected


class DiscError(ValueError):
    """A disc image that can't be used, or a file that can't go on it."""


class DirectoryEntry(NamedTuple):
    user: int
    name_field: bytes                   # 11 characters, without attribute bits
    blocks: tuple


def name_field(name):
    """"NAME.EXT" as a directory holds it."""
    stem, _, extension = name.upper().partition(".")
    if not 0 < len(stem) <= 8 or len(extension) > 3:
        raise DiscError(f"{name} is not a name of 8 characters and 3")
    return stem.ljust(8).encode("ascii") + extension.ljust(3).encode("ascii")


def amsdos_binary(name, contents):
    """A file as AMSDOS keeps a binary file: a 128-byte header, then its contents."""
    header = bytearray(AMSDOS_HEADER_BYTES)
    header[1:12] = name_field(name)
    header[18] = BINARY_FILE_TYPE
    header[24:26] = len(contents).to_bytes(2, "little")
    header[64:67] = len(contents).to_bytes(3, "little")
    header[67:69] = sum(header[:67]).to_bytes(2, "little")
    return bytes(header) + contents


def blank_image():
    """An empty extended image in the DATA format."""
    track_bytes = TRACK_HEADER_BYTES + SECTORS_A_TRACK * SECTOR_BYTES
    image = bytearray(b"EXTENDED CPC DSK File\r\nDisk-Info\r\n".ljust(IMAGE_HEADER_BYTES, b"\0"))
    image[0x22:0x30] = b"SpecDrum Tools"
    image[0x30:0x32] = TRACKS, 1
    image[0x34:0x34 + TRACKS] = bytes([track_bytes // 256]) * TRACKS
    for track in range(TRACKS):
        header = bytearray(b"Track-Info\r\n".ljust(TRACK_HEADER_BYTES, b"\0"))
        header[0x10] = track
        header[0x14:0x18] = SECTOR_SIZE_CODE, SECTORS_A_TRACK, SECTOR_GAP, EMPTY_BYTE
        for index, sector in enumerate(SECTOR_ORDER):
            start = 0x18 + index * 8
            header[start:start + 4] = track, 0, DATA_FIRST_SECTOR + sector, SECTOR_SIZE_CODE
            header[start + 6:start + 8] = SECTOR_BYTES.to_bytes(2, "little")
        image += header + bytes([EMPTY_BYTE]) * SECTORS_A_TRACK * SECTOR_BYTES
    return bytes(image)


class Disc:
    """A disc image whose files can be read, added and deleted. ``image`` is
    its contents."""

    def __init__(self, image):
        self.image = bytearray(image)
        self._sector_offsets = self._find_sectors()
        self._block_count = len(self._sector_offsets) * SECTOR_BYTES // BLOCK_BYTES

    def _find_sectors(self):
        """Where each sector's data is in the image, in the file system's order."""
        image = self.image
        extended = image.startswith(EXTENDED_SIGNATURE)
        if not extended and not image.startswith(STANDARD_SIGNATURE):
            raise DiscError("not a DSK disc image")
        if len(image) < IMAGE_HEADER_BYTES:
            raise DiscError("the disc image is cut short")
        track_count, side_count = image[0x30], image[0x31]
        if track_count < TRACKS or side_count not in (1, 2):
            raise DiscError(f"the disc doesn't have {TRACKS} tracks")
        tracks = []
        position = IMAGE_HEADER_BYTES
        for index in range(TRACKS * side_count):
            size = (image[0x34 + index] * 256 if extended
                    else int.from_bytes(image[0x32:0x34], "little"))
            if index % side_count == 0:
                tracks.append(self._track_sectors(position, size, index // side_count, extended))
            position += size
        first_sector = min(tracks[0])
        if first_sector not in RESERVED_TRACKS:
            raise DiscError("the disc is not in AMSDOS's DATA or SYSTEM format")
        wanted = range(first_sector, first_sector + SECTORS_A_TRACK)
        if any(sorted(sectors) != list(wanted) for sectors in tracks):
            raise DiscError("the disc's tracks are not all in AMSDOS's format")
        return [sectors[sector] for sectors in tracks[RESERVED_TRACKS[first_sector]:]
                for sector in wanted]

    def _track_sectors(self, position, size, track, extended):
        """{sector ID: where its data is} for the track at ``position``."""
        image = self.image
        if size == 0:
            raise DiscError(f"track {track} is not formatted")
        if position + size > len(image):
            raise DiscError("the disc image is cut short")
        if not image[position:].startswith(TRACK_SIGNATURE):
            raise DiscError(f"track {track} of the disc image is damaged")
        sectors = {}
        sector_count = image[position + 0x15]
        data = position + TRACK_HEADER_BYTES
        if sector_count != SECTORS_A_TRACK:
            raise DiscError(f"track {track} doesn't have {SECTORS_A_TRACK} sectors")
        for index in range(sector_count):
            information = position + 0x18 + index * 8
            stored_bytes = (int.from_bytes(image[information + 6:information + 8], "little")
                            if extended else SECTOR_BYTES)
            if image[information + 3] != SECTOR_SIZE_CODE or stored_bytes != SECTOR_BYTES:
                raise DiscError(f"track {track} doesn't have {SECTOR_BYTES}-byte sectors")
            sectors[image[information + 2]] = data
            data += stored_bytes
        if data > position + size:
            raise DiscError(f"track {track} of the disc image is damaged")
        return sectors

    # ---- blocks ----------------------------------------------------------
    def _block_offsets(self, block):
        sectors_a_block = BLOCK_BYTES // SECTOR_BYTES
        return self._sector_offsets[block * sectors_a_block:(block + 1) * sectors_a_block]

    def _read_block(self, block):
        return b"".join(self.image[offset:offset + SECTOR_BYTES]
                        for offset in self._block_offsets(block))

    def _write_block(self, block, contents):
        for index, offset in enumerate(self._block_offsets(block)):
            self.image[offset:offset + SECTOR_BYTES] = \
                contents[index * SECTOR_BYTES:(index + 1) * SECTOR_BYTES]

    # ---- the directory ---------------------------------------------------
    def _read_directory(self):
        return bytearray(b"".join(self._read_block(block) for block in range(DIRECTORY_BLOCKS)))

    def _write_directory(self, directory):
        for block in range(DIRECTORY_BLOCKS):
            self._write_block(block, directory[block * BLOCK_BYTES:(block + 1) * BLOCK_BYTES])

    @staticmethod
    def _entries(directory):
        """{offset: DirectoryEntry} for the entries in use."""
        entries = {}
        for offset in range(0, len(directory), ENTRY_BYTES):
            entry = directory[offset:offset + ENTRY_BYTES]
            if entry[0] != FREE_ENTRY:
                entries[offset] = DirectoryEntry(
                    entry[0], bytes(character & 0x7F for character in entry[1:12]),
                    tuple(block for block in entry[16:] if block))
        return entries

    def _file_entries(self, directory, name):
        wanted = name_field(name)
        return [offset for offset, entry in self._entries(directory).items()
                if entry.user == 0 and entry.name_field == wanted]

    def _free_blocks(self, directory):
        used = {block for entry in self._entries(directory).values() for block in entry.blocks}
        return [block for block in range(DIRECTORY_BLOCKS, self._block_count) if block not in used]

    # ---- files (user 0's) ------------------------------------------------
    def free_bytes(self):
        return len(self._free_blocks(self._read_directory())) * BLOCK_BYTES

    def has_file(self, name):
        return bool(self._file_entries(self._read_directory(), name))

    def read_file(self, name):
        """A file's bytes, whole 128-byte records, its AMSDOS header included."""
        directory = self._read_directory()
        offsets = self._file_entries(directory, name)
        if not offsets:
            raise DiscError(f"{name} is not on the disc")
        contents = b""
        for offset in sorted(offsets, key=lambda offset: directory[offset + 12]):
            blocks = self._entries(directory)[offset].blocks
            data = b"".join(self._read_block(block) for block in blocks)
            contents += data[:directory[offset + 15] * RECORD_BYTES]
        return contents

    def delete_file(self, name):
        directory = self._read_directory()
        for offset in self._file_entries(directory, name):
            directory[offset] = FREE_ENTRY
        self._write_directory(directory)

    def add_file(self, name, contents):
        """Adds a file as it is. The disc is unchanged if this raises DiscError."""
        if self.has_file(name):
            raise DiscError(f"{name} is already on the disc")
        directory = self._read_directory()
        used_entries = self._entries(directory)
        free_entries = [offset for offset in range(0, len(directory), ENTRY_BYTES)
                        if offset not in used_entries]
        record_count = -(-len(contents) // RECORD_BYTES)
        block_count = -(-len(contents) // BLOCK_BYTES)
        blocks = self._free_blocks(directory)[:block_count]
        entry_count = max(1, -(-block_count // BLOCKS_AN_ENTRY))
        if len(blocks) < block_count:
            raise DiscError(f"no room on the disc for {name}")
        if len(free_entries) < entry_count:
            raise DiscError(f"no room in the disc's directory for {name}")
        for index, block in enumerate(blocks):
            start = index * BLOCK_BYTES
            self._write_block(block, contents[start:start + BLOCK_BYTES].ljust(BLOCK_BYTES, b"\0"))
        for extent, offset in enumerate(free_entries[:entry_count]):
            records = min(record_count - extent * RECORDS_AN_ENTRY, RECORDS_AN_ENTRY)
            first = extent * BLOCKS_AN_ENTRY
            entry = bytes([0]) + name_field(name) + bytes([extent, 0, 0, records])
            entry += bytes(blocks[first:first + BLOCKS_AN_ENTRY]).ljust(BLOCKS_AN_ENTRY, b"\0")
            directory[offset:offset + ENTRY_BYTES] = entry
        self._write_directory(directory)
