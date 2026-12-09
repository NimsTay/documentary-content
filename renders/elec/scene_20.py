# Scene 20 of "elec": a bare stone prison room in 1890, somber, grim and silent, with a dark vintage photographic look.
# An empty heavy oak chair 1.4 m tall stands at the center of the stone floor, 4 m from the camera, facing it.
# Loose leather straps with brass buckles hang from its arms and front legs, and a thick black cable runs from its back
# across the floor and off the right of the frame. A rough stone wall stands 2 m behind it with a small high window
# with 3 iron bars in a deep stone recess. One narrow cold white beam falls through the window onto the chair,
# with hard bar shadows and drifting dust, a very faint cold blue fill and a black world.
# The camera, 1.1 m high with a 50 mm lens, pushes in very slowly from 4 m to 3.2 m from the chair.
#
# Still (middle frame):  blender --background --python scene_20.py
# Video (all frames):    blender --background --python scene_20.py -- video /Users/nimstay/Desktop/DEV/documentary_app/documentary-content/renders/elec/scene_20.mp4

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

output_folder = "/Users/nimstay/Desktop/DEV/documentary_app/documentary-content/renders/elec"
polyhaven_cache_folder = output_folder + "/polyhaven_cache"
still_image_path = output_folder + "/scene_20.jpg"

scene_duration_seconds = 18.56
frames_per_second = 24
total_frame_count = math.ceil(scene_duration_seconds * frames_per_second)
middle_frame_number = round(total_frame_count / 2)

# arguments after "--": nothing means still mode, "video <path>" means video mode
script_arguments = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
is_video_mode = len(script_arguments) >= 2 and script_arguments[0] == "video"

# the same random numbers on every run, so the still matches the video
random.seed(20)

# ---------- layout (meters): the chair stands at the origin, the camera looks along +y toward the wall ----------

camera_start_location = (0.0, -4.0, 1.1)
camera_end_location = (0.0, -3.2, 1.1)

# the camera aims at the middle of the chair, a little low so the chair legs and the floor stay in the frame
camera_aim_start = (0.0, 0.0, 0.75)
camera_aim_end = (0.0, 0.0, 0.8)

# the stone wall: its room side is 2 m behind the chair, 0.5 m thick so the window sits in a deep recess
wall_front_y = 2.0
wall_thickness = 0.5
wall_height = 3.6
wall_half_width = 4.0

# the small high window, up and to the left of the chair
window_center_x = -1.25
window_bottom_z = 1.25
window_top_z = 1.67
window_width = 0.55
window_center = mathutils.Vector((window_center_x, wall_front_y + wall_thickness / 2, (window_bottom_z + window_top_z) / 2))

# the beam enters through the window and falls on the left arm and seat of the chair
beam_target_on_chair = mathutils.Vector((-0.25, -0.12, 0.6))
# beam_direction points from the chair back out through the window toward the light outside
beam_direction = (window_center - beam_target_on_chair).normalized()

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
    # asset_type is "textures" or "models"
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

    # world positions with box projection: no UV maps needed, and joined wall pieces line up without seams
    geometry_node = nodes.new("ShaderNodeNewGeometry")
    mapping_node = nodes.new("ShaderNodeMapping")
    mapping_node.inputs["Scale"].default_value = (tiles_per_meter, tiles_per_meter, tiles_per_meter)
    links.new(geometry_node.outputs["Position"], mapping_node.inputs["Vector"])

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

def make_textured_material(name, base_color, roughness, metallic, keywords, tiles_per_meter, tint_color, tint_amount):
    # Poly Haven texture when one is found, noise variation otherwise
    material = make_material(name, base_color, roughness, metallic)
    texture_asset_id = find_asset_id("textures", keywords)
    if texture_asset_id is None:
        apply_procedural_variation(material)
    else:
        apply_polyhaven_texture(material, texture_asset_id, tiles_per_meter, tint_color, tint_amount)
    return material

def add_crack_network(material, crack_color, crack_pattern_scale, crack_width, bump_strength):
    # dark cracks from a voronoi edge pattern cut into the surface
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

    # any existing normal map is kept underneath the crack bump
    crack_bump_node = nodes.new("ShaderNodeBump")
    crack_bump_node.inputs["Strength"].default_value = bump_strength
    links.new(crack_sharpen_node.outputs["Result"], crack_bump_node.inputs["Height"])
    if normal_input.links:
        links.new(normal_input.links[0].from_socket, crack_bump_node.inputs["Normal"])
    links.new(crack_bump_node.outputs["Normal"], normal_input)

