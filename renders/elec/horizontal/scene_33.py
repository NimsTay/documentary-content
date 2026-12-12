# Scene 33: bright modern room, white wooden table with a smartphone, a closed laptop and a small solar panel, window onto a solar farm
# Still (middle frame, jpg):  blender --background --python scene_33.py
# Video (all frames):         blender --background --python scene_33.py -- video /path/to/scene_33.mp4
# No assets in the elec assets folder fit this scene (no phone, laptop or panel files), so every object is built here.
# Poly Haven gives the wood floor, table wood, grass and the sunny sky HDRI.

import bpy
import math
import os
import sys
import json
import urllib.request

output_folder = "/Users/nimstay/Desktop/DEV/documentary_app/documentary-content/renders/elec/horizontal"
scene_name = "scene_33"
polyhaven_cache_folder = output_folder + "/polyhaven_cache"

# ---------- still or video mode ----------

arguments_after_dashes = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
is_video_mode = len(arguments_after_dashes) >= 2 and arguments_after_dashes[0] == "video"

duration_seconds = 16.16
frames_per_second = 24
total_frames = math.ceil(duration_seconds * frames_per_second)
print(f"Total frames: {total_frames}")
middle_frame = round(total_frames / 2)

# ---------- Poly Haven helper functions ----------

request_headers = {"User-Agent": "blender-scene-script"}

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
    # asset_type is "textures", "models" or "hdris"; returns the first asset whose id contains a keyword as a whole word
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

def apply_polyhaven_texture(material, asset_id, tiles_per_meter, tint_color, tint_amount):
    # color, roughness and normal come from Poly Haven; tint_amount 0 keeps the texture color, 1 gives the pure tint color
    map_paths = download_texture_maps(asset_id)
    nodes = material.node_tree.nodes
    links = material.node_tree.links
    principled_node = nodes.get("Principled BSDF")

    texture_coordinate_node = nodes.new("ShaderNodeTexCoord")
    mapping_node = nodes.new("ShaderNodeMapping")
    mapping_node.inputs["Scale"].default_value = (tiles_per_meter, tiles_per_meter, tiles_per_meter)
    links.new(texture_coordinate_node.outputs["Object"], mapping_node.inputs["Vector"])

    color_image_node = make_image_node(material, map_paths["Diffuse"], True, mapping_node)
    roughness_image_node = make_image_node(material, map_paths["Rough"], False, mapping_node)
    normal_image_node = make_image_node(material, map_paths["nor_gl"], False, mapping_node)

    tint_mix_node = nodes.new("ShaderNodeMixRGB")
    tint_mix_node.blend_type = "MIX"
    tint_mix_node.inputs["Fac"].default_value = tint_amount
    tint_mix_node.inputs["Color2"].default_value = tint_color
    links.new(color_image_node.outputs["Color"], tint_mix_node.inputs["Color1"])
    links.new(tint_mix_node.outputs["Color"], principled_node.inputs["Base Color"])
    links.new(roughness_image_node.outputs["Color"], principled_node.inputs["Roughness"])

    normal_map_node = nodes.new("ShaderNodeNormalMap")
    links.new(normal_image_node.outputs["Color"], normal_map_node.inputs["Color"])
    links.new(normal_map_node.outputs["Normal"], principled_node.inputs["Normal"])

# ---------- material and shape helper functions ----------

def make_material(material_name, base_color, metallic, roughness):
    material = bpy.data.materials.new(material_name)
    material.use_nodes = True
    principled_node = material.node_tree.nodes["Principled BSDF"]
    principled_node.inputs["Base Color"].default_value = base_color
    principled_node.inputs["Metallic"].default_value = metallic
    principled_node.inputs["Roughness"].default_value = roughness
    return material

