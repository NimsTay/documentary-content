# Scene 28 of "elec": a close-up of a dark 1890s office desk at night, quiet and melancholy, with a sepia photographic look.
# A dark walnut desk with a green leather inlay holds a thick blank contract tied with a ribbon (center),
# a neat stack of 3 plain gold coins (left) and the user's brass oil lamp (right, from antique-oil-lamp.zip).
# Raised walnut paneling stands 1 m behind the desk. The camera pushes in from 1 m to 0.7 m while the lamp fades to half.
#
# Still (middle frame):  blender --background --python scene_28.py
# Video (all frames):    blender --background --python scene_28.py -- video /Users/nimstay/Desktop/DEV/documentary_app/documentary-content/renders/elec/scene_28.mp4

import bpy
import sys
import os
import math
import json
import random
import zipfile
import urllib.request
import mathutils

# ---------- paths and timing ----------

output_folder = "/Users/nimstay/Desktop/DEV/documentary_app/documentary-content/renders/elec"
assets_folder = "/Users/nimstay/Desktop/DEV/documentary_app/documentary-content/assets/elec"
polyhaven_cache_folder = output_folder + "/polyhaven_cache"
still_image_path = output_folder + "/scene_28.jpg"

oil_lamp_zip_path = assets_folder + "/antique-oil-lamp.zip"
oil_lamp_folder = assets_folder + "/antique-oil-lamp"
oil_lamp_fbx_path = oil_lamp_folder + "/source/oil_lamp.fbx"
oil_lamp_textures_folder = oil_lamp_folder + "/textures"

scene_duration_seconds = 16.08
frames_per_second = 24
total_frame_count = math.ceil(scene_duration_seconds * frames_per_second)
middle_frame_number = round(total_frame_count / 2)

# arguments after "--": nothing means still mode, "video <path>" means video mode
script_arguments = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
is_video_mode = len(script_arguments) >= 2 and script_arguments[0] == "video"

# ---------- layout (meters): desk centered on x = 0, +y goes away from the camera ----------

desk_width = 1.5
desk_depth = 0.8
desk_top_z = 0.76
desk_top_thickness = 0.04
desk_front_y = -desk_depth / 2
desk_back_y = desk_depth / 2
wall_front_y = desk_back_y + 1.0

# the leather inlay is 2 mm thick, everything on the desk stands on top of it
leather_thickness = 0.002
leather_top_z = desk_top_z + leather_thickness

# the contract: 30 cm long (pointing at the camera) and 21 cm wide
document_center_x = 0.0
document_center_y = -0.05
document_width = 0.21
document_length = 0.30

# gold coins on the left, oil lamp on the right
coin_stack_x = -0.145
coin_stack_y = -0.03
lamp_x = 0.19
lamp_y = 0.14
lamp_height = 0.36

# sepia look: every material keeps only this much of its color, the warm lamp light does the rest
sepia_saturation = 0.35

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
    # returns the first asset whose id contains a keyword as a whole word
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
    # replaces the color, roughness and normal of the material with Poly Haven maps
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

    # color: the Poly Haven color multiplied with a tint
    tint_mix_node = nodes.new("ShaderNodeMixRGB")
    tint_mix_node.blend_type = "MULTIPLY"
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
    # streak_stretch above 1 squeezes the noise along x into thin streaks, which read as fine scratches on metal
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
    bump_node.inputs["Strength"].default_value = 0.15
    links.new(noise_node.outputs["Fac"], bump_node.inputs["Height"])
    links.new(bump_node.outputs["Normal"], principled_node.inputs["Normal"])