def add_damp_stains(material, damp_height):
    # dark, slightly glossy damp patches, strongest near the floor and fading out by damp_height
    nodes = material.node_tree.nodes
    links = material.node_tree.links
    principled_node = nodes["Principled BSDF"]
    base_color_input = principled_node.inputs["Base Color"]
    roughness_input = principled_node.inputs["Roughness"]

    geometry_node = nodes.new("ShaderNodeNewGeometry")
    stain_noise_node = nodes.new("ShaderNodeTexNoise")
    stain_noise_node.inputs["Scale"].default_value = 1.2
    stain_noise_node.inputs["Detail"].default_value = 6.0
    links.new(geometry_node.outputs["Position"], stain_noise_node.inputs["Vector"])
    stain_patch_node = nodes.new("ShaderNodeMapRange")
    stain_patch_node.inputs["From Min"].default_value = 0.45
    stain_patch_node.inputs["From Max"].default_value = 0.62
    links.new(stain_noise_node.outputs["Fac"], stain_patch_node.inputs["Value"])

    # height fade: 1 at the floor, 0.25 above damp_height
    separate_position_node = nodes.new("ShaderNodeSeparateXYZ")
    links.new(geometry_node.outputs["Position"], separate_position_node.inputs["Vector"])
    height_fade_node = nodes.new("ShaderNodeMapRange")
    height_fade_node.inputs["From Min"].default_value = 0.0
    height_fade_node.inputs["From Max"].default_value = damp_height
    height_fade_node.inputs["To Min"].default_value = 1.0
    height_fade_node.inputs["To Max"].default_value = 0.25
    links.new(separate_position_node.outputs["Z"], height_fade_node.inputs["Value"])

    damp_mask_node = nodes.new("ShaderNodeMath")
    damp_mask_node.operation = "MULTIPLY"
    links.new(stain_patch_node.outputs["Result"], damp_mask_node.inputs[0])
    links.new(height_fade_node.outputs["Result"], damp_mask_node.inputs[1])

    # damp stone is darker and a little glossier
    damp_darken_node = nodes.new("ShaderNodeMixRGB")
    damp_darken_node.blend_type = "MULTIPLY"
    damp_darken_node.inputs["Color2"].default_value = (0.4, 0.42, 0.41, 1.0)
    links.new(base_color_input.links[0].from_socket, damp_darken_node.inputs["Color1"])
    links.new(damp_mask_node.outputs["Value"], damp_darken_node.inputs["Fac"])
    links.new(damp_darken_node.outputs["Color"], base_color_input)

    damp_gloss_node = nodes.new("ShaderNodeMixRGB")
    damp_gloss_node.inputs["Color2"].default_value = (0.3, 0.3, 0.3, 1.0)
    links.new(roughness_input.links[0].from_socket, damp_gloss_node.inputs["Color1"])
    links.new(damp_mask_node.outputs["Value"], damp_gloss_node.inputs["Fac"])
    links.new(damp_gloss_node.outputs["Color"], roughness_input)

def make_worn_oak_material(name, grain_stretch):
    # dark worn oak: streaky grain stretched along one axis, plus pale rough scuffs
    material = make_material(name, (0.075, 0.045, 0.025), 0.55, 0.0)
    nodes = material.node_tree.nodes
    links = material.node_tree.links
    principled_node = nodes["Principled BSDF"]
    geometry_node = nodes.new("ShaderNodeNewGeometry")

    # grain: noise squeezed in two directions so it runs as long streaks along the third
    grain_mapping_node = nodes.new("ShaderNodeMapping")
    grain_mapping_node.inputs["Scale"].default_value = grain_stretch
    links.new(geometry_node.outputs["Position"], grain_mapping_node.inputs["Vector"])
    grain_noise_node = nodes.new("ShaderNodeTexNoise")
    grain_noise_node.inputs["Scale"].default_value = 1.0
    grain_noise_node.inputs["Detail"].default_value = 10.0
    grain_noise_node.inputs["Distortion"].default_value = 1.5
    links.new(grain_mapping_node.outputs["Vector"], grain_noise_node.inputs["Vector"])
    grain_color_ramp_node = nodes.new("ShaderNodeValToRGB")
    grain_color_ramp_node.color_ramp.elements[0].position = 0.35
    grain_color_ramp_node.color_ramp.elements[0].color = (0.03, 0.017, 0.01, 1.0)
    grain_color_ramp_node.color_ramp.elements[1].position = 0.68
    grain_color_ramp_node.color_ramp.elements[1].color = (0.11, 0.068, 0.038, 1.0)
    links.new(grain_noise_node.outputs["Fac"], grain_color_ramp_node.inputs["Fac"])

    # scuffs: small worn patches that are paler and rougher
    scuff_noise_node = nodes.new("ShaderNodeTexNoise")
    scuff_noise_node.inputs["Scale"].default_value = 22.0
    scuff_noise_node.inputs["Detail"].default_value = 5.0
    links.new(geometry_node.outputs["Position"], scuff_noise_node.inputs["Vector"])
    scuff_mask_node = nodes.new("ShaderNodeMapRange")
    scuff_mask_node.inputs["From Min"].default_value = 0.6
    scuff_mask_node.inputs["From Max"].default_value = 0.7
    links.new(scuff_noise_node.outputs["Fac"], scuff_mask_node.inputs["Value"])

    scuff_color_node = nodes.new("ShaderNodeMixRGB")
    scuff_color_node.inputs["Color2"].default_value = (0.2, 0.15, 0.1, 1.0)
    links.new(grain_color_ramp_node.outputs["Color"], scuff_color_node.inputs["Color1"])
    links.new(scuff_mask_node.outputs["Result"], scuff_color_node.inputs["Fac"])
    links.new(scuff_color_node.outputs["Color"], principled_node.inputs["Base Color"])

    scuff_roughness_node = nodes.new("ShaderNodeMapRange")
    scuff_roughness_node.inputs["To Min"].default_value = 0.5
    scuff_roughness_node.inputs["To Max"].default_value = 0.85
    links.new(scuff_mask_node.outputs["Result"], scuff_roughness_node.inputs["Value"])
    links.new(scuff_roughness_node.outputs["Result"], principled_node.inputs["Roughness"])

    # grain bump, then scuffs pressed slightly into the wood
    grain_bump_node = nodes.new("ShaderNodeBump")
    grain_bump_node.inputs["Strength"].default_value = 0.15
    links.new(grain_noise_node.outputs["Fac"], grain_bump_node.inputs["Height"])
    scuff_bump_node = nodes.new("ShaderNodeBump")
    scuff_bump_node.inputs["Strength"].default_value = 0.1
    scuff_bump_node.invert = True
    links.new(scuff_mask_node.outputs["Result"], scuff_bump_node.inputs["Height"])
    links.new(grain_bump_node.outputs["Normal"], scuff_bump_node.inputs["Normal"])
    links.new(scuff_bump_node.outputs["Normal"], principled_node.inputs["Normal"])
    return material

