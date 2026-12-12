# Scene 18 of "elec": a New York street at dusk in 1888, menacing and dangerous, with a dark vintage look.
# A cracked, weathered wooden utility pole 12 m tall stands on wet cobblestones 6 m in front of the camera. Its 3 crossarms
# carry 10 sagging black rubber-coated wires on green glass insulators that run off the left and right of the frame.
# 2 of the wires cross just right of the pole top, where a blue-white arc flashes on and off and sparks fall.
# A gas street lamp glows dimly on the left, 8 m away, and 4-story sooty brick buildings stand 15 m behind the pole.
# The camera, 0.8 m high with a 28 mm lens, tilts up slowly from the base of the pole to the crossing wires.
#
# Still (middle frame):  blender --background --python scene_18.py
# Video (all frames):    blender --background --python scene_18.py -- video /Users/nimstay/Desktop/DEV/documentary_app/documentary-content/renders/elec/horizontal/scene_18.mp4

import bpy
import sys
import os
import math
import json
import random
import urllib.request
import bmesh
import mathutils

# ---------- paths and timing ----------

output_folder = "/Users/nimstay/Desktop/DEV/documentary_app/documentary-content/renders/elec/horizontal"
polyhaven_cache_folder = output_folder + "/polyhaven_cache"
still_image_path = output_folder + "/scene_18.jpg"

scene_duration_seconds = 13.28
frames_per_second = 24
total_frame_count = math.ceil(scene_duration_seconds * frames_per_second)
middle_frame_number = round(total_frame_count / 2)

# arguments after "--": nothing means still mode, "video <path>" means video mode
script_arguments = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
is_video_mode = len(script_arguments) >= 2 and script_arguments[0] == "video"

# the same random numbers on every run, so the still matches the video
random.seed(18)

# ---------- layout (meters): the camera looks along +y, the street runs left-right along x ----------

camera_location = (0.0, 0.0, 0.8)

pole_x = 0.0
pole_y = 6.0
pole_height = 12.0
pole_bottom_radius = 0.165
pole_top_radius = 0.115

# 3 crossarms near the top of the pole, mounted on the camera side of the pole
crossarm_height_list = [11.35, 10.65, 9.95]
crossarm_length_list = [2.4, 2.2, 2.2]
# insulator x positions on each crossarm: 4 + 3 + 3 = 10 wires
insulator_x_lists = [[-1.05, -0.45, 0.45, 1.05], [-0.9, -0.3, 0.95], [-0.9, 0.3, 0.9]]

wire_radius = 0.009
wire_far_end_x = 36.0

gas_lamp_location = (-3.6, 7.2, 0.0)

building_front_y = 21.0
sidewalk_front_y = 17.5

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
    # asset_type is "textures", "models" or "hdris"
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

def download_hdri(asset_id):
    # downloads the 2k hdr sky image and returns its path
    files = fetch_json("https://api.polyhaven.com/files/" + asset_id)
    hdri_path = polyhaven_cache_folder + "/" + asset_id + "_2k.hdr"
    download_file(files["hdri"]["2k"]["hdr"]["url"], hdri_path)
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

def apply_polyhaven_texture(material, asset_id, tiles_per_meter, tint_color, tint_amount, roughness_multiplier):
    # replaces the color, roughness and normal of the material with Poly Haven maps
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
    tint_mix_node.blend_type = "MULTIPLY"
    tint_mix_node.inputs["Fac"].default_value = tint_amount
    tint_mix_node.inputs["Color2"].default_value = tint_color
    links.new(color_image_node.outputs["Color"], tint_mix_node.inputs["Color1"])
    links.new(tint_mix_node.outputs["Color"], principled_node.inputs["Base Color"])

    # roughness: a multiplier below 1 makes the surface look wet or polished
    roughness_multiply_node = nodes.new("ShaderNodeMath")
    roughness_multiply_node.operation = "MULTIPLY"
    roughness_multiply_node.inputs[1].default_value = roughness_multiplier
    links.new(roughness_image_node.outputs["Color"], roughness_multiply_node.inputs[0])
    links.new(roughness_multiply_node.outputs["Value"], principled_node.inputs["Roughness"])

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

def lower_material_saturation(material, saturation_value):
    # vintage look: a Hue/Saturation node sits between the color and the base color input
    nodes = material.node_tree.nodes
    links = material.node_tree.links
    principled_node = nodes.get("Principled BSDF")
    base_color_links = principled_node.inputs["Base Color"].links
    saturation_node = nodes.new("ShaderNodeHueSaturation")
    saturation_node.inputs["Saturation"].default_value = saturation_value
    if base_color_links:
        links.new(base_color_links[0].from_socket, saturation_node.inputs["Color"])
    else:
        saturation_node.inputs["Color"].default_value = principled_node.inputs["Base Color"].default_value
    links.new(saturation_node.outputs["Color"], principled_node.inputs["Base Color"])

# ---------- material helper functions ----------

def make_material(name, base_color, roughness, metallic):
    material = bpy.data.materials.new(name)
    material.use_nodes = True
    principled_node = material.node_tree.nodes["Principled BSDF"]
    principled_node.inputs["Base Color"].default_value = (base_color[0], base_color[1], base_color[2], 1.0)
    principled_node.inputs["Roughness"].default_value = roughness
    principled_node.inputs["Metallic"].default_value = metallic
    return material

def make_textured_material(name, base_color, roughness, metallic, keywords, tiles_per_meter, tint_color, tint_amount, roughness_multiplier):
    # Poly Haven texture when one is found, noise variation otherwise
    material = make_material(name, base_color, roughness, metallic)
    texture_asset_id = find_asset_id("textures", keywords)
    if texture_asset_id is None:
        apply_procedural_variation(material)
    else:
        apply_polyhaven_texture(material, texture_asset_id, tiles_per_meter, tint_color, tint_amount, roughness_multiplier)
    return material

def add_crack_network(material, crack_color, crack_pattern_scale, crack_width, bump_strength):
    # dark cracks from a voronoi edge pattern; a stretched scale (like 12, 12, 1) makes long cracks along the grain
    nodes = material.node_tree.nodes
    links = material.node_tree.links
    principled_node = nodes["Principled BSDF"]
    base_color_input = principled_node.inputs["Base Color"]
    normal_input = principled_node.inputs["Normal"]

    texture_coordinate_node = nodes.new("ShaderNodeTexCoord")
    crack_mapping_node = nodes.new("ShaderNodeMapping")
    crack_mapping_node.inputs["Scale"].default_value = crack_pattern_scale
    links.new(texture_coordinate_node.outputs["Object"], crack_mapping_node.inputs["Vector"])
    crack_pattern_node = nodes.new("ShaderNodeTexVoronoi")
    crack_pattern_node.feature = "DISTANCE_TO_EDGE"
    crack_pattern_node.inputs["Scale"].default_value = 1.0
    links.new(crack_mapping_node.outputs["Vector"], crack_pattern_node.inputs["Vector"])

    # 0 inside a crack, 1 on the surface around it
    crack_sharpen_node = nodes.new("ShaderNodeMapRange")
    crack_sharpen_node.inputs["From Min"].default_value = 0.0
    crack_sharpen_node.inputs["From Max"].default_value = crack_width
    links.new(crack_pattern_node.outputs["Distance"], crack_sharpen_node.inputs["Value"])

    crack_color_node = nodes.new("ShaderNodeMixRGB")
    crack_color_node.inputs["Color1"].default_value = (crack_color[0], crack_color[1], crack_color[2], 1.0)
    if base_color_input.links:
        links.new(base_color_input.links[0].from_socket, crack_color_node.inputs["Color2"])
    else:
        crack_color_node.inputs["Color2"].default_value = base_color_input.default_value
    links.new(crack_sharpen_node.outputs["Result"], crack_color_node.inputs["Fac"])
    links.new(crack_color_node.outputs["Color"], base_color_input)

    # the cracks are cut into the surface; any existing normal map is kept underneath the bump
    crack_bump_node = nodes.new("ShaderNodeBump")
    crack_bump_node.inputs["Strength"].default_value = bump_strength
    links.new(crack_sharpen_node.outputs["Result"], crack_bump_node.inputs["Height"])
    if normal_input.links:
        links.new(normal_input.links[0].from_socket, crack_bump_node.inputs["Normal"])
    links.new(crack_bump_node.outputs["Normal"], normal_input)