def add_brushed_lines(material, bump_strength):
    # fine stretched noise as a bump map gives the brushed metal look
    nodes = material.node_tree.nodes
    links = material.node_tree.links
    texture_coordinate_node = nodes.new("ShaderNodeTexCoord")
    mapping_node = nodes.new("ShaderNodeMapping")
    mapping_node.inputs["Scale"].default_value = (3, 400, 3)
    noise_node = nodes.new("ShaderNodeTexNoise")
    noise_node.inputs["Scale"].default_value = 8.0
    bump_node = nodes.new("ShaderNodeBump")
    bump_node.inputs["Strength"].default_value = bump_strength
    links.new(texture_coordinate_node.outputs["Object"], mapping_node.inputs["Vector"])
    links.new(mapping_node.outputs["Vector"], noise_node.inputs["Vector"])
    links.new(noise_node.outputs["Fac"], bump_node.inputs["Height"])
    links.new(bump_node.outputs["Normal"], material.node_tree.nodes["Principled BSDF"].inputs["Normal"])

def make_solar_cell_material(material_name, columns, rows, add_glint):
    # dark blue cells with silver grid lines (brick texture with no offset is a square grid), optional glint band that sweeps across
    material = make_material(material_name, (0.02, 0.05, 0.2, 1), 0.3, 0.15)
    nodes = material.node_tree.nodes
    links = material.node_tree.links
    principled_node = nodes.get("Principled BSDF")

    texture_coordinate_node = nodes.new("ShaderNodeTexCoord")
    grid_mapping_node = nodes.new("ShaderNodeMapping")
    grid_mapping_node.inputs["Scale"].default_value = (columns, rows, 1)
    grid_node = nodes.new("ShaderNodeTexBrick")
    grid_node.offset = 0.0
    grid_node.inputs["Color1"].default_value = (0.02, 0.05, 0.22, 1)
    grid_node.inputs["Color2"].default_value = (0.025, 0.06, 0.25, 1)
    grid_node.inputs["Mortar"].default_value = (0.8, 0.82, 0.85, 1)
    grid_node.inputs["Mortar Size"].default_value = 0.02
    grid_node.inputs["Brick Width"].default_value = 1.0
    grid_node.inputs["Row Height"].default_value = 1.0
    links.new(texture_coordinate_node.outputs["Generated"], grid_mapping_node.inputs["Vector"])
    links.new(grid_mapping_node.outputs["Vector"], grid_node.inputs["Vector"])
    links.new(grid_node.outputs["Color"], principled_node.inputs["Base Color"])

    if not add_glint:
        return material

    # glint: a thin bright diagonal band where (x + y) - progress is near 0.5, progress is keyframed
    separate_node = nodes.new("ShaderNodeSeparateXYZ")
    add_node = nodes.new("ShaderNodeMath")
    add_node.operation = "ADD"
    subtract_node = nodes.new("ShaderNodeMath")
    subtract_node.operation = "SUBTRACT"
    progress_node = nodes.new("ShaderNodeValue")
    band_ramp_node = nodes.new("ShaderNodeValToRGB")
    band_ramp_node.color_ramp.elements[0].position = 0.45
    band_ramp_node.color_ramp.elements[0].color = (0, 0, 0, 1)
    band_ramp_node.color_ramp.elements[1].position = 0.5
    band_ramp_node.color_ramp.elements[1].color = (1, 1, 1, 1)
    band_end_element = band_ramp_node.color_ramp.elements.new(0.56)
    band_end_element.color = (0, 0, 0, 1)
    strength_node = nodes.new("ShaderNodeMath")
    strength_node.operation = "MULTIPLY"
    strength_node.inputs[1].default_value = 2.5
    links.new(texture_coordinate_node.outputs["Generated"], separate_node.inputs["Vector"])
    links.new(separate_node.outputs["X"], add_node.inputs[0])
    links.new(separate_node.outputs["Y"], add_node.inputs[1])
    links.new(add_node.outputs["Value"], subtract_node.inputs[0])
    links.new(progress_node.outputs["Value"], subtract_node.inputs[1])
    links.new(subtract_node.outputs["Value"], band_ramp_node.inputs["Fac"])
    links.new(band_ramp_node.outputs["Color"], strength_node.inputs[0])
    links.new(strength_node.outputs["Value"], principled_node.inputs["Emission Strength"])
    principled_node.inputs["Emission Color"].default_value = (1, 1, 1, 1)
    progress_node.outputs[0].default_value = -0.6
    progress_node.outputs[0].keyframe_insert("default_value", frame=1)
    progress_node.outputs[0].default_value = 1.7
    progress_node.outputs[0].keyframe_insert("default_value", frame=total_frames)
    return material

