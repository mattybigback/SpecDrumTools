# Plan: AmDrum kits as CDT tapes and DSK discs

SpecDrum Tools writes SpecDrum kits as TZX tapes. The `amdrum` command only
scrambles an audio block, and leaves the user to make something loadable out of
it. This plan adds finished output for the Cheetah AmDrum on the Amstrad CPC:

- **CDT**, the tape image CPC emulators and tape players use;
- **Extended DSK**, the usual disc image of CPC emulators, and of the floppy
  emulators fitted to real CPCs.

Of this, `add-to-disc` is built: [MX's own files](#mx-songs-and-kits-for-amdrum-mx)
on a DSK, with the image and AMSDOS header code in `lib/cpc_disc.py`. The
original AmDrum's kits, and CDT, are not.

## The AmDrum kit

Taken from the kit on side B of an original AmDrum cassette image, whose tape
CRCs all check, and from the disc that Cheetah's tape-to-disc program on the
same side writes, which holds the same data, scrambled as AMSDOS scrambles
protected files.

A kit is two files:

| | Names file | Audio file |
|---|---|---|
| Name | `AMKIT` | `#MKIT` |
| File type | `&0F` | `&0B` |
| Length | 57 bytes | 21504 bytes |
| Load address | `&2819` | `&4400` |
| Entry address | `&0005` | `&0005` |

- **Names file:** `c`, then eight names of 7 characters, drums 1 to 8, upper
  case and padded with spaces. It is the SpecDrum names block without its flag
  and checksum bytes.
- **Audio file:** the SpecDrum audio block without its flag and checksum bytes,
  in the same drum order, XORed with a repeating 32-byte key:
  `"  " + &7F + "1986. A Pateman & P Hennig.  "`, starting at the first byte
  of the file. `XORFile.py` uses this key.

So a kit's audio is processed the same way for both machines, at the same
default rate, 20275 Hz, which is also SpecDrum MX's. The original AmDrum
program plays at about 19750 Hz, so such a kit sounds nearly half a semitone
low in it. `--rate 19750` is there for anyone to whom that matters. Levels are
an [open question](#open-questions).

## CDT output

A CDT is a TZX file with another extension, so the
[TZX specification](https://k1.spdns.de/Develop/Projects/zxsp/Info/File%20Formats/TZX%20format.html)
is its specification (the link is a copy of revision 1.20; write that version).
It gives the header, block `&11` (turbo speed data) and block `&20` (pause),
with pulse lengths in T-states of 3.5 MHz. What goes inside the blocks is the
CPC firmware's tape format, from section 8 of the CPC firmware manual (SOFT
968). The details below agree with the original cassette, and a writer built on
them loads in konCePCja.

**Tape layout.** The firmware splits a file into blocks of up to 2048 bytes.
Each block is two records, a header and the data, and each record is one TZX
turbo speed block (ID `&11`):

- the sync byte: `&2C` for a header, `&16` for data;
- the contents in 256-byte segments, the last padded with zeros, each followed
  by its CRC: CCITT, starting at `&FFFF`, inverted, high byte first;
- four bytes of `&FF`.

**Header record** (64 bytes used):

| Offset | Bytes | Field |
|---|---|---|
| 0 | 16 | name, padded with zeros |
| 16 | 1 | block number, from 1 |
| 17 | 1 | `&FF` on the last block, else 0 |
| 18 | 1 | file type |
| 19 | 2 | bytes in this block |
| 21 | 2 | load address of this block |
| 23 | 1 | `&FF` on the first block, else 0 |
| 24 | 2 | length of the whole file |
| 26 | 2 | entry address |

Numbers are low byte first. The audio file is eleven blocks, its load address
rising by `&800` each time.

**Timing.** The original uses the firmware's 1000 baud: in T-states of 3.5 MHz,
a 0 bit is two pulses of about 1166, a 1 bit two of about 2332, after a leader
of 2048 1 bits (4096 pulses) and one 0 bit. The firmware learns the speed from
the leader, and its 0 bit is half its 1 bit. Write the same as the original,
with the two sync pulses the length of a 0 bit's. It takes about four minutes
to load a kit. 2000 baud halves that, and could be an option.

**Pauses.** 2 s of silence before the first block, for the motor (without it
konCePCja misses the first block), 15 ms between a header and its data, and
about 2.5 s after data. The original leaves about 10 s between the names file
and the audio file; keep that until a shorter pause has been tried in the
AmDrum program.

## DSK output

**Disc image.** Extended DSK, AMSDOS DATA format: 40 tracks, one side, nine
512-byte sectors a track, 178K for files.

- File header: 256 bytes, starting `EXTENDED CPC DSK File\r\nDisk-Info\r\n`, the
  creator's name at `&22`, tracks at `&30`, sides at `&31`, and from `&34` one
  byte for each track: its size divided by 256 (`&13`).
- Each track: a 256-byte header starting `Track-Info\r\n`, track at `&10`, side
  at `&11`, size code 2 at `&14`, 9 sectors at `&15`, gap `&4E`, filler `&E5`,
  then eight bytes for each sector from `&18` (track, side, ID, size code, two
  status bytes, length). The sector data follows.
- Sector IDs, in the order they are laid on the track: `C1 C6 C2 C7 C3 C8 C4
  C9 C5`.

These are the values in a blank DATA disc made by konCePCja 6.14.0.

**File system.** CP/M's: 1K blocks, a 64-entry directory in the first two, and
one 32-byte entry for each 16K of a file (user 0, name and extension padded
with spaces, extent number, count of 128-byte records, 16 block numbers). Block
0 starts at track 0, sector `&C1`, and blocks run on in sector ID order.

**AMSDOS header.** Each file starts with 128 bytes. Unused bytes are zero.

| Offset | Bytes | Field | Names file | Audio file |
|---|---|---|---|---|
| 0 | 1 | user number | 0 | 0 |
| 1 | 11 | name and extension, padded with spaces | `AMKIT` | `#MKIT` |
| 18 | 1 | file type | `&0F` | `&0B` |
| 21 | 2 | load address | `&2792` | `&4400` |
| 24 | 2 | length | 57 | 21504 |
| 26 | 2 | entry address | 0 | 0 |
| 64 | 3 | length | 57 | 21504 |
| 67 | 2 | sum of bytes 0 to 66 | | |

The values are those on the disc Cheetah's program writes. Its names file has
another load address than on tape, so the AmDrum program presumably ignores it.
The layout agrees with
[CPCWiki](https://www.cpcwiki.eu/index.php/AMSDOS_Header) and
[addamsdosheader](https://github.com/Zigazou/addamsdosheader/blob/master/addamsdosheader.c).

**Protected files.** Both of a kit's file types have the protect bit (bit 0)
set, and AMSDOS scrambles a protected file's contents on disc: every byte after
the header is XORed with a repeating 128-byte pattern, starting at the first
byte of the file. It starts `AB 2C ED EA 6C 37 3F EC`. Saving 512 zeros as type
`&0B` with the firmware, in konCePCja, gives all 128 bytes, and undoing them
gives back the cassette's names and audio. Write the files as Cheetah's program
does: protected types, contents scrambled. The pattern goes in
`lib/cpc_disc.py`. This applies to disc only; the tape holds the files as they
are.

**Names.** The AmDrum manual says the disc version of the kit is saved under
the name `AMKIT`. Until it is known whether the program can load a kit of
another name, put one kit on each disc.

## Command line

The format follows the machine, so choose it by the output file's extension:

```
specdrum-tools build-kit drums -o kit.tzx    # SpecDrum tape, as now
specdrum-tools build-kit drums -o kit.cdt    # AmDrum tape
specdrum-tools build-kit drums -o kit.dsk    # AmDrum disc
```

`make-tzx` takes a name file and an audio block to any of the three. Its name
no longer fits then: add `make-image` and keep `make-tzx` as another name for
it. `amdrum` stays for converting a bare audio block; its README section no
longer needs to tell the user to add headers.

## MX songs and kits for AmDrum MX

AmDrum MX, the CPC version of SpecDrum MX, opens the same `.MXS` song and
`.MXK` kit files as the Spectrum version. The two machines' discs are not
compatible, so getting a file across is this repository's job: `add-to-disc`
adds the AMSDOS header to a `.MXS`, `.MXK` or `.MXD` file, leaving its contents
as they are, and puts the result on a DSK. `extract-songs` makes `.MXS` files
from TZX tapes. The same contents could be written to a CDT.

These are MX's own files, so they need none of the original AmDrum's XOR, file
types or scrambling: an unprotected binary file (type `&02`) does.

## Code

| File | Holds |
|---|---|
| `lib/kit.py` | a kit (eight names, 21504 bytes of audio), read from the name file and audio block |
| `lib/tzx.py` | TZX blocks, and the SpecDrum tape |
| `lib/amdrum.py` | the XOR key, and the two files of a kit with their types and addresses |
| `lib/cpc_tape.py` | CPC tape records, to CDT |
| `lib/cpc_disc.py` | AMSDOS headers and DSK (built; needs protected files) |

`tzx_builder.py` does its work at module level, and `build_kit.py` runs it by
changing `sys.argv`. Move that work into functions first, keeping the TZX
output byte for byte, and call them from both. While there: the clip check
resets its count inside its loop, so the total it prints covers only the last
drum combination.

No new dependencies, so the release build is unaffected.

The SpecDrum MX repository has a CPC tape writer for its tests
(`amDrum/tools/cdt.py`), which writes one binary file at 2000 baud. This
repository stands alone, so it gets its own writer; that one is a working
reference for the pulse and CRC details.

## Testing

- **First, pin the present output:** a test that the TZX from a known kit
  doesn't change while the code moves.
- **Unit tests:** the CRC; and reading back a CDT and a DSK to get the same
  files. Rebuilding the original kit from its decoded names and audio should
  give the same file bytes and headers as the cassette. That test needs the
  cassette image, which is not ours to publish, so it skips when the image is
  absent.
- **In an emulator:** load a built CDT and DSK into the original AmDrum
  program, and check that the drum names appear and the drums play. This is the
  test that counts.
- **On a real CPC**, when one is available.

## Order of work

1. Test the present TZX output, then move the tape code into `lib/`.
2. CDT, and load it in the AmDrum program.
3. DSK, and load it.
4. README.

## Open questions

- **Levels.** The tools normalise drum 1 to 63 and the others to 31, so that
  three drums can't overflow. The original AmDrum kit is louder: kick 51, snare
  45, toms 45 to 48, claps 49. The mixing loop adds three signed samples and
  `&80`, with no limiting visible, so those could wrap together. Keeping the
  SpecDrum's levels is safe, but quieter than Cheetah's kits.
- **Kit names on disc**, as above.
- **Single voices.** The AmDrum can load one drum on its own. No example of
  such a file is at hand, so this plan leaves it out.