def lower_material_saturation(material, saturation):
    # a Hue/Saturation node between the color and the base color input gives the faded sepia photo look
    nodes = material.node_tree.nodes
    links = material.node_tree.links
    principled_node = nodes.get("Principled BSDF")
    base_color_links = principled_node.inputs["Base Color"].links

    saturation_node = nodes.new("ShaderNodeHueSaturation")
    saturation_node.inputs["Saturation"].default_value = saturation
    if base_color_links:
        links.new(base_color_links[0].from_socket, saturation_node.inputs["Color"])
    else:
        saturation_node.inputs["Color"].default_value = principled_node.inputs["Base Color"].default_value
    links.new(saturation_node.outputs["Color"], principled_node.inputs["Base Color"])

# ---------- material helper ----------

def make_material(material_name, base_color, metallic, roughness):
    material = bpy.data.materials.new(material_name)
    material.use_nodes = True
    principled_node = material.node_tree.nodes.get("Principled BSDF")
    principled_node.inputs["Base Color"].default_value = base_color
    principled_node.inputs["Metallic"].default_value = metallic
    principled_node.inputs["Roughness"].default_value = roughness
    return material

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
    bpy.ops.mesh.primitive_cylinder_add(vertices=64, radius=radius, depth=height, location=location, rotation=rotation)
    cylinder_object = bpy.context.object
    cylinder_object.name = cylinder_name
    return finish_object(cylinder_object, material, bevel_width, parent_object)

def make_ring(ring_name, ring_radius, wire_radius, location, rotation, material, parent_object):
    bpy.ops.mesh.primitive_torus_add(major_radius=ring_radius, minor_radius=wire_radius, major_segments=64, minor_segments=12, location=location, rotation=rotation)
    ring_object = bpy.context.object
    ring_object.name = ring_name
    return finish_object(ring_object, material, 0, parent_object)

# ---------- imported model helper ----------

def get_mesh_bounding_corners(mesh_objects):
    corners = []
    for mesh_object in mesh_objects:
        for corner in mesh_object.bound_box:
            corners.append(mesh_object.matrix_world @ mathutils.Vector(corner))
    return corners

def place_imported_model_by_height(new_objects, model_name, target_x, target_y, base_z, target_height):
    # hangs the imported objects on one empty, scales it to the wanted height and stands it on base_z at target_x, target_y
    model_empty = new_empty(model_name, (0, 0, 0), (0, 0, 0), None)
    for new_object in new_objects:
        new_object.name = model_name + "_" + new_object.name
        if new_object.parent is None:
            new_object.parent = model_empty
    mesh_objects = [new_object for new_object in new_objects if new_object.type == "MESH"]
    bpy.context.view_layer.update()

    corners = get_mesh_bounding_corners(mesh_objects)
    current_height = max(corner.z for corner in corners) - min(corner.z for corner in corners)
    scale_factor = target_height / current_height
    model_empty.scale = (scale_factor, scale_factor, scale_factor)
    bpy.context.view_layer.update()

    corners = get_mesh_bounding_corners(mesh_objects)
    center_x = (max(corner.x for corner in corners) + min(corner.x for corner in corners)) / 2
    center_y = (max(corner.y for corner in corners) + min(corner.y for corner in corners)) / 2
    lowest_z = min(corner.z for corner in corners)
    model_empty.location = (target_x - center_x, target_y - center_y, base_z - lowest_z)
    bpy.context.view_layer.update()
    return mesh_objects

# ---------- start from an empty scene ----------

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene

# ---------- materials ----------

dark_walnut = make_material("dark_walnut", (0.22, 0.13, 0.08, 1), 0.0, 0.4)
walnut_paneling = make_material("walnut_paneling", (0.16, 0.10, 0.06, 1), 0.0, 0.55)
dark_green_leather = make_material("dark_green_leather", (0.03, 0.08, 0.045, 1), 0.0, 0.55)
cream_paper = make_material("cream_paper", (0.86, 0.79, 0.64, 1), 0.0, 0.85)
yellowed_paper_edge = make_material("yellowed_paper_edge", (0.70, 0.57, 0.36, 1), 0.0, 0.9)
polished_gold = make_material("polished_gold", (1.0, 0.75, 0.32, 1), 1.0, 0.16)
ribbon_silk = make_material("ribbon_silk", (0.28, 0.035, 0.03, 1), 0.0, 0.4)
dark_floor = make_material("dark_floor", (0.05, 0.035, 0.025, 1), 0.0, 0.8)

