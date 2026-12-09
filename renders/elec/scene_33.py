# Scene 33 of "elec": a bright modern room on a sunny day, hopeful and clean, with a modern product photography look.
# A white painted wooden table (2 m wide) holds 3 devices in a row, 40 cm apart (center to center) and not touching:
# a smartphone lying flat with a blank dark screen (left), a closed silver laptop (center) and a small 40 cm solar panel
# propped up on a stand facing the camera (right). A large window with a thin black frame 3 m behind the table
# shows a solar farm with rows of panels on a sunny hillside. Warm sun shines in through the window, a soft white fill
# lights the devices, and the camera pushes in from 1.5 m to 1.1 m from the table while a sun glint slides across the solar panel.
#
# Still (middle frame):  blender --background --python scene_33.py
# Video (all frames):    blender --background --python scene_33.py -- video /Users/nimstay/Desktop/DEV/documentary_app/documentary-content/renders/elec/scene_33.mp4

import bpy
import sys
import os
import math
import json
import urllib.request
import mathutils

# ---------- paths and timing ----------

output_folder = "/Users/nimstay/Desktop/DEV/documentary_app/documentary-content/renders/elec"
assets_folder = "/Users/nimstay/Desktop/DEV/documentary_app/documentary-content/assets/elec"
polyhaven_cache_folder = output_folder + "/polyhaven_cache"
still_image_path = output_folder + "/scene_33.jpg"

scene_duration_seconds = 16.16
frames_per_second = 24
total_frame_count = math.ceil(scene_duration_seconds * frames_per_second)
middle_frame_number = round(total_frame_count / 2)

# arguments after "--": nothing means still mode, "video <path>" means video mode
script_arguments = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
is_video_mode = len(script_arguments) >= 2 and script_arguments[0] == "video"

# ---------- layout (meters): table centered on x = 0, +y goes away from the camera toward the window ----------

table_width = 2.0
table_depth = 0.9
table_top_z = 0.75
table_top_thickness = 0.035
table_front_y = -table_depth / 2
table_back_y = table_depth / 2

# the 3 devices stand in a row, 40 cm apart center to center
devices_row_y = 0.05
phone_center_x = -0.4
laptop_center_x = 0.0
solar_panel_center_x = 0.4

# the back wall with the window is 3 m behind the table
wall_inner_y = 3.0
wall_thickness = 0.15
window_left_x = -1.6
window_right_x = 1.6
window_bottom_z = 0.45
window_top_z = 2.75

# the solar farm outside sits on a hillside that rises away from the window, so the rows read as stacked bands
hill_base_z = -1.0
hill_base_y = 6.0
hill_slope = 0.12

def get_hill_height(position_y):
    return hill_base_z + (position_y - hill_base_y) * hill_slope

# the camera is 1 m high, 1.5 m from the table at the start and 1.1 m at the end
camera_height_z = 1.0
camera_x = 0.08
camera_start_y = table_front_y - 1.5
camera_end_y = table_front_y - 1.1

# ---------- Poly Haven helper functions (from the template) ----------

request_headers = {"User-Agent": "documentary-blender-script"}

def fetch_json(url):
    request = urllib.request.Request(url, headers=request_headers)
    return json.loads(urllib.request.urlopen(request).read())

def download_file(url, destination_path):
    # skip files that were already downloaded on an earlier run
    if os.path.exists(destination_path):
        return
    os.makedirs(os.path.dirname(destination_path), exist_ok=True)
    request = urllib.request.Request(url, headers=request_headers)
    open(destination_path, "wb").write(urllib.request.urlopen(request).read())

def find_asset_id(asset_type, keywords):
    # asset_type is "textures", "models" or "hdris", returns the first asset whose id contains a keyword as a whole word
    all_assets = fetch_json("https://api.polyhaven.com/assets?t=" + asset_type)
    for keyword in keywords:
        for asset_id in sorted(all_assets.keys()):
            if "_" + keyword + "_" in "_" + asset_id + "_":
                print("Poly Haven " + asset_type + " for '" + keyword + "': " + asset_id)
                return asset_id
    print("No Poly Haven " + asset_type + " found for " + str(keywords))
    return None

def download_texture_maps(asset_id):
    # downloads the color, roughness and normal maps at 1k and returns their file paths
    files = fetch_json("https://api.polyhaven.com/files/" + asset_id)
    color_map_name = "Diffuse" if "Diffuse" in files else "col_01"
    map_paths = {}
    for map_name in [color_map_name, "Rough", "nor_gl"]:
        map_path = polyhaven_cache_folder + "/" + asset_id + "_" + map_name + ".jpg"
        download_file(files[map_name]["1k"]["jpg"]["url"], map_path)
        map_paths[map_name] = map_path
    map_paths["Diffuse"] = map_paths[color_map_name]
    return map_paths

def download_hdri(asset_id):
    # downloads the 1k hdr sky image and returns its file path
    files = fetch_json("https://api.polyhaven.com/files/" + asset_id)
    hdri_path = polyhaven_cache_folder + "/" + asset_id + "_1k.hdr"
    download_file(files["hdri"]["1k"]["hdr"]["url"], hdri_path)
    return hdri_path

def make_image_node(material, image_path, is_color_image, mapping_node):
    image_node = material.node_tree.nodes.new("ShaderNodeTexImage")
    image_node.image = bpy.data.images.load(image_path)
    image_node.projection = "BOX"
    image_node.projection_blend = 0.2
    if not is_color_image:
        image_node.image.colorspace_settings.name = "Non-Color"
    material.node_tree.links.new(mapping_node.outputs["Vector"], image_node.inputs["Vector"])
    return image_node

