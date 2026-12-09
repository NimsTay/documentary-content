# Scene 37 (elec): a quiet present-day suburban street at night, a peaceful closing shot.
# A white two-story house with glowing windows and a lit porch light, 4 more houses receding to the right,
# a wooden power pole with a crossarm, transformer and 3 wires running to the houses, lawn and sidewalk in front.
# The camera pulls out slowly from 12 m to 20 m, and all lights fade to black over the last 30 frames.
#
# Still (middle frame, default):  blender --background --python scene_37.py
# Video (all frames):             blender --background --python scene_37.py -- video /Users/nimstay/Desktop/DEV/documentary_app/documentary-content/renders/elec/scene_37.mp4

import bpy
import math
import os
import sys
import json
import urllib.request
import mathutils

output_folder = "/Users/nimstay/Desktop/DEV/documentary_app/documentary-content/renders/elec"
scene_name = "scene_37"
still_image_path = output_folder + "/" + scene_name + ".jpg"
polyhaven_cache_folder = output_folder + "/polyhaven_cache"

# ---------- scene length ----------

scene_duration_seconds = 21.60
frames_per_second = 24
total_frame_count = math.ceil(scene_duration_seconds * frames_per_second)
middle_frame = round(total_frame_count / 2)
# all lights fade to black over the last 30 frames
fade_start_frame = total_frame_count - 30

# ---------- Poly Haven helper functions ----------

# Poly Haven asks API users to send a User-Agent header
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
    # asset_type is "textures", "models" or "hdris"
    # returns the first asset whose id contains a keyword as a whole word (so "car" does not match "carpet")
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
    # some assets call the color map "Diffuse", others offer color variants named col_01, col_02 and so on
    color_map_name = "Diffuse" if "Diffuse" in files else "col_01"
    map_paths = {}
    for map_name in [color_map_name, "Rough", "nor_gl"]:
        map_path = polyhaven_cache_folder + "/" + asset_id + "_" + map_name + ".jpg"
        download_file(files[map_name]["1k"]["jpg"]["url"], map_path)
        map_paths[map_name] = map_path
    map_paths["Diffuse"] = map_paths[color_map_name]
    return map_paths

def download_hdri(asset_id):
    # downloads the 1k hdr file of a Poly Haven HDRI and returns its path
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
    # tint_blend_type "MULTIPLY" darkens or colors the texture, "MIX" paints over it (used for white painted wood)
    map_paths = download_texture_maps(asset_id)
    nodes = material.node_tree.nodes
    links = material.node_tree.links
    principled_node = nodes.get("Principled BSDF")

    # object coordinates with box projection, so the shapes do not need UV maps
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

def apply_procedural_variation(material):
    # for materials without a Poly Haven texture: noise based color, roughness and bump variation
    nodes = material.node_tree.nodes
    links = material.node_tree.links
    principled_node = nodes.get("Principled BSDF")

    noise_node = nodes.new("ShaderNodeTexNoise")
    noise_node.inputs["Scale"].default_value = 40.0
    noise_node.inputs["Detail"].default_value = 8.0

    color_mix_node = nodes.new("ShaderNodeMixRGB")
    color_mix_node.blend_type = "MULTIPLY"
    color_mix_node.inputs["Fac"].default_value = 0.35
    color_mix_node.inputs["Color1"].default_value = principled_node.inputs["Base Color"].default_value
    links.new(noise_node.outputs["Fac"], color_mix_node.inputs["Color2"])
    links.new(color_mix_node.outputs["Color"], principled_node.inputs["Base Color"])

    base_roughness = principled_node.inputs["Roughness"].default_value
    roughness_map_node = nodes.new("ShaderNodeMapRange")
    roughness_map_node.inputs["To Min"].default_value = max(base_roughness - 0.15, 0.0)
    roughness_map_node.inputs["To Max"].default_value = min(base_roughness + 0.15, 1.0)
    links.new(noise_node.outputs["Fac"], roughness_map_node.inputs["Value"])
    links.new(roughness_map_node.outputs["Result"], principled_node.inputs["Roughness"])

    bump_node = nodes.new("ShaderNodeBump")
    bump_node.inputs["Strength"].default_value = 0.2
    links.new(noise_node.outputs["Fac"], bump_node.inputs["Height"])
    links.new(bump_node.outputs["Normal"], principled_node.inputs["Normal"])

# ---------- start from an empty scene ----------

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene

# ---------- material helper functions ----------

def make_material(material_name, base_color, roughness, metallic):
    material = bpy.data.materials.new(material_name)
    material.use_nodes = True
    principled_node = material.node_tree.nodes.get("Principled BSDF")
    principled_node.inputs["Base Color"].default_value = base_color
    principled_node.inputs["Roughness"].default_value = roughness
    principled_node.inputs["Metallic"].default_value = metallic
    return material

def make_glow_material(material_name, glow_color, glow_strength):
    # warm light emitting material for windows and the porch lamp
    material = make_material(material_name, (0.05, 0.04, 0.03, 1.0), 0.3, 0.0)
    principled_node = material.node_tree.nodes.get("Principled BSDF")
    principled_node.inputs["Emission Color"].default_value = glow_color
    principled_node.inputs["Emission Strength"].default_value = glow_strength
    return material