def make_glow_material(name, glow_color, glow_strength):
    # a plain glowing surface; returns the material and its emission node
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

def make_light_beam_material():
    # see-through glowing light shaft: bright in the middle of the tube, fading at its edges,
    # broken up by drifting dusty noise; returns the material and the noise node so the dust can be animated
    material = bpy.data.materials.new("light_beam_haze")
    material.use_nodes = True
    material.surface_render_method = "BLENDED"
    material.use_backface_culling = False
    nodes = material.node_tree.nodes
    links = material.node_tree.links
    nodes.clear()
    output_node = nodes.new("ShaderNodeOutputMaterial")
    transparent_node = nodes.new("ShaderNodeBsdfTransparent")
    glow_node = nodes.new("ShaderNodeEmission")
    glow_node.inputs["Color"].default_value = (0.78, 0.86, 1.0, 1.0)
    add_shader_node = nodes.new("ShaderNodeAddShader")

    # edge fade: (1 - facing) to the power 3, so the tube edges disappear softly
    layer_weight_node = nodes.new("ShaderNodeLayerWeight")
    layer_weight_node.inputs["Blend"].default_value = 0.5
    face_on_amount_node = nodes.new("ShaderNodeMath")
    face_on_amount_node.operation = "SUBTRACT"
    face_on_amount_node.inputs[0].default_value = 1.0
    links.new(layer_weight_node.outputs["Facing"], face_on_amount_node.inputs[1])
    edge_fade_node = nodes.new("ShaderNodeMath")
    edge_fade_node.operation = "POWER"
    edge_fade_node.inputs[1].default_value = 3.0
    links.new(face_on_amount_node.outputs["Value"], edge_fade_node.inputs[0])

    # dust: 4D noise whose W value is animated, so the haze drifts slowly
    geometry_node = nodes.new("ShaderNodeNewGeometry")
    dust_noise_node = nodes.new("ShaderNodeTexNoise")
    dust_noise_node.noise_dimensions = "4D"
    dust_noise_node.inputs["Scale"].default_value = 5.0
    dust_noise_node.inputs["Detail"].default_value = 4.0
    links.new(geometry_node.outputs["Position"], dust_noise_node.inputs["Vector"])
    dust_amount_node = nodes.new("ShaderNodeMapRange")
    dust_amount_node.inputs["From Min"].default_value = 0.3
    dust_amount_node.inputs["From Max"].default_value = 0.75
    dust_amount_node.inputs["To Min"].default_value = 0.35
    dust_amount_node.inputs["To Max"].default_value = 1.0
    links.new(dust_noise_node.outputs["Fac"], dust_amount_node.inputs["Value"])

    # brightness = edge fade x dust x 0.45 (a light, thin haze)
    fade_times_dust_node = nodes.new("ShaderNodeMath")
    fade_times_dust_node.operation = "MULTIPLY"
    links.new(edge_fade_node.outputs["Value"], fade_times_dust_node.inputs[0])
    links.new(dust_amount_node.outputs["Result"], fade_times_dust_node.inputs[1])
    beam_brightness_node = nodes.new("ShaderNodeMath")
    beam_brightness_node.operation = "MULTIPLY"
    beam_brightness_node.inputs[1].default_value = 0.45
    links.new(fade_times_dust_node.outputs["Value"], beam_brightness_node.inputs[0])
    links.new(beam_brightness_node.outputs["Value"], glow_node.inputs["Strength"])

    links.new(transparent_node.outputs["BSDF"], add_shader_node.inputs[0])
    links.new(glow_node.outputs["Emission"], add_shader_node.inputs[1])
    links.new(add_shader_node.outputs["Shader"], output_node.inputs["Surface"])
    return material, dust_noise_node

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