def add_wet_puddles(material):
    # shallow puddles: noise patches where the stones turn mirror-glossy and darker
    nodes = material.node_tree.nodes
    links = material.node_tree.links
    principled_node = nodes["Principled BSDF"]
    roughness_input = principled_node.inputs["Roughness"]
    base_color_input = principled_node.inputs["Base Color"]

    texture_coordinate_node = nodes.new("ShaderNodeTexCoord")
    puddle_noise_node = nodes.new("ShaderNodeTexNoise")
    puddle_noise_node.inputs["Scale"].default_value = 0.25
    puddle_noise_node.inputs["Detail"].default_value = 4.0
    links.new(texture_coordinate_node.outputs["Object"], puddle_noise_node.inputs["Vector"])
    puddle_mask_node = nodes.new("ShaderNodeMapRange")
    puddle_mask_node.inputs["From Min"].default_value = 0.5
    puddle_mask_node.inputs["From Max"].default_value = 0.56
    links.new(puddle_noise_node.outputs["Fac"], puddle_mask_node.inputs["Value"])

    puddle_roughness_node = nodes.new("ShaderNodeMixRGB")
    puddle_roughness_node.inputs["Color2"].default_value = (0.03, 0.03, 0.03, 1.0)
    links.new(roughness_input.links[0].from_socket, puddle_roughness_node.inputs["Color1"])
    links.new(puddle_mask_node.outputs["Result"], puddle_roughness_node.inputs["Fac"])
    links.new(puddle_roughness_node.outputs["Color"], roughness_input)

    puddle_darken_node = nodes.new("ShaderNodeMixRGB")
    puddle_darken_node.blend_type = "MULTIPLY"
    puddle_darken_node.inputs["Color2"].default_value = (0.55, 0.55, 0.6, 1.0)
    links.new(base_color_input.links[0].from_socket, puddle_darken_node.inputs["Color1"])
    links.new(puddle_mask_node.outputs["Result"], puddle_darken_node.inputs["Fac"])
    links.new(puddle_darken_node.outputs["Color"], base_color_input)

def make_glow_material(name, glow_color, glow_strength):
    # a plain glowing surface; returns the material and its emission node so the strength can be animated
    material = bpy.data.materials.new(name)
    material.use_nodes = True
    nodes = material.node_tree.nodes
    nodes.clear()
    output_node = nodes.new("ShaderNodeOutputMaterial")
    glow_node = nodes.new("ShaderNodeEmission")
    glow_node.inputs["Color"].default_value = (glow_color[0], glow_color[1], glow_color[2], 1.0)
    glow_node.inputs["Strength"].default_value = glow_strength
    material.node_tree.links.new(glow_node.outputs["Emission"], output_node.inputs["Surface"])
    return material, glow_node

def make_halo_material(name, halo_color, halo_strength):
    # a soft see-through glow ball: bright in the middle, fading to nothing at the edges
    # returns the material and a Value node that sets the brightness (animated for the flashing arc)
    material = bpy.data.materials.new(name)
    material.use_nodes = True
    material.surface_render_method = "BLENDED"
    nodes = material.node_tree.nodes
    links = material.node_tree.links
    nodes.clear()
    output_node = nodes.new("ShaderNodeOutputMaterial")
    transparent_node = nodes.new("ShaderNodeBsdfTransparent")
    glow_node = nodes.new("ShaderNodeEmission")
    glow_node.inputs["Color"].default_value = (halo_color[0], halo_color[1], halo_color[2], 1.0)
    add_shader_node = nodes.new("ShaderNodeAddShader")

    layer_weight_node = nodes.new("ShaderNodeLayerWeight")
    layer_weight_node.inputs["Blend"].default_value = 0.5
    face_on_amount_node = nodes.new("ShaderNodeMath")
    face_on_amount_node.operation = "SUBTRACT"
    face_on_amount_node.inputs[0].default_value = 1.0
    links.new(layer_weight_node.outputs["Facing"], face_on_amount_node.inputs[1])
    falloff_node = nodes.new("ShaderNodeMath")
    falloff_node.operation = "POWER"
    falloff_node.inputs[1].default_value = 4.0
    links.new(face_on_amount_node.outputs["Value"], falloff_node.inputs[0])

    brightness_value_node = nodes.new("ShaderNodeValue")
    brightness_value_node.outputs[0].default_value = halo_strength
    brightness_multiply_node = nodes.new("ShaderNodeMath")
    brightness_multiply_node.operation = "MULTIPLY"
    links.new(falloff_node.outputs["Value"], brightness_multiply_node.inputs[0])
    links.new(brightness_value_node.outputs[0], brightness_multiply_node.inputs[1])
    links.new(brightness_multiply_node.outputs["Value"], glow_node.inputs["Strength"])

    links.new(transparent_node.outputs["BSDF"], add_shader_node.inputs[0])
    links.new(glow_node.outputs["Emission"], add_shader_node.inputs[1])
    links.new(add_shader_node.outputs["Shader"], output_node.inputs["Surface"])
    return material, brightness_value_node