def make_louvered_shutter_material():
    # dark painted shutters with horizontal louver ridges made by a bump from a wave texture
    material = make_material("shutter_paint", (0.02, 0.035, 0.03, 1.0), 0.55, 0.0)
    nodes = material.node_tree.nodes
    wave_node = nodes.new("ShaderNodeTexWave")
    wave_node.wave_type = "BANDS"
    wave_node.bands_direction = "Z"
    wave_node.inputs["Scale"].default_value = 14.0
    bump_node = nodes.new("ShaderNodeBump")
    bump_node.inputs["Strength"].default_value = 0.5
    material.node_tree.links.new(wave_node.outputs["Fac"], bump_node.inputs["Height"])
    material.node_tree.links.new(bump_node.outputs["Normal"], nodes.get("Principled BSDF").inputs["Normal"])
    return material

def make_chimney_brick_material():
    # brick texture placed with object coordinates, x + y across and z up, so bricks show on every side
    material = make_material("chimney_brick", (0.2, 0.07, 0.04, 1.0), 0.85, 0.0)
    nodes = material.node_tree.nodes
    links = material.node_tree.links
    texture_coordinate_node = nodes.new("ShaderNodeTexCoord")
    separate_node = nodes.new("ShaderNodeSeparateXYZ")
    add_node = nodes.new("ShaderNodeMath")
    add_node.operation = "ADD"
    combine_node = nodes.new("ShaderNodeCombineXYZ")
    links.new(texture_coordinate_node.outputs["Object"], separate_node.inputs["Vector"])
    links.new(separate_node.outputs["X"], add_node.inputs[0])
    links.new(separate_node.outputs["Y"], add_node.inputs[1])
    links.new(add_node.outputs["Value"], combine_node.inputs["X"])
    links.new(separate_node.outputs["Z"], combine_node.inputs["Y"])

    brick_node = nodes.new("ShaderNodeTexBrick")
    brick_node.inputs["Color1"].default_value = (0.22, 0.07, 0.04, 1.0)
    brick_node.inputs["Color2"].default_value = (0.14, 0.05, 0.03, 1.0)
    brick_node.inputs["Mortar"].default_value = (0.3, 0.3, 0.28, 1.0)
    brick_node.inputs["Scale"].default_value = 2.5
    links.new(combine_node.outputs["Vector"], brick_node.inputs["Vector"])
    links.new(brick_node.outputs["Color"], nodes.get("Principled BSDF").inputs["Base Color"])

    bump_node = nodes.new("ShaderNodeBump")
    bump_node.inputs["Strength"].default_value = 0.4
    links.new(brick_node.outputs["Fac"], bump_node.inputs["Height"])
    links.new(bump_node.outputs["Normal"], nodes.get("Principled BSDF").inputs["Normal"])
    return material

# ---------- materials ----------

warm_window_color = (1.0, 0.68, 0.32, 1.0)

white_wood_siding = make_material("white_wood_siding", (0.82, 0.81, 0.77, 1.0), 0.6, 0.0)
white_trim = make_material("white_trim", (0.85, 0.84, 0.8, 1.0), 0.45, 0.0)
dark_shingles = make_material("dark_shingles", (0.035, 0.035, 0.04, 1.0), 0.85, 0.0)
door_paint = make_material("door_paint", (0.12, 0.03, 0.025, 1.0), 0.4, 0.0)
porch_floor_paint = make_material("porch_floor_paint", (0.22, 0.23, 0.24, 1.0), 0.6, 0.0)
green_lawn = make_material("green_lawn", (0.08, 0.2, 0.05, 1.0), 0.9, 0.0)
gray_concrete = make_material("gray_concrete", (0.45, 0.45, 0.44, 1.0), 0.8, 0.0)
dark_asphalt = make_material("dark_asphalt", (0.03, 0.03, 0.035, 1.0), 0.65, 0.0)
weathered_wood = make_material("weathered_wood", (0.22, 0.19, 0.15, 1.0), 0.9, 0.0)
gray_metal = make_material("gray_metal", (0.35, 0.36, 0.37, 1.0), 0.45, 0.8)
ceramic_insulator = make_material("ceramic_insulator", (0.32, 0.36, 0.4, 1.0), 0.2, 0.0)
power_wire_black = make_material("power_wire_black", (0.01, 0.01, 0.01, 1.0), 0.4, 0.0)
shutter_paint = make_louvered_shutter_material()
chimney_brick = make_chimney_brick_material()
window_glow = make_glow_material("window_glow_warm", warm_window_color, 8.0)
porch_lamp_glow = make_glow_material("porch_lamp_glow", (1.0, 0.72, 0.4, 1.0), 25.0)

# Poly Haven textures for the siding, lawn and concrete, procedural noise if no match is found
siding_asset_id = find_asset_id("textures", ["siding", "planks", "plank"])
if siding_asset_id is None:
    apply_procedural_variation(white_wood_siding)
else:
    # MIX with white keeps the wood grain and plank lines but paints the color white
    apply_polyhaven_texture(white_wood_siding, siding_asset_id, 0.5, (0.86, 0.85, 0.8, 1.0), 0.85, "MIX")

grass_asset_id = find_asset_id("textures", ["grass", "lawn"])
if grass_asset_id is None:
    apply_procedural_variation(green_lawn)
else:
    apply_polyhaven_texture(green_lawn, grass_asset_id, 0.25, (0.35, 0.6, 0.2, 1.0), 0.6, "MULTIPLY")