# waxed walnut: a thin glossy coat on top of the wood
for waxed_walnut_material in [dark_walnut, walnut_paneling]:
    waxed_walnut_material.node_tree.nodes.get("Principled BSDF").inputs["Coat Weight"].default_value = 0.35
    waxed_walnut_material.node_tree.nodes.get("Principled BSDF").inputs["Coat Roughness"].default_value = 0.25

# the silk ribbon gets a soft sheen
ribbon_silk.node_tree.nodes.get("Principled BSDF").inputs["Sheen Weight"].default_value = 0.6

# the small lamp flame glows orange
flame_glow = make_material("flame_glow", (1.0, 0.55, 0.2, 1), 0.0, 0.5)
flame_principled_node = flame_glow.node_tree.nodes.get("Principled BSDF")
flame_principled_node.inputs["Emission Color"].default_value = (1.0, 0.5, 0.15, 1)
flame_start_emission_strength = 25.0
flame_principled_node.inputs["Emission Strength"].default_value = flame_start_emission_strength

# ---------- floor (only seen as dark bounce light) ----------

make_box("floor_boards", 6.0, 6.0, 0.02, (0, 0, -0.01), (0, 0, 0), dark_floor, 0.002, None)

# ---------- dark walnut desk: beveled top, molded lip, green leather inlay, 2 pedestals ----------

make_box("desk_top", desk_width, desk_depth, desk_top_thickness, (0, 0, desk_top_z - desk_top_thickness / 2), (0, 0, 0), dark_walnut, 0.012, None)
# a slightly smaller molded lip under the top gives the edge a stepped profile
make_box("desk_top_lip", desk_width - 0.03, desk_depth - 0.03, 0.02, (0, 0, desk_top_z - desk_top_thickness - 0.01), (0, 0, 0), dark_walnut, 0.007, None)

# leather inlay with a 10 cm walnut border around it
make_box("desk_leather_inlay", desk_width - 0.2, desk_depth - 0.2, leather_thickness, (0, 0, desk_top_z + leather_thickness / 2), (0, 0, 0), dark_green_leather, 0.0008, None)

# 2 pedestals with recessed drawer fronts
pedestal_width = 0.42
pedestal_height = desk_top_z - desk_top_thickness - 0.02
for pedestal_x in [-desk_width / 2 + pedestal_width / 2 + 0.04, desk_width / 2 - pedestal_width / 2 - 0.04]:
    make_box("desk_pedestal", pedestal_width, desk_depth - 0.08, pedestal_height, (pedestal_x, 0, pedestal_height / 2), (0, 0, 0), dark_walnut, 0.006, None)
    for drawer_index in range(3):
        drawer_center_z = 0.08 + (pedestal_height - 0.1) * (drawer_index + 0.5) / 3
        make_box("desk_drawer_front", pedestal_width - 0.05, 0.015, (pedestal_height - 0.1) / 3 - 0.025, (pedestal_x, desk_front_y + 0.04 - 0.0075, drawer_center_z), (0, 0, 0), dark_walnut, 0.005, None)

# ---------- dark walnut paneling 1 m behind the desk: backing, raised panels, chair rail and top rail ----------