def make_street_fog_material():
    # light ground fog on big see-through cards: thickest near the ground, faded at the sides and top, uneven with noise
    material = make_material("street_fog", (0.32, 0.36, 0.45), 1.0, 0.0)
    material.surface_render_method = "BLENDED"
    material.use_backface_culling = False
    nodes = material.node_tree.nodes
    links = material.node_tree.links
    principled_node = nodes["Principled BSDF"]
    principled_node.inputs["Emission Color"].default_value = (0.05, 0.06, 0.09, 1.0)
    principled_node.inputs["Emission Strength"].default_value = 1.0

    texture_coordinate_node = nodes.new("ShaderNodeTexCoord")
    separate_node = nodes.new("ShaderNodeSeparateXYZ")
    links.new(texture_coordinate_node.outputs["Generated"], separate_node.inputs["Vector"])

    # side fade: sine of (x times pi) is 0 at both side edges and 1 in the middle
    side_angle_node = nodes.new("ShaderNodeMath")
    side_angle_node.operation = "MULTIPLY"
    side_angle_node.inputs[1].default_value = math.pi
    links.new(separate_node.outputs["X"], side_angle_node.inputs[0])
    side_fade_node = nodes.new("ShaderNodeMath")
    side_fade_node.operation = "SINE"
    links.new(side_angle_node.outputs["Value"], side_fade_node.inputs[0])

    # height fade: 1 at the ground, 0 at the top of the card
    height_fade_node = nodes.new("ShaderNodeMath")
    height_fade_node.operation = "SUBTRACT"
    height_fade_node.inputs[0].default_value = 1.0
    links.new(separate_node.outputs["Y"], height_fade_node.inputs[1])
    height_curve_node = nodes.new("ShaderNodeMath")
    height_curve_node.operation = "POWER"
    height_curve_node.inputs[1].default_value = 1.8
    links.new(height_fade_node.outputs["Value"], height_curve_node.inputs[0])

    fog_noise_node = nodes.new("ShaderNodeTexNoise")
    fog_noise_node.inputs["Scale"].default_value = 0.35
    fog_noise_node.inputs["Detail"].default_value = 4.0
    links.new(texture_coordinate_node.outputs["Object"], fog_noise_node.inputs["Vector"])
    fog_patch_node = nodes.new("ShaderNodeMapRange")
    fog_patch_node.inputs["From Min"].default_value = 0.35
    fog_patch_node.inputs["From Max"].default_value = 0.75
    links.new(fog_noise_node.outputs["Fac"], fog_patch_node.inputs["Value"])

    # alpha = side fade x height fade x noise patches x 0.2 (light fog)
    side_times_height_node = nodes.new("ShaderNodeMath")
    side_times_height_node.operation = "MULTIPLY"
    links.new(side_fade_node.outputs["Value"], side_times_height_node.inputs[0])
    links.new(height_curve_node.outputs["Value"], side_times_height_node.inputs[1])
    times_noise_node = nodes.new("ShaderNodeMath")
    times_noise_node.operation = "MULTIPLY"
    links.new(side_times_height_node.outputs["Value"], times_noise_node.inputs[0])
    links.new(fog_patch_node.outputs["Result"], times_noise_node.inputs[1])
    fog_density_node = nodes.new("ShaderNodeMath")
    fog_density_node.operation = "MULTIPLY"
    fog_density_node.inputs[1].default_value = 0.2
    links.new(times_noise_node.outputs["Value"], fog_density_node.inputs[0])
    links.new(fog_density_node.outputs["Value"], principled_node.inputs["Alpha"])
    return material

# ---------- shape helper functions ----------

def object_from_mesh_data(name, vertices, faces, material):
    # builds a mesh object from vertex and face lists, merges duplicate points and fixes the normals
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(vertices, [], faces)
    mesh_editor = bmesh.new()
    mesh_editor.from_mesh(mesh)
    bmesh.ops.remove_doubles(mesh_editor, verts=mesh_editor.verts, dist=0.0001)
    bmesh.ops.recalc_face_normals(mesh_editor, faces=mesh_editor.faces)
    mesh_editor.to_mesh(mesh)
    mesh_editor.free()
    new_object = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(new_object)
    mesh.materials.append(material)
    return new_object

def smooth_by_angle(target_object):
    # smooth shading on curved faces, sharp edges stay sharp
    bpy.ops.object.select_all(action="DESELECT")
    target_object.select_set(True)
    bpy.context.view_layer.objects.active = target_object
    bpy.ops.object.shade_smooth_by_angle(angle=math.radians(40))

def add_bevel(target_object, bevel_width):
    bevel_modifier = target_object.modifiers.new("edge_bevel", "BEVEL")
    bevel_modifier.width = bevel_width
    bevel_modifier.segments = 2
    bevel_modifier.limit_method = "ANGLE"

def make_box(name, center, size, material, bevel_width=0.01):
    # a box with its scale applied, so bevels and textures are not stretched
    bpy.ops.mesh.primitive_cube_add(size=1, location=center, scale=size)
    box = bpy.context.object
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    box.name = name
    box.data.materials.append(material)
    if bevel_width > 0:
        add_bevel(box, bevel_width)
    return box

def make_bar_between(name, start_point, end_point, width, height, material):
    # a flat iron bar from one point to another
    start_vector = mathutils.Vector(start_point)
    end_vector = mathutils.Vector(end_point)
    direction = end_vector - start_vector
    bar = make_box(name, (start_vector + end_vector) / 2, (width, height, direction.length), material, min(width, height) * 0.2)
    bar.rotation_euler = direction.to_track_quat("Z", "Y").to_euler()
    return bar

def make_rod_between(name, start_point, end_point, radius, material, side_count=16):
    # a round rod from one point to another
    start_vector = mathutils.Vector(start_point)
    end_vector = mathutils.Vector(end_point)
    direction = end_vector - start_vector
    bpy.ops.mesh.primitive_cylinder_add(vertices=side_count, radius=radius, depth=direction.length, location=(start_vector + end_vector) / 2)
    rod = bpy.context.object
    rod.rotation_euler = direction.to_track_quat("Z", "Y").to_euler()
    rod.name = name
    rod.data.materials.append(material)
    add_bevel(rod, radius * 0.3)
    smooth_by_angle(rod)
    return rod

def make_lathe(name, profile_points, center, segment_count, material):
    # spins a profile of (radius, height) points around the vertical axis through center
    # with 4 segments it makes square tapered shapes, like the panes and roof of a lantern
    vertices = []
    faces = []
    point_count = len(profile_points)
    for segment_index in range(segment_count):
        angle = 2 * math.pi * segment_index / segment_count
        for radius, height in profile_points:
            vertices.append((center[0] + radius * math.cos(angle), center[1] + radius * math.sin(angle), center[2] + height))
    for segment_index in range(segment_count):
        next_segment_index = (segment_index + 1) % segment_count
        for point_index in range(point_count - 1):
            faces.append((segment_index * point_count + point_index, segment_index * point_count + point_index + 1, next_segment_index * point_count + point_index + 1, next_segment_index * point_count + point_index))
    lathe_object = object_from_mesh_data(name, vertices, faces, material)
    smooth_by_angle(lathe_object)
    return lathe_object

def make_prism(name, outline_points, start_x, end_x, offset_y, offset_z, material, bevel_width):
    # pushes a closed (y, z) outline along x, like a run of pressed-metal cornice
    vertices = []
    for x_position in (start_x, end_x):
        for outline_y, outline_z in outline_points:
            vertices.append((x_position, outline_y + offset_y, outline_z + offset_z))
    point_count = len(outline_points)
    faces = []
    for point_index in range(point_count):
        next_point_index = (point_index + 1) % point_count
        faces.append((point_index, next_point_index, point_count + next_point_index, point_count + point_index))
    faces.append(tuple(range(point_count)))
    faces.append(tuple(range(point_count, 2 * point_count)))
    prism_object = object_from_mesh_data(name, vertices, faces, material)
    add_bevel(prism_object, bevel_width)
    return prism_object