def apply_polyhaven_texture(material, asset_id, tiles_per_meter, tint_color, tint_amount, tint_blend_type):
    # replaces the color, roughness and normal of the material with Poly Haven maps
    # tint_blend_type "MULTIPLY" darkens or colors the texture, "SCREEN" lifts it toward the tint (used for white paint over wood)
    map_paths = download_texture_maps(asset_id)
    nodes = material.node_tree.nodes
    links = material.node_tree.links
    principled_node = nodes.get("Principled BSDF")

    # object coordinates with box projection, so no UV maps are needed
    texture_coordinate_node = nodes.new("ShaderNodeTexCoord")
    mapping_node = nodes.new("ShaderNodeMapping")
    mapping_node.inputs["Scale"].default_value = (tiles_per_meter, tiles_per_meter, tiles_per_meter)
    links.new(texture_coordinate_node.outputs["Object"], mapping_node.inputs["Vector"])

    color_image_node = make_image_node(material, map_paths["Diffuse"], True, mapping_node)
    roughness_image_node = make_image_node(material, map_paths["Rough"], False, mapping_node)
    normal_image_node = make_image_node(material, map_paths["nor_gl"], False, mapping_node)

    # color: the Poly Haven color mixed with a tint
    tint_mix_node = nodes.new("ShaderNodeMixRGB")
    tint_mix_node.blend_type = tint_blend_type
    tint_mix_node.inputs["Fac"].default_value = tint_amount
    tint_mix_node.inputs["Color2"].default_value = tint_color
    links.new(color_image_node.outputs["Color"], tint_mix_node.inputs["Color1"])
    links.new(tint_mix_node.outputs["Color"], principled_node.inputs["Base Color"])

    links.new(roughness_image_node.outputs["Color"], principled_node.inputs["Roughness"])

    normal_map_node = nodes.new("ShaderNodeNormalMap")
    links.new(normal_image_node.outputs["Color"], normal_map_node.inputs["Color"])
    links.new(normal_map_node.outputs["Normal"], principled_node.inputs["Normal"])

def apply_procedural_variation(material, noise_scale, streak_stretch):
    # noise based color, roughness and bump variation
    # streak_stretch above 1 squeezes the noise along x into thin streaks, which read as brushed metal
    nodes = material.node_tree.nodes
    links = material.node_tree.links
    principled_node = nodes.get("Principled BSDF")

    texture_coordinate_node = nodes.new("ShaderNodeTexCoord")
    mapping_node = nodes.new("ShaderNodeMapping")
    mapping_node.inputs["Scale"].default_value = (noise_scale * streak_stretch, noise_scale, noise_scale)
    links.new(texture_coordinate_node.outputs["Object"], mapping_node.inputs["Vector"])

    noise_node = nodes.new("ShaderNodeTexNoise")
    noise_node.inputs["Scale"].default_value = 1.0
    noise_node.inputs["Detail"].default_value = 8.0
    links.new(mapping_node.outputs["Vector"], noise_node.inputs["Vector"])

    color_mix_node = nodes.new("ShaderNodeMixRGB")
    color_mix_node.blend_type = "MULTIPLY"
    color_mix_node.inputs["Fac"].default_value = 0.2
    color_mix_node.inputs["Color1"].default_value = principled_node.inputs["Base Color"].default_value
    links.new(noise_node.outputs["Fac"], color_mix_node.inputs["Color2"])
    links.new(color_mix_node.outputs["Color"], principled_node.inputs["Base Color"])

    base_roughness = principled_node.inputs["Roughness"].default_value
    roughness_map_node = nodes.new("ShaderNodeMapRange")
    roughness_map_node.inputs["To Min"].default_value = max(base_roughness - 0.1, 0.0)
    roughness_map_node.inputs["To Max"].default_value = min(base_roughness + 0.1, 1.0)
    links.new(noise_node.outputs["Fac"], roughness_map_node.inputs["Value"])
    links.new(roughness_map_node.outputs["Result"], principled_node.inputs["Roughness"])

    bump_node = nodes.new("ShaderNodeBump")
    bump_node.inputs["Strength"].default_value = 0.08
    links.new(noise_node.outputs["Fac"], bump_node.inputs["Height"])
    links.new(bump_node.outputs["Normal"], principled_node.inputs["Normal"])

# ---------- material helper ----------

def make_material(material_name, base_color, metallic, roughness):
    material = bpy.data.materials.new(material_name)
    material.use_nodes = True
    principled_node = material.node_tree.nodes.get("Principled BSDF")
    principled_node.inputs["Base Color"].default_value = base_color
    principled_node.inputs["Metallic"].default_value = metallic
    principled_node.inputs["Roughness"].default_value = roughness
    return material

def add_clear_coat(material, coat_weight, coat_roughness):
    # a thin glossy coat on top, like glass or lacquer
    principled_node = material.node_tree.nodes.get("Principled BSDF")
    principled_node.inputs["Coat Weight"].default_value = coat_weight
    principled_node.inputs["Coat Roughness"].default_value = coat_roughness

# ---------- shape helper functions ----------

def new_empty(empty_name, location, rotation, parent_object):
    # an empty is used as the pivot of a group of parts, children use positions relative to it
    empty_object = bpy.data.objects.new(empty_name, None)
    bpy.context.scene.collection.objects.link(empty_object)
    empty_object.location = location
    empty_object.rotation_euler = rotation
    empty_object.parent = parent_object
    return empty_object

