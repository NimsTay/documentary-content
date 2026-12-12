# Reads inputs/<doc_name>/horizontal/real_images_suggestions.md and prints the "Image Attribution:" part of the video description.
# Run from the documentary-content folder:
#   python ~/.claude/skills/youtube-description-maker/description_attribution_generator.py <doc_name>
# Add --orientation vertical for the mobile version: it reads inputs/<doc_name>/vertical/real_images_suggestions-mobile.md
import re
import sys
from urllib.parse import unquote

# The doc name is passed in as the first argument
doc_name = sys.argv[1]
# Vertical (mobile) files have -mobile at the end of their names
file_suffix = "-mobile" if "vertical" in sys.argv[2:] else ""
# Every docName folder has a horizontal and a vertical subfolder
orientation_folder = "vertical" if "vertical" in sys.argv[2:] else "horizontal"
suggestions_path = "inputs/" + doc_name + "/" + orientation_folder + "/real_images_suggestions" + file_suffix + ".md"

with open(suggestions_path, encoding="utf-8") as suggestions_file:
    suggestions_text = suggestions_file.read()

# Some attribution values have broken quoting (\" or no outer quotes), so the file is searched as text instead of parsed as JSON
suggestions_text = suggestions_text.replace('\\"', '"')

# Each match is one attribution line: the wikimedia link, the photographer and the license text after the name
attribution_pattern = r'"attribution":.*?<a href="(https://commons\.wikimedia\.org/wiki/[^"]+)">(.*?)</a>(.*?)via Wikimedia Commons'
attribution_matches = re.findall(attribution_pattern, suggestions_text)

attribution_text = "Image Attribution:\n"
links_already_added = []

for wikimedia_link, photographer_name, license_html in attribution_matches:
    # The same photo can be used in more than one scene, only credit it once
    if wikimedia_link in links_already_added:
        continue
    links_already_added.append(wikimedia_link)

    # The filename is the last part of the link, with %20 style codes and underscores turned back into normal text
    image_filename = unquote(wikimedia_link.split("/wiki/")[1]).replace("_", " ")
    # Remove the html tags and the commas around the license name
    license_name = re.sub(r"<.*?>", "", license_html).strip(" ,")

    attribution_text += "\n"
    attribution_text += "* filename: " + image_filename + "\n"
    attribution_text += "* photographer: " + photographer_name + "\n"
    attribution_text += "* license: " + license_name + "\n"
    attribution_text += "* link: " + wikimedia_link + "\n"

# Printed instead of saved, the skill pastes this at the end of description.txt
print(attribution_text)