concrete_asset_id = find_asset_id("textures", ["concrete_floor", "concrete", "concrete_pavement"])
if concrete_asset_id is None:
    apply_procedural_variation(gray_concrete)
else:
    apply_polyhaven_texture(gray_concrete, concrete_asset_id, 0.4, (0.8, 0.8, 0.8, 1.0), 0.3, "MULTIPLY")

for plain_material in [white_trim, dark_shingles, door_paint, porch_floor_paint, dark_asphalt, weathered_wood, gray_metal, ceramic_insulator]:
    apply_procedural_variation(plain_material)

# ---------- shape helper functions ----------

def make_box(object_name, size_x, size_y, size_z, center_x, center_y, center_z, material):
    # a box with its real size baked into the mesh (so textures are not stretched) and beveled edges
    bpy.ops.mesh.primitive_cube_add(size=1, location=(center_x, center_y, center_z))
    box_object = bpy.context.object
    box_object.name = object_name
    box_object.data.transform(mathutils.Matrix.Diagonal((size_x, size_y, size_z, 1.0)))
    box_object.data.materials.append(material)
    bevel_modifier = box_object.modifiers.new("edge_bevel", "BEVEL")
    bevel_modifier.width = min(0.02, 0.3 * min(size_x, size_y, size_z))
    bevel_modifier.segments = 2
    return box_object

def finish_round_object(round_object, object_name, material):
    # smooth shading with a tiny bevel, harden normals keeps the flat caps clean
    round_object.name = object_name
    round_object.data.materials.append(material)
    for polygon in round_object.data.polygons:
        polygon.use_smooth = True
    bevel_modifier = round_object.modifiers.new("edge_bevel", "BEVEL")
    bevel_modifier.width = 0.005
    bevel_modifier.segments = 2
    bevel_modifier.harden_normals = True
    return round_object

def make_cylinder(object_name, radius, depth, center_x, center_y, center_z, material):
    bpy.ops.mesh.primitive_cylinder_add(vertices=32, radius=radius, depth=depth, location=(center_x, center_y, center_z))
    return finish_round_object(bpy.context.object, object_name, material)

def make_cone(object_name, bottom_radius, top_radius, depth, center_x, center_y, center_z, material):
    bpy.ops.mesh.primitive_cone_add(vertices=24, radius1=bottom_radius, radius2=top_radius, depth=depth, location=(center_x, center_y, center_z))
    return finish_round_object(bpy.context.object, object_name, material)

def make_gable_prism(object_name, center_x, half_width, front_y, back_y, eave_z, ridge_z, material):
    # the triangular attic block under a gabled roof, ridge running left to right
    middle_y = (front_y + back_y) / 2
    vertices = []
    for side_x in (center_x - half_width, center_x + half_width):
        vertices += [(side_x, front_y, eave_z), (side_x, back_y, eave_z), (side_x, middle_y, ridge_z)]
    faces = [(0, 1, 2), (3, 5, 4), (0, 3, 4, 1), (0, 2, 5, 3), (1, 4, 5, 2)]
    gable_mesh = bpy.data.meshes.new(object_name)
    gable_mesh.from_pydata(vertices, [], faces)
    gable_mesh.update()
    gable_mesh.materials.append(material)
    gable_object = bpy.data.objects.new(object_name, gable_mesh)
    scene.collection.objects.link(gable_object)
    return gable_object

def make_wire(object_name, start_point, end_point, sag_depth):
    # a thin curve between two points that sags in the middle like a real power line
    curve_data = bpy.data.curves.new(object_name, "CURVE")
    curve_data.dimensions = "3D"
    curve_data.bevel_depth = 0.012
    curve_data.bevel_resolution = 2
    wire_spline = curve_data.splines.new("POLY")
    point_count = 24
    wire_spline.points.add(point_count - 1)
    for point_number in range(point_count):
        t = point_number / (point_count - 1)
        point_x = start_point[0] + (end_point[0] - start_point[0]) * t
        point_y = start_point[1] + (end_point[1] - start_point[1]) * t
        point_z = start_point[2] + (end_point[2] - start_point[2]) * t - sag_depth * 4 * t * (1 - t)
        wire_spline.points[point_number].co = (point_x, point_y, point_z, 1.0)
    curve_data.materials.append(power_wire_black)
    wire_object = bpy.data.objects.new(object_name, curve_data)
    scene.collection.objects.link(wire_object)
    return wire_object

# ---------- house helper functions ----------