def finish_object(shape_object, material, bevel_width, parent_object):
    # material, smooth shading, a small bevel so edges catch the light, and the parent group
    shape_object.data.materials.append(material)
    for polygon in shape_object.data.polygons:
        polygon.use_smooth = True
    if bevel_width > 0:
        bevel_modifier = shape_object.modifiers.new("edge_bevel", "BEVEL")
        bevel_modifier.width = bevel_width
        bevel_modifier.segments = 3
        bevel_modifier.limit_method = "ANGLE"
        bevel_modifier.harden_normals = True
    shape_object.parent = parent_object
    return shape_object

def make_box(box_name, size_x, size_y, size_z, location, rotation, material, bevel_width, parent_object):
    # the size is put into the mesh itself (not the object scale) so the bevel stays even on every edge
    bpy.ops.mesh.primitive_cube_add(size=1, location=location, rotation=rotation)
    box_object = bpy.context.object
    box_object.name = box_name
    box_object.data.transform(mathutils.Matrix.Diagonal((size_x, size_y, size_z, 1)))
    return finish_object(box_object, material, bevel_width, parent_object)

def make_cylinder(cylinder_name, radius, height, location, rotation, material, bevel_width, parent_object):
    bpy.ops.mesh.primitive_cylinder_add(vertices=48, radius=radius, depth=height, location=location, rotation=rotation)
    cylinder_object = bpy.context.object
    cylinder_object.name = cylinder_name
    return finish_object(cylinder_object, material, bevel_width, parent_object)

def make_rounded_slab(slab_name, size_x, size_y, thickness, corner_radius, edge_bevel_width, location, rotation, material, parent_object):
    # a rounded rectangle outline in the xy plane pushed up to the thickness, used for the phone, laptop, table top and solar cells
    # each corner is a quarter circle of 9 points, the bevel then rounds the top and bottom rims
    corner_centers = [(size_x / 2 - corner_radius, size_y / 2 - corner_radius), (-size_x / 2 + corner_radius, size_y / 2 - corner_radius), (-size_x / 2 + corner_radius, -size_y / 2 + corner_radius), (size_x / 2 - corner_radius, -size_y / 2 + corner_radius)]
    outline_points = []
    for corner_index, (corner_center_x, corner_center_y) in enumerate(corner_centers):
        for step_index in range(9):
            angle = math.radians(corner_index * 90 + step_index * 90 / 8)
            outline_points.append((corner_center_x + corner_radius * math.cos(angle), corner_center_y + corner_radius * math.sin(angle)))
    point_count = len(outline_points)

    # bottom ring, then top ring, the bottom face is reversed so it faces down
    vertices = [(point_x, point_y, -thickness / 2) for point_x, point_y in outline_points] + [(point_x, point_y, thickness / 2) for point_x, point_y in outline_points]
    faces = [list(reversed(range(point_count))), list(range(point_count, 2 * point_count))]
    for point_index in range(point_count):
        next_point_index = (point_index + 1) % point_count
        faces.append((point_index, next_point_index, point_count + next_point_index, point_count + point_index))

    slab_mesh = bpy.data.meshes.new(slab_name)
    slab_mesh.from_pydata(vertices, [], faces)
    slab_object = bpy.data.objects.new(slab_name, slab_mesh)
    bpy.context.scene.collection.objects.link(slab_object)
    slab_object.location = location
    slab_object.rotation_euler = rotation
    return finish_object(slab_object, material, edge_bevel_width, parent_object)

def make_strut(strut_name, start_point, end_point, width_x, width_y, material, bevel_width):
    # a thin bar from one world point to another, used for the solar panel stand legs
    direction = end_point - start_point
    middle_point = (start_point + end_point) / 2
    strut_rotation = tuple(direction.to_track_quat("Z", "Y").to_euler())
    return make_box(strut_name, width_x, width_y, direction.length, tuple(middle_point), strut_rotation, material, bevel_width, None)

# ---------- start from an empty scene ----------

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene

# ---------- materials ----------

white_painted_wood = make_material("white_painted_wood", (0.92, 0.91, 0.89, 1), 0.0, 0.45)
light_oak_floor = make_material("light_oak_floor", (0.62, 0.48, 0.34, 1), 0.0, 0.5)
white_wall_paint = make_material("white_wall_paint", (0.95, 0.95, 0.93, 1), 0.0, 0.85)
black_window_frame = make_material("black_window_frame", (0.015, 0.015, 0.016, 1), 0.3, 0.35)
glossy_black_glass = make_material("glossy_black_glass", (0.004, 0.004, 0.006, 1), 0.0, 0.03)
graphite_phone_frame = make_material("graphite_phone_frame", (0.09, 0.09, 0.10, 1), 1.0, 0.22)
brushed_aluminum = make_material("brushed_aluminum", (0.80, 0.81, 0.83, 1), 1.0, 0.28)
dark_aluminum = make_material("dark_aluminum", (0.28, 0.28, 0.30, 1), 1.0, 0.3)
black_rubber = make_material("black_rubber", (0.02, 0.02, 0.02, 1), 0.0, 0.8)
solar_backsheet_white = make_material("solar_backsheet_white", (0.85, 0.86, 0.88, 1), 0.0, 0.5)
silver_grid_line = make_material("silver_grid_line", (0.86, 0.87, 0.89, 1), 1.0, 0.2)
far_solar_panel_blue = make_material("far_solar_panel_blue", (0.02, 0.04, 0.13, 1), 0.0, 0.1)
galvanized_steel = make_material("galvanized_steel", (0.62, 0.63, 0.64, 1), 1.0, 0.4)
outdoor_grass = make_material("outdoor_grass", (0.18, 0.32, 0.08, 1), 0.0, 0.9)