def make_block(name, x_min, x_max, y_min, y_max, z_min, z_max, material, bevel_width):
    # a box given by its min and max corners, with its scale applied so bevels and textures are not stretched
    center = ((x_min + x_max) / 2, (y_min + y_max) / 2, (z_min + z_max) / 2)
    size = (x_max - x_min, y_max - y_min, z_max - z_min)
    bpy.ops.mesh.primitive_cube_add(size=1, location=center, scale=size)
    block = bpy.context.object
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    block.name = name
    block.data.materials.append(material)
    if bevel_width > 0:
        add_bevel(block, bevel_width)
        smooth_by_angle(block)
    return block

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

def make_strap(name, center_points, width_direction, strap_width, strap_thickness, material):
    # a flat leather strap that follows a list of points; width_direction is the side-to-side direction of the strap
    half_width_vector = mathutils.Vector(width_direction).normalized() * (strap_width / 2)
    vertices = []
    for center_point in center_points:
        vertices.append(mathutils.Vector(center_point) - half_width_vector)
        vertices.append(mathutils.Vector(center_point) + half_width_vector)
    faces = []
    for point_index in range(len(center_points) - 1):
        faces.append((2 * point_index, 2 * point_index + 1, 2 * point_index + 3, 2 * point_index + 2))
    strap = object_from_mesh_data(name, vertices, faces, material)
    strap.modifiers.new("strap_thickness", "SOLIDIFY").thickness = strap_thickness
    strap.modifiers.new("strap_smooth_bends", "SUBSURF").levels = 2
    for polygon in strap.data.polygons:
        polygon.use_smooth = True
    return strap

def make_buckle(name, center, width_axis, height_axis, buckle_width, buckle_height, material):
    # a rectangular brass buckle frame with a prong across the middle, lying in the plane of the two axes
    center_vector = mathutils.Vector(center)
    half_width_vector = mathutils.Vector(width_axis).normalized() * (buckle_width / 2)
    half_height_vector = mathutils.Vector(height_axis).normalized() * (buckle_height / 2)
    corner_points = [center_vector - half_width_vector - half_height_vector, center_vector + half_width_vector - half_height_vector, center_vector + half_width_vector + half_height_vector, center_vector - half_width_vector + half_height_vector]
    buckle_parts = []
    for corner_index in range(4):
        buckle_parts.append(make_rod_between(name + "_side", corner_points[corner_index], corner_points[(corner_index + 1) % 4], 0.0045, material, 8))
    buckle_parts.append(make_rod_between(name + "_prong", center_vector - half_height_vector, center_vector + half_height_vector * 0.9, 0.003, material, 8))
    return join_objects(name, buckle_parts)

def make_elliptic_tube(name, start_center, direction, length, half_width, half_height, side_count, material):
    # an open tube with an oval cross-section running from start_center along direction (used for the light beam)
    axis = mathutils.Vector(direction).normalized()
    side_axis = axis.cross(mathutils.Vector((0, 0, 1))).normalized()
    up_axis = side_axis.cross(axis).normalized()
    vertices = []
    for ring_center in [mathutils.Vector(start_center), mathutils.Vector(start_center) + axis * length]:
        for side_index in range(side_count):
            angle = 2 * math.pi * side_index / side_count
            vertices.append(ring_center + side_axis * (half_width * math.cos(angle)) + up_axis * (half_height * math.sin(angle)))
    faces = []
    for side_index in range(side_count):
        next_side_index = (side_index + 1) % side_count
        faces.append((side_index, next_side_index, side_count + next_side_index, side_count + side_index))
    tube = object_from_mesh_data(name, vertices, faces, material)
    for polygon in tube.data.polygons:
        polygon.use_smooth = True
    return tube

# ---------- start from an empty scene ----------

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene

# ---------- materials ----------

rough_gray_stone = make_textured_material("rough_gray_stone", (0.2, 0.2, 0.19), 0.9, 0.0, ["castle_wall_slates", "stone_wall", "rough_block_wall", "medieval_blocks", "stone_brick_wall", "rock_wall"], 0.45, (0.55, 0.56, 0.57, 1), 0.7)
add_damp_stains(rough_gray_stone, 1.6)

stone_floor = make_textured_material("stone_floor", (0.16, 0.16, 0.15), 0.85, 0.0, ["stone_floor", "stone_tiles", "flagstone", "stone_slabs", "cobblestone_floor"], 0.55, (0.5, 0.5, 0.5, 1), 0.7)
add_damp_stains(stone_floor, 0.5)

