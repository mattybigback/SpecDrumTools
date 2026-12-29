"""Move loose MX songs, kits and drums between Spectrum and CPC tape images."""
from typing import NamedTuple

from lib import cpc_tape, mx_files, tzx


class TapeFile(NamedTuple):
    name: str
    extension: str
    contents: bytes


def spectrum_files(blocks, songs_only=False):
    """Identify MX files in the Spectrum blocks and report damaged pairs."""
    files, problems = [], []
    consumed = -1
    for index, block in enumerate(blocks):
        if index == consumed:
            continue
        header = block.contents
        if block.flag == 0xFF and mx_files.is_song_header(header):
            extension, name = ".MXS", mx_files.song_name(header)
        elif songs_only or block.flag != 0x00:
            continue
        elif len(header) == mx_files.KIT_HEADER_BYTES and header.startswith(mx_files.KIT_MARK):
            extension, name = ".MXK", ""
        elif len(header) == 8 and header[0] in mx_files.VOICE_SAMPLE_BYTES:
            extension, name = ".MXD", header[1:].decode("latin-1").strip()
        else:
            continue

        try:
            following = blocks[index + 1] if index + 1 < len(blocks) else None
            if not (block.intact and following and following.flag == 0xFF and following.intact):
                raise ValueError("missing data or bad tape checksum")
            contents = header + following.contents
            if extension == ".MXD":
                if len(following.contents) != mx_files.VOICE_SAMPLE_BYTES[header[0]]:
                    raise ValueError("voice audio length does not match its tape group")
                contents = mx_files.drum_file(header[1:], following.contents)
            mx_files.validate_file(extension, contents)
            consumed = index + 1
            item = TapeFile(name, extension, contents)
            if item not in files:
                files.append(item)
        except ValueError as error:
            description = mx_files.FILE_KINDS[extension][0]
            problems.append(f"the {description} {name or '(unnamed)'} is damaged ({error})")
    return files, problems


def _cpc_songs(contents, name):
    """A CPC song file can contain a sequence of songs saved as a dump."""
    offset = 0
    while offset < len(contents):
        start = offset
        song = _song_prefix(contents[start:])
        if not song:
            raise ValueError("damaged or invalid song")
        offset += len(song)
        yield TapeFile(name if start == 0 and offset == len(contents) else mx_files.song_name(song),
                       ".MXS", song)


def _song_prefix(contents):
    header_end = mx_files.SONG_HEADER_BYTES
    end = header_end + mx_files.song_bytes(contents[:header_end])
    song = contents[:end]
    return song if mx_files.song_is_valid(song) else b""


def cpc_files(image, songs_only=False):
    """Read loose MX payloads from CPC firmware files."""
    files, problems = [], []
    marks = {mx_files.SONG_MARK: ".MXS", mx_files.KIT_MARK: ".MXK", mx_files.DRUM_MARK: ".MXD"}
    for name, contents in cpc_tape.read_files(image):
        stem, dot, suffix = name.rpartition(".")
        named_type = (dot + suffix).upper()
        if named_type not in mx_files.FILE_KINDS:
            stem = name
        # The CPC loads by contents. Require a recognizable name or a valid
        # MX payload to avoid treating unrelated binary files as damaged MX files.
        marked_type = marks.get(contents[:1])
        extension = named_type
        if marked_type == ".MXS" and _song_prefix(contents):
            extension = marked_type
        elif marked_type and mx_files.FILE_KINDS[marked_type][1](contents):
            extension = marked_type
        if extension not in mx_files.FILE_KINDS or (songs_only and extension != ".MXS"):
            continue
        try:
            if extension == ".MXS":
                for song in _cpc_songs(contents, stem):
                    if song not in files:
                        files.append(song)
            else:
                mx_files.validate_file(extension, contents)
                item = TapeFile(stem, extension, contents)
                if item not in files:
                    files.append(item)
        except ValueError as error:
            problems.append(f"{name}: {error}")
    return files, problems


def read_image(path, songs_only=False):
    extension = tape_extension(path)
    image = path.read_bytes()
    if extension == ".cdt":
        return cpc_files(image, songs_only)
    return spectrum_files(tzx.read_blocks(image), songs_only)


def tape_extension(path):
    extension = path.suffix.lower()
    if extension not in (".tzx", ".cdt"):
        raise ValueError(f"{path}: expected a .tzx or .cdt tape image")
    return extension


def output_names(files, tape_stem, spectrum):
    """Give each entry a unique 8.3 name, preserving CPC tape filenames."""
    names = set()
    song_count = sum(item.extension == ".MXS" for item in files)
    for item in files:
        fallback = mx_files.FILE_KINDS[item.extension][0].upper()
        wanted = item.name
        if spectrum and ((item.extension == ".MXS" and song_count == 1) or not wanted):
            wanted = tape_stem
        stem = mx_files.file_stem(wanted) or fallback
        name = stem + item.extension
        copy_number = 1
        while name in names:
            copy_number += 1
            number = str(copy_number)
            name = stem[:8 - len(number)] + number + item.extension
        names.add(name)
        yield name


def _spectrum_blocks(extension, contents, voice):
    if extension == ".MXS":
        header_size, header_flag = mx_files.SONG_HEADER_BYTES, 0xFF
    elif extension == ".MXK":
        header_size, header_flag = mx_files.KIT_HEADER_BYTES, 0x00
    else:
        samples = contents[mx_files.DRUM_HEADER_BYTES:]
        group = (mx_files.VOICE_GROUPS[voice - 1] if voice is not None
                 else next(group for group, size in mx_files.VOICE_SAMPLE_BYTES.items()
                           if size == len(samples)))
        if len(samples) != mx_files.VOICE_SAMPLE_BYTES[group]:
            raise ValueError(f"this {len(samples)}-sample drum does not fit voice {voice}")
        header = bytes([group]) + contents[1:1 + mx_files.DRUM_NAME_LENGTH]
        return tzx.spectrum_block(0x00, header) + tzx.spectrum_block(0xFF, samples)
    return (tzx.spectrum_block(header_flag, contents[:header_size])
            + tzx.spectrum_block(0xFF, contents[header_size:]))


def write_image(path, files, voices=None):
    """Build the image for (host path, MX payload) pairs."""
    extension = tape_extension(path)
    voices = voices or {}
    if extension == ".tzx":
        blocks = [tzx.SPECTRUM_HEADER]
        for source, contents in files:
            try:
                blocks.append(_spectrum_blocks(source.suffix.upper(), contents, voices.get(source)))
            except ValueError as error:
                raise ValueError(f"{source}: {error}") from error
        return b"".join(blocks)

    if voices:
        raise ValueError("--voice applies to Spectrum TZX drums")
    named = []
    for source, contents in files:
        suffix = source.suffix.upper()
        stem = mx_files.file_stem(source.stem) or mx_files.FILE_KINDS[suffix][0].upper()
        name = stem + suffix
        if any(existing == name for existing, _ in named):
            raise ValueError(f"more than one input would be named {name} on the tape")
        named.append((name, contents))
    return cpc_tape.write_files(named)