def make_box(object_name, size_x, size_y, size_z, location, material, bevel_width=0.003):
    # box with real dimensions in the mesh (not in the scale) so the bevel is even, smooth shaded
    bpy.ops.mesh.primitive_cube_add(location=location)
    box_object = bpy.context.object
    box_object.name = object_name
    for vertex in box_object.data.vertices:
        vertex.co.x *= size_x / 2
        vertex.co.y *= size_y / 2
        vertex.co.z *= size_z / 2
    box_object.data.materials.append(material)
    for polygon in box_object.data.polygons:
        polygon.use_smooth = True
    if bevel_width > 0:
        bevel_modifier = box_object.modifiers.new("edge_bevel", "BEVEL")
        bevel_modifier.width = bevel_width
        bevel_modifier.segments = 3
        bevel_modifier.harden_normals = True
    return box_object

def make_rounded_slab(object_name, width_x, length_y, thickness, corner_radius, location, material):
    # flat rectangle with rounded corners, extruded upward, with softly rounded edges. location is the bottom center
    bpy.ops.mesh.primitive_plane_add(location=location)
    slab_object = bpy.context.object
    slab_object.name = object_name
    for vertex in slab_object.data.vertices:
        vertex.co.x *= width_x / 2
        vertex.co.y *= length_y / 2
    slab_object.data.materials.append(material)
    for polygon in slab_object.data.polygons:
        polygon.use_smooth = True
    corner_modifier = slab_object.modifiers.new("round_corners", "BEVEL")
    corner_modifier.affect = "VERTICES"
    corner_modifier.limit_method = "NONE"
    corner_modifier.width = corner_radius
    corner_modifier.segments = 8
    thickness_modifier = slab_object.modifiers.new("thickness", "SOLIDIFY")
    thickness_modifier.thickness = thickness
    thickness_modifier.offset = 1
    edge_modifier = slab_object.modifiers.new("soft_edges", "BEVEL")
    edge_modifier.width = min(thickness / 3, 0.002)
    edge_modifier.segments = 3
    edge_modifier.harden_normals = True
    return slab_object

def point_at(pointing_object, target_object):
    # makes cameras and lights look at the target (their -Z axis points at it)
    track_constraint = pointing_object.constraints.new("TRACK_TO")
    track_constraint.target = target_object
    track_constraint.track_axis = "TRACK_NEGATIVE_Z"
    track_constraint.up_axis = "UP_Y"

def make_empty(empty_name, location):
    empty_object = bpy.data.objects.new(empty_name, None)
    empty_object.location = location
    bpy.context.scene.collection.objects.link(empty_object)
    return empty_object

def smoothstep(progress):
    # smooth ease in and ease out from 0 to 1
    return progress * progress * (3 - 2 * progress)

# ---------- empty scene ----------

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene

# ---------- materials ----------

white_paint = make_material("white_painted_wood", (0.95, 0.95, 0.93, 1), 0.0, 0.5)
floor_wood = make_material("light_floor_wood", (0.6, 0.45, 0.3, 1), 0.0, 0.5)
grass_ground = make_material("sunny_grass", (0.2, 0.35, 0.1, 1), 0.0, 0.9)
wall_plaster = make_material("white_plaster", (0.95, 0.95, 0.95, 1), 0.0, 0.85)
black_frame_metal = make_material("thin_black_window_frame", (0.01, 0.01, 0.01, 1), 0.6, 0.4)
black_glass = make_material("glossy_black_glass", (0.005, 0.005, 0.007, 1), 0.0, 0.04)
graphite_aluminum = make_material("graphite_aluminum", (0.12, 0.12, 0.13, 1), 1.0, 0.3)
brushed_aluminum = make_material("brushed_aluminum", (0.8, 0.8, 0.82, 1), 1.0, 0.35)
add_brushed_lines(brushed_aluminum, 0.08)
panel_frame_aluminum = make_material("silver_panel_frame", (0.75, 0.76, 0.78, 1), 1.0, 0.3)
table_solar_cells = make_solar_cell_material("dark_blue_solar_cells", 6, 10, True)
farm_solar_cells = make_solar_cell_material("farm_solar_cells", 24, 4, False)