cracked_brown_leather = make_textured_material("cracked_brown_leather", (0.12, 0.06, 0.03), 0.6, 0.0, ["brown_leather", "leather"], 3.0, (0.32, 0.18, 0.09, 1), 0.85)
add_crack_network(cracked_brown_leather, (0.025, 0.015, 0.01), (90.0, 90.0, 90.0), 0.03, 0.4)

dull_brass = make_material("dull_brass", (0.4, 0.29, 0.13), 0.55, 1.0)
apply_procedural_variation(dull_brass)

rusty_black_iron = make_material("rusty_black_iron", (0.05, 0.04, 0.035), 0.7, 0.7)
apply_procedural_variation(rusty_black_iron)

cracked_black_rubber = make_material("cracked_black_rubber", (0.012, 0.012, 0.012), 0.55, 0.0)
add_crack_network(cracked_black_rubber, (0.04, 0.04, 0.04), (60.0, 60.0, 60.0), 0.04, 0.5)

# three oak materials, so the grain always runs along the length of each part
worn_oak_vertical = make_worn_oak_material("worn_oak_vertical", (14.0, 14.0, 1.2))
worn_oak_across = make_worn_oak_material("worn_oak_across", (1.2, 14.0, 14.0))
worn_oak_depth = make_worn_oak_material("worn_oak_depth", (14.0, 1.2, 14.0))

# cold pale daylight seen through the window opening
window_sky_glow, window_sky_glow_node = make_glow_material("window_cold_sky", (0.78, 0.85, 1.0), 2.5)
beam_dust_glow, beam_dust_glow_node = make_glow_material("beam_dust_motes", (0.85, 0.9, 1.0), 5.0)
light_beam_haze, beam_dust_noise_node = make_light_beam_material()

# ---------- stone floor ----------

bpy.ops.mesh.primitive_plane_add(size=12, location=(0, 0, 0))
floor_stone = bpy.context.object
floor_stone.name = "floor_stone"
floor_stone.data.materials.append(stone_floor)

# ---------- rough stone wall with the window opening: four pieces around the hole, joined into one ----------

wall_back_y = wall_front_y + wall_thickness
window_left_x = window_center_x - window_width / 2
window_right_x = window_center_x + window_width / 2

wall_left_piece = make_block("wall_left", -wall_half_width, window_left_x, wall_front_y, wall_back_y, 0, wall_height, rough_gray_stone, 0)
wall_right_piece = make_block("wall_right", window_right_x, wall_half_width, wall_front_y, wall_back_y, 0, wall_height, rough_gray_stone, 0)
wall_below_piece = make_block("wall_below", window_left_x, window_right_x, wall_front_y, wall_back_y, 0, window_bottom_z, rough_gray_stone, 0)
wall_above_piece = make_block("wall_above", window_left_x, window_right_x, wall_front_y, wall_back_y, window_top_z, wall_height, rough_gray_stone, 0)
wall_stone = join_objects("wall_stone", [wall_left_piece, wall_right_piece, wall_below_piece, wall_above_piece])

# ---------- the deep stone window recess: a jutting sill, a heavy lintel and dressed jamb stones ----------

window_sill_stone = make_block("window_sill_stone", window_left_x - 0.1, window_right_x + 0.1, wall_front_y - 0.07, wall_back_y, window_bottom_z - 0.08, window_bottom_z, rough_gray_stone, 0.015)
window_lintel_stone = make_block("window_lintel_stone", window_left_x - 0.14, window_right_x + 0.14, wall_front_y - 0.05, wall_front_y + 0.2, window_top_z, window_top_z + 0.14, rough_gray_stone, 0.015)
window_jamb_left_stone = make_block("window_jamb_left_stone", window_left_x - 0.09, window_left_x, wall_front_y - 0.04, wall_front_y + 0.15, window_bottom_z, window_top_z, rough_gray_stone, 0.012)
window_jamb_right_stone = make_block("window_jamb_right_stone", window_right_x, window_right_x + 0.09, wall_front_y - 0.04, wall_front_y + 0.15, window_bottom_z, window_top_z, rough_gray_stone, 0.012)

# 3 iron bars set deep in the recess, their ends sunk into the stone above and below
window_bars_y = wall_front_y + wall_thickness / 2
for bar_offset_x in [-0.14, 0.0, 0.14]:
    make_rod_between("window_iron_bar", (window_center_x + bar_offset_x, window_bars_y, window_bottom_z - 0.04), (window_center_x + bar_offset_x, window_bars_y, window_top_z + 0.04), 0.018, rusty_black_iron, 12)

# pale cold sky behind the window; it casts no shadow so the beam light passes through it
window_sky_card = make_block("window_sky_card", window_center_x - 0.7, window_center_x + 0.7, wall_back_y + 0.15, wall_back_y + 0.16, window_bottom_z - 0.5, window_top_z + 0.5, window_sky_glow, 0)
window_sky_card.visible_shadow = False

