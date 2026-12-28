# SpecDrum Tools
Tools for making custom kits for the Cheetah SpecDrum

## Requirements

```
 python -m pip install -r requirements.txt
```

## Kit processor
Converts folders of drum recordings into the audio blocks that tzx-builder takes.

```
 python process_kit.py input_dir [-o OUTPUT_DIR] [options]
```

Name the recordings `<name>_1` to `<name>_8` (WAV or AIFF). Each `<name>` in the folder becomes a kit. For each one, the output folder (`output_samples` by default) gets `<name>.raw`, the 21504-byte audio block, and `<name>_1.raw` to `<name>_8.raw`, the separate drums. A drum with no recording is silent.

| Drum | Offset in block | Length | Peak | Standard kit |
|---|---|---|---|---|
| 1 | 19456 | 2048 | 63 | Kick |
| 2 | 0 | 3072 | 31 | Snare |
| 3 | 3072 | 3072 | 31 | Mid tom |
| 4 | 6144 | 3072 | 31 | Low tom |
| 5 | 9216 | 2048 | 31 | Cowbell |
| 6 | 11264 | 2048 | 31 | Closed hi-hat |
| 7 | 13312 | 3072 | 31 | Open hi-hat |
| 8 | 16384 | 3072 | 31 | Claps |

The SpecDrum adds up to three drums together: drum 1, one of drums 2-4 and one of drums 5-8. Each recording is normalised to the peak above, so the loudest possible mix is 125 and can't clip.

## Audio processor
Converts one recording to a raw 8-bit signed sample.

```
 python audio_processor.py input_file output_file [--length 2048] [--start 0] [--peak 127] [options]
```

## Conversion options
Both processors mix to mono, apply any filters, resample, trim or pad to length and fade out the end.

| Option | Meaning | Default |
|---|---|---|
| `--rate HZ` | Output sample rate. The default is the original program's on a 48K; SpecDrum MX plays at 20000 | 20276 |
| `--fade SAMPLES` | Length of the logarithmic fade-out | 20 |
| `--highpass HZ` | Remove content below this frequency | off |
| `--lowpass HZ` | Remove content above this frequency | off |
| `--highpass-slope DB` | 6, 12 or 24 dB per octave | 12 |
| `--lowpass-slope DB` | 6, 12 or 24 dB per octave | 12 |

The filters are Butterworth, so the level at the cutoff frequency is 3 dB down. They run before resampling, and the kit processor uses the same settings for all eight drums.

## tzx-builder

Creates a TZX file that can be loaded into the SpecDrum software. This release incorporates the clip detector code, so there is no need to run it separately.

### Usage
```
 tzx-builder  name_file audio_file [-o OUTPUT_FILE]
```
If no output file name is specified then the output is saved in the working directory as "kit.tzx"

#### Name File
Text file, with one line for each drum name. All drum names will be capitalised and padded to the correct length, and all non-alphanumeric character will be removed.

#### Audio File
Must be exactly 21504 samples long and use 8 bit signed samples in a headerless file.

A single file EXE is available on the [releases](https://github.com/mattybigback/SpecDrumTools/releases/) page.

## SpecDrum Clip Detector
SpecDrumClipDetector analyses the audio block and looks for potential clipping issues. The SpecDrum software uses a very simple summing algorithm for mixing samples together, so if samples are triggered together and they clip the result will be a nasty clicking sound as the sample wraps around.

Run from the command line/terminal, passing the file to be checked as an argument.


## XORFile
XORFile converts audio blocks to work with the AmDrum software. For some reason the developers XORed the audio with a text string. This script applies that process to SpecDrum audio blocks so they can be imported into AmDrum (you will need to add AMSDOS headers to both the header block and audio block to get them to import correctly).