make_box("wall_paneling_backing", 4.0, 0.03, 2.8, (0, wall_front_y + 0.015, 1.4), (0, 0, 0), walnut_paneling, 0.003, None)
panel_width = 0.5
panel_column_count = 6
for panel_column_index in range(panel_column_count):
    panel_x = -panel_column_count * 0.6 / 2 + 0.6 * (panel_column_index + 0.5)
    # a short lower panel under the chair rail and a tall upper panel above it
    make_box("wall_raised_panel_lower", panel_width, 0.018, 0.7, (panel_x, wall_front_y - 0.009, 0.5), (0, 0, 0), walnut_paneling, 0.009, None)
    make_box("wall_raised_panel_upper", panel_width, 0.018, 1.2, (panel_x, wall_front_y - 0.009, 1.7), (0, 0, 0), walnut_paneling, 0.009, None)
make_box("wall_chair_rail", 4.0, 0.04, 0.06, (0, wall_front_y - 0.02, 0.95), (0, 0, 0), walnut_paneling, 0.01, None)
make_box("wall_top_rail", 4.0, 0.035, 0.08, (0, wall_front_y - 0.0175, 2.4), (0, 0, 0), walnut_paneling, 0.01, None)

# ---------- the thick contract: layered pages, a curled top sheet and a ribbon tie ----------

document_empty = new_empty("prop_contract_document", (document_center_x, document_center_y, leather_top_z), (0, 0, 0), None)

# 16 stacked pages, each a little off so the page edges read as separate layers
random.seed(28)
page_thickness = 0.0009
page_count = 16
for page_index in range(page_count):
    page_size_x = document_width + random.uniform(-0.002, 0.001)
    page_size_y = document_length + random.uniform(-0.002, 0.001)
    page_offset = (random.uniform(-0.0012, 0.0012), random.uniform(-0.0012, 0.0012), page_thickness * (page_index + 0.5))
    page_rotation = (0, 0, math.radians(random.uniform(-0.4, 0.4)))
    make_box("document_page_layer", page_size_x, page_size_y, page_thickness * 0.92, page_offset, page_rotation, yellowed_paper_edge, 0.0003, document_empty)
stack_top_z = page_thickness * page_count

# the blank top sheet in cream paper, its front right corner curls up a little
bpy.ops.mesh.primitive_grid_add(x_subdivisions=24, y_subdivisions=32, size=1)
top_sheet = bpy.context.object
top_sheet.name = "document_top_sheet"
top_sheet.data.transform(mathutils.Matrix.Diagonal((document_width, document_length, 1, 1)))
for sheet_vertex in top_sheet.data.vertices:
    # only the corner nearest the camera on the right side lifts, the lift grows with the distance into the corner
    curl_amount = max(0.0, sheet_vertex.co.x - sheet_vertex.co.y - 0.12)
    sheet_vertex.co.z = 1.2 * curl_amount * curl_amount
top_sheet.location = (0, 0, stack_top_z + 0.0002)
top_sheet.modifiers.new("paper_thickness", "SOLIDIFY").thickness = 0.0003
top_sheet.modifiers.new("paper_smoothing", "SUBSURF").levels = 1
finish_object(top_sheet, cream_paper, 0, document_empty)

# the ribbon wraps around the far half of the bundle, across its width
ribbon_y = 0.07
ribbon_width = 0.012
ribbon_thickness = 0.0006
ribbon_top_z = stack_top_z + 0.0008
make_box("document_ribbon_top", document_width + 0.003, ribbon_width, ribbon_thickness, (0, ribbon_y, ribbon_top_z), (0, 0, 0), ribbon_silk, 0.0002, document_empty)
for ribbon_side_sign in [-1, 1]:
    make_box("document_ribbon_side", ribbon_thickness, ribbon_width, stack_top_z + 0.0015, (ribbon_side_sign * (document_width / 2 + 0.0015), ribbon_y, (stack_top_z + 0.0015) / 2), (0, 0, 0), ribbon_silk, 0.0002, document_empty)

