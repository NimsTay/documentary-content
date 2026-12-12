# Blender script for scene_37: quiet suburban street at night, 5 houses, a wooden power pole with wires, camera pulls out and rises, lights fade to black
# Still (middle frame):  blender --background --python scene_37.py
# Video (all frames):    blender --background --python scene_37.py -- video /Users/nimstay/Desktop/DEV/documentary_app/documentary-content/renders/elec/horizontal/scene_37.mp4
# No user models fit this scene (the street_light.zip is not a wooden pole), so everything is built here with Poly Haven textures and a Poly Haven night HDRI

import bpy
import bmesh
import math
import os
import sys
import json
import urllib.request

output_folder = "/Users/nimstay/Desktop/DEV/documentary_app/documentary-content/renders/elec/horizontal"
scene_name = "scene_37"
polyhaven_cache_folder = output_folder + "/polyhaven_cache"
duration_seconds = 21.60
frames_per_second = 24
total_frames = math.ceil(duration_seconds * frames_per_second)
print(f"Total frames: {total_frames}")
fade_start_frame = total_frames - 30

# mode comes from the arguments after "--"
script_arguments = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
video_mode = len(script_arguments) >= 2 and script_arguments[0] == "video"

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

def apply_polyhaven_texture(material, asset_id, tiles_per_meter, tint_color, tint_amount):
    # replaces the color, roughness and normal of the material with Poly Haven maps (box projection, so no UV maps are needed)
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
    tint_mix_node.blend_type = "MULTIPLY"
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

def make_air_volume_box(center, size, density, noise_scale):
    # a big invisible box of hazy air: lights shining through it make real soft glow, never a fake glowing mesh
    air_box = bpy.data.objects.new("air_volume_box", bpy.data.meshes.new("air_volume_box"))
    bpy.context.collection.objects.link(air_box)
    box_editor = bmesh.new()
    bmesh.ops.create_cube(box_editor, size=1.0)
    box_editor.to_mesh(air_box.data)
    box_editor.free()
    air_box.location = center
    air_box.scale = size
    air_box.display_type = "WIRE"
    air_box.visible_shadow = False

    air_material = bpy.data.materials.new("hazy_air")
    air_material.use_nodes = True
    nodes = air_material.node_tree.nodes
    links = air_material.node_tree.links
    nodes.clear()
    output_node = nodes.new("ShaderNodeOutputMaterial")
    scatter_node = nodes.new("ShaderNodeVolumeScatter")
    scatter_node.inputs["Anisotropy"].default_value = 0.6
    coordinate_node = nodes.new("ShaderNodeTexCoord")
    noise_node = nodes.new("ShaderNodeTexNoise")
    noise_node.inputs["Scale"].default_value = noise_scale
    links.new(coordinate_node.outputs["Object"], noise_node.inputs["Vector"])
    density_node = nodes.new("ShaderNodeMath")
    density_node.operation = "MULTIPLY"
    density_node.inputs[1].default_value = density * 2.0
    links.new(noise_node.outputs["Fac"], density_node.inputs[0])
    links.new(density_node.outputs["Value"], scatter_node.inputs["Density"])
    links.new(scatter_node.outputs["Volume"], output_node.inputs["Volume"])
    air_box.data.materials.append(air_material)
    return air_box

# ---------- start from an empty scene ----------

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene

# lists of everything that fades to black over the last 30 frames
fading_emission_inputs = []
fading_lights = []

# ---------- shape helper functions ----------

def link_new_object(name, mesh_editor, material, location, rotation, smooth, bevel_width):
    # turns a bmesh into an object in the scene, with optional smooth shading and a small bevel so edges catch light
    mesh = bpy.data.meshes.new(name)
    mesh_editor.to_mesh(mesh)
    mesh_editor.free()
    new_object = bpy.data.objects.new(name, mesh)
    scene.collection.objects.link(new_object)
    new_object.location = location
    new_object.rotation_euler = rotation
    new_object.data.materials.append(material)
    if smooth:
        for polygon in mesh.polygons:
            polygon.use_smooth = True
    if bevel_width > 0:
        bevel_modifier = new_object.modifiers.new("edge_bevel", "BEVEL")
        bevel_modifier.width = bevel_width
        bevel_modifier.segments = 2
    return new_object