def join_objects(name, object_list):
    # joins several objects into one mesh (materials are kept per face)
    bpy.ops.object.select_all(action="DESELECT")
    for part in object_list:
        part.select_set(True)
    bpy.context.view_layer.objects.active = object_list[0]
    bpy.ops.object.join()
    joined_object = bpy.context.view_layer.objects.active
    joined_object.name = name
    return joined_object

def span_height(start_x, start_z, end_x, end_z, sag_depth, x):
    # height of a wire hanging between two points: a straight line minus a parabola sag, deepest in the middle
    t = (x - start_x) / (end_x - start_x)
    return start_z + (end_z - start_z) * t - 4 * sag_depth * t * (1 - t)

def make_sagging_wire(name, wire_y, left_end_z, left_sag, insulator_x, insulator_z, right_end_x, right_end_z, right_sag, material):
    # one wire: a sagging span from far left to the insulator, and another from the insulator to the far right
    wire_points = []
    for step in range(81):
        x = -wire_far_end_x + (insulator_x + wire_far_end_x) * step / 80
        wire_points.append((x, wire_y, span_height(-wire_far_end_x, left_end_z, insulator_x, insulator_z, left_sag, x)))
    for step in range(1, 81):
        x = insulator_x + (right_end_x - insulator_x) * step / 80
        wire_points.append((x, wire_y, span_height(insulator_x, insulator_z, right_end_x, right_end_z, right_sag, x)))

    curve_data = bpy.data.curves.new(name, "CURVE")
    curve_data.dimensions = "3D"
    curve_data.bevel_depth = wire_radius
    curve_data.bevel_resolution = 3
    curve_data.use_fill_caps = True
    wire_spline = curve_data.splines.new("POLY")
    wire_spline.points.add(len(wire_points) - 1)
    for point_index, wire_point in enumerate(wire_points):
        wire_spline.points[point_index].co = (wire_point[0], wire_point[1], wire_point[2], 1.0)
    wire_spline.use_smooth = True
    curve_data.materials.append(material)
    wire_object = bpy.data.objects.new(name, curve_data)
    bpy.context.collection.objects.link(wire_object)
    return wire_object

# ---------- start from an empty scene ----------

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene

# ---------- materials ----------

weathered_gray_wood = make_textured_material("weathered_gray_wood", (0.32, 0.31, 0.29), 0.8, 0.0, ["weathered_planks", "wood_planks_grey", "old_planks", "wood_planks"], 1.2, (0.6, 0.6, 0.62, 1), 0.7, 1.0)
add_crack_network(weathered_gray_wood, (0.03, 0.028, 0.025), (14.0, 14.0, 0.9), 0.05, 0.9)

wet_cobblestone = make_textured_material("wet_cobblestone", (0.15, 0.14, 0.13), 0.4, 0.0, ["cobblestone_floor", "cobblestone", "cobblestones", "stone_pathway"], 0.5, (0.45, 0.45, 0.5, 1), 0.8, 0.35)
add_wet_puddles(wet_cobblestone)

sooty_brick_dark = make_textured_material("sooty_brick_dark", (0.18, 0.08, 0.06), 0.85, 0.0, ["dark_brick_wall", "red_brick", "brick_wall", "brick"], 0.4, (0.3, 0.26, 0.24, 1), 0.85, 1.0)
sooty_brick_red = make_textured_material("sooty_brick_red", (0.22, 0.09, 0.06), 0.85, 0.0, ["dark_brick_wall", "red_brick", "brick_wall", "brick"], 0.4, (0.42, 0.3, 0.26, 1), 0.8, 1.0)

black_iron = make_material("black_iron", (0.025, 0.025, 0.027), 0.55, 0.8)
apply_procedural_variation(black_iron)

cracked_black_rubber_wire = make_material("cracked_black_rubber_wire", (0.018, 0.018, 0.02), 0.55, 0.0)
add_crack_network(cracked_black_rubber_wire, (0.06, 0.055, 0.05), (90.0, 90.0, 90.0), 0.04, 0.5)

dull_green_insulator_glass = make_material("dull_green_insulator_glass", (0.18, 0.38, 0.26), 0.3, 0.0)
dull_green_insulator_glass.surface_render_method = "BLENDED"
dull_green_insulator_glass.node_tree.nodes["Principled BSDF"].inputs["Alpha"].default_value = 0.75

bluestone_sidewalk = make_material("bluestone_sidewalk", (0.13, 0.135, 0.15), 0.45, 0.0)
apply_procedural_variation(bluestone_sidewalk)
granite_curb = make_material("granite_curb", (0.2, 0.2, 0.21), 0.5, 0.0)
apply_procedural_variation(granite_curb)
brownstone_trim = make_material("brownstone_trim", (0.14, 0.1, 0.08), 0.8, 0.0)
apply_procedural_variation(brownstone_trim)
dark_cornice_metal = make_material("dark_cornice_metal", (0.05, 0.05, 0.055), 0.5, 0.6)
apply_procedural_variation(dark_cornice_metal)
painted_sash_wood = make_material("painted_sash_wood", (0.07, 0.06, 0.05), 0.6, 0.0)
window_shadow = make_material("window_shadow", (0.005, 0.005, 0.006), 0.9, 0.0)
dark_window_glass = make_material("dark_window_glass", (0.015, 0.017, 0.02), 0.05, 0.0)

# a few windows glow with dim gas light from inside
lit_window_glass = make_material("lit_window_glass", (0.2, 0.12, 0.06), 0.1, 0.0)
lit_window_glass.node_tree.nodes["Principled BSDF"].inputs["Emission Color"].default_value = (1.0, 0.58, 0.25, 1.0)
lit_window_glass.node_tree.nodes["Principled BSDF"].inputs["Emission Strength"].default_value = 1.2

# the gas lamp's glass glows warm from the flame inside
lantern_glass = make_material("lantern_glass", (0.6, 0.45, 0.25), 0.2, 0.0)
lantern_glass.surface_render_method = "BLENDED"
lantern_glass.node_tree.nodes["Principled BSDF"].inputs["Alpha"].default_value = 0.55
lantern_glass.node_tree.nodes["Principled BSDF"].inputs["Emission Color"].default_value = (1.0, 0.6, 0.28, 1.0)
lantern_glass.node_tree.nodes["Principled BSDF"].inputs["Emission Strength"].default_value = 2.5

gas_flame_glow, gas_flame_emission_node = make_glow_material("gas_flame_glow", (1.0, 0.62, 0.28), 30.0)
gas_lamp_halo, gas_lamp_halo_value_node = make_halo_material("gas_lamp_halo", (1.0, 0.55, 0.25), 0.6)
arc_core_glow, arc_core_emission_node = make_glow_material("arc_core_glow", (0.75, 0.88, 1.0), 60.0)
arc_halo, arc_halo_value_node = make_halo_material("arc_halo", (0.6, 0.78, 1.0), 6.0)
spark_glow, spark_emission_node = make_glow_material("spark_glow", (1.0, 0.82, 0.55), 40.0)
street_fog = make_street_fog_material()