# the bow on top: 2 flattened loops, a small knot and 2 tails pointing toward the camera
bow_z = ribbon_top_z + 0.0015
for bow_side_sign in [-1, 1]:
    bow_loop = make_ring("document_ribbon_bow_loop", 0.012, 0.0022, (bow_side_sign * 0.013, ribbon_y, bow_z), (0, 0, bow_side_sign * math.radians(15)), ribbon_silk, document_empty)
    bow_loop.scale = (1.0, 0.55, 0.35)
    make_box("document_ribbon_tail", 0.009, 0.05, ribbon_thickness, (bow_side_sign * 0.012, ribbon_y - 0.026, ribbon_top_z + 0.0006), (0, 0, bow_side_sign * math.radians(20)), ribbon_silk, 0.0002, document_empty)
bpy.ops.mesh.primitive_uv_sphere_add(segments=24, ring_count=12, radius=0.006, location=(0, ribbon_y, bow_z))
bow_knot = bpy.context.object
bow_knot.name = "document_ribbon_knot"
bow_knot.scale = (1.0, 0.8, 0.45)
finish_object(bow_knot, ribbon_silk, 0, document_empty)

# ---------- 3 plain gold coins stacked with their edges aligned, raised rims and no markings ----------

coin_radius = 0.015
coin_thickness = 0.0022
coin_stack_empty = new_empty("prop_gold_coin_stack", (coin_stack_x, coin_stack_y, leather_top_z), (0, 0, 0), None)
for coin_index in range(3):
    coin_center_z = coin_thickness * (coin_index + 0.5) + 0.0006 * coin_index
    coin_empty = new_empty("prop_gold_coin", (0, 0, coin_center_z), (0, 0, 0), coin_stack_empty)
    make_cylinder("gold_coin_body", coin_radius, coin_thickness, (0, 0, 0), (0, 0, 0), polished_gold, 0.0004, coin_empty)
    # a raised rim on both faces
    for rim_side_sign in [-1, 1]:
        make_ring("gold_coin_raised_rim", coin_radius - 0.0009, 0.0006, (0, 0, rim_side_sign * coin_thickness / 2), (0, 0, 0), polished_gold, coin_empty)

# ---------- the user's antique oil lamp: upright on the right of the desk ----------

# extract the zip once into a folder next to it
if not os.path.exists(oil_lamp_folder):
    zipfile.ZipFile(oil_lamp_zip_path).extractall(oil_lamp_folder)

objects_before_lamp = set(bpy.data.objects)
bpy.ops.import_scene.fbx(filepath=oil_lamp_fbx_path)
oil_lamp_objects = [new_object for new_object in bpy.data.objects if new_object not in objects_before_lamp]
oil_lamp_mesh_objects = place_imported_model_by_height(oil_lamp_objects, "lamp_oil_lamp", lamp_x, lamp_y, leather_top_z, lamp_height)

def setup_oil_lamp_material(material):
    # rebuilds the lamp material from the texture files that came in the zip (scratched brass, sooty glass with opacity)
    nodes = material.node_tree.nodes
    links = material.node_tree.links
    nodes.clear()
    output_node = nodes.new("ShaderNodeOutputMaterial")
    principled_node = nodes.new("ShaderNodeBsdfPrincipled")
    links.new(principled_node.outputs["BSDF"], output_node.inputs["Surface"])
    texture_plan = [("DefaultMaterial_Base_color.png", "Base Color", True), ("DefaultMaterial_Metallic.png", "Metallic", False), ("DefaultMaterial_Roughness.png", "Roughness", False), ("DefaultMaterial_Opacity.png", "Alpha", False)]
    for texture_file_name, input_name, is_color_image in texture_plan:
        image_node = nodes.new("ShaderNodeTexImage")
        image_node.image = bpy.data.images.load(oil_lamp_textures_folder + "/" + texture_file_name)
        if not is_color_image:
            image_node.image.colorspace_settings.name = "Non-Color"
        links.new(image_node.outputs["Color"], principled_node.inputs[input_name])
    normal_image_node = nodes.new("ShaderNodeTexImage")
    normal_image_node.image = bpy.data.images.load(oil_lamp_textures_folder + "/DefaultMaterial_Normal_OpenGL.png")
    normal_image_node.image.colorspace_settings.name = "Non-Color"
    normal_map_node = nodes.new("ShaderNodeNormalMap")
    links.new(normal_image_node.outputs["Color"], normal_map_node.inputs["Color"])
    links.new(normal_map_node.outputs["Normal"], principled_node.inputs["Normal"])