def make_box(name, center, size, material, rotation=(0, 0, 0), bevel_width=0.01):
    # size is baked into the mesh so the box projected textures keep their real scale
    mesh_editor = bmesh.new()
    bmesh.ops.create_cube(mesh_editor, size=1.0)
    bmesh.ops.scale(mesh_editor, vec=size, verts=mesh_editor.verts)
    return link_new_object(name, mesh_editor, material, center, rotation, False, bevel_width)

def make_cylinder(name, center, radius_bottom, depth, material, radius_top=None, rotation=(0, 0, 0)):
    # a cylinder, or a cone when radius_top is different
    mesh_editor = bmesh.new()
    bmesh.ops.create_cone(mesh_editor, cap_ends=True, segments=16, radius1=radius_bottom, radius2=radius_top if radius_top is not None else radius_bottom, depth=depth)
    return link_new_object(name, mesh_editor, material, center, rotation, True, 0.008)

def make_sphere(name, center, radius, material):
    mesh_editor = bmesh.new()
    bmesh.ops.create_uvsphere(mesh_editor, u_segments=16, v_segments=8, radius=radius)
    return link_new_object(name, mesh_editor, material, center, (0, 0, 0), True, 0)

def make_gable_prism(name, x_min, x_max, y_front, y_back, z_base, z_apex, material):
    # a triangular prism: the triangle (seen from the side) has its ridge running along x
    mesh_editor = bmesh.new()
    y_middle = (y_front + y_back) / 2
    triangle_corners = [(y_front, z_base), (y_back, z_base), (y_middle, z_apex)]
    prism_vertices = [mesh_editor.verts.new((x, y, z)) for x in (x_min, x_max) for (y, z) in triangle_corners]
    for face_indices in [[0, 1, 2], [3, 4, 5], [0, 1, 4, 3], [1, 2, 5, 4], [2, 0, 3, 5]]:
        mesh_editor.faces.new([prism_vertices[index] for index in face_indices])
    bmesh.ops.recalc_face_normals(mesh_editor, faces=mesh_editor.faces)
    return link_new_object(name, mesh_editor, material, (0, 0, 0), (0, 0, 0), False, 0)

def make_wire(name, anchor_points, material):
    # a thin black wire through the anchor points, sagging a little between each pair like a real power line
    sampled_points = []
    for start_point, end_point in zip(anchor_points, anchor_points[1:]):
        span_length = math.dist(start_point, end_point)
        sag_depth = span_length * 0.03
        for step in range(11):
            t = step / 10
            sampled_points.append((start_point[0] + (end_point[0] - start_point[0]) * t, start_point[1] + (end_point[1] - start_point[1]) * t, start_point[2] + (end_point[2] - start_point[2]) * t - sag_depth * 4 * t * (1 - t)))
    wire_curve = bpy.data.curves.new(name, "CURVE")
    wire_curve.dimensions = "3D"
    wire_curve.bevel_depth = 0.015
    wire_curve.bevel_resolution = 2
    wire_spline = wire_curve.splines.new("POLY")
    wire_spline.points.add(len(sampled_points) - 1)
    for spline_point, (point_x, point_y, point_z) in zip(wire_spline.points, sampled_points):
        spline_point.co = (point_x, point_y, point_z, 1)
    wire_curve.materials.append(material)
    wire_object = bpy.data.objects.new(name, wire_curve)
    scene.collection.objects.link(wire_object)

def add_light(name, light_type, location, rotation, color, energy, size):
    # adds a light and remembers it so it fades to black at the end
    light_data = bpy.data.lights.new(name, light_type)
    light_data.color = color
    light_data.energy = energy
    if light_type == "AREA":
        light_data.shape = "RECTANGLE"
        light_data.size = size[0]
        light_data.size_y = size[1]
    else:
        light_data.shadow_soft_size = size
    light_object = bpy.data.objects.new(name, light_data)
    scene.collection.objects.link(light_object)
    light_object.location = location
    light_object.rotation_euler = rotation
    fading_lights.append((light_data, energy))
    return light_object

# ---------- materials ----------

def make_material(name, color, roughness, metallic=0.0):
    material = bpy.data.materials.new(name)
    material.use_nodes = True
    principled_node = material.node_tree.nodes["Principled BSDF"]
    principled_node.inputs["Base Color"].default_value = color
    principled_node.inputs["Roughness"].default_value = roughness
    principled_node.inputs["Metallic"].default_value = metallic
    return material