def make_window(name_prefix, center_x, wall_y, center_z, width, height):
    # a glowing window on a front wall (wall faces -y): frame, cross mullions, sill, two louvered shutters and a warm light spill
    half_width = width / 2
    half_height = height / 2
    make_box(name_prefix + "_frame", width + 0.2, 0.1, 0.1, center_x, wall_y - 0.05, center_z + half_height + 0.05, white_trim)
    make_box(name_prefix + "_frame", width + 0.2, 0.1, 0.1, center_x, wall_y - 0.05, center_z - half_height - 0.05, white_trim)
    make_box(name_prefix + "_frame", 0.1, 0.1, height, center_x - half_width - 0.05, wall_y - 0.05, center_z, white_trim)
    make_box(name_prefix + "_frame", 0.1, 0.1, height, center_x + half_width + 0.05, wall_y - 0.05, center_z, white_trim)

    # the glowing glass sits a little behind the frame
    make_box(name_prefix + "_glow", width, 0.02, height, center_x, wall_y - 0.02, center_z, window_glow)
    make_box(name_prefix + "_mullion", 0.05, 0.05, height, center_x, wall_y - 0.045, center_z, white_trim)
    make_box(name_prefix + "_mullion", width, 0.05, 0.05, center_x, wall_y - 0.045, center_z, white_trim)
    make_box(name_prefix + "_sill", width + 0.4, 0.16, 0.06, center_x, wall_y - 0.08, center_z - half_height - 0.13, white_trim)

    for side_sign in (-1, 1):
        shutter_x = center_x + side_sign * (half_width + 0.12 + width * 0.25)
        make_box(name_prefix + "_shutter", width * 0.5, 0.05, height + 0.1, shutter_x, wall_y - 0.03, center_z, shutter_paint)

    # a soft area light just outside the glass, facing the street (-y), throws the warm glow onto porch and lawn
    bpy.ops.object.light_add(type="AREA", location=(center_x, wall_y - 0.25, center_z), rotation=(math.radians(-90), 0, 0))
    window_light = bpy.context.object
    window_light.name = name_prefix + "_light"
    window_light.data.shape = "RECTANGLE"
    window_light.data.size = width
    window_light.data.size_y = height
    window_light.data.energy = 40
    window_light.data.color = warm_window_color[:3]

def make_railing(name_prefix, start_x, start_y, end_x, end_y):
    # porch railing: a top rail, a bottom rail and thin balusters between them (porch floor is at z 0.5)
    rail_length = math.hypot(end_x - start_x, end_y - start_y)
    runs_along_x = abs(end_x - start_x) > abs(end_y - start_y)
    rail_size_x = rail_length if runs_along_x else 0.07
    rail_size_y = 0.07 if runs_along_x else rail_length
    for rail_z in (0.6, 1.4):
        make_box(name_prefix + "railing_rail", rail_size_x, rail_size_y, 0.06, (start_x + end_x) / 2, (start_y + end_y) / 2, rail_z, white_trim)
    baluster_count = int(rail_length / 0.14)
    for baluster_number in range(1, baluster_count):
        t = baluster_number / baluster_count
        make_box(name_prefix + "railing_baluster", 0.04, 0.04, 0.8, start_x + (end_x - start_x) * t, start_y + (end_y - start_y) * t, 1.0, white_trim)

def make_porch_light(name_prefix, lantern_x, wall_y):
    # a small wall lantern beside the door: back plate, metal body, glowing glass, pyramid cap and a warm point light
    make_box(name_prefix + "porch_lantern_plate", 0.12, 0.03, 0.4, lantern_x, wall_y - 0.015, 2.45, gray_metal)
    make_box(name_prefix + "porch_lantern_body", 0.2, 0.16, 0.06, lantern_x, wall_y - 0.12, 2.3, gray_metal)
    make_box(name_prefix + "porch_lantern_glow", 0.14, 0.14, 0.26, lantern_x, wall_y - 0.12, 2.46, porch_lamp_glow)
    make_cone(name_prefix + "porch_lantern_cap", 0.15, 0.02, 0.12, lantern_x, wall_y - 0.12, 2.65, gray_metal)

    bpy.ops.object.light_add(type="POINT", location=(lantern_x, wall_y - 0.4, 2.4))
    porch_light = bpy.context.object
    porch_light.name = name_prefix + "porch_light"
    porch_light.data.energy = 40
    porch_light.data.color = (1.0, 0.72, 0.42)
    porch_light.data.shadow_soft_size = 0.15