oil_lamp_materials = set()
for oil_lamp_mesh_object in oil_lamp_mesh_objects:
    # the lamp casts no shadow, so the light inside the glass chimney can shine out
    oil_lamp_mesh_object.visible_shadow = False
    for material_slot in oil_lamp_mesh_object.material_slots:
        oil_lamp_materials.add(material_slot.material)
for oil_lamp_material in oil_lamp_materials:
    setup_oil_lamp_material(oil_lamp_material)

# find the chimney spot: about 55 percent up the lamp, in its middle
lamp_corners = get_mesh_bounding_corners(oil_lamp_mesh_objects)
chimney_center_x = (max(corner.x for corner in lamp_corners) + min(corner.x for corner in lamp_corners)) / 2
chimney_center_y = (max(corner.y for corner in lamp_corners) + min(corner.y for corner in lamp_corners)) / 2
lamp_bottom_z = min(corner.z for corner in lamp_corners)
lamp_measured_height = max(corner.z for corner in lamp_corners) - lamp_bottom_z
flame_z = lamp_bottom_z + lamp_measured_height * 0.55

# a small glowing flame inside the chimney
bpy.ops.mesh.primitive_uv_sphere_add(segments=24, ring_count=12, radius=0.006, location=(chimney_center_x, chimney_center_y, flame_z))
lamp_flame = bpy.context.object
lamp_flame.name = "lamp_flame"
lamp_flame.scale = (0.8, 0.8, 2.4)
lamp_flame.visible_shadow = False
finish_object(lamp_flame, flame_glow, 0, None)

# ---------- world: near black ----------

world = bpy.data.worlds.new("near_black_night")
scene.world = world
world.use_nodes = True
world.node_tree.nodes["Background"].inputs["Color"].default_value = (0.0025, 0.0022, 0.002, 1.0)
world.node_tree.nodes["Background"].inputs["Strength"].default_value = 1.0

# ---------- lights ----------

# main light: a warm orange point light inside the lamp chimney, a wide radius keeps the shadows soft
bpy.ops.object.light_add(type="POINT", location=(chimney_center_x, chimney_center_y, flame_z + 0.012))
lamp_light = bpy.context.object
lamp_light.name = "lamp_chimney_light"
lamp_light.data.color = (1.0, 0.52, 0.2)
lamp_start_energy = 16.0
lamp_light.data.energy = lamp_start_energy
lamp_light.data.shadow_soft_size = 0.05

# the document center is the point the camera and the fill light look at
document_look_target = new_empty("document_look_target", (document_center_x, document_center_y, leather_top_z + 0.01), (0, 0, 0), None)

# faint cool fill from the left, a large area light so it stays soft
bpy.ops.object.light_add(type="AREA", location=(-1.6, -0.5, 1.4))
cool_fill_light = bpy.context.object
cool_fill_light.name = "cool_fill_light_left"
cool_fill_light.data.shape = "RECTANGLE"
cool_fill_light.data.size = 0.8
cool_fill_light.data.size_y = 1.0
cool_fill_light.data.color = (0.55, 0.68, 1.0)
cool_fill_light.data.energy = 4.0
fill_track_constraint = cool_fill_light.constraints.new("TRACK_TO")
fill_track_constraint.target = document_look_target
fill_track_constraint.track_axis = "TRACK_NEGATIVE_Z"
fill_track_constraint.up_axis = "UP_Y"