def make_emission_material(name, color, strength):
    # a glowing surface (windows, lantern); its strength fades to zero at the end
    material = bpy.data.materials.new(name)
    material.use_nodes = True
    nodes = material.node_tree.nodes
    nodes.clear()
    output_node = nodes.new("ShaderNodeOutputMaterial")
    emission_node = nodes.new("ShaderNodeEmission")
    emission_node.inputs["Color"].default_value = color
    emission_node.inputs["Strength"].default_value = strength
    material.node_tree.links.new(emission_node.outputs["Emission"], output_node.inputs["Surface"])
    fading_emission_inputs.append((emission_node.inputs["Strength"], strength))
    return material

mat = {
    "siding": make_material("painted_white_siding", (0.85, 0.85, 0.82, 1), 0.7),
    "trim": make_material("painted_white_trim", (0.8, 0.8, 0.78, 1), 0.5),
    "shingles": make_material("dark_shingles", (0.05, 0.05, 0.06, 1), 0.9),
    "lawn": make_material("green_lawn", (0.1, 0.3, 0.06, 1), 1.0),
    "concrete": make_material("gray_concrete", (0.4, 0.4, 0.4, 1), 0.9),
    "asphalt": make_material("street_asphalt", (0.08, 0.08, 0.09, 1), 0.85),
    "wood": make_material("weathered_wood", (0.22, 0.16, 0.11, 1), 0.9),
    "shutter": make_material("shutter_paint", (0.07, 0.12, 0.12, 1), 0.6),
    "metal": make_material("gray_metal", (0.35, 0.37, 0.4, 1), 0.45, 0.9),
    "wire": make_material("wire_black", (0.02, 0.02, 0.02, 1), 0.5),
    "window_glow": make_emission_material("warm_window_emission", (1.0, 0.62, 0.18, 1), 6.0),
    "lantern_glow": make_emission_material("porch_lantern_emission", (1.0, 0.7, 0.3, 1), 25.0),
}

# ---------- house: gabled roof, porch with railings, window frames, shutters, chimney ----------

def make_window(prefix, center_x, center_z):
    # glowing pane, white frame bars, cross muntins, sill and two shutters on the front wall (front wall is at y = 0)
    window_width = 1.1
    window_height = 1.6
    bar_size = 0.08
    make_box(prefix + "_pane", (center_x, -0.02, center_z), (window_width, 0.03, window_height), mat["window_glow"], bevel_width=0)
    make_box(prefix + "_frame_top", (center_x, -0.04, center_z + window_height / 2 + bar_size / 2), (window_width + 2 * bar_size, 0.08, bar_size), mat["trim"])
    make_box(prefix + "_frame_bottom", (center_x, -0.04, center_z - window_height / 2 - bar_size / 2), (window_width + 2 * bar_size, 0.08, bar_size), mat["trim"])
    for side_sign in (-1, 1):
        make_box(prefix + "_frame_side", (center_x + side_sign * (window_width / 2 + bar_size / 2), -0.04, center_z), (bar_size, 0.08, window_height), mat["trim"])
        make_box(prefix + "_shutter", (center_x + side_sign * (window_width / 2 + bar_size + 0.28), -0.04, center_z), (0.5, 0.05, window_height + 0.16), mat["shutter"], bevel_width=0.008)
    make_box(prefix + "_muntin_vertical", (center_x, -0.045, center_z), (0.03, 0.05, window_height), mat["trim"], bevel_width=0)
    make_box(prefix + "_muntin_horizontal", (center_x, -0.045, center_z), (window_width, 0.05, 0.03), mat["trim"], bevel_width=0)
    make_box(prefix + "_sill", (center_x, -0.1, center_z - window_height / 2 - bar_size - 0.03), (window_width + 0.4, 0.2, 0.07), mat["trim"])

