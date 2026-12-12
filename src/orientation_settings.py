# Shared by every script in src/: reads the "--orientation horizontal" or "--orientation vertical" option from the command line.
# Every docName folder has a horizontal/ and a vertical/ subfolder, e.g. images/<doc_name>/horizontal/scene_1.png
# horizontal (used when the option is left out): a 16:9 video, files are in horizontal/ (scene_1.png, narrative.md)
# vertical: a 9:16 mobile video, files are in vertical/ and every file name ends with "-mobile" (scene_1-mobile.png, narrative-mobile.md)
# Import this BEFORE reading sys.argv, because it takes the option out of sys.argv so the other arguments keep their usual places.
import argparse
import sys

orientation_parser = argparse.ArgumentParser(add_help=False, allow_abbrev=False)
orientation_parser.add_argument("--orientation", choices=["horizontal", "vertical"], default="horizontal")
orientation_arguments, other_arguments = orientation_parser.parse_known_args()
sys.argv = [sys.argv[0]] + other_arguments

is_vertical = orientation_arguments.orientation == "vertical"

# The subfolder of every docName folder that the scripts read from and write to
orientation_folder = orientation_arguments.orientation

# Goes at the end of every file name, right before the extension
file_suffix = "-mobile" if is_vertical else ""

# Size and shape of the finished video
video_width, video_height = (1080, 1920) if is_vertical else (1920, 1080)
screen_ratio = "9:16" if is_vertical else "16:9"