# Poly Haven textures: floor wood, table wood (mostly painted white, grain still shows) and grass
floor_asset_id = find_asset_id("textures", ["wood_floor", "wood_planks", "plank", "wood"])
if floor_asset_id:
    apply_polyhaven_texture(floor_wood, floor_asset_id, 0.5, (1, 1, 1, 1), 0.0)
table_asset_id = find_asset_id("textures", ["wood_table", "painted_wood", "wood_planks", "wood"])
if table_asset_id:
    apply_polyhaven_texture(white_paint, table_asset_id, 1.0, (0.95, 0.95, 0.93, 1), 0.88)
grass_asset_id = find_asset_id("textures", ["grass", "aerial_grass_rock", "dry_ground"])
if grass_asset_id:
    apply_polyhaven_texture(grass_ground, grass_asset_id, 0.25, (1, 1, 1, 1), 0.0)

# ---------- room: floor, ceiling, walls and the window wall with a large opening ----------

make_box("floor_room", 7, 7, 0.1, (0, 1.0, -0.05), floor_wood, 0)
make_box("ceiling_room", 7, 7, 0.1, (0, 1.0, 3.05), wall_plaster, 0)
make_box("wall_left", 0.2, 7, 3, (-3.6, 1.0, 1.5), wall_plaster, 0)
make_box("wall_right", 0.2, 7, 3, (3.6, 1.0, 1.5), wall_plaster, 0)
make_box("wall_behind_camera", 7, 0.2, 3, (0, -2.4, 1.5), wall_plaster, 0)

# window wall at y = 4.5 (3 m behind the table), opening from x -1.8 to 1.8 and z 0.3 to 2.6
make_box("wall_window_left", 1.8, 0.2, 3, (-2.7, 4.6, 1.5), wall_plaster, 0)
make_box("wall_window_right", 1.8, 0.2, 3, (2.7, 4.6, 1.5), wall_plaster, 0)
make_box("wall_window_below", 3.6, 0.2, 0.3, (0, 4.6, 0.15), wall_plaster, 0)
make_box("wall_window_above", 3.6, 0.2, 0.4, (0, 4.6, 2.8), wall_plaster, 0)

# thin black window frame: outer border and two vertical bars
make_box("window_frame_left", 0.05, 0.08, 2.3, (-1.775, 4.6, 1.45), black_frame_metal, 0.004)
make_box("window_frame_right", 0.05, 0.08, 2.3, (1.775, 4.6, 1.45), black_frame_metal, 0.004)
make_box("window_frame_bottom", 3.6, 0.08, 0.05, (0, 4.6, 0.325), black_frame_metal, 0.004)
make_box("window_frame_top", 3.6, 0.08, 0.05, (0, 4.6, 2.575), black_frame_metal, 0.004)
make_box("window_frame_bar_left", 0.04, 0.08, 2.3, (-0.6, 4.6, 1.45), black_frame_metal, 0.004)
make_box("window_frame_bar_right", 0.04, 0.08, 2.3, (0.6, 4.6, 1.45), black_frame_metal, 0.004)

# ---------- outdoors: grass ground and rows of tilted solar panels in the sun ----------

make_box("ground_outdoor", 140, 90, 0.1, (0, 49.7, -0.05), grass_ground, 0)

farm_row_number = 0
for row_y in range(10, 55, 5):
    for column_x in [-24, -12, 0, 12, 24]:
        farm_row = make_box("farm_panel_row_" + str(farm_row_number), 11, 2.0, 0.06, (column_x, row_y, 0.8), farm_solar_cells, 0.01)
        farm_row.rotation_euler = (math.radians(30), 0, 0)
        farm_row_number += 1

# ---------- white wooden table, 2 m wide, center 1.5 m in front of the camera start (y = 1.5), top at 0.75 m ----------

table_center_y = 1.5
table_top_z = 0.75
make_box("table_top", 2.0, 0.8, 0.04, (0, table_center_y, 0.73), white_paint, 0.008)
for leg_x in [-0.92, 0.92]:
    for leg_y in [table_center_y - 0.33, table_center_y + 0.33]:
        make_box("table_leg", 0.07, 0.07, 0.71, (leg_x, leg_y, 0.355), white_paint, 0.006)