# ---------- wet cobblestone street, sidewalk and curb ----------

bpy.ops.mesh.primitive_plane_add(size=1, location=(0, 12, 0), scale=(120, 80, 1))
street_ground = bpy.context.object
bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
street_ground.name = "ground_wet_cobblestone_street"
street_ground.data.materials.append(wet_cobblestone)

make_box("sidewalk_bluestone", (0, (sidewalk_front_y + building_front_y + 1.0) / 2, 0.075), (90, building_front_y + 1.0 - sidewalk_front_y, 0.15), bluestone_sidewalk, 0.01)
make_box("curb_granite", (0, sidewalk_front_y, 0.1), (90, 0.25, 0.2), granite_curb, 0.02)

# ---------- the wooden utility pole: tapered, cracked, weathered ----------

# profile from the ground to a rounded top, with small random bulges so the trunk is not perfectly even
pole_profile_points = [(0.0, 0.0)]
for height_step in range(25):
    height_along_pole = pole_height * height_step / 24
    taper_radius = pole_bottom_radius + (pole_top_radius - pole_bottom_radius) * height_along_pole / pole_height
    pole_profile_points.append((taper_radius + random.uniform(-0.004, 0.004), height_along_pole))
pole_profile_points += [(pole_top_radius * 0.8, pole_height + 0.04), (pole_top_radius * 0.4, pole_height + 0.08), (0.0, pole_height + 0.09)]
utility_pole = make_lathe("pole_wooden_utility_pole", pole_profile_points, (pole_x, pole_y, 0.0), 28, weathered_gray_wood)

def pole_radius_at(height_along_pole):
    return pole_bottom_radius + (pole_top_radius - pole_bottom_radius) * height_along_pole / pole_height

# iron climbing steps: bent rods sticking out left and right alternately, angled a little toward the camera
for step_index in range(17):
    step_z = 2.4 + step_index * 0.42
    side_sign = 1 if step_index % 2 == 0 else -1
    step_angle = math.radians(-90 + side_sign * 70)
    step_direction = (math.cos(step_angle), math.sin(step_angle))
    step_root_radius = pole_radius_at(step_z) - 0.03
    step_root = (pole_x + step_direction[0] * step_root_radius, pole_y + step_direction[1] * step_root_radius, step_z)
    step_end = (pole_x + step_direction[0] * 0.33, pole_y + step_direction[1] * 0.33, step_z)
    make_rod_between("pole_iron_step_" + str(step_index), step_root, step_end, 0.011, black_iron, 10)
    make_rod_between("pole_iron_step_tip_" + str(step_index), step_end, (step_end[0], step_end[1], step_z + 0.05), 0.011, black_iron, 10)

# ---------- 3 crossarms with iron braces, wooden pins and green glass insulators ----------

insulator_profile_points = [(0.0, 0.0), (0.03, 0.0), (0.048, 0.012), (0.05, 0.045), (0.04, 0.055), (0.038, 0.07), (0.042, 0.085), (0.036, 0.1), (0.02, 0.118), (0.0, 0.122)]

# remembers where each wire rests: (crossarm number, insulator x, wire height)
wire_rest_points = []

for crossarm_index, crossarm_z in enumerate(crossarm_height_list):
    crossarm_y = pole_y - pole_radius_at(crossarm_z) - 0.05
    crossarm_length = crossarm_length_list[crossarm_index]
    crossarm_top_z = crossarm_z + 0.05
    make_box("pole_crossarm_" + str(crossarm_index), (pole_x, crossarm_y, crossarm_z), (crossarm_length, 0.1, 0.1), weathered_gray_wood, 0.012)

    # a through bolt into the pole and 2 diagonal iron braces under the arm
    make_rod_between("pole_crossarm_bolt_" + str(crossarm_index), (pole_x, crossarm_y - 0.07, crossarm_z), (pole_x, pole_y + 0.2, crossarm_z), 0.012, black_iron, 10)
    for side_sign in (-1, 1):
        brace_top = (pole_x + side_sign * 0.6, crossarm_y, crossarm_z - 0.05)
        brace_bottom = (pole_x + side_sign * 0.05, crossarm_y + 0.04, crossarm_z - 0.6)
        make_bar_between("pole_crossarm_brace_" + str(crossarm_index), brace_top, brace_bottom, 0.045, 0.008, black_iron)

    for insulator_x in insulator_x_lists[crossarm_index]:
        make_rod_between("pole_insulator_pin", (insulator_x, crossarm_y, crossarm_top_z), (insulator_x, crossarm_y, crossarm_top_z + 0.08), 0.016, weathered_gray_wood, 12)
        insulator_base_z = crossarm_top_z + 0.04
        make_lathe("pole_glass_insulator", insulator_profile_points, (insulator_x, crossarm_y, insulator_base_z), 20, dull_green_insulator_glass)
        wire_rest_points.append((crossarm_index, insulator_x, insulator_base_z + 0.122 + wire_radius, crossarm_y))

# ---------- 10 sagging wires running off the left and right of the frame ----------

# the 2 crossing wires: the right end of the top arm's outer wire drops away, the middle arm's outer wire rises,
# so they cross a few meters right of the pole top
crossing_wire_drop_end_z = 9.0
crossing_wire_rise_end_z = 18.0
crossing_wire_end_x = 30.0
crossing_wire_sag = 0.25

for wire_index, (crossarm_index, insulator_x, wire_z, wire_y) in enumerate(wire_rest_points):
    left_end_z = wire_z + random.uniform(-0.3, 0.3)
    left_sag = random.uniform(0.9, 1.3)
    if crossarm_index == 0 and insulator_x == 1.05:
        crossing_drop_wire_start = (insulator_x, wire_z)
        make_sagging_wire("wire_crossing_dropping", wire_y, left_end_z, left_sag, insulator_x, wire_z, crossing_wire_end_x, crossing_wire_drop_end_z, crossing_wire_sag, cracked_black_rubber_wire)
    elif crossarm_index == 1 and insulator_x == 0.95:
        crossing_rise_wire_start = (insulator_x, wire_z)
        make_sagging_wire("wire_crossing_rising", wire_y, left_end_z, left_sag, insulator_x, wire_z, crossing_wire_end_x, crossing_wire_rise_end_z, crossing_wire_sag, cracked_black_rubber_wire)
    else:
        right_end_z = wire_z + random.uniform(-0.3, 0.3)
        right_sag = random.uniform(0.9, 1.3)
        make_sagging_wire("wire_" + str(wire_index), wire_y, left_end_z, left_sag, insulator_x, wire_z, wire_far_end_x, right_end_z, right_sag, cracked_black_rubber_wire)

# find where the 2 crossing wires meet: step along x until their heights are closest
wire_crossing_y = pole_y - pole_radius_at(crossarm_height_list[0]) - 0.05
closest_height_gap = 999.0
for step in range(2000):
    test_x = 1.1 + step * 0.005
    dropping_wire_z = span_height(crossing_drop_wire_start[0], crossing_drop_wire_start[1], crossing_wire_end_x, crossing_wire_drop_end_z, crossing_wire_sag, test_x)
    rising_wire_z = span_height(crossing_rise_wire_start[0], crossing_rise_wire_start[1], crossing_wire_end_x, crossing_wire_rise_end_z, crossing_wire_sag, test_x)
    if abs(dropping_wire_z - rising_wire_z) < closest_height_gap:
        closest_height_gap = abs(dropping_wire_z - rising_wire_z)
        spark_location = (test_x, wire_crossing_y, (dropping_wire_z + rising_wire_z) / 2)