def make_railing(prefix, start_xy, end_xy, deck_top_z):
    # top rail, bottom rail and a row of balusters between two points
    delta_x = end_xy[0] - start_xy[0]
    delta_y = end_xy[1] - start_xy[1]
    rail_length = math.hypot(delta_x, delta_y)
    rail_angle = math.atan2(delta_y, delta_x)
    middle_x = (start_xy[0] + end_xy[0]) / 2
    middle_y = (start_xy[1] + end_xy[1]) / 2
    make_box(prefix + "_top_rail", (middle_x, middle_y, deck_top_z + 0.95), (rail_length, 0.09, 0.06), mat["trim"], (0, 0, rail_angle))
    make_box(prefix + "_bottom_rail", (middle_x, middle_y, deck_top_z + 0.15), (rail_length, 0.07, 0.05), mat["trim"], (0, 0, rail_angle))
    baluster_count = int(rail_length / 0.25)
    for baluster_index in range(baluster_count + 1):
        t = baluster_index / baluster_count
        make_box(prefix + "_baluster", (start_xy[0] + delta_x * t, start_xy[1] + delta_y * t, deck_top_z + 0.55), (0.04, 0.04, 0.8), mat["trim"], bevel_width=0)

def build_house(house_number, house_x, is_hero_house):
    # house is 10 m wide (x), 8 m deep (y), front wall at y = 0 facing the street at negative y
    prefix = "house" + str(house_number)
    roof_angle = math.atan2(3.2, 4.6)
    roof_slab_length = math.hypot(4.6, 3.2) + 0.3

    # foundation, walls and the siding filled gable ends
    make_box(prefix + "_foundation", (house_x, 4, 0.25), (10.2, 8.2, 0.5), mat["concrete"])
    make_box(prefix + "_walls", (house_x, 4, 3.0), (10, 8, 6), mat["siding"], bevel_width=0.02)
    make_gable_prism(prefix + "_gable_fill", house_x - 5, house_x + 5, 0, 8, 6.0, 8.95, mat["siding"])

    # gabled roof from two shingle slabs plus a ridge cap
    make_box(prefix + "_roof_front", (house_x, 1.7, 7.4), (11.2, roof_slab_length, 0.2), mat["shingles"], (roof_angle, 0, 0), 0.02)
    make_box(prefix + "_roof_back", (house_x, 6.3, 7.4), (11.2, roof_slab_length, 0.2), mat["shingles"], (-roof_angle, 0, 0), 0.02)
    make_box(prefix + "_roof_ridge", (house_x, 4, 9.05), (11.2, 0.35, 0.15), mat["shingles"])

    # brick style chimney with a cap and a flue pot
    make_box(prefix + "_chimney", (house_x + 3.3, 5.5, 7.15), (0.9, 0.9, 6.3), mat["concrete"])
    make_box(prefix + "_chimney_cap", (house_x + 3.3, 5.5, 10.35), (1.1, 1.1, 0.15), mat["concrete"])
    make_cylinder(prefix + "_chimney_pot", (house_x + 3.3, 5.5, 10.6), 0.14, 0.35, mat["metal"])

    # windows: 2 on the ground floor beside the door, 3 upstairs
    for window_x in (-3.7, 3.7):
        make_window(prefix + "_window_low", house_x + window_x, 2.0)
    for window_x in (-3.7, 0, 3.7):
        make_window(prefix + "_window_up", house_x + window_x, 4.6)

    # front door with trim and a glowing fanlight above it
    make_box(prefix + "_door", (house_x, -0.04, 1.5), (1.0, 0.07, 2.1), mat["wood"])
    make_box(prefix + "_door_trim_top", (house_x, -0.06, 2.62), (1.3, 0.1, 0.1), mat["trim"])
    for side_sign in (-1, 1):
        make_box(prefix + "_door_trim_side", (house_x + side_sign * 0.6, -0.06, 1.6), (0.1, 0.1, 2.3), mat["trim"])
    make_box(prefix + "_fanlight", (house_x, -0.03, 2.85), (0.9, 0.03, 0.25), mat["window_glow"], bevel_width=0)

    # porch: deck, steps, two posts, railings, sloped roof and a concrete walkway to the sidewalk
    make_box(prefix + "_porch_deck", (house_x, -1.2, 0.2), (4.8, 2.4, 0.4), mat["wood"])
    make_box(prefix + "_porch_step_upper", (house_x, -2.6, 0.27), (1.8, 0.4, 0.27), mat["wood"])
    make_box(prefix + "_porch_step_lower", (house_x, -2.95, 0.13), (1.8, 0.4, 0.27), mat["wood"])
    for post_x in (-2.3, 2.3):
        make_box(prefix + "_porch_post", (house_x + post_x, -2.25, 1.8), (0.18, 0.18, 2.8), mat["trim"])
    make_railing(prefix + "_rail_front_left", (house_x - 2.3, -2.25), (house_x - 0.9, -2.25), 0.4)
    make_railing(prefix + "_rail_front_right", (house_x + 0.9, -2.25), (house_x + 2.3, -2.25), 0.4)
    make_railing(prefix + "_rail_side_left", (house_x - 2.3, -2.25), (house_x - 2.3, -0.2), 0.4)
    make_railing(prefix + "_rail_side_right", (house_x + 2.3, -2.25), (house_x + 2.3, -0.2), 0.4)
    make_box(prefix + "_porch_roof", (house_x, -1.2, 3.45), (5.2, 2.9, 0.15), mat["shingles"], (math.radians(8), 0, 0), 0.02)
    make_box(prefix + "_walkway", (house_x, -4.15, 0.03), (1.4, 2.8, 0.06), mat["concrete"])

    # service mast that carries the wires to this house
    make_cylinder(prefix + "_wire_mast", (house_x - 4.5, -0.9, 3.6), 0.045, 6.4, mat["metal"])
    make_box(prefix + "_wire_mast_bracket", (house_x - 4.5, -0.9, 6.75), (0.06, 0.6, 0.06), mat["metal"], bevel_width=0)

    # soft warm light spilling from the windows onto the lawn, plus real light from the lit windows
    spill_strength = 500 if is_hero_house else 300
    add_light(prefix + "_window_spill", "AREA", (house_x, -0.35, 4.5), (math.radians(-90), 0, 0), (1.0, 0.65, 0.28), spill_strength, (6, 1.5))

    # the lit porch light: lantern with a glowing glass, a cap, a bracket and a real point light (hero house only)
    if is_hero_house:
        lantern_position = (house_x + 1.5, -0.25, 2.3)
        make_sphere(prefix + "_porch_lantern_glass", lantern_position, 0.11, mat["lantern_glow"])
        make_cylinder(prefix + "_porch_lantern_cap", (lantern_position[0], lantern_position[1], 2.46), 0.13, 0.05, mat["metal"], 0.04)
        make_cylinder(prefix + "_porch_lantern_base", (lantern_position[0], lantern_position[1], 2.17), 0.07, 0.05, mat["metal"])
        make_box(prefix + "_porch_lantern_bracket", (lantern_position[0], -0.1, 2.3), (0.04, 0.2, 0.04), mat["metal"], bevel_width=0)
        add_light(prefix + "_porch_light", "POINT", lantern_position, (0, 0, 0), (1.0, 0.7, 0.35), 120, 0.1)