# the lamp light and the flame fade down to half strength over the whole scene
flame_strength_input = flame_principled_node.inputs["Emission Strength"]
lamp_light.data.energy = lamp_start_energy
lamp_light.data.keyframe_insert("energy", frame=1)
flame_strength_input.default_value = flame_start_emission_strength
flame_strength_input.keyframe_insert("default_value", frame=1)
lamp_light.data.energy = lamp_start_energy / 2
lamp_light.data.keyframe_insert("energy", frame=total_frame_count)
flame_strength_input.default_value = flame_start_emission_strength / 2
flame_strength_input.keyframe_insert("default_value", frame=total_frame_count)

# ---------- camera: 0.3 m above the desk, 85 mm lens, push in from 1 m to 0.7 m from the document ----------

camera_height_z = desk_top_z + 0.3
bpy.ops.object.camera_add(location=(document_center_x, document_center_y - 1.0, camera_height_z))
camera = bpy.context.object
scene.camera = camera
camera.data.lens = 85
camera_track_constraint = camera.constraints.new("TRACK_TO")
camera_track_constraint.target = document_look_target
camera_track_constraint.track_axis = "TRACK_NEGATIVE_Z"
camera_track_constraint.up_axis = "UP_Y"

camera.location = (document_center_x, document_center_y - 1.0, camera_height_z)
camera.keyframe_insert("location", frame=1)
camera.location = (document_center_x, document_center_y - 0.7, camera_height_z)
camera.keyframe_insert("location", frame=total_frame_count)

# shallow depth of field, always focused on the document
camera.data.dof.use_dof = True
camera.data.dof.focus_object = document_look_target
camera.data.dof.aperture_fstop = 2.0

# ---------- Poly Haven textures: walnut for the desk and paneling, leather for the inlay, paper for the contract ----------

walnut_asset_id = find_asset_id("textures", ["walnut", "dark_wood", "wood_table", "oak_veneer"])
leather_asset_id = find_asset_id("textures", ["leather"])
paper_asset_id = find_asset_id("textures", ["paper", "parchment"])

# dark stained waxed walnut
if walnut_asset_id is not None:
    apply_polyhaven_texture(dark_walnut, walnut_asset_id, 1.5, (0.30, 0.18, 0.11, 1), 0.9)
    apply_polyhaven_texture(walnut_paneling, walnut_asset_id, 1.0, (0.22, 0.14, 0.09, 1), 1.0)
else:
    apply_procedural_variation(dark_walnut, 40.0, 4.0)
    apply_procedural_variation(walnut_paneling, 20.0, 0.25)

# leather tinted dark green
if leather_asset_id is not None:
    apply_polyhaven_texture(dark_green_leather, leather_asset_id, 3.0, (0.10, 0.28, 0.15, 1), 1.0)
else:
    apply_procedural_variation(dark_green_leather, 150.0, 1.0)

# cream paper for the top sheet, a yellower tint for the page edges
if paper_asset_id is not None:
    apply_polyhaven_texture(cream_paper, paper_asset_id, 4.0, (0.95, 0.88, 0.72, 1), 0.6)
    apply_polyhaven_texture(yellowed_paper_edge, paper_asset_id, 4.0, (0.80, 0.64, 0.40, 1), 0.9)
else:
    apply_procedural_variation(cream_paper, 200.0, 1.0)
    apply_procedural_variation(yellowed_paper_edge, 200.0, 1.0)

# polished gold with fine scratches, silk ribbon and floor get procedural variation
apply_procedural_variation(polished_gold, 400.0, 20.0)
apply_procedural_variation(ribbon_silk, 300.0, 6.0)
apply_procedural_variation(dark_floor, 10.0, 4.0)

# ---------- sepia look: lower the color of every material except the flame ----------

for material in bpy.data.materials:
    if material.name != "flame_glow" and material.node_tree is not None and material.node_tree.nodes.get("Principled BSDF") is not None:
        lower_material_saturation(material, sepia_saturation)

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