print("Wires cross at " + str(spark_location))

# ---------- the gas street lamp on the left: fluted cast-iron post with a glass lantern ----------

lamp_x, lamp_y, lamp_ground_z = gas_lamp_location
lamp_post_profile = [(0.0, 0.0), (0.2, 0.0), (0.2, 0.1), (0.16, 0.14), (0.16, 0.45), (0.13, 0.5), (0.1, 0.62), (0.085, 0.75), (0.07, 0.85), (0.06, 2.35), (0.08, 2.4), (0.08, 2.46), (0.05, 2.5), (0.05, 2.62), (0.1, 2.66), (0.1, 2.7), (0.0, 2.7)]
make_lathe("lamp_gas_post", lamp_post_profile, gas_lamp_location, 24, black_iron)

# the ladder bar near the top that lamplighters leaned their ladders on
make_rod_between("lamp_ladder_bar", (lamp_x - 0.35, lamp_y, 2.2), (lamp_x + 0.35, lamp_y, 2.2), 0.014, black_iron, 10)
for end_sign in (-1, 1):
    make_lathe("lamp_ladder_bar_knob", [(0.0, -0.025), (0.025, -0.012), (0.025, 0.012), (0.0, 0.025)], (lamp_x + end_sign * 0.36, lamp_y, 2.2), 12, black_iron)

# the lantern: square tapered glass panes, iron corner frames, a pyramid roof and a chimney finial
lantern_base_z = 2.7
lantern_center = (lamp_x, lamp_y, lantern_base_z)
make_lathe("lamp_lantern_floor", [(0.0, 0.0), (0.15, 0.0), (0.15, 0.04), (0.0, 0.04)], lantern_center, 4, black_iron)
lantern_glass_panes = make_lathe("lamp_lantern_glass", [(0.0, 0.04), (0.13, 0.04), (0.2, 0.5), (0.0, 0.5)], lantern_center, 4, lantern_glass)
lantern_glass_panes.visible_shadow = False
for corner_index in range(4):
    corner_angle = corner_index * math.pi / 2
    corner_bottom = (lamp_x + 0.135 * math.cos(corner_angle), lamp_y + 0.135 * math.sin(corner_angle), lantern_base_z + 0.04)
    corner_top = (lamp_x + 0.205 * math.cos(corner_angle), lamp_y + 0.205 * math.sin(corner_angle), lantern_base_z + 0.5)
    make_rod_between("lamp_lantern_corner_frame", corner_bottom, corner_top, 0.012, black_iron, 8)
make_lathe("lamp_lantern_top_ring", [(0.0, 0.5), (0.23, 0.5), (0.23, 0.54), (0.0, 0.54)], lantern_center, 4, black_iron)
make_lathe("lamp_lantern_roof", [(0.0, 0.54), (0.26, 0.54), (0.13, 0.69), (0.05, 0.75), (0.0, 0.77)], lantern_center, 4, black_iron)
make_lathe("lamp_lantern_finial", [(0.0, 0.75), (0.03, 0.75), (0.03, 0.83), (0.05, 0.87), (0.03, 0.92), (0.0, 0.95)], lantern_center, 16, black_iron)

# the gas flame and its warm glow
make_lathe("lamp_gas_flame", [(0.0, 0.0), (0.022, 0.02), (0.016, 0.055), (0.0, 0.085)], (lamp_x, lamp_y, lantern_base_z + 0.12), 12, gas_flame_glow)
bpy.ops.mesh.primitive_uv_sphere_add(radius=0.6, segments=32, ring_count=16, location=(lamp_x, lamp_y, lantern_base_z + 0.27))
gas_lamp_glow_ball = bpy.context.object
gas_lamp_glow_ball.name = "lamp_gas_glow_halo"
gas_lamp_glow_ball.data.materials.append(gas_lamp_halo)
gas_lamp_glow_ball.visible_shadow = False
smooth_by_angle(gas_lamp_glow_ball)

# ---------- 4-story sooty brick buildings 15 m behind the pole ----------

def build_window_template(name, glass_material):
    # a 2-over-2 sash window built at the origin, facing the camera (-y), its back flush with the wall at y = 0
    window_parts = [
        make_box("part", (0, -0.005, 0), (1.0, 0.01, 1.8), window_shadow, 0),
        make_box("part", (0, -0.015, 0), (0.94, 0.005, 1.74), glass_material, 0),
        make_box("part", (-0.47, -0.03, 0), (0.06, 0.05, 1.8), painted_sash_wood, 0),
        make_box("part", (0.47, -0.03, 0), (0.06, 0.05, 1.8), painted_sash_wood, 0),
        make_box("part", (0, -0.03, 0.87), (1.0, 0.05, 0.06), painted_sash_wood, 0),
        make_box("part", (0, -0.03, -0.87), (1.0, 0.05, 0.06), painted_sash_wood, 0),
        make_box("part", (0, -0.035, 0), (0.94, 0.05, 0.05), painted_sash_wood, 0),
        make_box("part", (0, -0.035, 0.45), (0.03, 0.04, 0.84), painted_sash_wood, 0),
        make_box("part", (0, -0.035, -0.45), (0.03, 0.04, 0.84), painted_sash_wood, 0),
        make_box("part", (0, -0.05, 1.0), (1.25, 0.1, 0.2), brownstone_trim, 0),
        make_box("part", (0, -0.07, -0.95), (1.2, 0.14, 0.08), brownstone_trim, 0),
    ]
    window_template = join_objects(name, window_parts)
    # the template itself is hidden far under the street; the buildings use copies that share its mesh
    window_template.location = (0, 0, -100)
    return window_template

dark_window_template = build_window_template("window_template_dark", dark_window_glass)
lit_window_template = build_window_template("window_template_lit", lit_window_glass)

def place_window(window_template, location, scale):
    window_copy = bpy.data.objects.new("window_sash", window_template.data)
    window_copy.location = location
    window_copy.scale = scale
    bpy.context.collection.objects.link(window_copy)

# cornice profile (y forward offset, z) for pressed-metal cornices: a stepped, overhanging crown
cornice_outline = [(0.0, 0.0), (-0.1, 0.0), (-0.1, 0.12), (-0.22, 0.2), (-0.32, 0.3), (-0.5, 0.42), (-0.52, 0.55), (0.0, 0.55)]

# (width, floor height, front set back, brick material) for each building from left to right
building_list = [
    (8.0, 3.5, 0.1, sooty_brick_dark),
    (7.0, 3.7, 0.0, sooty_brick_red),
    (9.0, 3.4, 0.25, sooty_brick_dark),
    (8.0, 3.8, 0.05, sooty_brick_red),
    (7.0, 3.5, 0.2, sooty_brick_dark),
    (8.0, 3.6, 0.0, sooty_brick_red),
    (9.0, 3.4, 0.15, sooty_brick_dark),
    (8.0, 3.7, 0.05, sooty_brick_red),
]