# glass and lacquer coats
add_clear_coat(glossy_black_glass, 1.0, 0.02)
add_clear_coat(far_solar_panel_blue, 1.0, 0.05)
add_clear_coat(white_painted_wood, 0.3, 0.2)

# brushed aluminum reflects light in long streaks
brushed_aluminum.node_tree.nodes.get("Principled BSDF").inputs["Anisotropic"].default_value = 0.7

# the dark blue solar cell: thin silver finger lines across each cell from a wave texture, under a glassy coat
dark_blue_solar_cell = make_material("dark_blue_solar_cell", (0.012, 0.025, 0.10, 1), 0.0, 0.15)
add_clear_coat(dark_blue_solar_cell, 1.0, 0.02)
cell_nodes = dark_blue_solar_cell.node_tree.nodes
cell_links = dark_blue_solar_cell.node_tree.links
cell_principled_node = cell_nodes.get("Principled BSDF")
cell_texture_coordinate_node = cell_nodes.new("ShaderNodeTexCoord")
finger_wave_node = cell_nodes.new("ShaderNodeTexWave")
finger_wave_node.wave_type = "BANDS"
finger_wave_node.bands_direction = "Y"
# a scale of 52 gives one line every 6 mm across the cell
finger_wave_node.inputs["Scale"].default_value = 52.0
finger_wave_node.inputs["Distortion"].default_value = 0.0
cell_links.new(cell_texture_coordinate_node.outputs["Object"], finger_wave_node.inputs["Vector"])
# only the top of each wave becomes a thin line
finger_line_mask_node = cell_nodes.new("ShaderNodeMath")
finger_line_mask_node.operation = "GREATER_THAN"
finger_line_mask_node.inputs[1].default_value = 0.9
cell_links.new(finger_wave_node.outputs["Fac"], finger_line_mask_node.inputs[0])
cell_color_mix_node = cell_nodes.new("ShaderNodeMixRGB")
cell_color_mix_node.inputs["Color1"].default_value = (0.012, 0.025, 0.10, 1)
cell_color_mix_node.inputs["Color2"].default_value = (0.6, 0.62, 0.66, 1)
cell_links.new(finger_line_mask_node.outputs["Value"], cell_color_mix_node.inputs["Fac"])
cell_links.new(cell_color_mix_node.outputs["Color"], cell_principled_node.inputs["Base Color"])
cell_links.new(finger_line_mask_node.outputs["Value"], cell_principled_node.inputs["Metallic"])

# ---------- room: light oak floor and a white back wall with a large window opening ----------

make_box("floor_light_oak", 8.0, 7.0, 0.02, (0, -0.5, -0.01), (0, 0, 0), light_oak_floor, 0.0, None)

wall_center_y = wall_inner_y + wall_thickness / 2
wall_height = 3.2
window_width = window_right_x - window_left_x
window_height = window_top_z - window_bottom_z
side_wall_width = 4.0 - window_right_x
for wall_side_sign in [-1, 1]:
    make_box("wall_beside_window", side_wall_width, wall_thickness, wall_height, (wall_side_sign * (window_right_x + side_wall_width / 2), wall_center_y, wall_height / 2), (0, 0, 0), white_wall_paint, 0.005, None)
make_box("wall_below_window", window_width, wall_thickness, window_bottom_z, (0, wall_center_y, window_bottom_z / 2), (0, 0, 0), white_wall_paint, 0.005, None)
make_box("wall_above_window", window_width, wall_thickness, wall_height - window_top_z, (0, wall_center_y, (wall_height + window_top_z) / 2), (0, 0, 0), white_wall_paint, 0.005, None)

# a white sill on the inside of the window
make_box("window_sill", window_width + 0.1, 0.18, 0.03, (0, wall_inner_y - 0.06, window_bottom_z - 0.015), (0, 0, 0), white_wall_paint, 0.006, None)

# ---------- thin black window frame with 2 slim mullions (open panes so the sun shines straight in) ----------

frame_bar_width = 0.045
frame_bar_depth = 0.07
make_box("window_frame_top", window_width, frame_bar_depth, frame_bar_width, (0, wall_center_y, window_top_z - frame_bar_width / 2), (0, 0, 0), black_window_frame, 0.004, None)
make_box("window_frame_bottom", window_width, frame_bar_depth, frame_bar_width, (0, wall_center_y, window_bottom_z + frame_bar_width / 2), (0, 0, 0), black_window_frame, 0.004, None)
for frame_side_sign in [-1, 1]:
    make_box("window_frame_side", frame_bar_width, frame_bar_depth, window_height, (frame_side_sign * (window_right_x - frame_bar_width / 2), wall_center_y, window_bottom_z + window_height / 2), (0, 0, 0), black_window_frame, 0.004, None)
    make_box("window_frame_mullion", 0.035, frame_bar_depth - 0.01, window_height - 2 * frame_bar_width, (frame_side_sign * window_width / 6, wall_center_y, window_bottom_z + window_height / 2), (0, 0, 0), black_window_frame, 0.004, None)

# ---------- white painted wooden table: rounded top, apron and 4 legs ----------

make_rounded_slab("table_top", table_width, table_depth, table_top_thickness, 0.03, 0.008, (0, 0, table_top_z - table_top_thickness / 2), (0, 0, 0), white_painted_wood, None)
table_leg_size = 0.05
table_leg_inset = 0.08
table_leg_height = table_top_z - table_top_thickness
apron_height = 0.08
for leg_side_x in [-1, 1]:
    for leg_side_y in [-1, 1]:
        leg_x = leg_side_x * (table_width / 2 - table_leg_inset)
        leg_y = leg_side_y * (table_depth / 2 - table_leg_inset)
        make_box("table_leg", table_leg_size, table_leg_size, table_leg_height, (leg_x, leg_y, table_leg_height / 2), (0, 0, 0), white_painted_wood, 0.006, None)