# ---------- smartphone on the left (x = -0.4): rounded body, glossy black screen, camera bump on the back ----------

phone_x = -0.4
phone_body = make_rounded_slab("phone_body", 0.0746, 0.1471, 0.0078, 0.011, (phone_x, table_center_y, table_top_z), graphite_aluminum)
phone_screen = make_rounded_slab("phone_screen", 0.0712, 0.1436, 0.0006, 0.009, (phone_x, table_center_y, table_top_z + 0.0078), black_glass)
# the camera bump sits on the back, so it is under the phone and sinks into the table top
phone_camera_bump = make_rounded_slab("phone_camera_bump", 0.032, 0.032, 0.0035, 0.008, (phone_x + 0.015, table_center_y + 0.05, table_top_z - 0.0035), black_glass)

# ---------- closed silver laptop in the center (x = 0): base, lid, hinge ----------

laptop_base = make_rounded_slab("laptop_base", 0.30, 0.21, 0.012, 0.01, (0, table_center_y, table_top_z), brushed_aluminum)
laptop_lid = make_rounded_slab("laptop_lid", 0.30, 0.21, 0.006, 0.01, (0, table_center_y, table_top_z + 0.012), brushed_aluminum)
bpy.ops.mesh.primitive_cylinder_add(radius=0.0065, depth=0.26, location=(0, table_center_y + 0.105, table_top_z + 0.012), rotation=(0, math.pi / 2, 0))
laptop_hinge = bpy.context.object
laptop_hinge.name = "laptop_hinge"
laptop_hinge.data.materials.append(graphite_aluminum)
for polygon in laptop_hinge.data.polygons:
    polygon.use_smooth = True

# ---------- small solar panel on the right (x = 0.4): base plate, post, frame, cell grid, tilted back 15 degrees, facing the camera ----------

panel_x = 0.4
make_rounded_slab("solar_stand_base", 0.2, 0.14, 0.01, 0.01, (panel_x, table_center_y, table_top_z), graphite_aluminum)
make_box("solar_stand_post", 0.03, 0.02, 0.09, (panel_x, table_center_y + 0.03, table_top_z + 0.055), graphite_aluminum, 0.003)

panel_group = make_empty("solar_panel_group", (panel_x, table_center_y, table_top_z + 0.015))
panel_group.rotation_euler = (math.radians(-15), 0, 0)
# frame and cells are built flat (top faces +Z) and stood up by turning 90 degrees around X, so they face the camera (-Y)
solar_frame = make_box("solar_panel_frame", 0.4, 0.3, 0.025, (0, 0, 0.15), panel_frame_aluminum, 0.003)
solar_cells = make_box("solar_panel_cells", 0.37, 0.27, 0.004, (0, -0.0115, 0.15), table_solar_cells, 0.0005)
for panel_part in [solar_frame, solar_cells]:
    panel_part.rotation_euler = (math.pi / 2, 0, 0)
    panel_part.parent = panel_group

# ---------- world: sunny sky HDRI from Poly Haven (pale blue sky color if none is found) ----------

world = bpy.data.worlds.new("sunny_pale_blue_sky")
scene.world = world
world.use_nodes = True
world_background_node = world.node_tree.nodes["Background"]
world_background_node.inputs["Color"].default_value = (0.55, 0.75, 1.0, 1)
world_background_node.inputs["Strength"].default_value = 0.8
sky_asset_id = find_asset_id("hdris", ["sunny", "noon", "midday", "clear", "sky"])
if sky_asset_id:
    sky_image_node = world.node_tree.nodes.new("ShaderNodeTexEnvironment")
    sky_image_node.image = bpy.data.images.load(download_hdri(sky_asset_id))
    world.node_tree.links.new(sky_image_node.outputs["Color"], world_background_node.inputs["Color"])

# ---------- light: warm low sun through the window that slowly moves across the table, soft white fill ----------

