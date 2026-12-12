# Shared by every script in src/: reads the "--orientation horizontal" or "--orientation vertical" option from the command line.
# horizontal (used when the option is left out): a 16:9 video, file names stay as they always were (scene_1.png, narrative.md)
# vertical: a 9:16 mobile video, every input and output file name ends with "-mobile" (scene_1-mobile.png, narrative-mobile.md)
# Import this BEFORE reading sys.argv, because it takes the option out of sys.argv so the other arguments keep their usual places.
import argparse
import sys

orientation_parser = argparse.ArgumentParser(add_help=False, allow_abbrev=False)
orientation_parser.add_argument("--orientation", choices=["horizontal", "vertical"], default="horizontal")
orientation_arguments, other_arguments = orientation_parser.parse_known_args()
sys.argv = [sys.argv[0]] + other_arguments

is_vertical = orientation_arguments.orientation == "vertical"

# Goes at the end of every file name, right before the extension
file_suffix = "-mobile" if is_vertical else ""

# Size and shape of the finished video
video_width, video_height = (1080, 1920) if is_vertical else (1920, 1080)
screen_ratio = "9:16" if is_vertical else "16:9"


def keep_files_for_orientation(file_paths):
    # Both orientations share the same folders, so keep only the "-mobile" files for vertical and only the others for horizontal
    return [file_path for file_path in file_paths if ("-mobile." in file_path) == is_vertical]