apron_z = table_leg_height - apron_height / 2
for apron_side_sign in [-1, 1]:
    make_box("table_apron_long", table_width - 2 * table_leg_inset, 0.022, apron_height, (0, apron_side_sign * (table_depth / 2 - table_leg_inset), apron_z), (0, 0, 0), white_painted_wood, 0.004, None)
    make_box("table_apron_short", 0.022, table_depth - 2 * table_leg_inset, apron_height, (apron_side_sign * (table_width / 2 - table_leg_inset), 0, apron_z), (0, 0, 0), white_painted_wood, 0.004, None)

# ---------- smartphone lying flat, screen up: rounded body, black glass screen, side buttons and a camera bump underneath ----------

phone_width = 0.0716
phone_length = 0.1476
phone_thickness = 0.0078
phone_corner_radius = 0.0095
camera_bump_size = 0.032
camera_bump_height = 0.0015
camera_bump_center_from_bottom_end = phone_length - 0.019

# the pivot is the bottom end edge on the table, the phone tips up a little because it rests on its camera bump
phone_tilt_angle = math.atan(camera_bump_height / camera_bump_center_from_bottom_end)
phone_empty = new_empty("prop_smartphone", (phone_center_x, devices_row_y - phone_length / 2, table_top_z), (phone_tilt_angle, 0, 0), None)

make_rounded_slab("phone_body_frame", phone_width, phone_length, phone_thickness, phone_corner_radius, 0.0022, (0, phone_length / 2, phone_thickness / 2), (0, 0, 0), graphite_phone_frame, phone_empty)
# the blank dark screen covers the whole top, a hair above the frame
make_rounded_slab("phone_screen_glass", phone_width - 0.0012, phone_length - 0.0012, 0.0008, phone_corner_radius - 0.0006, 0.0003, (0, phone_length / 2, phone_thickness - 0.0002), (0, 0, 0), glossy_black_glass, phone_empty)
# the back glass under the body
make_rounded_slab("phone_back_glass", phone_width - 0.0012, phone_length - 0.0012, 0.0006, phone_corner_radius - 0.0006, 0.0002, (0, phone_length / 2, 0.0002), (0, 0, 0), glossy_black_glass, phone_empty)

# camera bump with 2 lenses on the back, near the top end
camera_bump_center_x = phone_width / 2 - 0.019
make_rounded_slab("phone_camera_bump", camera_bump_size, camera_bump_size, camera_bump_height, 0.008, 0.0004, (camera_bump_center_x, camera_bump_center_from_bottom_end, -camera_bump_height / 2), (0, 0, 0), glossy_black_glass, phone_empty)
for lens_offset in [-0.008, 0.008]:
    make_cylinder("phone_camera_lens_ring", 0.0058, camera_bump_height + 0.0002, (camera_bump_center_x, camera_bump_center_from_bottom_end + lens_offset, -camera_bump_height / 2 + 0.0001), (0, 0, 0), graphite_phone_frame, 0.0003, phone_empty)

# power button on the right side, 2 volume buttons on the left side
make_box("phone_power_button", 0.0012, 0.016, 0.0028, (phone_width / 2 + 0.0004, phone_length * 0.62, phone_thickness / 2), (0, 0, 0), graphite_phone_frame, 0.0004, phone_empty)
for volume_button_y in [phone_length * 0.68, phone_length * 0.58]:
    make_box("phone_volume_button", 0.0012, 0.011, 0.0028, (-phone_width / 2 - 0.0004, volume_button_y, phone_thickness / 2), (0, 0, 0), graphite_phone_frame, 0.0004, phone_empty)

# ---------- closed silver laptop lying flat: rubber feet, base, lid, dark seam and a hinge at the back ----------

laptop_width = 0.304
laptop_depth = 0.212
laptop_base_thickness = 0.0075
laptop_lid_thickness = 0.0055
laptop_feet_height = 0.002
laptop_seam_gap = 0.0005
laptop_empty = new_empty("prop_laptop", (laptop_center_x, devices_row_y, table_top_z), (0, 0, 0), None)

for foot_side_x in [-1, 1]:
    for foot_side_y in [-1, 1]:
        make_cylinder("laptop_rubber_foot", 0.005, laptop_feet_height, (foot_side_x * (laptop_width / 2 - 0.03), foot_side_y * (laptop_depth / 2 - 0.025), laptop_feet_height / 2), (0, 0, 0), black_rubber, 0.0, laptop_empty)

laptop_base_center_z = laptop_feet_height + laptop_base_thickness / 2
make_rounded_slab("laptop_base", laptop_width, laptop_depth, laptop_base_thickness, 0.012, 0.002, (0, 0, laptop_base_center_z), (0, 0, 0), brushed_aluminum, laptop_empty)

# the closed lid sits just above the base, the small gap shows a dark rubber seam
laptop_seam_z = laptop_feet_height + laptop_base_thickness + laptop_seam_gap / 2
make_rounded_slab("laptop_screen_seam", laptop_width - 0.004, laptop_depth - 0.004, laptop_seam_gap * 1.5, 0.011, 0.0, (0, 0, laptop_seam_z), (0, 0, 0), black_rubber, laptop_empty)
laptop_lid_center_z = laptop_feet_height + laptop_base_thickness + laptop_seam_gap + laptop_lid_thickness / 2
make_rounded_slab("laptop_lid", laptop_width, laptop_depth, laptop_lid_thickness, 0.012, 0.0018, (0, 0, laptop_lid_center_z), (0, 0, 0), brushed_aluminum, laptop_empty)