# hero house at x = 0, then 4 more 20 m apart down the street to the right
house_x_positions = [0, 20, 40, 60, 80]
for house_index, house_x_position in enumerate(house_x_positions):
    build_house(house_index + 1, house_x_position, house_index == 0)

# ---------- ground: street, sidewalks, lawns ----------

make_box("ground_street", (45, -10.5, -0.3), (150, 7, 0.5), mat["asphalt"], bevel_width=0)
make_box("ground_sidewalk_near", (45, -6.25, -0.13), (150, 1.5, 0.5), mat["concrete"], bevel_width=0.01)
make_box("ground_sidewalk_far", (45, -14.75, -0.13), (150, 1.5, 0.5), mat["concrete"], bevel_width=0.01)
make_box("ground_lawn_near", (45, 12.25, -0.5), (150, 35.5, 1.0), mat["lawn"], bevel_width=0)
make_box("ground_lawn_far", (45, -27.75, -0.5), (150, 24.5, 1.0), mat["lawn"], bevel_width=0)

# ---------- wooden power pole: crossarm, braces, insulators, transformer can ----------

pole_x = -2.5
pole_y = -6.2
make_cylinder("pole_trunk", (pole_x, pole_y, 5.0), 0.2, 10.0, mat["wood"], 0.15)
make_box("pole_crossarm", (pole_x, pole_y, 9.3), (0.12, 2.4, 0.14), mat["wood"])
for side_sign in (-1, 1):
    make_box("pole_brace", (pole_x - 0.1, pole_y + side_sign * 0.45, 8.9), (0.06, 1.08, 0.06), mat["wood"], (side_sign * math.radians(34), 0, 0))