# ---------- the heavy oak chair, facing the camera (-y), centered on the origin ----------

leg_size = 0.09
front_leg_y = -0.24
rear_post_y = 0.21
leg_x = 0.27
seat_top_z = 0.5
arm_bottom_z = 0.72
arm_top_z = 0.78
arm_center_x = 0.29
chair_bevel = 0.01

for side_sign in [-1, 1]:
    side_x = side_sign * leg_x
    # thick square front leg, running up to carry the arm
    make_block("chair_front_leg", side_x - leg_size / 2, side_x + leg_size / 2, front_leg_y - leg_size / 2, front_leg_y + leg_size / 2, 0, arm_bottom_z, worn_oak_vertical, chair_bevel)
    # tall straight rear post, running up to the top rail
    make_block("chair_rear_post", side_x - 0.05, side_x + 0.05, rear_post_y - 0.045, rear_post_y + 0.045, 0, 1.3, worn_oak_vertical, chair_bevel)
    # broad arm, overhanging the front leg and butting into the rear post
    make_block("chair_arm", side_sign * arm_center_x - 0.065, side_sign * arm_center_x + 0.065, -0.36, rear_post_y - 0.04, arm_bottom_z, arm_top_z, worn_oak_depth, 0.014)
    # side seat rail and low side crossbar between the front leg and rear post
    make_block("chair_side_seat_rail", side_x - 0.025, side_x + 0.025, front_leg_y, rear_post_y, 0.36, 0.45, worn_oak_depth, 0.006)
    make_block("chair_side_crossbar", side_x - 0.025, side_x + 0.025, front_leg_y, rear_post_y, 0.1, 0.16, worn_oak_depth, 0.006)

# seat: three thick planks with thin gaps
for plank_index in range(3):
    plank_front_y = -0.31 + plank_index * 0.17
    make_block("chair_seat_plank", -0.31, 0.31, plank_front_y, plank_front_y + 0.165, seat_top_z - 0.055, seat_top_z, worn_oak_across, 0.008)

# front and back seat rails and the low front and back crossbars
make_block("chair_front_seat_rail", -leg_x, leg_x, front_leg_y - 0.025, front_leg_y + 0.025, 0.36, 0.445, worn_oak_across, 0.006)
make_block("chair_front_crossbar", -leg_x, leg_x, front_leg_y - 0.025, front_leg_y + 0.025, 0.12, 0.18, worn_oak_across, 0.006)
make_block("chair_back_crossbar", -leg_x, leg_x, rear_post_y - 0.025, rear_post_y + 0.025, 0.14, 0.2, worn_oak_across, 0.006)

# straight tall back: low, middle and heavy top rails with three broad vertical boards between them
make_block("chair_back_low_rail", -leg_x, leg_x, rear_post_y - 0.03, rear_post_y + 0.03, 0.52, 0.6, worn_oak_across, 0.006)
make_block("chair_back_middle_rail", -leg_x, leg_x, rear_post_y - 0.03, rear_post_y + 0.03, 0.94, 1.01, worn_oak_across, 0.006)
make_block("chair_back_top_rail", -0.36, 0.36, rear_post_y - 0.05, rear_post_y + 0.05, 1.27, 1.4, worn_oak_across, 0.016)
for board_x in [-0.15, 0.0, 0.15]:
    make_block("chair_back_board", board_x - 0.055, board_x + 0.055, rear_post_y - 0.015, rear_post_y + 0.015, 0.6, 1.27, worn_oak_vertical, 0.005)

# brass junction box on the back of the chair where the cable is fastened
chair_cable_junction_box = make_block("chair_cable_junction_box", 0.05, 0.15, rear_post_y + 0.03, rear_post_y + 0.08, 0.87, 0.97, dull_brass, 0.008)

# ---------- loose leather straps with brass buckles ----------

# arm straps drape over each arm: (outward offset from the arm center, height) points, from the inner tail over the top to the outer tail
arm_strap_short_profile = [(-0.085, 0.62), (-0.082, 0.69), (-0.076, 0.755), (-0.055, 0.788), (0.0, 0.793), (0.055, 0.788), (0.076, 0.755), (0.082, 0.69), (0.088, 0.6), (0.096, 0.52), (0.102, 0.46)]
arm_strap_long_profile = [(-0.085, 0.68), (-0.08, 0.74), (-0.055, 0.788), (0.0, 0.793), (0.055, 0.788), (0.076, 0.755), (0.083, 0.68), (0.09, 0.58), (0.1, 0.48), (0.108, 0.4), (0.112, 0.34)]

for side_sign in [-1, 1]:
    arm_x = side_sign * arm_center_x
    for strap_y, strap_profile, buckle_height in [(-0.24, arm_strap_short_profile, 0.53), (0.02, arm_strap_long_profile, 0.42)]:
        strap_points = [(arm_x + side_sign * outward_offset, strap_y, strap_height) for outward_offset, strap_height in strap_profile]
        make_strap("strap_arm_leather", strap_points, (0, 1, 0), 0.05, 0.006, cracked_brown_leather)
        # the buckle hangs on the outer tail of the strap
        make_buckle("buckle_arm_brass", (arm_x + side_sign * 0.104, strap_y, buckle_height), (0, 1, 0), (0, 0, 1), 0.065, 0.055, dull_brass)

