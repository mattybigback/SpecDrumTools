""" Checks SpecDrum audio blocks for clipping (integer overflow) """
import sys
from argparse import ArgumentParser
from lib import specdrum


# [samples, length, drum name], in the order the drums are stored in the audio block
group_samples = [[bytearray(), 3072, "Drum 2"],
                 [bytearray(), 3072, "Drum 3"],
                 [bytearray(), 3072, "Drum 4"],
                 [bytearray(), 2048, "Drum 5"],
                 [bytearray(), 2048, "Drum 6"],
                 [bytearray(), 3072, "Drum 7"],
                 [bytearray(), 3072, "Drum 8"],
                 [bytearray(), 2048, "Drum 1"]]

parser = ArgumentParser()
parser.add_argument("fileName", help="Open specified file")
args = parser.parse_args()
audio_block_path = args.fileName

if audio_block_path is None:
    print("No input file specified. Please specify a file")
    sys.exit()

specdrum.verify_file(audio_block_path, "audio")
group_samples = specdrum.assign_samples(audio_block_path, group_samples)

# A mix is at most drum 1, one of drums 2-4 and one of drums 5-8
drum1_samples, _, drum1_name = group_samples[7]
clip_count = 0
for samples2, _, name2 in group_samples[0:3]:
    for samples3, _, name3 in group_samples[3:7]:
        clip_count += specdrum.detect_clips(drum1_samples, samples2, samples3,
                                       drum1_name, name2, name3)
print(f"{clip_count} clips found")