# three insulators on the crossarm, each a two stage cone stack on a metal pin
wire_start_points = []
for insulator_offset_y in (-0.8, 0, 0.8):
    make_cylinder("pole_insulator_pin", (pole_x, pole_y + insulator_offset_y, 9.42), 0.02, 0.14, mat["metal"])
    make_cylinder("pole_insulator_lower", (pole_x, pole_y + insulator_offset_y, 9.47), 0.07, 0.12, mat["metal"], 0.05)
    make_cylinder("pole_insulator_upper", (pole_x, pole_y + insulator_offset_y, 9.57), 0.05, 0.1, mat["metal"], 0.035)
    wire_start_points.append((pole_x, pole_y + insulator_offset_y, 9.65))

# transformer can: cylinder, domed lid, bushing and two brackets bolted to the pole
make_cylinder("pole_transformer_can", (pole_x + 0.42, pole_y, 8.2), 0.28, 0.85, mat["metal"])
make_cylinder("pole_transformer_lid", (pole_x + 0.42, pole_y, 8.7), 0.3, 0.15, mat["metal"], 0.1)
make_cylinder("pole_transformer_bushing", (pole_x + 0.42, pole_y, 8.85), 0.04, 0.12, mat["metal"])
for bracket_z in (8.55, 7.9):
    make_box("pole_transformer_bracket", (pole_x + 0.2, pole_y, bracket_z), (0.4, 0.1, 0.06), mat["metal"])

# three wires from the insulators to the mast of every house, one after another down the row
for wire_index, wire_start_point in enumerate(wire_start_points):
    wire_y_offset = (wire_index - 1) * 0.15
    wire_anchor_points = [wire_start_point] + [(house_x - 4.5, -0.9 + wire_y_offset, 6.8) for house_x in house_x_positions]
    make_wire("power_wire_" + str(wire_index + 1), wire_anchor_points, mat["wire"])

# ---------- materials get Poly Haven textures (box projection), the rest get noise variation ----------

# material name: (search keywords, texture repeats per meter, tint color, tint amount)
texture_plan = {
    "painted_white_siding": (["wood_siding", "clapboard", "painted_wood", "planks"], 0.5, (0.9, 0.9, 0.9, 1), 0.85),
    "dark_shingles": (["roof_shingles", "shingles", "roof_slates", "roof_tiles", "slate"], 0.5, (0.12, 0.12, 0.14, 1), 1.0),
    "green_lawn": (["grass"], 0.4, (0.35, 0.7, 0.25, 1), 1.0),
    "gray_concrete": (["concrete_pavement", "concrete_floor", "concrete"], 0.4, (0.75, 0.75, 0.75, 1), 0.6),
    "street_asphalt": (["asphalt"], 0.4, (0.6, 0.6, 0.6, 1), 1.0),
    "weathered_wood": (["weathered_planks", "wood_planks", "planks", "wood"], 0.6, (0.7, 0.6, 0.5, 1), 0.8),
}
for material_name, (keywords, tiles_per_meter, tint_color, tint_amount) in texture_plan.items():
    texture_asset_id = find_asset_id("textures", keywords)
    if texture_asset_id is None:
        apply_procedural_variation(bpy.data.materials[material_name])
    else:
        apply_polyhaven_texture(bpy.data.materials[material_name], texture_asset_id, tiles_per_meter, tint_color, tint_amount)
for material_name in ["painted_white_trim", "shutter_paint", "gray_metal"]:
    apply_procedural_variation(bpy.data.materials[material_name])

# ---------- world: Poly Haven night sky HDRI tinted deep navy, with stars ----------

world = bpy.data.worlds.new("night_sky")
scene.world = world
world.use_nodes = True
world_nodes = world.node_tree.nodes
world_links = world.node_tree.links
background_node = world_nodes["Background"]
background_node.inputs["Strength"].default_value = 0.6
night_hdri_id = find_asset_id("hdris", ["night", "starry", "stars", "moonlit"])
if night_hdri_id is None:
    background_node.inputs["Color"].default_value = (0.01, 0.02, 0.07, 1)
else:
    environment_node = world_nodes.new("ShaderNodeTexEnvironment")
    environment_node.image = bpy.data.images.load(download_hdri(night_hdri_id))
    navy_tint_node = world_nodes.new("ShaderNodeMixRGB")
    navy_tint_node.blend_type = "MULTIPLY"
    navy_tint_node.inputs["Fac"].default_value = 1.0
    navy_tint_node.inputs["Color2"].default_value = (0.4, 0.55, 1.0, 1)
    world_links.new(environment_node.outputs["Color"], navy_tint_node.inputs["Color1"])
    world_links.new(navy_tint_node.outputs["Color"], background_node.inputs["Color"])