def build_house(house_number, house_x, front_y, has_porch_light):
    # a two-story house 10 m wide and 8 m deep, front wall at front_y facing the street (-y)
    name_prefix = "house_" + str(house_number) + "_"
    back_y = front_y + 8.0
    middle_y = front_y + 4.0
    wall_top_z = 5.6
    roof_pitch = math.radians(31)
    ridge_z = wall_top_z + 4.0 * math.tan(roof_pitch)

    # foundation, siding walls and the triangular attic under the roof
    make_box(name_prefix + "foundation", 10.2, 8.2, 0.5, house_x, middle_y, 0.25, gray_concrete)
    make_box(name_prefix + "walls", 10.0, 8.0, wall_top_z - 0.5, house_x, middle_y, (wall_top_z + 0.5) / 2, white_wood_siding)
    make_gable_prism(name_prefix + "gable", house_x, 5.0, front_y, back_y, wall_top_z, ridge_z, white_wood_siding)

    # gabled roof: two shingled slopes with a 0.5 m overhang, a ridge cap and white fascia boards at the eaves
    slope_length = 4.5 / math.cos(roof_pitch)
    for side_sign in (-1, 1):
        roof_slope = make_box(name_prefix + "roof_shingles", 10.8, slope_length, 0.15, house_x, middle_y + side_sign * 2.25, ridge_z - 2.25 * math.tan(roof_pitch) + 0.1, dark_shingles)
        roof_slope.rotation_euler.x = -side_sign * roof_pitch
        make_box(name_prefix + "fascia", 10.8, 0.06, 0.22, house_x, middle_y + side_sign * 4.5, ridge_z - 4.5 * math.tan(roof_pitch), white_trim)
    make_box(name_prefix + "ridge_cap", 10.8, 0.35, 0.12, house_x, middle_y, ridge_z + 0.15, dark_shingles)

    # white corner boards and a trim band between the two floors
    for corner_x, corner_y in [(-5, front_y), (5, front_y), (-5, back_y), (5, back_y)]:
        make_box(name_prefix + "corner_board", 0.16, 0.16, wall_top_z - 0.5, house_x + corner_x, corner_y, (wall_top_z + 0.5) / 2, white_trim)
    make_box(name_prefix + "floor_band", 10.1, 8.1, 0.14, house_x, middle_y, 3.1, white_trim)

    # brick chimney on the back slope with a concrete cap
    make_box(name_prefix + "chimney", 0.9, 0.9, 4.2, house_x - 3.6, middle_y + 0.6, 7.1, chimney_brick)
    make_box(name_prefix + "chimney_cap", 1.05, 1.05, 0.12, house_x - 3.6, middle_y + 0.6, 9.26, gray_concrete)

    # electric service mast on the front slope where the power wire ends
    make_cylinder(name_prefix + "service_mast", 0.035, 2.2, house_x - 3.5, front_y + 1.5, 7.3, gray_metal)
    make_cone(name_prefix + "service_weatherhead", 0.09, 0.03, 0.15, house_x - 3.5, front_y + 1.5, 8.45, gray_metal)

    # windows: two on the ground floor, three upstairs
    for window_x in (-3.0, 3.0):
        make_window(name_prefix + "window", house_x + window_x, front_y, 2.0, 1.1, 1.5)
    for window_x in (-3.0, 0.0, 3.0):
        make_window(name_prefix + "window", house_x + window_x, front_y, 4.4, 1.0, 1.3)

    # front door with a small glowing glass panel and trim
    make_box(name_prefix + "front_door", 1.0, 0.08, 2.2, house_x, front_y - 0.02, 1.6, door_paint)
    make_box(name_prefix + "front_door_glow", 0.5, 0.02, 0.45, house_x, front_y - 0.065, 2.25, window_glow)
    make_box(name_prefix + "door_trim", 0.12, 0.1, 2.3, house_x - 0.56, front_y - 0.05, 1.65, white_trim)
    make_box(name_prefix + "door_trim", 0.12, 0.1, 2.3, house_x + 0.56, front_y - 0.05, 1.65, white_trim)
    make_box(name_prefix + "door_trim", 1.3, 0.1, 0.12, house_x, front_y - 0.05, 2.76, white_trim)

    # front porch: deck, skirt, concrete steps, posts, beam, ceiling and a shingled roof sloping away from the wall
    make_box(name_prefix + "porch_deck", 4.4, 2.2, 0.15, house_x, front_y - 1.1, 0.425, porch_floor_paint)
    make_box(name_prefix + "porch_skirt", 4.3, 2.1, 0.35, house_x, front_y - 1.1, 0.175, white_trim)
    for step_number in (1, 2, 3):
        step_top_z = 0.5 - step_number * 0.125
        make_box(name_prefix + "porch_step", 1.4, 0.3, step_top_z, house_x, front_y - 2.35 - (step_number - 1) * 0.3, step_top_z / 2, gray_concrete)
    for post_x in (-2.1, -0.75, 0.75, 2.1):
        make_box(name_prefix + "porch_post", 0.14, 0.14, 2.7, house_x + post_x, front_y - 2.1, 1.85, white_trim)
    make_box(name_prefix + "porch_beam", 4.5, 0.2, 0.25, house_x, front_y - 2.1, 3.2, white_trim)
    make_box(name_prefix + "porch_ceiling", 4.4, 2.2, 0.05, house_x, front_y - 1.1, 3.1, white_trim)
    porch_roof = make_box(name_prefix + "porch_roof_shingles", 4.8, 2.6, 0.1, house_x, front_y - 1.2, 3.42, dark_shingles)
    porch_roof.rotation_euler.x = math.radians(8)

    # railings on both sides of the steps and along both porch sides
    make_railing(name_prefix, house_x - 2.1, front_y - 2.1, house_x - 0.75, front_y - 2.1)
    make_railing(name_prefix, house_x + 0.75, front_y - 2.1, house_x + 2.1, front_y - 2.1)
    make_railing(name_prefix, house_x - 2.1, front_y - 2.1, house_x - 2.1, front_y - 0.1)
    make_railing(name_prefix, house_x + 2.1, front_y - 2.1, house_x + 2.1, front_y - 0.1)

    # concrete walkway from the steps toward the street
    make_box(name_prefix + "front_walkway", 1.3, 3.6, 0.04, house_x, front_y - 4.9, 0.02, gray_concrete)

    if has_porch_light:
        make_porch_light(name_prefix, house_x + 0.85, front_y)

    # the wire end point at the top of the service mast
    return (house_x - 3.5, front_y + 1.5, 8.4)

# ---------- power pole helper function ----------