# leg straps: a loose leather cuff around each front leg with two tails falling to the floor
for side_sign in [-1, 1]:
    side_x = side_sign * leg_x
    make_block("strap_leg_cuff", side_x - 0.053, side_x + 0.053, front_leg_y - 0.053, front_leg_y + 0.053, 0.27, 0.33, cracked_brown_leather, 0.004)
    # front tail: down the front of the leg and curling onto the floor
    front_tail_points = [(side_x, -0.296, 0.3), (side_x, -0.299, 0.22), (side_x, -0.303, 0.14), (side_x, -0.313, 0.07), (side_x, -0.333, 0.025), (side_x, -0.37, 0.006), (side_x, -0.42, 0.005)]
    make_strap("strap_leg_leather", front_tail_points, (1, 0, 0), 0.045, 0.006, cracked_brown_leather)
    make_buckle("buckle_leg_brass", (side_x, -0.311, 0.12), (1, 0, 0), (0, 0, 1), 0.06, 0.05, dull_brass)
    # outer tail: down the outer side of the leg and onto the floor
    outer_tail_points = [(side_sign * 0.322, front_leg_y, 0.3), (side_sign * 0.326, front_leg_y, 0.2), (side_sign * 0.331, front_leg_y, 0.1), (side_sign * 0.345, front_leg_y, 0.03), (side_sign * 0.38, front_leg_y, 0.006), (side_sign * 0.44, front_leg_y, 0.005)]
    make_strap("strap_leg_leather", outer_tail_points, (0, 1, 0), 0.045, 0.006, cracked_brown_leather)

# ---------- the thick black cable: from the junction box down to the floor and off the right of the frame ----------

cable_radius = 0.025
cable_points = [(0.1, rear_post_y + 0.09, 0.92), (0.13, 0.4, 0.75), (0.18, 0.5, 0.4), (0.24, 0.58, 0.1), (0.36, 0.64, cable_radius), (0.8, 0.72, cable_radius), (1.4, 0.6, cable_radius), (2.1, 0.78, cable_radius), (2.9, 0.66, cable_radius), (4.2, 0.74, cable_radius)]
cable_curve_data = bpy.data.curves.new("cable_rubber", "CURVE")
cable_curve_data.dimensions = "3D"
cable_curve_data.bevel_depth = cable_radius
cable_curve_data.bevel_resolution = 4
cable_curve_data.use_fill_caps = True
cable_spline = cable_curve_data.splines.new("BEZIER")
cable_spline.bezier_points.add(len(cable_points) - 1)
for point_index, cable_point in enumerate(cable_points):
    cable_spline.bezier_points[point_index].co = cable_point
    cable_spline.bezier_points[point_index].handle_left_type = "AUTO"
    cable_spline.bezier_points[point_index].handle_right_type = "AUTO"
cable_spline.use_smooth = True
cable_curve_data.materials.append(cracked_black_rubber)
cable_rubber = bpy.data.objects.new("cable_rubber", cable_curve_data)
scene.collection.objects.link(cable_rubber)

# ---------- the visible light shaft: a soft glowing tube from the window down through the chair to the floor ----------

# where the beam leaves the recess on the room side of the wall
beam_room_side_center = window_center + beam_direction * ((wall_front_y - window_center.y) / beam_direction.y)
beam_length_to_floor = (beam_room_side_center.z + 0.3) / beam_direction.z
light_beam_shaft = make_elliptic_tube("light_beam_shaft", beam_room_side_center, -beam_direction, beam_length_to_floor, 0.17, 0.1, 24, light_beam_haze)
light_beam_shaft.visible_shadow = False

# ---------- dust motes drifting slowly in the beam ----------

bpy.context.preferences.edit.keyframe_new_interpolation_type = "LINEAR"

bpy.ops.mesh.primitive_ico_sphere_add(radius=1.0, subdivisions=2, location=(0, 0, -5))
dust_mote_template = bpy.context.object
dust_mote_mesh = dust_mote_template.data
dust_mote_mesh.materials.append(beam_dust_glow)
for polygon in dust_mote_mesh.polygons:
    polygon.use_smooth = True
bpy.data.objects.remove(dust_mote_template)

