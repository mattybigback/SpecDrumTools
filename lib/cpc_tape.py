"""Unprotected binary files in CPC firmware recordings inside a CDT."""
from binascii import crc_hqx
import struct
from typing import NamedTuple

from lib import tzx


BINARY_FILE_TYPE = 2
FILE_BLOCK_BYTES = 2048
SEGMENT_BYTES = 256
HEADER_SYNC, DATA_SYNC = 0x2C, 0x16
TRAILER = b"\xff" * 4
FILE_HEADER = struct.Struct("<16sBBBHHBHH")
ZERO_BIT_PULSE = 583             # 2,000 baud, in T-states of 3.5 MHz
ONE_BIT_PULSE = 2 * ZERO_BIT_PULSE
LEADER_PULSES = 4096
MOTOR_START_MS, HEADER_PAUSE_MS, DATA_PAUSE_MS = 2000, 15, 2000
LOAD_ADDRESS = 0x4000


class Header(NamedTuple):
    name: bytes
    block_number: int
    last_block: int
    file_type: int
    block_length: int
    load_address: int
    first_block: int
    file_length: int
    entry_address: int


def segment_crc(segment):
    return crc_hqx(segment, 0xFFFF) ^ 0xFFFF


def _record(sync, contents, pause_ms):
    recorded = bytearray([sync])
    for offset in range(0, len(contents), SEGMENT_BYTES):
        segment = contents[offset:offset + SEGMENT_BYTES].ljust(SEGMENT_BYTES, b"\0")
        recorded += segment + segment_crc(segment).to_bytes(2, "big")
    recorded += TRAILER
    return (struct.pack("<BHHHHHHBH", tzx.TURBO_SPEED, ONE_BIT_PULSE, ZERO_BIT_PULSE,
                        ZERO_BIT_PULSE, ZERO_BIT_PULSE, ONE_BIT_PULSE, LEADER_PULSES,
                        8, pause_ms) + len(recorded).to_bytes(3, "little") + recorded)


def write_files(files):
    """Build a CDT from (name, payload) pairs for AmDrum MX."""
    image = bytearray(tzx.CPC_HEADER)
    for name, contents in files:
        name_bytes = name.encode("ascii")
        if not 0 < len(name_bytes) <= 16 or not 0 < len(contents) <= 0x10000 - LOAD_ADDRESS:
            raise ValueError(f"{name}: the name or file is too long or empty for CPC tape")
        image += struct.pack("<BH", tzx.PAUSE, MOTOR_START_MS)
        for offset in range(0, len(contents), FILE_BLOCK_BYTES):
            block = contents[offset:offset + FILE_BLOCK_BYTES]
            header = FILE_HEADER.pack(name_bytes, offset // FILE_BLOCK_BYTES + 1,
                                      0xFF if offset + len(block) == len(contents) else 0,
                                      BINARY_FILE_TYPE, len(block), LOAD_ADDRESS + offset,
                                      0xFF if offset == 0 else 0, len(contents), 0)
            image += _record(HEADER_SYNC, header, HEADER_PAUSE_MS)
            image += _record(DATA_SYNC, block, DATA_PAUSE_MS)
    return bytes(image)


def _record_contents(record, size, sync):
    segment_span = SEGMENT_BYTES + 2
    segments = (size + SEGMENT_BYTES - 1) // SEGMENT_BYTES
    if (len(record) != 1 + segments * segment_span + len(TRAILER)
            or record[0] != sync or not record.endswith(TRAILER)):
        raise ValueError("invalid CPC tape record")
    contents = bytearray()
    for offset in range(1, 1 + segments * segment_span, segment_span):
        checksum_offset = offset + SEGMENT_BYTES
        segment = record[offset:checksum_offset]
        checksum = int.from_bytes(record[checksum_offset:checksum_offset + 2], "big")
        if segment_crc(segment) != checksum:
            raise ValueError("bad CRC in CPC tape record")
        contents += segment
    return bytes(contents[:size])


def read_files(image):
    """Yield (name, payload) pairs for complete unprotected CPC binary files."""
    records = (raw for block_id, raw in tzx.data_blocks(image)
               if block_id != tzx.STANDARD_SPEED and raw and raw[0] in (HEADER_SYNC, DATA_SYNC))
    first_header = None
    contents = bytearray()
    block_number = 0
    for raw_header in records:
        header = Header(*FILE_HEADER.unpack(
            _record_contents(raw_header, FILE_HEADER.size, HEADER_SYNC)))
        name = header.name.rstrip(b"\0 ").decode("latin-1")
        if first_header is None:
            if not header.first_block or header.block_number != 1:
                raise ValueError(f"{name}: first CPC tape block is missing")
            first_header = header
        elif (header.first_block or header.name != first_header.name
              or header.file_type != first_header.file_type
              or header.block_number != block_number + 1):
            raise ValueError(f"{name}: CPC tape blocks are out of order")
        block_number = header.block_number
        if not 0 < header.block_length <= FILE_BLOCK_BYTES:
            raise ValueError(f"{name}: invalid CPC tape block length")
        raw_data = next(records, None)
        if raw_data is None:
            raise ValueError(f"{name}: data block is missing")
        contents += _record_contents(raw_data, header.block_length, DATA_SYNC)
        if header.last_block:
            if first_header.file_length and len(contents) != first_header.file_length:
                raise ValueError(f"{name}: CPC tape file length does not match its header")
            if header.file_type == BINARY_FILE_TYPE:
                yield name, bytes(contents)
            contents.clear()
            first_header = None
    if first_header is not None:
        raise ValueError("last CPC tape block is missing")