# a long round hinge barrel across the back edge, between base and lid
make_cylinder("laptop_hinge", 0.0045, laptop_width - 0.05, (0, laptop_depth / 2 - 0.002, laptop_seam_z), (0, math.pi / 2, 0), dark_aluminum, 0.0008, laptop_empty)

# ---------- small solar panel 40 cm wide, tilted back 15 degrees on a kickstand, facing the camera ----------

solar_panel_width = 0.40
solar_panel_height = 0.28
solar_frame_bar_width = 0.014
solar_frame_depth = 0.012
solar_panel_tilt_angle = math.radians(-15)
solar_panel_feet_height = 0.006

# the pivot is the bottom front edge, children are placed in the panel plane (x across, z up, -y toward the camera)
solar_panel_origin = mathutils.Vector((solar_panel_center_x, devices_row_y, table_top_z + solar_panel_feet_height))
solar_panel_empty = new_empty("prop_solar_panel", tuple(solar_panel_origin), (solar_panel_tilt_angle, 0, 0), None)
panel_middle_z = solar_panel_height / 2

# aluminum frame: top, bottom and 2 side bars
make_box("solar_panel_frame_top", solar_panel_width, solar_frame_depth, solar_frame_bar_width, (0, 0.002, solar_panel_height - solar_frame_bar_width / 2), (0, 0, 0), brushed_aluminum, 0.0015, solar_panel_empty)
make_box("solar_panel_frame_bottom", solar_panel_width, solar_frame_depth, solar_frame_bar_width, (0, 0.002, solar_frame_bar_width / 2), (0, 0, 0), brushed_aluminum, 0.0015, solar_panel_empty)
for frame_side_sign in [-1, 1]:
    make_box("solar_panel_frame_side", solar_frame_bar_width, solar_frame_depth, solar_panel_height - 2 * solar_frame_bar_width, (frame_side_sign * (solar_panel_width / 2 - solar_frame_bar_width / 2), 0.002, panel_middle_z), (0, 0, 0), brushed_aluminum, 0.0015, solar_panel_empty)

# white backsheet behind the cells shows in the thin gaps between them
cell_area_width = solar_panel_width - 2 * solar_frame_bar_width
cell_area_height = solar_panel_height - 2 * solar_frame_bar_width
make_box("solar_panel_backsheet", cell_area_width, 0.003, cell_area_height, (0, 0.002, panel_middle_z), (0, 0, 0), solar_backsheet_white, 0.0, solar_panel_empty)

# 6 by 4 dark blue cells with clipped corners, the rotation turns each flat slab upright to face the camera
cell_column_count = 6
cell_row_count = 4
cell_gap = 0.003
cell_pitch_x = cell_area_width / cell_column_count
cell_pitch_z = cell_area_height / cell_row_count
for cell_column_index in range(cell_column_count):
    cell_x = -cell_area_width / 2 + cell_pitch_x * (cell_column_index + 0.5)
    for cell_row_index in range(cell_row_count):
        cell_z = solar_frame_bar_width + cell_pitch_z * (cell_row_index + 0.5)
        make_rounded_slab("solar_panel_cell", cell_pitch_x - cell_gap, cell_pitch_z - cell_gap, 0.0012, 0.006, 0.0, (cell_x, -0.0001, cell_z), (math.pi / 2, 0, 0), dark_blue_solar_cell, solar_panel_empty)
    # 2 silver busbars run up each column of cells
    for busbar_offset in [-cell_pitch_x / 4, cell_pitch_x / 4]:
        make_box("solar_panel_busbar", 0.0016, 0.0004, cell_area_height - 0.004, (cell_x + busbar_offset, -0.0009, panel_middle_z), (0, 0, 0), silver_grid_line, 0.0, solar_panel_empty)

# rubber feet under the bottom frame bar and a hinge bracket on the back for the kickstand
for foot_side_sign in [-1, 1]:
    make_box("solar_panel_rubber_foot", 0.03, 0.018, solar_panel_feet_height, (foot_side_sign * 0.15, 0.002, -solar_panel_feet_height / 2), (0, 0, 0), black_rubber, 0.0015, solar_panel_empty)
stand_attach_height = 0.17
make_box("solar_panel_stand_hinge_bracket", 0.28, 0.008, 0.024, (0, 0.012, stand_attach_height), (0, 0, 0), dark_aluminum, 0.002, solar_panel_empty)

# 2 kickstand legs from the bracket down and back to the table, joined by a foot bar
solar_panel_tilt_matrix = mathutils.Matrix.Rotation(solar_panel_tilt_angle, 3, "X")
for leg_side_sign in [-1, 1]:
    leg_attach_point = solar_panel_origin + solar_panel_tilt_matrix @ mathutils.Vector((leg_side_sign * 0.12, 0.014, stand_attach_height))
    leg_foot_point = mathutils.Vector((leg_attach_point.x, leg_attach_point.y + 0.1, table_top_z + 0.004))
    make_strut("solar_panel_stand_leg", leg_attach_point, leg_foot_point, 0.012, 0.005, dark_aluminum, 0.0015)
make_box("solar_panel_stand_foot_bar", 0.26, 0.014, 0.007, (solar_panel_center_x, leg_foot_point.y, table_top_z + 0.0035), (0, 0, 0), dark_aluminum, 0.002, None)