# the sun is outside the window and shines toward the camera, 15 degrees above the horizon, so the beam lands on the table
bpy.ops.object.light_add(type="SUN", rotation=(math.radians(-75), 0, math.radians(-14)))
warm_sun = bpy.context.object
warm_sun.data.color = (1.0, 0.88, 0.7)
warm_sun.data.energy = 7.0
warm_sun.data.angle = math.radians(3)
warm_sun.keyframe_insert("rotation_euler", frame=1)
warm_sun.rotation_euler = (math.radians(-73), 0, math.radians(14))
warm_sun.keyframe_insert("rotation_euler", frame=total_frames)

table_look_target = make_empty("table_center_target", (0, table_center_y, 0.8))
bpy.ops.object.light_add(type="AREA", location=(0, -1.8, 2.6))
soft_white_fill = bpy.context.object
soft_white_fill.data.color = (1, 1, 1)
soft_white_fill.data.energy = 150
soft_white_fill.data.shape = "SQUARE"
soft_white_fill.data.size = 3.0
point_at(soft_white_fill, table_look_target)

# ---------- camera: 50 mm, starts 1 m high and 1.5 m from the table, pushes in to 0.9 m, arcs 20 degrees right, rises 0.15 m ----------

camera_look_target = make_empty("camera_look_target", (0, 2.0, 0.9))
focus_target = make_empty("focus_target", (phone_x, table_center_y, table_top_z + 0.01))

bpy.ops.object.camera_add(location=(0, 0, 1.0))
camera = bpy.context.object
scene.camera = camera
camera.data.lens = 50
camera.data.dof.use_dof = True
camera.data.dof.aperture_fstop = 1.8
camera.data.dof.focus_object = focus_target
point_at(camera, camera_look_target)

# one keyframe every 4 frames with smooth ease in and out of the whole move
keyframe_frames = list(range(1, total_frames, 4)) + [total_frames]
for frame_number in keyframe_frames:
    move_progress = smoothstep((frame_number - 1) / (total_frames - 1))
    distance_to_table = 1.5 + (0.9 - 1.5) * move_progress
    arc_angle = math.radians(20) * move_progress
    camera.location = (distance_to_table * math.sin(arc_angle), table_center_y - distance_to_table * math.cos(arc_angle), 1.0 + 0.15 * move_progress)
    camera.keyframe_insert("location", frame=frame_number)
    # the look target slides toward the panel side as the camera comes close, so the panel stays in frame
    camera_look_target.location = (0.3 * move_progress, 2.0 - 0.4 * move_progress, 0.9 - 0.05 * move_progress)
    camera_look_target.keyframe_insert("location", frame=frame_number)

# focus holds on the smartphone, then shifts to the solar panel, then holds there
phone_focus_point = (phone_x, table_center_y, table_top_z + 0.01)
panel_focus_point = (panel_x, table_center_y - 0.02, table_top_z + 0.17)
for focus_frame, focus_point in [(1, phone_focus_point), (round(total_frames * 0.3), phone_focus_point), (round(total_frames * 0.8), panel_focus_point), (total_frames, panel_focus_point)]:
    focus_target.location = focus_point
    focus_target.keyframe_insert("location", frame=focus_frame)

# ---------- render settings ----------

scene.render.engine = "BLENDER_EEVEE"
scene.eevee.use_raytracing = True
scene.render.resolution_x = 1920
scene.render.resolution_y = 1080
scene.render.resolution_percentage = 100
scene.render.fps = frames_per_second
scene.frame_start = 1
scene.frame_end = total_frames

if is_video_mode:
    scene.render.image_settings.media_type = "VIDEO"
    scene.render.image_settings.file_format = "FFMPEG"
    scene.render.ffmpeg.format = "MPEG4"
    scene.render.ffmpeg.codec = "H264"
    scene.render.filepath = arguments_after_dashes[1]
    bpy.app.handlers.render_post.append(lambda scene, *args: print(f"Rendered frame {scene.frame_current}/{total_frames}"))
    bpy.ops.render.render(animation=True)
else:
    scene.render.image_settings.media_type = "IMAGE"
    scene.render.image_settings.file_format = "JPEG"
    scene.render.filepath = output_folder + "/" + scene_name + ".jpg"
    scene.frame_set(middle_frame)
    bpy.ops.render.render(write_still=True)