def build_power_pole(pole_x, pole_y):
    # a 10 m weathered wooden pole with a crossarm, braces, three insulators and a transformer can facing the street
    make_cone("pole_wooden_shaft", 0.17, 0.12, 10.0, pole_x, pole_y, 5.0, weathered_wood)
    make_box("pole_crossarm", 2.6, 0.12, 0.12, pole_x, pole_y, 9.35, weathered_wood)
    for side_sign in (-1, 1):
        crossarm_brace = make_box("pole_crossarm_brace", 0.05, 0.04, 0.85, pole_x + side_sign * 0.3, pole_y - 0.14, 9.0, gray_metal)
        crossarm_brace.rotation_euler.y = side_sign * math.radians(40)

    # insulators: two on the crossarm ends and one on top of the pole, each a metal pin with a ceramic bell
    insulator_base_points = [(pole_x - 1.1, 9.41), (pole_x, 10.0), (pole_x + 1.1, 9.41)]
    wire_attach_points = []
    for insulator_x, insulator_base_z in insulator_base_points:
        make_cylinder("pole_insulator_pin", 0.015, 0.1, insulator_x, pole_y, insulator_base_z + 0.05, gray_metal)
        make_cone("pole_insulator_bell", 0.075, 0.04, 0.12, insulator_x, pole_y, insulator_base_z + 0.12, ceramic_insulator)
        make_cylinder("pole_insulator_top", 0.04, 0.06, insulator_x, pole_y, insulator_base_z + 0.21, ceramic_insulator)
        wire_attach_points.append((insulator_x, pole_y, insulator_base_z + 0.22))

    # transformer can hung on a bracket on the street side of the pole
    transformer_y = pole_y - 0.5
    make_box("pole_transformer_bracket", 0.12, 0.35, 0.5, pole_x, pole_y - 0.28, 7.9, gray_metal)
    make_cylinder("pole_transformer_can", 0.3, 1.0, pole_x, transformer_y, 7.9, gray_metal)
    make_cylinder("pole_transformer_band", 0.31, 0.04, pole_x, transformer_y, 7.6, gray_metal)
    make_cylinder("pole_transformer_band", 0.31, 0.04, pole_x, transformer_y, 8.2, gray_metal)
    make_cylinder("pole_transformer_lid", 0.33, 0.06, pole_x, transformer_y, 8.43, gray_metal)
    make_cone("pole_transformer_dome", 0.33, 0.1, 0.1, pole_x, transformer_y, 8.51, gray_metal)
    for bushing_side in (-1, 1):
        make_cone("pole_transformer_bushing", 0.04, 0.02, 0.14, pole_x + bushing_side * 0.15, transformer_y, 8.6, ceramic_insulator)
        # short drop wires from the bushings up to the crossarm insulators
        make_wire("pole_drop_wire", (pole_x + bushing_side * 0.15, transformer_y, 8.67), wire_attach_points[1 + bushing_side], 0.05)

    return wire_attach_points

# ---------- ground: lawn, sidewalk with joints, curb, street ----------

bpy.ops.mesh.primitive_plane_add(size=1, location=(0, 146.7, 0))
lawn_plane = bpy.context.object
lawn_plane.name = "ground_green_lawn"
lawn_plane.data.transform(mathutils.Matrix.Diagonal((300.0, 306.6, 1.0, 1.0)))
lawn_plane.data.materials.append(green_lawn)

make_box("ground_sidewalk", 300.0, 1.4, 0.1, 0, -7.3, 0.05, gray_concrete)
for joint_number in range(-20, 21):
    make_box("ground_sidewalk_joint", 0.02, 1.42, 0.102, joint_number * 1.5, -7.3, 0.05, dark_asphalt)
make_box("ground_curb", 300.0, 0.18, 0.22, 0, -8.09, -0.01, gray_concrete)

bpy.ops.mesh.primitive_plane_add(size=1, location=(0, -38.18, -0.12))
street_plane = bpy.context.object
street_plane.name = "ground_street_asphalt"
street_plane.data.transform(mathutils.Matrix.Diagonal((300.0, 60.0, 1.0, 1.0)))
street_plane.data.materials.append(dark_asphalt)

# ---------- houses: the first one facing the camera, 4 more every 20 m receding down the street to the right ----------

# each step goes 10.6 m right and 17 m back (about 20 m), so the row stays inside the frame
wire_end_points = []
for house_number in range(5):
    wire_end_point = build_house(house_number + 1, 10.6 * house_number, 17.0 * house_number, house_number == 0)
    wire_end_points.append(wire_end_point)

# ---------- power pole on the left sidewalk, about 6 m from the starting camera, with 3 wires to the first three houses ----------

pole_attach_points = build_power_pole(-3.6, -7.3)
make_wire("power_wire_house_1", pole_attach_points[0], wire_end_points[0], 0.2)
make_wire("power_wire_house_2", pole_attach_points[1], wire_end_points[1], 0.3)
make_wire("power_wire_house_3", pole_attach_points[2], wire_end_points[2], 0.3)

# ---------- very light haze: a few huge soft transparent puffs over the street (no world volume, it renders black) ----------

haze_material = bpy.data.materials.new("light_haze")
haze_material.use_nodes = True
haze_material.surface_render_method = "BLENDED"
haze_principled_node = haze_material.node_tree.nodes.get("Principled BSDF")
haze_principled_node.inputs["Base Color"].default_value = (0.3, 0.35, 0.45, 1.0)
haze_principled_node.inputs["Roughness"].default_value = 1.0
# the puffs fade out toward their edges so no outline shows
haze_layer_weight_node = haze_material.node_tree.nodes.new("ShaderNodeLayerWeight")
haze_alpha_node = haze_material.node_tree.nodes.new("ShaderNodeMapRange")
haze_alpha_node.inputs["To Min"].default_value = 0.035
haze_alpha_node.inputs["To Max"].default_value = 0.0
haze_material.node_tree.links.new(haze_layer_weight_node.outputs["Facing"], haze_alpha_node.inputs["Value"])
haze_material.node_tree.links.new(haze_alpha_node.outputs["Result"], haze_principled_node.inputs["Alpha"])

