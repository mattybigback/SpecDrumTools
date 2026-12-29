"""Functions required for creating SpecDrum tzx files"""
import os
import sys
import re
from colorama import Fore, Style

def print_welcome(program_name):
    """Prints the name of the program and my website"""
    print(program_name)
    print("mjharrison.co.uk")

def verify_file(file, file_type="names"):
    """
    Verifies the existence and contents of incoming files. 
    Text files are inspected to make sure they have enough lines and are not too big. 
    Audio files are checked to see if they are the correct length
    
    """
    try:
        file_stat = os.stat(file)
        file_size = file_stat.st_size
    except FileNotFoundError:
        print("File \"" + file + "\" not found")
        sys.exit()
    if file_size != 21504 and file_type == "audio":
        print ('File is not a valid SpecDrum audio data block')
        print (f'File size invalid - {file_stat.st_size} bytes')
        sys.exit()
    if file_type == "names":
        with open(file, 'r', encoding='UTF-8') as input_file:
            file_number_of_lines = len(input_file.readlines())
        if file_number_of_lines < 8:
            print("{}{} file \"{}\" invalid - not enough lines: ({}/8){}".format(Fore.RED,file_type.title(), file, file_number_of_lines, Style.RESET_ALL))
            sys.exit()
        if file_size > 100:
            print("{}{} file \"{}\" invalid - too large. {}".format(Fore.RED, file_type.title(), file, Style.RESET_ALL))
            sys.exit()
    print("{} file \"{}\" exists and is valid".format(file_type.title(), file))

def format_drum_names(name, idx):
    name = name.strip()
    if re.search('[^0-9a-zA-Z ]+',name):
        print("{}Special characters were found on line {} of name file ({}) and will be removed{}".format(Fore.YELLOW, idx, name, Style.RESET_ALL))
        name = re.sub('[^0-9a-zA-Z ]+', '', name)
    name = name[:7]
    name = name.ljust(7)
    name = name.upper()
    if name == '       ':
        name = "{}      ".format(idx)
        print("{}Drum {} name is blank, replacing name with slot number ({}){}".format(Fore.YELLOW, idx, name.strip(), Style.RESET_ALL))
    return name

def split_drum_file_name(file_path):
    """
    Returns (drum name, drum number) for a file called <drum name>_<1 to 8>,
    such as Kick_01.wav, or None for any other name.
    """
    stem = os.path.splitext(os.path.basename(file_path))[0]
    match = re.fullmatch(r"(.+)_0?([1-8])", stem)
    return (match[1], int(match[2])) if match else None

def find_drum_files(directory, extensions):
    """Returns {drum number: file path} for the drum files in 'directory'."""
    drum_paths = {}
    for file_name in sorted(os.listdir(directory)):
        path = os.path.join(directory, file_name)
        drum = split_drum_file_name(file_name)
        extension = os.path.splitext(file_name)[1].lower()
        if not drum or extension not in extensions or not os.path.isfile(path):
            continue
        drum_number = drum[1]
        if drum_number in drum_paths:
            raise ValueError(f"Two files for drum {drum_number}: "
                             f"{os.path.basename(drum_paths[drum_number])} and {file_name}")
        drum_paths[drum_number] = path
    return drum_paths

def calculate_length(block):
    print("Calculating block length", end='')
    print ("{} {}{}".format(Fore.YELLOW, len(block), Style.RESET_ALL))
    return(len(block))

def calculate_checksum(block):
    checksum = 0
    print("Calculating block checksum... ", end="")
    for i in block:
        checksum ^= i
    print(Fore.YELLOW + hex(checksum) + Style.RESET_ALL)
    return checksum

def to_signed_int8(n):
    n = n & 0xff
    return n | (-(n & 0x80))

def assign_samples(audio_block_path, group_samples):
    with open(audio_block_path, "rb") as block_file:
        for sample_block in group_samples:
            sample_block[0] = bytearray(block_file.read(sample_block[1]))
        return group_samples

def detect_clips(list1, list2, list3, name1, name2, name3):
    lists = []
    lists.append(list1.copy())
    lists.append(list2.copy())
    lists.append(list3.copy())
    padding = bytearray(1024)
    clip_count = 0
    for i in lists:
        if len(i) < 3072:
            i.extend(padding)

    #convert the lists to use 16 bit ints so that we can see if they exceed the values of 8 bit ints
    for sample in range(3072):
        total = to_signed_int8(lists[0][sample])+to_signed_int8(lists[1][sample])+to_signed_int8(lists[2][sample])
        if total >= 128 or total <= -129:
            print("{}Clip @ sample {} when summing {}, {} and {} ({}){}".format(Fore.RED, sample, name1.strip(), name2.strip(), name3.strip(), total, Style.RESET_ALL))
            clip_count += 1
    if clip_count == 0:
        print("{}No clips found when summing {}, {} and {}{}".format(Fore.GREEN, name1.strip(), name2.strip(), name3.strip(), Style.RESET_ALL))
    return clip_count


def check_kit_clips(drums):
    """Check mixes of (samples, name) pairs, supplied in drum number order."""
    clip_count = 0
    kick, kick_name = drums[0]
    for middle, middle_name in drums[1:4]:
        for last, last_name in drums[4:]:
            clip_count += detect_clips(kick, middle, last, kick_name, middle_name, last_name)
    print(f"{clip_count} clips found")