fading_emission_inputs.append((background_node.inputs["Strength"], 0.6))

# ---------- soft blue moonlight from above that slowly dims, then goes out ----------

moon_light_data = bpy.data.lights.new("moonlight", "SUN")
moon_light_data.color = (0.5, 0.65, 1.0)
moon_light_data.angle = math.radians(5)
moon_object = bpy.data.objects.new("moonlight", moon_light_data)
scene.collection.objects.link(moon_object)
moon_object.rotation_euler = (math.radians(55), 0, math.radians(25))
for moon_frame, moon_strength in [(1, 0.6), (fade_start_frame, 0.25), (total_frames, 0.0)]:
    moon_light_data.energy = moon_strength
    moon_light_data.keyframe_insert("energy", frame=moon_frame)

# ---------- very light haze: a volume on a box, never a world volume ----------

make_air_volume_box((45, -3, 6), (150, 45, 14), 0.01, 1.5)

# ---------- everything else fades to black over the last 30 frames ----------

for light_data, full_energy in fading_lights:
    light_data.energy = full_energy
    light_data.keyframe_insert("energy", frame=fade_start_frame)
    light_data.energy = 0.0
    light_data.keyframe_insert("energy", frame=total_frames)
for emission_input, full_strength in fading_emission_inputs:
    emission_input.default_value = full_strength
    emission_input.keyframe_insert("default_value", frame=fade_start_frame)
    emission_input.default_value = 0.0
    emission_input.keyframe_insert("default_value", frame=total_frames)

# ---------- camera: 35 mm, pulls out from 12 m to 24 m and rises from 1.6 m to 3 m, looking at the first house ----------

look_target = bpy.data.objects.new("camera_look_target", None)
look_target.location = (0, 0, 4.0)
scene.collection.objects.link(look_target)

camera_data = bpy.data.cameras.new("camera")
camera_data.lens = 35
camera_data.dof.use_dof = True
camera_data.dof.focus_object = look_target
camera_data.dof.aperture_fstop = 2.8
camera = bpy.data.objects.new("camera", camera_data)
scene.collection.objects.link(camera)
scene.camera = camera
track_constraint = camera.constraints.new("TRACK_TO")
track_constraint.target = look_target
track_constraint.track_axis = "TRACK_NEGATIVE_Z"
track_constraint.up_axis = "UP_Y"

# two keyframes with the default bezier curve give a smooth ease in and ease out
camera.location = (0, -12, 1.6)
camera.keyframe_insert("location", frame=1)
camera.location = (0, -24, 3.0)
camera.keyframe_insert("location", frame=total_frames)

# ---------- render settings ----------

scene.render.engine = "BLENDER_EEVEE"
if hasattr(scene.eevee, "use_raytracing"):
    scene.eevee.use_raytracing = True
scene.eevee.use_volumetric_shadows = True
if hasattr(scene.eevee, "volumetric_tile_size"):
    scene.eevee.volumetric_tile_size = "2"
if hasattr(scene.eevee, "volumetric_samples"):
    scene.eevee.volumetric_samples = 64
scene.render.resolution_x = 1920
scene.render.resolution_y = 1080
scene.render.resolution_percentage = 100
scene.render.fps = frames_per_second
scene.frame_start = 1
scene.frame_end = total_frames

if video_mode:
    scene.render.image_settings.media_type = "VIDEO"
    scene.render.image_settings.file_format = "FFMPEG"
    scene.render.ffmpeg.format = "MPEG4"
    scene.render.ffmpeg.codec = "H264"
    scene.render.filepath = script_arguments[1]
    bpy.app.handlers.render_post.append(lambda scene, *args: print(f"Rendered frame {scene.frame_current}/{total_frames}"))
    bpy.ops.render.render(animation=True)
else:
    scene.render.image_settings.media_type = "IMAGE"
    scene.render.image_settings.file_format = "JPEG"
    scene.render.filepath = output_folder + "/" + scene_name + ".jpg"
    scene.frame_set(round(total_frames / 2))
    bpy.ops.render.render(write_still=True)