for haze_x, haze_y, haze_z, haze_scale_x, haze_scale_y in [(12, 30, 1.5, 30, 12), (28, 58, 2.0, 30, 14), (-12, 40, 1.5, 25, 12)]:
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=3, radius=1, location=(haze_x, haze_y, haze_z))
    haze_puff = bpy.context.object
    haze_puff.name = "haze_puff"
    haze_puff.scale = (haze_scale_x, haze_scale_y, 4.0)
    haze_puff.visible_shadow = False
    haze_puff.data.materials.append(haze_material)
    for polygon in haze_puff.data.polygons:
        polygon.use_smooth = True

# ---------- world: deep navy sky with stars for the camera, the Poly Haven night HDRI tinted blue for the lighting ----------

world = bpy.data.worlds.new("night_sky")
scene.world = world
world.use_nodes = True
world_nodes = world.node_tree.nodes
world_links = world.node_tree.links
world_output_node = world_nodes.get("World Output")
world_nodes.remove(world_nodes.get("Background"))

# view direction: in a world shader the Generated coordinate is the direction of the ray
world_coordinate_node = world_nodes.new("ShaderNodeTexCoord")
direction_split_node = world_nodes.new("ShaderNodeSeparateXYZ")
world_links.new(world_coordinate_node.outputs["Generated"], direction_split_node.inputs["Vector"])

# navy gradient: lighter navy at the horizon, deeper navy overhead
gradient_amount_node = world_nodes.new("ShaderNodeMapRange")
gradient_amount_node.inputs["From Max"].default_value = 0.5
world_links.new(direction_split_node.outputs["Z"], gradient_amount_node.inputs["Value"])
navy_gradient_node = world_nodes.new("ShaderNodeMixRGB")
navy_gradient_node.inputs["Color1"].default_value = (0.025, 0.04, 0.09, 1.0)
navy_gradient_node.inputs["Color2"].default_value = (0.003, 0.006, 0.025, 1.0)
world_links.new(gradient_amount_node.outputs["Result"], navy_gradient_node.inputs["Fac"])

# stars: tiny dots in the center of some voronoi cells, only above the horizon
star_cells_node = world_nodes.new("ShaderNodeTexVoronoi")
star_cells_node.inputs["Scale"].default_value = 120.0
world_links.new(world_coordinate_node.outputs["Generated"], star_cells_node.inputs["Vector"])
star_dot_node = world_nodes.new("ShaderNodeMapRange")
star_dot_node.inputs["From Max"].default_value = 0.06
star_dot_node.inputs["To Min"].default_value = 1.0
star_dot_node.inputs["To Max"].default_value = 0.0
world_links.new(star_cells_node.outputs["Distance"], star_dot_node.inputs["Value"])
star_keep_node = world_nodes.new("ShaderNodeMath")
star_keep_node.operation = "GREATER_THAN"
star_keep_node.inputs[1].default_value = 0.7
world_links.new(star_cells_node.outputs["Color"], star_keep_node.inputs[0])
above_horizon_node = world_nodes.new("ShaderNodeMath")
above_horizon_node.operation = "GREATER_THAN"
above_horizon_node.inputs[1].default_value = 0.03
world_links.new(direction_split_node.outputs["Z"], above_horizon_node.inputs[0])
star_mask_node = world_nodes.new("ShaderNodeMath")
star_mask_node.operation = "MULTIPLY"
world_links.new(star_dot_node.outputs["Result"], star_mask_node.inputs[0])
world_links.new(star_keep_node.outputs["Value"], star_mask_node.inputs[1])
star_brightness_node = world_nodes.new("ShaderNodeMath")
star_brightness_node.operation = "MULTIPLY"
world_links.new(star_mask_node.outputs["Value"], star_brightness_node.inputs[0])
world_links.new(above_horizon_node.outputs["Value"], star_brightness_node.inputs[1])
star_strength_node = world_nodes.new("ShaderNodeMath")
star_strength_node.operation = "MULTIPLY"
star_strength_node.inputs[1].default_value = 2.5
world_links.new(star_brightness_node.outputs["Value"], star_strength_node.inputs[0])

sky_with_stars_node = world_nodes.new("ShaderNodeMixRGB")
sky_with_stars_node.blend_type = "ADD"
sky_with_stars_node.inputs["Fac"].default_value = 1.0
world_links.new(navy_gradient_node.outputs["Color"], sky_with_stars_node.inputs["Color1"])
world_links.new(star_strength_node.outputs["Value"], sky_with_stars_node.inputs["Color2"])

camera_sky_background_node = world_nodes.new("ShaderNodeBackground")
camera_sky_background_node.inputs["Strength"].default_value = 1.0
world_links.new(sky_with_stars_node.outputs["Color"], camera_sky_background_node.inputs["Color"])