# ---------- outside: a sunny grass hillside rising away from the window ----------

hill_tilt_angle = math.atan(hill_slope)
hill_start_y = wall_inner_y
hill_end_y = 81.0
hill_center_y = (hill_start_y + hill_end_y) / 2
bpy.ops.mesh.primitive_plane_add(size=1, location=(0, hill_center_y, get_hill_height(hill_center_y)), rotation=(hill_tilt_angle, 0, 0))
outdoor_ground = bpy.context.object
outdoor_ground.name = "ground_outdoor_grass"
outdoor_ground.data.transform(mathutils.Matrix.Diagonal((200.0, (hill_end_y - hill_start_y) / math.cos(hill_tilt_angle), 1, 1)))
finish_object(outdoor_ground, outdoor_grass, 0.0, None)

# ---------- solar farm: 10 rows of tilted panel modules on steel beams and posts, repeated with array modifiers ----------

solar_farm_row_count = 10
solar_farm_first_row_y = 7.0
solar_farm_row_spacing = 4.5
solar_farm_start_x = -36.0
for farm_row_index in range(solar_farm_row_count):
    farm_row_y = solar_farm_first_row_y + farm_row_index * solar_farm_row_spacing
    farm_ground_z = get_hill_height(farm_row_y)

    # 1 m by 2 m modules tilted 25 degrees toward the camera and the sky, 70 in a row with small gaps
    farm_modules = make_box("solar_farm_row_modules", 1.0, 2.0, 0.04, (solar_farm_start_x, farm_row_y, farm_ground_z + 1.15), (math.radians(25), 0, 0), far_solar_panel_blue, 0.01, None)
    module_array_modifier = farm_modules.modifiers.new("module_row", "ARRAY")
    module_array_modifier.count = 70
    module_array_modifier.relative_offset_displace = (1.03, 0, 0)

    # a long steel beam under the modules
    make_box("solar_farm_row_beam", 72.0, 0.1, 0.1, (0, farm_row_y + 0.1, farm_ground_z + 1.0), (0, 0, 0), galvanized_steel, 0.01, None)

    # steel posts every 4 m
    farm_post = make_box("solar_farm_row_posts", 0.09, 0.09, 1.0 + 0.3, (solar_farm_start_x, farm_row_y + 0.1, farm_ground_z + 0.5 - 0.15), (0, 0, 0), galvanized_steel, 0.01, None)
    post_array_modifier = farm_post.modifiers.new("post_row", "ARRAY")
    post_array_modifier.count = 19
    post_array_modifier.use_relative_offset = False
    post_array_modifier.use_constant_offset = True
    post_array_modifier.constant_offset_displace = (4.0, 0, 0)

# ---------- world: a sunny pale blue sky HDRI from Poly Haven (a plain pale blue sky if none is found) ----------

world = bpy.data.worlds.new("sunny_sky")
scene.world = world
world.use_nodes = True
world_background_node = world.node_tree.nodes["Background"]
world_background_node.inputs["Strength"].default_value = 1.0

sky_hdri_asset_id = find_asset_id("hdris", ["clear_puresky", "puresky", "sunny"])
if sky_hdri_asset_id is not None:
    environment_node = world.node_tree.nodes.new("ShaderNodeTexEnvironment")
    environment_node.image = bpy.data.images.load(download_hdri(sky_hdri_asset_id))
    world.node_tree.links.new(environment_node.outputs["Color"], world_background_node.inputs["Color"])
else:
    world_background_node.inputs["Color"].default_value = (0.62, 0.78, 1.0, 1.0)

# the sun light below gives the shadows, so the sun inside the sky picture casts none (Blender 4.2 and later)
if hasattr(world, "use_sun_shadow"):
    world.use_sun_shadow = False

# ---------- lights ----------

# bright warm sun, low in the sky behind the window so it pours in over the table, a wide angle keeps the shadows soft
sun_elevation = math.radians(26)
sun_side_angle = math.radians(15)
sun_direction = mathutils.Vector((math.sin(sun_side_angle) * math.cos(sun_elevation), -math.cos(sun_side_angle) * math.cos(sun_elevation), -math.sin(sun_elevation)))
bpy.ops.object.light_add(type="SUN", location=(0, 6, 4))
warm_sun = bpy.context.object
warm_sun.name = "warm_sun_through_window"
warm_sun.rotation_euler = sun_direction.to_track_quat("-Z", "Y").to_euler()
warm_sun.data.color = (1.0, 0.9, 0.75)
warm_sun.data.energy = 3.5
warm_sun.data.angle = math.radians(6)

# the middle of the laptop is the point the lights and the focus use
devices_focus_target = new_empty("devices_focus_target", (laptop_center_x, devices_row_y, table_top_z + 0.02), (0, 0, 0), None)

# soft white fill from behind the camera, a big area light so it stays soft
bpy.ops.object.light_add(type="AREA", location=(-1.0, -3.4, 2.2))
soft_white_fill = bpy.context.object
soft_white_fill.name = "soft_white_fill_light"
soft_white_fill.data.shape = "RECTANGLE"
soft_white_fill.data.size = 2.5
soft_white_fill.data.size_y = 2.0
soft_white_fill.data.color = (1.0, 1.0, 1.0)
soft_white_fill.data.energy = 200.0
fill_track_constraint = soft_white_fill.constraints.new("TRACK_TO")
fill_track_constraint.target = devices_focus_target
fill_track_constraint.track_axis = "TRACK_NEGATIVE_Z"
fill_track_constraint.up_axis = "UP_Y"