beam_side_axis = beam_direction.cross(mathutils.Vector((0, 0, 1))).normalized()
beam_up_axis = beam_side_axis.cross(beam_direction).normalized()
for dust_mote_index in range(220):
    # a random spot inside the beam, between the window and the chair
    distance_along_beam = random.uniform(0.1, 2.6)
    side_offset = random.uniform(-0.14, 0.14)
    up_offset = random.uniform(-0.08, 0.08)
    dust_start = beam_room_side_center - beam_direction * distance_along_beam + beam_side_axis * side_offset + beam_up_axis * up_offset
    dust_drift = mathutils.Vector((random.uniform(-0.05, 0.05), random.uniform(-0.05, 0.05), random.uniform(-0.12, 0.02)))

    dust_mote = bpy.data.objects.new("beam_dust_mote", dust_mote_mesh)
    scene.collection.objects.link(dust_mote)
    dust_mote_size = random.uniform(0.0015, 0.004)
    dust_mote.scale = (dust_mote_size, dust_mote_size, dust_mote_size)
    dust_mote.visible_shadow = False
    dust_mote.location = dust_start
    dust_mote.keyframe_insert("location", frame=1)
    dust_mote.location = dust_start + dust_drift
    dust_mote.keyframe_insert("location", frame=total_frame_count)

# the hazy dust pattern inside the beam drifts too
beam_dust_noise_node.inputs["W"].default_value = 0.0
beam_dust_noise_node.inputs["W"].keyframe_insert("default_value", frame=1)
beam_dust_noise_node.inputs["W"].default_value = 0.8
beam_dust_noise_node.inputs["W"].keyframe_insert("default_value", frame=total_frame_count)

bpy.context.preferences.edit.keyframe_new_interpolation_type = "BEZIER"

# ---------- world: pure black ----------
# A world haze volume made the whole render black in a test, so the haze uses the beam tube above instead

world = bpy.data.worlds.new("black_world")
scene.world = world
world.use_nodes = True
world.node_tree.nodes["Background"].inputs["Color"].default_value = (0.0, 0.0, 0.0, 1.0)
world.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.0

# ---------- lights ----------

def aim_light_at(light_object, target_point):
    light_object.rotation_euler = (mathutils.Vector(target_point) - mathutils.Vector(light_object.location)).to_track_quat("-Z", "Y").to_euler()

# one narrow cold white beam from outside, shining through the barred window onto the chair, with very hard shadows
window_beam_data = bpy.data.lights.new("light_window_beam", "SPOT")
window_beam_data.color = (0.86, 0.91, 1.0)
window_beam_data.energy = 1600
window_beam_data.spot_size = math.radians(22)
window_beam_data.spot_blend = 0.1
window_beam_data.shadow_soft_size = 0.005
light_window_beam = bpy.data.objects.new("light_window_beam", window_beam_data)
light_window_beam.location = window_center + beam_direction * 3.0
scene.collection.objects.link(light_window_beam)
aim_light_at(light_window_beam, beam_target_on_chair)

# very faint cold blue fill from the camera side, so the front of the chair is just readable
blue_fill_data = bpy.data.lights.new("light_faint_blue_fill", "AREA")
blue_fill_data.color = (0.5, 0.62, 1.0)
blue_fill_data.energy = 22
blue_fill_data.size = 2.5
light_faint_blue_fill = bpy.data.objects.new("light_faint_blue_fill", blue_fill_data)
light_faint_blue_fill.location = (-1.2, -3.6, 2.6)
scene.collection.objects.link(light_faint_blue_fill)
aim_light_at(light_faint_blue_fill, (0.0, 0.0, 0.7))

# ---------- camera: 1.1 m high, 50 mm lens, gentle depth of field on the chair, slow push in from 4 m to 3.2 m ----------

camera_aim_point = bpy.data.objects.new("camera_aim_point", None)
scene.collection.objects.link(camera_aim_point)

camera_data = bpy.data.cameras.new("push_in_camera")
camera_data.lens = 50
camera_data.dof.use_dof = True
camera_data.dof.focus_object = camera_aim_point
camera_data.dof.aperture_fstop = 2.8
camera = bpy.data.objects.new("push_in_camera", camera_data)
scene.collection.objects.link(camera)
scene.camera = camera

aim_constraint = camera.constraints.new("TRACK_TO")
aim_constraint.target = camera_aim_point
aim_constraint.track_axis = "TRACK_NEGATIVE_Z"
aim_constraint.up_axis = "UP_Y"

camera.location = camera_start_location
camera.keyframe_insert("location", frame=1)
camera.location = camera_end_location
camera.keyframe_insert("location", frame=total_frame_count)

camera_aim_point.location = camera_aim_start
camera_aim_point.keyframe_insert("location", frame=1)
camera_aim_point.location = camera_aim_end
camera_aim_point.keyframe_insert("location", frame=total_frame_count)

# ---------- dark vintage photographic look: strongly lower the color saturation of every surface material ----------

for material in bpy.data.materials:
    if material.use_nodes and material.node_tree.nodes.get("Principled BSDF") is not None:
        lower_material_saturation(material, 0.35)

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
    scene.frame_set(middle_frame_number)
    scene.render.image_settings.media_type = "IMAGE"
    scene.render.image_settings.file_format = "JPEG"
    scene.render.image_settings.quality = 92
    scene.render.filepath = still_image_path
    bpy.ops.render.render(write_still=True)