# lighting: the Poly Haven night HDRI tinted cool blue, or a plain navy color if none is found
lighting_background_node = world_nodes.new("ShaderNodeBackground")
lighting_background_node.inputs["Strength"].default_value = 1.0
lighting_background_node.inputs["Color"].default_value = (0.02, 0.03, 0.07, 1.0)
night_hdri_asset_id = find_asset_id("hdris", ["night", "moonlit", "moonless", "starry"])
if night_hdri_asset_id is not None:
    night_hdri_node = world_nodes.new("ShaderNodeTexEnvironment")
    night_hdri_node.image = bpy.data.images.load(download_hdri(night_hdri_asset_id))
    blue_tint_node = world_nodes.new("ShaderNodeMixRGB")
    blue_tint_node.blend_type = "MULTIPLY"
    blue_tint_node.inputs["Fac"].default_value = 1.0
    blue_tint_node.inputs["Color2"].default_value = (0.45, 0.55, 1.0, 1.0)
    world_links.new(night_hdri_node.outputs["Color"], blue_tint_node.inputs["Color1"])
    world_links.new(blue_tint_node.outputs["Color"], lighting_background_node.inputs["Color"])

# the camera sees the navy star sky, everything else is lit by the HDRI
camera_ray_node = world_nodes.new("ShaderNodeLightPath")
sky_mix_node = world_nodes.new("ShaderNodeMixShader")
world_links.new(camera_ray_node.outputs["Is Camera Ray"], sky_mix_node.inputs["Fac"])
world_links.new(lighting_background_node.outputs["Background"], sky_mix_node.inputs[1])
world_links.new(camera_sky_background_node.outputs["Background"], sky_mix_node.inputs[2])
world_links.new(sky_mix_node.outputs["Shader"], world_output_node.inputs["Surface"])

# ---------- soft blue moonlight from above ----------

bpy.ops.object.light_add(type="SUN", rotation=(math.radians(30), 0, math.radians(-35)))
moon_light = bpy.context.object
moon_light.name = "moonlight_sun"
moon_light.data.color = (0.55, 0.65, 1.0)
moon_light.data.energy = 0.25
# a wide angle gives soft shadow edges
moon_light.data.angle = math.radians(6)

# ---------- camera: 1.6 m above the street, 35 mm lens, slow pull out from 12 m to 20 m from the first house ----------

# the street is 0.12 m below the lawn, so the camera sits at z 1.48
camera_height_z = -0.12 + 1.6
# tilted up 7 degrees to fit the roof, turned 3 degrees right to leave room for the receding row of houses
bpy.ops.object.camera_add(location=(0, -12.0, camera_height_z), rotation=(math.radians(97), 0, math.radians(-3)))
camera = bpy.context.object
camera.name = "camera_main"
scene.camera = camera
camera.data.lens = 35
camera.data.clip_end = 400

camera.location = (0, -12.0, camera_height_z)
camera.keyframe_insert("location", frame=1)
camera.location = (0, -20.0, camera_height_z)
camera.keyframe_insert("location", frame=total_frame_count)

# gentle depth of field, focus stays on the front of the first house during the move
house_focus_point = bpy.data.objects.new("camera_focus_house_front", None)
house_focus_point.location = (0, 0, 3.0)
scene.collection.objects.link(house_focus_point)
camera.data.dof.use_dof = True
camera.data.dof.focus_object = house_focus_point
camera.data.dof.aperture_fstop = 2.0

# ---------- fade every light to black over the last 30 frames ----------

def keyframe_fade_out(owner, property_name):
    # holds the current value until the fade starts, then goes down to zero at the last frame
    owner.keyframe_insert(property_name, frame=fade_start_frame)
    setattr(owner, property_name, 0.0)
    owner.keyframe_insert(property_name, frame=total_frame_count)

for light_data in bpy.data.lights:
    keyframe_fade_out(light_data, "energy")
for glowing_material in [window_glow, porch_lamp_glow]:
    keyframe_fade_out(glowing_material.node_tree.nodes.get("Principled BSDF").inputs["Emission Strength"], "default_value")
keyframe_fade_out(camera_sky_background_node.inputs["Strength"], "default_value")
keyframe_fade_out(lighting_background_node.inputs["Strength"], "default_value")

# ---------- render settings ----------

# Blender 5.x calls the engine BLENDER_EEVEE, Blender 4.2 to 4.5 call it BLENDER_EEVEE_NEXT
scene.render.engine = "BLENDER_EEVEE" if bpy.app.version >= (5, 0, 0) else "BLENDER_EEVEE_NEXT"
scene.eevee.taa_render_samples = 64
scene.eevee.use_raytracing = True
scene.render.resolution_x = 1920
scene.render.resolution_y = 1080
scene.render.resolution_percentage = 100
scene.render.fps = frames_per_second
scene.frame_start = 1
scene.frame_end = total_frame_count

# ---------- still mode (default) or video mode ----------

script_arguments = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []

if len(script_arguments) >= 2 and script_arguments[0] == "video":
    # video mode: render every frame to an H264 mp4
    scene.render.image_settings.media_type = "VIDEO"
    scene.render.image_settings.file_format = "FFMPEG"
    scene.render.ffmpeg.format = "MPEG4"
    scene.render.ffmpeg.codec = "H264"
    scene.render.filepath = script_arguments[1]
    bpy.ops.render.render(animation=True)
else:
    # still mode: render only the middle frame as a jpg
    scene.frame_set(middle_frame)
    scene.render.image_settings.media_type = "IMAGE"
    scene.render.image_settings.file_format = "JPEG"
    scene.render.filepath = still_image_path
    bpy.ops.render.render(write_still=True)