# sun glint: a small warm disk light in front of and above the panel, its mirror reflection is seen in the glossy cells
# it slides from left to right over the whole scene, so the bright glint sweeps across the solar panel
solar_panel_face_center = solar_panel_origin + solar_panel_tilt_matrix @ mathutils.Vector((0, 0, panel_middle_z))
solar_panel_glint_target = new_empty("solar_panel_glint_target", tuple(solar_panel_face_center), (0, 0, 0), None)
glint_light_y = -1.66
glint_light_z = 1.8
bpy.ops.object.light_add(type="AREA", location=(-0.2, glint_light_y, glint_light_z))
sun_glint_light = bpy.context.object
sun_glint_light.name = "sun_glint_light"
sun_glint_light.data.shape = "DISK"
sun_glint_light.data.size = 0.3
sun_glint_light.data.color = (1.0, 0.88, 0.7)
sun_glint_light.data.energy = 80.0
glint_track_constraint = sun_glint_light.constraints.new("TRACK_TO")
glint_track_constraint.target = solar_panel_glint_target
glint_track_constraint.track_axis = "TRACK_NEGATIVE_Z"
glint_track_constraint.up_axis = "UP_Y"

sun_glint_light.location = (-0.2, glint_light_y, glint_light_z)
sun_glint_light.keyframe_insert("location", frame=1)
sun_glint_light.location = (1.6, glint_light_y, glint_light_z)
sun_glint_light.keyframe_insert("location", frame=total_frame_count)

# ---------- camera: 1 m high, 50 mm lens, looking past the devices to the window, push in from 1.5 m to 1.1 m ----------

# the aim point is on the wall line, a little below eye height, so the devices sit low and the window fills the back
camera_look_target = new_empty("camera_look_target", (camera_x, wall_inner_y, camera_height_z - (wall_inner_y - camera_start_y) * math.tan(math.radians(3))), (0, 0, 0), None)

bpy.ops.object.camera_add(location=(camera_x, camera_start_y, camera_height_z))
camera = bpy.context.object
scene.camera = camera
camera.data.lens = 50
camera_track_constraint = camera.constraints.new("TRACK_TO")
camera_track_constraint.target = camera_look_target
camera_track_constraint.track_axis = "TRACK_NEGATIVE_Z"
camera_track_constraint.up_axis = "UP_Y"

camera.location = (camera_x, camera_start_y, camera_height_z)
camera.keyframe_insert("location", frame=1)
camera.location = (camera_x, camera_end_y, camera_height_z)
camera.keyframe_insert("location", frame=total_frame_count)

# shallow depth of field, always focused on the devices, the window view melts into a bright blur
camera.data.dof.use_dof = True
camera.data.dof.focus_object = devices_focus_target
camera.data.dof.aperture_fstop = 2.8

# ---------- Poly Haven textures: wood for the table and floor, grass for the hillside ----------

table_wood_asset_id = find_asset_id("textures", ["wood_table", "fine_grained_wood", "plywood", "wood_planks", "wood"])
floor_wood_asset_id = find_asset_id("textures", ["laminate_floor", "wood_floor", "wooden_floor", "plank_flooring"])
grass_asset_id = find_asset_id("textures", ["aerial_grass_rock", "grass", "meadow"])

# white paint over wood: the screen blend lifts the wood toward white so only a soft grain shows through
if table_wood_asset_id is not None:
    apply_polyhaven_texture(white_painted_wood, table_wood_asset_id, 0.8, (0.86, 0.86, 0.85, 1), 0.95, "SCREEN")
else:
    apply_procedural_variation(white_painted_wood, 8.0, 6.0)

# light oak floor
if floor_wood_asset_id is not None:
    apply_polyhaven_texture(light_oak_floor, floor_wood_asset_id, 0.5, (1.0, 0.95, 0.88, 1), 0.3, "MULTIPLY")
else:
    apply_procedural_variation(light_oak_floor, 4.0, 8.0)

# sunny green grass on the hillside
if grass_asset_id is not None:
    apply_polyhaven_texture(outdoor_grass, grass_asset_id, 0.25, (0.85, 1.0, 0.7, 1), 0.5, "MULTIPLY")
else:
    apply_procedural_variation(outdoor_grass, 0.5, 1.0)

# brushed streaks on the aluminum, soft variation on the wall paint and the steel
apply_procedural_variation(brushed_aluminum, 300.0, 25.0)
apply_procedural_variation(white_wall_paint, 3.0, 1.0)
apply_procedural_variation(galvanized_steel, 20.0, 4.0)

# ---------- render settings ----------

scene.render.engine = "BLENDER_EEVEE"
scene.eevee.taa_render_samples = 64
scene.eevee.use_raytracing = True
scene.render.resolution_x = 1920
scene.render.resolution_y = 1080
scene.render.resolution_percentage = 100
scene.render.fps = frames_per_second
scene.frame_start = 1
scene.frame_end = total_frame_count

if is_video_mode:
    # video mode: every frame as an H264 mp4
    scene.render.image_settings.media_type = "VIDEO"
    scene.render.image_settings.file_format = "FFMPEG"
    scene.render.ffmpeg.format = "MPEG4"
    scene.render.ffmpeg.codec = "H264"
    scene.render.filepath = script_arguments[1]
    bpy.ops.render.render(animation=True)
else:
    # still mode: only the middle frame as a JPEG
    scene.frame_set(middle_frame_number)
    scene.render.image_settings.media_type = "IMAGE"
    scene.render.image_settings.file_format = "JPEG"
    scene.render.filepath = still_image_path
    bpy.ops.render.render(write_still=True)