building_left_x = -32.0
for building_index, (building_width, floor_height, set_back, brick_material) in enumerate(building_list):
    facade_front_y = building_front_y + set_back
    base_course_top_z = 0.65
    facade_height = base_course_top_z + 4 * floor_height + 0.6
    building_center_x = building_left_x + building_width / 2

    # brick mass, stone base course and a stone belt course above the ground floor
    make_box("building_brick_facade_" + str(building_index), (building_center_x, facade_front_y + 4, facade_height / 2), (building_width, 8, facade_height), brick_material, 0.02)
    make_box("building_stone_base_" + str(building_index), (building_center_x, facade_front_y - 0.05, base_course_top_z / 2), (building_width, 0.1, base_course_top_z), brownstone_trim, 0.015)
    make_box("building_belt_course_" + str(building_index), (building_center_x, facade_front_y - 0.07, base_course_top_z + floor_height - 0.1), (building_width, 0.14, 0.22), brownstone_trim, 0.015)

    # sash windows on all 4 floors; the ground floor has wider, taller shop windows
    window_count = max(2, int(building_width / 2.0))
    window_spacing = building_width / window_count
    for floor_index in range(4):
        window_center_z = base_course_top_z + floor_index * floor_height + floor_height * 0.5 + 0.1
        window_scale = (1.5, 1.0, 1.25) if floor_index == 0 else (1.0, 1.0, 1.0)
        for window_index in range(window_count):
            window_x = building_left_x + window_spacing * (window_index + 0.5)
            window_template = lit_window_template if random.random() < 0.15 else dark_window_template
            place_window(window_template, (window_x, facade_front_y, window_center_z), window_scale)

    # frieze band, brackets and the overhanging cornice at the top
    make_box("building_frieze_" + str(building_index), (building_center_x, facade_front_y - 0.04, facade_height - 0.35), (building_width, 0.08, 0.5), dark_cornice_metal, 0.01)
    bracket_count = int(building_width / 0.9)
    for bracket_index in range(bracket_count):
        bracket_x = building_left_x + building_width * (bracket_index + 0.5) / bracket_count
        make_box("building_cornice_bracket", (bracket_x, facade_front_y - 0.2, facade_height - 0.2), (0.12, 0.32, 0.36), dark_cornice_metal, 0.015)
    make_prism("building_cornice_" + str(building_index), cornice_outline, building_left_x - 0.05, building_left_x + building_width + 0.05, facade_front_y, facade_height - 0.05, dark_cornice_metal, 0.01)

    building_left_x += building_width

# ---------- light street fog: see-through cards across the street ----------

for fog_index, fog_card_y in enumerate([3.5, 8.0, 12.5, 17.0]):
    bpy.ops.mesh.primitive_plane_add(size=1, location=(0, fog_card_y, 2.0), rotation=(math.pi / 2, 0, 0))
    fog_card = bpy.context.object
    fog_card.scale = (40, 4, 1)
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    fog_card.name = "fog_street_card_" + str(fog_index)
    fog_card.data.materials.append(street_fog)
    fog_card.visible_shadow = False

# ---------- the electric arc where the wires cross: glowing core, soft halo and falling spark bursts ----------

bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=3, radius=0.035, location=spark_location)
arc_core = bpy.context.object
arc_core.name = "spark_arc_core"
arc_core.data.materials.append(arc_core_glow)
arc_core.visible_shadow = False
smooth_by_angle(arc_core)

bpy.ops.mesh.primitive_uv_sphere_add(radius=0.5, segments=32, ring_count=16, location=spark_location)
arc_glow_ball = bpy.context.object
arc_glow_ball.name = "spark_arc_halo"
arc_glow_ball.data.materials.append(arc_halo)
arc_glow_ball.visible_shadow = False
smooth_by_angle(arc_glow_ball)

# a hidden stretched streak template for the spark particles, far under the street
bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=1, radius=1.0, location=(0, 0, -50))
spark_streak_template = bpy.context.object
spark_streak_template.name = "spark_streak_template"
spark_streak_template.scale = (3.0, 0.5, 0.5)
spark_streak_template.data.materials.append(spark_glow)

# when the arc is on: dark gaps of 5 to 22 frames, then flashes of 2 to 6 frames
spark_on_frames = set()
flash_start_frames = []
flash_frame = 1
while flash_frame <= total_frame_count:
    flash_frame += random.randint(5, 22)
    flash_length = random.randint(2, 6)
    flash_start_frames.append(flash_frame)
    for on_frame in range(flash_frame, flash_frame + flash_length):
        spark_on_frames.add(on_frame)
    flash_frame += flash_length

# make sure the arc is flashing in the middle frame, so the still shows it
flash_start_frames.append(middle_frame_number - 3)
for on_frame in range(middle_frame_number - 3, middle_frame_number + 2):
    spark_on_frames.add(on_frame)

def add_spark_burst(burst_index, burst_start_frame):
    # a tiny hidden emitter at the crossing that throws glowing streaks out for a few frames; gravity pulls them down
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=1, radius=0.03, location=spark_location)
    spark_emitter = bpy.context.object
    spark_emitter.name = "spark_burst_emitter_" + str(burst_index)
    spark_emitter.show_instancer_for_render = False
    spark_emitter.show_instancer_for_viewport = False
    spark_particle_modifier = spark_emitter.modifiers.new("spark_particles", "PARTICLE_SYSTEM")
    spark_particle_modifier.particle_system.seed = burst_index
    spark_settings = spark_particle_modifier.particle_system.settings
    spark_settings.count = random.randint(40, 80)
    spark_settings.frame_start = burst_start_frame
    spark_settings.frame_end = burst_start_frame + 3
    spark_settings.lifetime = 26
    spark_settings.lifetime_random = 0.5
    spark_settings.emit_from = "FACE"
    spark_settings.normal_factor = 1.2
    spark_settings.factor_random = 1.2
    spark_settings.render_type = "OBJECT"
    spark_settings.instance_object = spark_streak_template
    spark_settings.particle_size = 0.012
    spark_settings.size_random = 0.5
    spark_settings.use_rotations = True
    spark_settings.rotation_mode = "VEL"

for burst_index, burst_start_frame in enumerate(flash_start_frames):
    if burst_start_frame <= total_frame_count:
        add_spark_burst(burst_index, burst_start_frame)

# ---------- world: Poly Haven dusk sky, tinted deep blue and kept dark ----------
# A world haze volume made the whole render black in a test, so the fog uses the cards above instead

world = bpy.data.worlds.new("deep_blue_dusk_sky")
scene.world = world
world.use_nodes = True
world_nodes = world.node_tree.nodes
world_links = world.node_tree.links
world_background_node = world_nodes["Background"]
world_background_node.inputs["Strength"].default_value = 0.45
dusk_hdri_id = find_asset_id("hdris", ["dusk", "twilight", "blue_hour", "evening", "sunset"])
if dusk_hdri_id is None:
    world_background_node.inputs["Color"].default_value = (0.02, 0.035, 0.09, 1.0)
