"""Reads the data blocks of a TZX tape image."""
from functools import reduce
from operator import xor
from typing import NamedTuple

SIGNATURE = b"ZXTape!\x1a"
HEADER_BYTES = 10

# Blocks that hold a byte string: {ID: (offset of its length, bytes in that
# length, offset of the string)}, from the byte after the ID
DATA_BLOCKS = {0x10: (2, 2, 4),         # standard speed
               0x11: (15, 3, 18),       # turbo speed
               0x14: (7, 3, 10)}        # pure data

# The rest: {ID: (offset of the length, bytes in it, bytes for each one
# counted, other bytes in the block)}, or the size alone if it is fixed
OTHER_BLOCKS = {0x12: 4,                # pure tone
                0x13: (0, 1, 2, 1),     # pulse sequence
                0x15: (5, 3, 1, 8),     # direct recording
                0x18: (0, 4, 1, 4),     # CSW recording
                0x19: (0, 4, 1, 4),     # generalized data
                0x20: 2,                # pause
                0x21: (0, 1, 1, 1),     # group start
                0x22: 0,                # group end
                0x23: 2,                # jump
                0x24: 2,                # loop start
                0x25: 0,                # loop end
                0x26: (0, 2, 2, 2),     # call sequence
                0x27: 0,                # return
                0x28: (0, 2, 1, 2),     # select
                0x2A: 4,                # stop on a 48K
                0x2B: 5,                # signal level
                0x30: (0, 1, 1, 1),     # text
                0x31: (1, 1, 1, 2),     # message
                0x32: (0, 2, 1, 2),     # archive information
                0x33: (0, 1, 3, 1),     # hardware type
                0x35: (16, 4, 1, 20),   # custom information
                0x5A: 9}                # where two files were joined


class TapeBlock(NamedTuple):
    """A Spectrum block: flag byte, contents, and whether its checksum is right."""
    flag: int
    contents: bytes
    intact: bool


def read_blocks(data):
    """The TapeBlocks of a TZX file's contents, in order."""
    if data[:len(SIGNATURE)] != SIGNATURE:
        raise ValueError("not a TZX file")
    blocks = []
    position = HEADER_BYTES
    while position < len(data):
        block_id = data[position]
        position += 1

        def number(offset, size, start=position):
            field = data[start + offset:start + offset + size]
            if len(field) != size:
                raise ValueError("the TZX file is cut short")
            return int.from_bytes(field, "little")

        if block_id in DATA_BLOCKS:
            length_offset, length_size, data_offset = DATA_BLOCKS[block_id]
            start = position + data_offset
            position = start + number(length_offset, length_size)
            raw = data[start:position]
            if position <= len(data) and len(raw) >= 2:
                blocks.append(TapeBlock(raw[0], raw[1:-1], reduce(xor, raw) == 0))
        elif block_id in OTHER_BLOCKS:
            size = OTHER_BLOCKS[block_id]
            if isinstance(size, tuple):
                length_offset, length_size, scale, other_bytes = size
                size = number(length_offset, length_size) * scale + other_bytes
            position += size
        else:
            raise ValueError(f"unknown TZX block &{block_id:02X}")
        if position > len(data):
            raise ValueError("the TZX file is cut short")
    return blocks
