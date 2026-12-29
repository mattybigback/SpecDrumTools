# SpecDrum Tools
Tools for making custom kits for the Cheetah SpecDrum.

**To turn eight recordings into a kit, use `build-kit`.** It does the whole job. The other commands each do one part of it, or a separate task.

| I want to... | Command | Processes audio? | What you get |
|---|---|---|---|
| Make a kit from recordings | [`build-kit`](#make-a-kit) | yes | a `.tzx`, or an `.MXK` with `--mxk` |
| Process recordings without making a tape | [`process-kit`](#process-without-making-a-tape) | yes, the same as `build-kit` | the audio block and the processed drums |
| Process a single recording | [`process-audio`](#process-one-recording) | yes | one processed sample |
| Make a name file from processed samples | [`make-names`](#make-a-name-file) | no | `names.txt` |
| Make a tape from a name file and an audio block | [`make-tzx`](#make-a-tape-from-raw-audio) | no | a `.tzx` |
| Check an audio block for clipping | [`check-clips`](#check-for-clipping) | no | a report |
| Convert an audio block for the AmDrum | [`amdrum`](#convert-for-the-amdrum) | no | a converted audio block |
| Get the songs off a tape | [`extract-songs`](#get-songs-off-a-tape) | no | an `.MXS` for each song |
| Put songs on an Amstrad disc | [`add-to-disc`](#put-files-on-an-amstrad-disc) | no | a `.dsk` |

Processed audio is headerless 8-bit signed mono, in files ending `.raw`.

## Install

**Download:** the [releases](https://github.com/mattybigback/SpecDrumTools/releases/) page has builds for Windows and Linux that don't need Python. Unpack the archive and open a terminal in its folder. The Linux build needs glibc 2.39 or newer, as in Ubuntu 24.04.

**Or run from source**, with Python 3.11 or newer:

```
 python -m pip install -r requirements.txt
```

This page writes commands as `specdrum-tools <command>`. What you type depends on how you installed it:

| Installed from | Type |
|---|---|
| Windows download | `.\specdrum-tools <command>` |
| Linux download | `./specdrum-tools <command>` |
| Source | `python specdrum_tools.py <command>` |

`specdrum-tools --help` lists the commands, and `specdrum-tools <command> --help` lists a command's options.

## Make a kit

1. Put up to eight WAV or AIFF recordings in a folder called `input_samples`, where you run the command. Name each one after its drum, with the drum number on the end: `Kick_01.wav`, `Snare_02.aif` and so on.
2. Run:

```
 specdrum-tools build-kit
```

3. Load `output_samples/input_samples/input_samples.tzx`.

The drum names on the tape come from the file names: `Kick_01.wav` becomes `KICK`.

```
 specdrum-tools build-kit [input_dir] [-o OUTPUT_FILE] [--mxk] [--trim DRUM=DB] [processing options]
```

A folder holds one kit, and takes its name from the folder. The only output is the tape, `output_samples/<folder name>/<folder name>.tzx` unless `-o` says otherwise. For the `.raw` files, use `process-kit`. A drum with no recording is silent. See [drum trim](#drum-trim) and [processing options](#processing-options).

**For SpecDrum MX's SD card page, or AmDrum MX,** add `--mxk`. The output is then an `.MXK` kit file instead of a tape: `output_samples/<folder name>/<folder name>.MXK`, unless `-o` says otherwise. The audio is the same as on the tape. [`add-to-disc`](#put-files-on-an-amstrad-disc) puts it on an Amstrad disc.

## Process without making a tape

`process-kit` does the same processing as `build-kit`, with the same options, and saves the raw audio instead of making a tape. Use it to inspect or edit the audio before making a tape.

```
 specdrum-tools process-kit input_dir [-o OUTPUT_DIR] [--trim DRUM=DB] [processing options]
```

The output folder (`output_samples/<folder name>` by default) gets `<folder name>.raw`, the 21504-byte audio block, and a `.raw` for each recording, named like it.

## Drums and levels

| Drum | Standard kit | Length in samples | Offset in block | Peak (of 127) | Default trim |
|---|---|---|---|---|---|
| 1 | Kick | 2048 | 19456 | 63 | none |
| 2 | Snare | 3072 | 0 | 31 | none |
| 3 | Mid tom | 3072 | 3072 | 31 | none |
| 4 | Low tom | 3072 | 6144 | 31 | none |
| 5 | Cowbell | 2048 | 9216 | 31 | none |
| 6 | Closed hi-hat | 2048 | 11264 | 31 | -5 dB |
| 7 | Open hi-hat | 3072 | 13312 | 31 | -6 dB |
| 8 | Claps | 3072 | 16384 | 31 | none |

The SpecDrum adds up to three drums together: drum 1, one of drums 2-4 and one of drums 5-8. Each recording is normalised to the peak above, so the loudest possible mix is 125 and can't clip.

## Drum trim

`--trim DRUM=DB` turns one drum down, for `build-kit` and `process-kit`. Repeat it for more drums:

```
 specdrum-tools build-kit --trim 2=-2 --trim 8=-3.5
```

`DRUM` is 1 to 8. `DB` is 0 or less, and may have decimals. Drums can't be turned up, so that mixes can't clip.

Matching peaks doesn't match loudness: hi-hats sound much louder than their peaks suggest. So drums 6 and 7 have the default trims above. For a kit with other sounds in those places, turn them off with `--trim 6=0 --trim 7=0`.

## Processing options

These work with `build-kit`, `process-kit` and `process-audio`. Each recording is mixed to mono, filtered, resampled, cleared of any DC offset, cut or padded to length, normalised and faded out.

| Option | Meaning | Default |
|---|---|---|
| `--rate HZ` | Output sample rate. The default is the rate the original program and SpecDrum MX both play at on a 48K | 20275 |
| `--fade SAMPLES` | Length of the logarithmic fade-out | 20 |
| `--no-antialias` | Resample without band limiting, so content above half the output rate aliases | anti-aliasing on |
| `--highpass HZ` | Remove content below this frequency | off |
| `--lowpass HZ` | Remove content above this frequency | off |
| `--highpass-slope DB` | 6, 12 or 24 dB per octave | 12 |
| `--lowpass-slope DB` | 6, 12 or 24 dB per octave | 12 |

The filters are Butterworth, so the level at the cutoff frequency is 3 dB down. They run before resampling. A kit uses the same settings for all eight drums.

## Process one recording

```
 specdrum-tools process-audio input_file output_file [--length 2048] [--start 0] [--peak 127] [processing options]
```

`--length` is the number of samples to write, `--start` the first sample to keep and `--peak` the level of the loudest one. It has no drum trim: set the level with `--peak`.

## Make a name file

```
 specdrum-tools make-names sample_dir [-o OUTPUT_FILE]
```

Reads the file names of processed samples: `Kick_01.raw` names drum 1 `KICK`. Names are uppercased and trimmed to 7 characters, underscores become spaces and other special characters are removed. A drum with no sample is named after its number. The name file is `names.txt` in the sample folder by default.

## Make a tape from raw audio

For an audio block made some other way, such as in an audio editor. `build-kit` runs this for you.

```
 specdrum-tools make-tzx name_file audio_file [-o OUTPUT_FILE]
```

The output is `kit.tzx` in the working directory by default.

- **Name file:** a text file with one line for each drum name. Names are capitalised and padded to the correct length, and non-alphanumeric characters are removed.
- **Audio file:** exactly 21504 samples, 8-bit signed, with no header.

## Check for clipping

```
 specdrum-tools check-clips audio_file
```

The SpecDrum software mixes drums by adding their samples, so drums that are too loud together wrap around and click. `make-tzx` does this check itself.

## Convert for the AmDrum

```
 specdrum-tools amdrum -i input_file [-o output_file]
```

The AmDrum software XORs its audio with a text string. This applies that to a SpecDrum audio block. To import the result, add AMSDOS headers to both the header block and the audio block.

## Get songs off a tape

```
 specdrum-tools extract-songs tape.tzx [more.tzx ...] [-o OUTPUT_DIR] [--replace]
```

Saves each song on a TZX tape as an `.MXS` file, the song file SpecDrum MX and AmDrum MX open. The tape can be from SpecDrum MX or the original SpecDrum program, and can hold several songs.

- **Names:** a tape's only song is named after the tape, so `hiphop92.tzx` gives `HIPHOP92.MXS`. Several songs are named by the names inside them. Names are cut to 8 letters, digits and hyphens, for Amstrad discs.
- A song that is on the tape twice is saved once.
- A damaged song is reported and not saved.
- Files already there are kept, unless you use `--replace`.

## Put files on an Amstrad disc

```
 specdrum-tools add-to-disc disc.dsk SONG.MXS [more files ...] [--create] [--replace]
```

Adds `.MXS` songs, `.MXK` kits and `.MXD` drums to a disc image for AmDrum MX, each with the AMSDOS header it needs. To go from a tape to a new disc:

```
 specdrum-tools extract-songs jungle.tzx
 specdrum-tools add-to-disc songs.dsk JUNGLE.MXS --create
```

- `--create` makes a blank disc image first. Without it, the image must exist.
- `--replace` replaces files of the same name on the disc. Without it, they stop the command.
- If any file can't be added, the disc image isn't changed.
- The image can be a standard or extended DSK in AMSDOS's DATA or SYSTEM format. On a two-sided image, files go on the first side.
- AmDrum MX loads songs of up to 2048 bytes. Longer ones are added with a warning.

Eject the disc image from your emulator before adding to it.

## Build the program

To build the release archive for your own system, in `dist`:

```
 python -m pip install -r requirements.txt pyinstaller
 python release/build.py
```

## Licence

[GNU General Public License, version 3](LICENSE). The released programs include third-party libraries under their own licences, listed in [release/THIRD-PARTY-NOTICES.txt](release/THIRD-PARTY-NOTICES.txt).