else:
    sky_image_node = world_nodes.new("ShaderNodeTexEnvironment")
    sky_image_node.image = bpy.data.images.load(download_hdri(dusk_hdri_id))
    # multiply by deep blue so any warm sunset color turns into a cold blue dusk
    sky_blue_tint_node = world_nodes.new("ShaderNodeMixRGB")
    sky_blue_tint_node.blend_type = "MULTIPLY"
    sky_blue_tint_node.inputs["Fac"].default_value = 0.8
    sky_blue_tint_node.inputs["Color2"].default_value = (0.25, 0.4, 1.0, 1.0)
    world_links.new(sky_image_node.outputs["Color"], sky_blue_tint_node.inputs["Color1"])
    world_links.new(sky_blue_tint_node.outputs["Color"], world_background_node.inputs["Color"])

# ---------- lights ----------

# cold blue dusk light from low behind the buildings, giving rims on the pole, wires and cornices
dusk_sun_data = bpy.data.lights.new("blue_dusk_sun", "SUN")
dusk_sun_data.color = (0.45, 0.58, 1.0)
dusk_sun_data.energy = 0.5
dusk_sun_data.angle = math.radians(8)
blue_dusk_sun = bpy.data.objects.new("blue_dusk_sun", dusk_sun_data)
blue_dusk_sun.rotation_euler = mathutils.Vector((0.3, -1.0, -0.35)).normalized().to_track_quat("-Z", "Y").to_euler()
scene.collection.objects.link(blue_dusk_sun)

# soft blue sky fill from behind the camera so the front of the pole is readable
sky_fill_data = bpy.data.lights.new("blue_sky_fill", "AREA")
sky_fill_data.color = (0.5, 0.6, 1.0)
sky_fill_data.energy = 60
sky_fill_data.size = 8.0
blue_sky_fill = bpy.data.objects.new("blue_sky_fill", sky_fill_data)
blue_sky_fill.location = (0.0, -4.0, 6.0)
blue_sky_fill.rotation_euler = (mathutils.Vector((pole_x, pole_y, 5.0)) - mathutils.Vector(blue_sky_fill.location)).to_track_quat("-Z", "Y").to_euler()
scene.collection.objects.link(blue_sky_fill)

# dim warm glow from the gas flame
gas_lamp_light_data = bpy.data.lights.new("gas_lamp_warm_light", "POINT")
gas_lamp_light_data.color = (1.0, 0.6, 0.28)
gas_lamp_light_data.energy = 70
gas_lamp_light_data.shadow_soft_size = 0.05
gas_lamp_light = bpy.data.objects.new("gas_lamp_warm_light", gas_lamp_light_data)
gas_lamp_light.location = (lamp_x, lamp_y, lantern_base_z + 0.2)
scene.collection.objects.link(gas_lamp_light)

# the bright blue-white arc light at the crossing wires (energy is animated below)
spark_light_data = bpy.data.lights.new("spark_arc_light", "POINT")
spark_light_data.color = (0.72, 0.86, 1.0)
spark_light_data.shadow_soft_size = 0.02
spark_arc_light = bpy.data.objects.new("spark_arc_light", spark_light_data)
spark_arc_light.location = (spark_location[0], spark_location[1] - 0.15, spark_location[2])
scene.collection.objects.link(spark_arc_light)

# ---------- camera: 0.8 m high, 28 mm lens, tilts up slowly from the pole base to the crossing wires ----------

camera_aim_point = bpy.data.objects.new("camera_aim_point", None)
scene.collection.objects.link(camera_aim_point)

camera_data = bpy.data.cameras.new("tilt_up_camera")
camera_data.lens = 28
camera_data.dof.use_dof = True
camera_data.dof.focus_object = camera_aim_point
camera_data.dof.aperture_fstop = 4.0
camera = bpy.data.objects.new("tilt_up_camera", camera_data)
camera.location = camera_location
scene.collection.objects.link(camera)
scene.camera = camera

aim_constraint = camera.constraints.new("TRACK_TO")
aim_constraint.target = camera_aim_point
aim_constraint.track_axis = "TRACK_NEGATIVE_Z"
aim_constraint.up_axis = "UP_Y"

# the aim point (also the focus point) climbs from the pole base to between the pole top and the wire crossing
camera_aim_point.location = (pole_x, pole_y, 0.55)
camera_aim_point.keyframe_insert("location", frame=1)
camera_aim_point.location = ((pole_x + spark_location[0]) / 2, pole_y, spark_location[2] - 0.3)
camera_aim_point.keyframe_insert("location", frame=total_frame_count)

# ---------- arc flicker: hard on/off keys every frame, random brightness while on ----------

bpy.context.preferences.edit.keyframe_new_interpolation_type = "CONSTANT"
for frame_number in range(1, total_frame_count + 1):
    is_arc_on = frame_number in spark_on_frames
    spark_light_data.energy = random.uniform(1500.0, 3500.0) if is_arc_on else 0.0
    spark_light_data.keyframe_insert("energy", frame=frame_number)
    arc_core_emission_node.inputs["Strength"].default_value = random.uniform(40.0, 80.0) if is_arc_on else 0.0
    arc_core_emission_node.inputs["Strength"].keyframe_insert("default_value", frame=frame_number)
    arc_halo_value_node.outputs[0].default_value = random.uniform(4.0, 8.0) if is_arc_on else 0.0
    arc_halo_value_node.outputs[0].keyframe_insert("default_value", frame=frame_number)
bpy.context.preferences.edit.keyframe_new_interpolation_type = "BEZIER"

# ---------- dark vintage look: lower the color saturation of every surface material ----------

for material in bpy.data.materials:
    if material.use_nodes and material.node_tree.nodes.get("Principled BSDF") is not None:
        lower_material_saturation(material, 0.6)

# ---------- render settings ----------

scene.render.engine = "BLENDER_EEVEE" if bpy.app.version >= (5, 0, 0) else "BLENDER_EEVEE_NEXT"
scene.eevee.taa_render_samples = 64
scene.eevee.use_raytracing = True
scene.view_settings.view_transform = "AgX"
scene.render.resolution_x = 1920
scene.render.resolution_y = 1080
scene.render.resolution_percentage = 100
scene.render.fps = frames_per_second
scene.frame_start = 1
scene.frame_end = total_frame_count

if is_video_mode:
    scene.render.image_settings.media_type = "VIDEO"
    scene.render.image_settings.file_format = "FFMPEG"
    scene.render.ffmpeg.format = "MPEG4"
    scene.render.ffmpeg.codec = "H264"
    scene.render.filepath = script_arguments[1]
    bpy.ops.render.render(animation=True)
else:
    # step through every frame up to the middle one so the spark particles are simulated correctly
    for frame_number in range(1, middle_frame_number + 1):
        scene.frame_set(frame_number)
    scene.render.image_settings.media_type = "IMAGE"
    scene.render.image_settings.file_format = "JPEG"
    scene.render.image_settings.quality = 92
    scene.render.filepath = still_image_path
    bpy.ops.render.render(write_still=True)
