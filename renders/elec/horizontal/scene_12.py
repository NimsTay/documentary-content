# Scene 12 of "elec": an idle 1880s factory hall in dusty late-afternoon light, still and waiting, with a sepia look.
# 4 dark-green iron lathes stand in a row on the left, facing the center aisle. A long iron line shaft runs under the ceiling
# above them with 4 slack leather belts hanging down to the lathes. An empty iron motor mount is bolted to the wooden floor
# in the center of the aisle, 6 m from the camera. 3 tall multi-pane windows on the right wall throw long sunbeams with dust.
# The camera, 1.6 m high with a 35 mm lens, pushes in slowly from 6 m to 4 m away from the mount.
#
# Still (middle frame):  blender --background --python scene_12.py
# Video (all frames):    blender --background --python scene_12.py -- video /Users/nimstay/Desktop/DEV/documentary_app/documentary-content/renders/elec/horizontal/scene_12.mp4

import bpy
import sys
import os
import math
import json
import urllib.request
import bmesh
import mathutils

# ---------- paths and timing ----------

output_folder = "/Users/nimstay/Desktop/DEV/documentary_app/documentary-content/renders/elec/horizontal"
assets_folder = "/Users/nimstay/Desktop/DEV/documentary_app/documentary-content/assets/elec/horizontal"
polyhaven_cache_folder = output_folder + "/polyhaven_cache"
still_image_path = output_folder + "/scene_12.jpg"

scene_duration_seconds = 14.96
frames_per_second = 24
total_frame_count = math.ceil(scene_duration_seconds * frames_per_second)
middle_frame_number = round(total_frame_count / 2)

# arguments after "--": nothing means still mode, "video <path>" means video mode
script_arguments = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
is_video_mode = len(script_arguments) >= 2 and script_arguments[0] == "video"

# ---------- layout (meters): the aisle runs along +y away from the camera, x = 0 is the aisle center ----------

hall_left_wall_x = -6.5
hall_right_wall_x = 6.0
hall_near_wall_y = -4.0
hall_far_wall_y = 31.0
hall_ceiling_z = 5.2

lathe_row_x = -3.4
lathe_center_y_list = [6.0, 13.0, 20.0, 27.0]

line_shaft_x = lathe_row_x
line_shaft_z = 3.8
ceiling_beam_y_list = [-2.5 + 3.5 * beam_index for beam_index in range(10)]

window_center_y_list = [8.0, 15.0, 22.0]
window_half_width = 1.1
window_sill_z = 1.0
window_head_z = 4.3

motor_mount_center = (0.0, 6.0, 0.0)

camera_height = 1.6
camera_start_y = 0.0
camera_end_y = 2.0

# the late afternoon sun shines in through the right windows, toward the left wall and a little toward the camera
sun_travel_direction = mathutils.Vector((-1.0, -0.45, -0.42)).normalized()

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

    # roughness: a multiplier below 1 makes the surface look oily or polished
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
    # sepia look: a Hue/Saturation node sits between the color and the base color input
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

def splice_color_mix(material, blend_type, mix_color, mix_amount, mask_noise_scale):
    # puts one more color layer (whitewash, stains, worn paint, dust) in front of the base color
    # mask_noise_scale 0 means the layer covers everything evenly, otherwise noise patches decide where it shows
    nodes = material.node_tree.nodes
    links = material.node_tree.links
    base_color_input = nodes["Principled BSDF"].inputs["Base Color"]

    layer_mix_node = nodes.new("ShaderNodeMixRGB")
    layer_mix_node.blend_type = blend_type
    layer_mix_node.inputs["Color2"].default_value = (mix_color[0], mix_color[1], mix_color[2], 1.0)
    if base_color_input.links:
        links.new(base_color_input.links[0].from_socket, layer_mix_node.inputs["Color1"])
    else:
        layer_mix_node.inputs["Color1"].default_value = base_color_input.default_value

    if mask_noise_scale == 0:
        layer_mix_node.inputs["Fac"].default_value = mix_amount
    else:
        texture_coordinate_node = nodes.new("ShaderNodeTexCoord")
        mask_noise_node = nodes.new("ShaderNodeTexNoise")
        mask_noise_node.inputs["Scale"].default_value = mask_noise_scale
        mask_noise_node.inputs["Detail"].default_value = 8.0
        links.new(texture_coordinate_node.outputs["Object"], mask_noise_node.inputs["Vector"])
        mask_range_node = nodes.new("ShaderNodeMapRange")
        mask_range_node.inputs["From Min"].default_value = 0.5
        mask_range_node.inputs["From Max"].default_value = 0.68
        mask_range_node.inputs["To Max"].default_value = mix_amount
        links.new(mask_noise_node.outputs["Fac"], mask_range_node.inputs["Value"])
        links.new(mask_range_node.outputs["Result"], layer_mix_node.inputs["Fac"])

    links.new(layer_mix_node.outputs["Color"], base_color_input)

def make_cracked_leather_material():
    # old brown belt leather with a network of dry cracks from a voronoi edge pattern
    material = make_material("cracked_brown_leather", (0.15, 0.075, 0.035), 0.7, 0.0)
    nodes = material.node_tree.nodes
    links = material.node_tree.links
    principled_node = nodes["Principled BSDF"]

    crack_pattern_node = nodes.new("ShaderNodeTexVoronoi")
    crack_pattern_node.feature = "DISTANCE_TO_EDGE"
    crack_pattern_node.inputs["Scale"].default_value = 45.0

    crack_sharpen_node = nodes.new("ShaderNodeMapRange")
    crack_sharpen_node.inputs["From Min"].default_value = 0.0
    crack_sharpen_node.inputs["From Max"].default_value = 0.06
    links.new(crack_pattern_node.outputs["Distance"], crack_sharpen_node.inputs["Value"])

    # the cracks are paler and drier than the leather around them
    crack_color_node = nodes.new("ShaderNodeMixRGB")
    crack_color_node.inputs["Color1"].default_value = (0.32, 0.22, 0.13, 1.0)
    crack_color_node.inputs["Color2"].default_value = (0.15, 0.075, 0.035, 1.0)
    links.new(crack_sharpen_node.outputs["Result"], crack_color_node.inputs["Fac"])
    links.new(crack_color_node.outputs["Color"], principled_node.inputs["Base Color"])

    crack_bump_node = nodes.new("ShaderNodeBump")
    crack_bump_node.inputs["Strength"].default_value = 0.6
    links.new(crack_sharpen_node.outputs["Result"], crack_bump_node.inputs["Height"])
    links.new(crack_bump_node.outputs["Normal"], principled_node.inputs["Normal"])
    return material

def make_dirty_glass_material():
    # grimy old window glass: see-through, with noise patches of dirt that make it more cloudy
    material = make_material("dirty_window_glass", (0.55, 0.5, 0.4), 0.3, 0.0)
    material.surface_render_method = "BLENDED"
    nodes = material.node_tree.nodes
    links = material.node_tree.links
    dirt_noise_node = nodes.new("ShaderNodeTexNoise")
    dirt_noise_node.inputs["Scale"].default_value = 3.0
    dirt_noise_node.inputs["Detail"].default_value = 10.0
    dirt_alpha_node = nodes.new("ShaderNodeMapRange")
    dirt_alpha_node.inputs["To Min"].default_value = 0.15
    dirt_alpha_node.inputs["To Max"].default_value = 0.55
    links.new(dirt_noise_node.outputs["Fac"], dirt_alpha_node.inputs["Value"])
    links.new(dirt_alpha_node.outputs["Result"], nodes["Principled BSDF"].inputs["Alpha"])
    return material

def make_sunbeam_material():
    # see-through glowing haze for the light shafts: brightest where the beam is seen face on, faded at the edges,
    # with slow noise so the dust haze looks uneven
    material = bpy.data.materials.new("sunbeam_dust_haze")
    material.use_nodes = True
    material.surface_render_method = "BLENDED"
    material.use_backface_culling = False
    nodes = material.node_tree.nodes
    links = material.node_tree.links
    nodes.clear()

    output_node = nodes.new("ShaderNodeOutputMaterial")
    transparent_node = nodes.new("ShaderNodeBsdfTransparent")
    glow_node = nodes.new("ShaderNodeEmission")
    glow_node.inputs["Color"].default_value = (1.0, 0.74, 0.45, 1.0)
    add_shader_node = nodes.new("ShaderNodeAddShader")

    layer_weight_node = nodes.new("ShaderNodeLayerWeight")
    layer_weight_node.inputs["Blend"].default_value = 0.5
    face_on_amount_node = nodes.new("ShaderNodeMath")
    face_on_amount_node.operation = "SUBTRACT"
    face_on_amount_node.inputs[0].default_value = 1.0
    links.new(layer_weight_node.outputs["Facing"], face_on_amount_node.inputs[1])

    texture_coordinate_node = nodes.new("ShaderNodeTexCoord")
    haze_noise_node = nodes.new("ShaderNodeTexNoise")
    haze_noise_node.inputs["Scale"].default_value = 0.8
    haze_noise_node.inputs["Detail"].default_value = 3.0
    links.new(texture_coordinate_node.outputs["Object"], haze_noise_node.inputs["Vector"])

    haze_multiply_node = nodes.new("ShaderNodeMath")
    haze_multiply_node.operation = "MULTIPLY"
    links.new(face_on_amount_node.outputs["Value"], haze_multiply_node.inputs[0])
    links.new(haze_noise_node.outputs["Fac"], haze_multiply_node.inputs[1])
    glow_strength_node = nodes.new("ShaderNodeMath")
    glow_strength_node.operation = "MULTIPLY"
    glow_strength_node.inputs[1].default_value = 0.3
    links.new(haze_multiply_node.outputs["Value"], glow_strength_node.inputs[0])
    links.new(glow_strength_node.outputs["Value"], glow_node.inputs["Strength"])

    links.new(transparent_node.outputs["BSDF"], add_shader_node.inputs[0])
    links.new(glow_node.outputs["Emission"], add_shader_node.inputs[1])
    links.new(add_shader_node.outputs["Shader"], output_node.inputs["Surface"])
    return material

def make_glow_material(name, glow_color, glow_strength):
    # a plain glowing surface, used for the bright sunlit haze seen outside the windows
    material = bpy.data.materials.new(name)
    material.use_nodes = True
    nodes = material.node_tree.nodes
    nodes.clear()
    output_node = nodes.new("ShaderNodeOutputMaterial")
    glow_node = nodes.new("ShaderNodeEmission")
    glow_node.inputs["Color"].default_value = (glow_color[0], glow_color[1], glow_color[2], 1.0)
    glow_node.inputs["Strength"].default_value = glow_strength
    material.node_tree.links.new(glow_node.outputs["Emission"], output_node.inputs["Surface"])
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

def make_lathe(name, profile_points, center, axis, segment_count, material):
    # spins a profile of (radius, position along the axis) points around an axis ("X", "Y" or "Z")
    vertices = []
    faces = []
    point_count = len(profile_points)
    for segment_index in range(segment_count):
        angle = 2 * math.pi * segment_index / segment_count
        for radius, along_axis in profile_points:
            around_u = radius * math.cos(angle)
            around_v = radius * math.sin(angle)
            if axis == "X":
                offset = (along_axis, around_u, around_v)
            elif axis == "Y":
                offset = (around_u, along_axis, around_v)
            else:
                offset = (around_u, around_v, along_axis)
            vertices.append((center[0] + offset[0], center[1] + offset[1], center[2] + offset[2]))
    for segment_index in range(segment_count):
        next_segment_index = (segment_index + 1) % segment_count
        for point_index in range(point_count - 1):
            faces.append((segment_index * point_count + point_index, segment_index * point_count + point_index + 1, next_segment_index * point_count + point_index + 1, next_segment_index * point_count + point_index))
    lathe_object = object_from_mesh_data(name, vertices, faces, material)
    smooth_by_angle(lathe_object)
    return lathe_object

def make_prism(name, outline_points, axis, start_position, end_position, offset_a, offset_b, material, bevel_width):
    # pushes a closed 2D outline along an axis, like a cast iron part cut from a pattern
    # axis "Y": the outline is (x, z); axis "X": the outline is (y, z)
    vertices = []
    for axis_position in (start_position, end_position):
        for outline_a, outline_b in outline_points:
            if axis == "Y":
                vertices.append((outline_a + offset_a, axis_position, outline_b + offset_b))
            else:
                vertices.append((axis_position, outline_a + offset_a, outline_b + offset_b))
    point_count = len(outline_points)
    faces = []
    for point_index in range(point_count):
        next_point_index = (point_index + 1) % point_count
        faces.append((point_index, next_point_index, point_count + next_point_index, point_count + point_index))
    faces.append(tuple(range(point_count)))
    faces.append(tuple(range(point_count, 2 * point_count)))
    prism_object = object_from_mesh_data(name, vertices, faces, material)
    if bevel_width > 0:
        add_bevel(prism_object, bevel_width)
    return prism_object

def make_torus(name, location, rotation, major_radius, minor_radius, material):
    bpy.ops.mesh.primitive_torus_add(major_radius=major_radius, minor_radius=minor_radius, major_segments=32, minor_segments=10, location=location, rotation=rotation)
    ring = bpy.context.object
    ring.name = name
    ring.data.materials.append(material)
    smooth_by_angle(ring)
    return ring

def make_gear(name, center, radius, tooth_count, thickness, material):
    # a spur gear turning around the y axis, with square-ish teeth and a raised hub
    tooth_depth = radius * 0.12
    tooth_step_angle = 2 * math.pi / tooth_count
    gear_outline = []
    for tooth_index in range(tooth_count):
        tooth_start_angle = tooth_index * tooth_step_angle
        for fraction_of_step, point_radius in ((0.0, radius), (0.2, radius + tooth_depth), (0.5, radius + tooth_depth), (0.7, radius)):
            point_angle = tooth_start_angle + fraction_of_step * tooth_step_angle
            gear_outline.append((point_radius * math.cos(point_angle), point_radius * math.sin(point_angle)))
    make_prism(name, gear_outline, "Y", center[1] - thickness / 2, center[1] + thickness / 2, center[0], center[2], material, 0.003)
    hub_radius = radius * 0.3
    hub_profile = [(0.02, -thickness), (hub_radius, -thickness), (hub_radius, thickness), (0.02, thickness), (0.02, -thickness)]
    make_lathe(name + "_hub", hub_profile, center, "Y", 24, material)

def make_handwheel(name, center, axis, radius, material):
    # a cast handwheel: round rim, 3 spokes, a hub and a little crank knob; axis "X" or "Y"
    rim_rotation = (0, math.pi / 2, 0) if axis == "X" else (math.pi / 2, 0, 0)
    make_torus(name + "_rim", center, rim_rotation, radius, radius * 0.12, material)
    for spoke_index in range(3):
        spoke_angle = 2 * math.pi * spoke_index / 3 + 0.5
        if axis == "X":
            rim_point = (center[0], center[1] + radius * math.cos(spoke_angle), center[2] + radius * math.sin(spoke_angle))
        else:
            rim_point = (center[0] + radius * math.cos(spoke_angle), center[1], center[2] + radius * math.sin(spoke_angle))
        make_rod_between(name + "_spoke", center, rim_point, radius * 0.07, material, 8)
    if axis == "X":
        make_rod_between(name + "_hub", (center[0] - 0.03, center[1], center[2]), (center[0] + 0.03, center[1], center[2]), radius * 0.2, material)
        knob_base = (center[0], center[1] + radius * math.cos(0.5), center[2] + radius * math.sin(0.5))
        knob_tip = (knob_base[0] + 0.07, knob_base[1], knob_base[2])
    else:
        make_rod_between(name + "_hub", (center[0], center[1] - 0.03, center[2]), (center[0], center[1] + 0.03, center[2]), radius * 0.2, material)
        knob_base = (center[0] + radius * math.cos(0.5), center[1], center[2] + radius * math.sin(0.5))
        knob_tip = (knob_base[0], knob_base[1] + 0.07, knob_base[2])
    make_rod_between(name + "_knob", knob_base, knob_tip, 0.012, material, 12)

def arc_points(center_a, center_b, radius, start_angle, end_angle, step_count):
    # points along a circle arc in a 2D outline
    points = []
    for step_index in range(step_count + 1):
        angle = start_angle + (end_angle - start_angle) * step_index / step_count
        points.append((center_a + radius * math.cos(angle), center_b + radius * math.sin(angle)))
    return points

def make_slack_belt(name, belt_y, top_x, top_z, top_radius, bottom_x, bottom_z, bottom_radius, side_bulge, belt_width, material):
    # a closed flat leather belt hanging loose: it lies over the top of the shaft pulley and sags in a loop near the lathe,
    # the two straps bow outward because there is no tension on them; the belt lies in the x-z plane, its width runs along y
    belt_path = []
    for step_index in range(13):
        angle = math.pi * step_index / 12
        belt_path.append((top_x + top_radius * math.cos(angle), top_z + top_radius * math.sin(angle)))
    for step_index in range(1, 12):
        fraction = step_index / 12
        strap_x = (top_x - top_radius) + ((bottom_x - bottom_radius) - (top_x - top_radius)) * fraction - side_bulge * math.sin(math.pi * fraction)
        belt_path.append((strap_x, top_z + (bottom_z - top_z) * fraction))
    for step_index in range(13):
        angle = math.pi + math.pi * step_index / 12
        belt_path.append((bottom_x + bottom_radius * math.cos(angle), bottom_z + bottom_radius * math.sin(angle)))
    for step_index in range(1, 12):
        fraction = step_index / 12
        strap_x = (bottom_x + bottom_radius) + ((top_x + top_radius) - (bottom_x + bottom_radius)) * fraction + side_bulge * 0.6 * math.sin(math.pi * fraction)
        belt_path.append((strap_x, bottom_z + (top_z - bottom_z) * fraction))

    vertices = []
    for path_x, path_z in belt_path:
        vertices.append((path_x, belt_y - belt_width / 2, path_z))
        vertices.append((path_x, belt_y + belt_width / 2, path_z))
    faces = []
    path_point_count = len(belt_path)
    for path_index in range(path_point_count):
        next_path_index = (path_index + 1) % path_point_count
        faces.append((2 * path_index, 2 * next_path_index, 2 * next_path_index + 1, 2 * path_index + 1))
    belt = object_from_mesh_data(name, vertices, faces, material)
    belt.modifiers.new("leather_thickness", "SOLIDIFY").thickness = 0.007
    smooth_by_angle(belt)
    return belt

def make_hex_nut_with_washer(name, location, iron_material):
    # a floor anchor: washer, hex nut and the stub of the bolt poking out
    washer_profile = [(0.014, 0.0), (0.038, 0.0), (0.038, 0.006), (0.014, 0.006), (0.014, 0.0)]
    make_lathe(name + "_washer", washer_profile, location, "Z", 24, iron_material)
    bpy.ops.mesh.primitive_cylinder_add(vertices=6, radius=0.028, depth=0.024, location=(location[0], location[1], location[2] + 0.018))
    hex_nut = bpy.context.object
    hex_nut.name = name + "_hex_nut"
    hex_nut.data.materials.append(iron_material)
    add_bevel(hex_nut, 0.003)
    make_rod_between(name + "_bolt_stub", (location[0], location[1], location[2] + 0.02), (location[0], location[1], location[2] + 0.05), 0.012, iron_material, 12)

# ---------- start from an empty scene ----------

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene

# ---------- materials ----------

# oily dark floor planks from Poly Haven, darkened and made a little glossy, with darker oil stains
floor_planks_material = make_textured_material("oily_dark_floor_planks", (0.12, 0.08, 0.05), 0.6, 0.0, ["dark_wooden_planks", "wood_floor", "wooden_floor", "old_planks", "weathered_planks", "planks"], 0.5, (0.32, 0.25, 0.19, 1.0), 1.0, 0.55)
splice_color_mix(floor_planks_material, "MULTIPLY", (0.25, 0.2, 0.16), 0.9, 0.6)

# whitewashed brick walls with stains: Poly Haven brick, washed over with lime white, then grimy patches
whitewashed_brick_material = make_textured_material("whitewashed_brick", (0.7, 0.66, 0.58), 0.85, 0.0, ["whitewashed_brick", "painted_brick", "white_bricks", "brick_wall", "brick"], 0.35, (1.0, 1.0, 1.0, 1.0), 0.0, 1.0)
splice_color_mix(whitewashed_brick_material, "MIX", (0.72, 0.68, 0.6), 0.55, 0)
splice_color_mix(whitewashed_brick_material, "MULTIPLY", (0.45, 0.38, 0.3), 0.85, 0.35)

# dusty dark-green painted iron with worn edges: Poly Haven painted metal tinted green, bare iron patches and a dust layer
painted_green_iron_material = make_textured_material("dusty_green_painted_iron", (0.08, 0.13, 0.09), 0.6, 0.0, ["green_metal_rust", "painted_metal", "metal_plate", "rusty_metal"], 2.0, (0.13, 0.2, 0.14, 1.0), 1.0, 1.0)
splice_color_mix(painted_green_iron_material, "MIX", (0.07, 0.065, 0.06), 0.85, 9.0)
splice_color_mix(painted_green_iron_material, "MIX", (0.36, 0.32, 0.26), 0.35, 3.0)

# dark cast iron for the line shaft, hangers and the motor mount
cast_iron_material = make_textured_material("dark_cast_iron", (0.06, 0.055, 0.05), 0.55, 0.6, ["rusty_metal", "metal_plate"], 1.5, (0.14, 0.13, 0.12, 1.0), 1.0, 0.9)
splice_color_mix(cast_iron_material, "MIX", (0.3, 0.27, 0.22), 0.3, 3.0)

# bright worn steel on spindles, screws, handwheels and tool parts
machined_steel_material = make_material("machined_steel", (0.42, 0.4, 0.37), 0.35, 1.0)
apply_procedural_variation(machined_steel_material)

# timber for the roof beams and the planked ceiling
old_timber_material = make_material("old_timber_beams", (0.13, 0.09, 0.06), 0.8, 0.0)
apply_procedural_variation(old_timber_material)
ceiling_planks_material = make_textured_material("ceiling_planks", (0.15, 0.11, 0.07), 0.8, 0.0, ["wooden_planks", "wood_planks", "old_planks", "planks"], 0.5, (0.45, 0.38, 0.3, 1.0), 1.0, 1.0)

# dark painted window frames and a stone sill
window_frame_material = make_material("dark_painted_window_frame", (0.07, 0.065, 0.055), 0.7, 0.0)
apply_procedural_variation(window_frame_material)
stone_sill_material = make_material("limestone_sill", (0.45, 0.42, 0.37), 0.85, 0.0)
apply_procedural_variation(stone_sill_material)

slack_leather_material = make_cracked_leather_material()
dirty_glass_material = make_dirty_glass_material()
sunbeam_material = make_sunbeam_material()
sunlit_outside_haze_material = make_glow_material("sunlit_outside_haze", (1.0, 0.8, 0.56), 2.2)

dust_mote_material = make_material("dust_mote", (0.9, 0.8, 0.65), 0.8, 0.0)
dust_mote_material.node_tree.nodes["Principled BSDF"].inputs["Emission Color"].default_value = (1.0, 0.85, 0.65, 1.0)
dust_mote_material.node_tree.nodes["Principled BSDF"].inputs["Emission Strength"].default_value = 0.4

# ---------- the hall: floor, walls, ceiling and roof beams ----------

hall_center_x = (hall_left_wall_x + hall_right_wall_x) / 2
hall_center_y = (hall_near_wall_y + hall_far_wall_y) / 2
hall_width = hall_right_wall_x - hall_left_wall_x
hall_length = hall_far_wall_y - hall_near_wall_y

make_box("floor_planks", (hall_center_x, hall_center_y, -0.05), (hall_width, hall_length, 0.1), floor_planks_material, 0.002)
make_box("wall_left_brick", (hall_left_wall_x - 0.2, hall_center_y, hall_ceiling_z / 2), (0.4, hall_length + 0.8, hall_ceiling_z), whitewashed_brick_material)
make_box("wall_far_brick", (hall_center_x, hall_far_wall_y + 0.2, hall_ceiling_z / 2), (hall_width + 0.9, 0.4, hall_ceiling_z), whitewashed_brick_material)
make_box("wall_near_brick", (hall_center_x, hall_near_wall_y - 0.2, hall_ceiling_z / 2), (hall_width + 0.9, 0.4, hall_ceiling_z), whitewashed_brick_material)

# the right wall is built in pieces around the 3 window openings
right_wall_center_x = hall_right_wall_x + 0.225
make_box("wall_right_brick_below_sills", (right_wall_center_x, hall_center_y, window_sill_z / 2), (0.45, hall_length, window_sill_z), whitewashed_brick_material)
make_box("wall_right_brick_above_windows", (right_wall_center_x, hall_center_y, (window_head_z + hall_ceiling_z) / 2), (0.45, hall_length, hall_ceiling_z - window_head_z), whitewashed_brick_material)
pier_edges_y = [hall_near_wall_y]
for window_center_y in window_center_y_list:
    pier_edges_y.append(window_center_y - window_half_width)
    pier_edges_y.append(window_center_y + window_half_width)
pier_edges_y.append(hall_far_wall_y)
for pier_index in range(0, len(pier_edges_y), 2):
    pier_start_y = pier_edges_y[pier_index]
    pier_end_y = pier_edges_y[pier_index + 1]
    make_box("wall_right_brick_pier", (right_wall_center_x, (pier_start_y + pier_end_y) / 2, (window_sill_z + window_head_z) / 2), (0.45, pier_end_y - pier_start_y, window_head_z - window_sill_z), whitewashed_brick_material)

# planked ceiling and heavy timber beams across the hall
make_box("ceiling_planks", (hall_center_x, hall_center_y, hall_ceiling_z + 0.1), (hall_width + 0.9, hall_length + 0.8, 0.2), ceiling_planks_material, 0.002)
for beam_y in ceiling_beam_y_list:
    make_box("roof_timber_beam", (hall_center_x, beam_y, hall_ceiling_z - 0.15), (hall_width, 0.22, 0.3), old_timber_material, 0.015)

# ---------- 3 tall multi-pane windows on the right wall ----------

def build_window(window_center_y):
    window_height = window_head_z - window_sill_z
    window_middle_z = (window_sill_z + window_head_z) / 2
    frame_x = hall_right_wall_x + 0.2

    # dirty glass: it does not block the sun, so the beams come through
    window_glass = make_box("window_glass", (frame_x + 0.02, window_center_y, window_middle_z), (0.01, 2 * window_half_width, window_height), dirty_glass_material, 0.0005)
    window_glass.visible_shadow = False

    # outer frame
    make_box("window_frame_bottom", (frame_x, window_center_y, window_sill_z + 0.05), (0.12, 2 * window_half_width, 0.1), window_frame_material)
    make_box("window_frame_top", (frame_x, window_center_y, window_head_z - 0.05), (0.12, 2 * window_half_width, 0.1), window_frame_material)
    make_box("window_frame_side", (frame_x, window_center_y - window_half_width + 0.05, window_middle_z), (0.12, 0.1, window_height), window_frame_material)
    make_box("window_frame_side", (frame_x, window_center_y + window_half_width - 0.05, window_middle_z), (0.12, 0.1, window_height), window_frame_material)

    # muntins split the window into 4 columns and 7 rows of small panes
    for column_index in range(1, 4):
        muntin_y = window_center_y - window_half_width + column_index * 2 * window_half_width / 4
        make_box("window_muntin_vertical", (frame_x, muntin_y, window_middle_z), (0.05, 0.035, window_height), window_frame_material, 0.004)
    for row_index in range(1, 7):
        muntin_z = window_sill_z + row_index * window_height / 7
        make_box("window_muntin_horizontal", (frame_x, window_center_y, muntin_z), (0.05, 2 * window_half_width, 0.035), window_frame_material, 0.004)

    # stone sill on the inside
    make_box("window_sill_stone", (hall_right_wall_x - 0.07, window_center_y, window_sill_z - 0.03), (0.16, 2 * window_half_width + 0.2, 0.06), stone_sill_material)

for window_center_y in window_center_y_list:
    build_window(window_center_y)

# bright sunlit haze seen through the dirty glass, it does not block the sun
outside_haze_plane = make_box("sunlit_outside_haze", (hall_right_wall_x + 4.0, hall_center_y, 3.0), (0.05, hall_length + 20, 14.0), sunlit_outside_haze_material, 0.0005)
outside_haze_plane.visible_shadow = False

# ---------- the line shaft along the ceiling, with hangers and pulleys ----------

make_rod_between("line_shaft", (line_shaft_x, hall_near_wall_y + 0.1, line_shaft_z), (line_shaft_x, hall_far_wall_y - 0.1, line_shaft_z), 0.045, cast_iron_material, 20)

def build_shaft_hanger(beam_y):
    # a cast drop hanger: a plate bolted under the roof beam, two arms and a bearing that holds the shaft
    make_box("shaft_hanger_ceiling_plate", (line_shaft_x, beam_y, hall_ceiling_z - 0.32), (0.5, 0.18, 0.04), cast_iron_material)
    make_bar_between("shaft_hanger_arm", (line_shaft_x - 0.22, beam_y, hall_ceiling_z - 0.33), (line_shaft_x - 0.05, beam_y, line_shaft_z + 0.06), 0.05, 0.12, cast_iron_material)
    make_bar_between("shaft_hanger_arm", (line_shaft_x + 0.22, beam_y, hall_ceiling_z - 0.33), (line_shaft_x + 0.05, beam_y, line_shaft_z + 0.06), 0.05, 0.12, cast_iron_material)
    bearing_profile = [(0.046, -0.1), (0.085, -0.1), (0.095, -0.06), (0.095, 0.06), (0.085, 0.1), (0.046, 0.1), (0.046, -0.1)]
    make_lathe("shaft_hanger_bearing", bearing_profile, (line_shaft_x, beam_y, line_shaft_z), "Y", 24, cast_iron_material)
    make_rod_between("shaft_hanger_oil_cup", (line_shaft_x, beam_y, line_shaft_z + 0.09), (line_shaft_x, beam_y, line_shaft_z + 0.16), 0.018, machined_steel_material, 12)

for beam_y in ceiling_beam_y_list:
    if hall_near_wall_y < beam_y < hall_far_wall_y:
        build_shaft_hanger(beam_y)

def build_shaft_pulley(pulley_y):
    # a crowned iron pulley with a solid web and a hub, plus set collars on both sides
    pulley_profile = [(0.046, -0.08), (0.08, -0.08), (0.08, -0.015), (0.27, -0.015), (0.27, -0.07), (0.3, -0.07), (0.306, 0.0), (0.3, 0.07), (0.27, 0.07), (0.27, 0.015), (0.08, 0.015), (0.08, 0.08), (0.046, 0.08), (0.046, -0.08)]
    make_lathe("line_shaft_pulley", pulley_profile, (line_shaft_x, pulley_y, line_shaft_z), "Y", 40, cast_iron_material)
    for collar_offset_y in (-0.11, 0.11):
        collar_profile = [(0.046, -0.02), (0.07, -0.02), (0.07, 0.02), (0.046, 0.02), (0.046, -0.02)]
        make_lathe("line_shaft_collar", collar_profile, (line_shaft_x, pulley_y + collar_offset_y, line_shaft_z), "Y", 20, cast_iron_material)

# ---------- 4 lathes on the left side, facing the aisle (+x side is the operator side) ----------

cast_leg_outline = [(-0.42, 0.0), (-0.27, 0.0), (-0.2, 0.22), (-0.1, 0.32), (0.0, 0.35), (0.1, 0.32), (0.2, 0.22), (0.27, 0.0), (0.42, 0.0), (0.42, 0.07), (0.3, 0.12), (0.24, 0.82), (0.3, 0.86), (-0.3, 0.86), (-0.24, 0.82), (-0.3, 0.12), (-0.42, 0.07)]
chip_pan_outline = [(-0.4, 0.0), (0.4, 0.0), (0.4, 0.08), (0.37, 0.08), (0.37, 0.02), (-0.37, 0.02), (-0.37, 0.08), (-0.4, 0.08)]
bed_way_outline = [(-0.05, 0.0), (0.05, 0.0), (0.05, 0.12), (0.0, 0.16), (-0.05, 0.12)]
step_cone_profile = [(0.03, -0.2), (0.11, -0.2), (0.11, -0.07), (0.14, -0.07), (0.14, 0.07), (0.17, 0.07), (0.17, 0.2), (0.03, 0.2), (0.03, -0.2)]
chuck_profile = [(0.03, 0.0), (0.15, 0.0), (0.16, 0.02), (0.16, 0.09), (0.15, 0.11), (0.03, 0.11), (0.03, 0.0)]
lathe_spindle_z = 1.3

def build_lathe(lathe_number, center_x, center_y):
    name_prefix = "lathe_" + str(lathe_number) + "_"
    headstock_y = center_y - 1.1
    iron = painted_green_iron_material
    steel = machined_steel_material

    # heavy cast pedestal legs at both ends and a chip pan slung between them
    for leg_y in (center_y - 1.2, center_y + 1.2):
        make_prism(name_prefix + "cast_leg", cast_leg_outline, "Y", leg_y - 0.08, leg_y + 0.08, center_x, 0.0, iron, 0.012)
    make_prism(name_prefix + "chip_pan", chip_pan_outline, "Y", center_y - 1.12, center_y + 1.12, center_x, 0.35, iron, 0.004)

    # the bed: two V-topped ways 3 m long joined by cross girts
    for way_offset_x in (-0.14, 0.14):
        make_prism(name_prefix + "bed_way", bed_way_outline, "Y", center_y - 1.5, center_y + 1.5, center_x + way_offset_x, 0.86, iron, 0.006)
    for girt_index in range(6):
        make_box(name_prefix + "bed_girt", (center_x, center_y - 1.25 + girt_index * 0.5, 0.92), (0.24, 0.07, 0.1), iron)

    # headstock: base, two bearing uprights, spindle, step cone pulley, bull gear and back gear
    make_box(name_prefix + "headstock_base", (center_x, headstock_y, 1.06), (0.42, 0.8, 0.08), iron, 0.012)
    bearing_outline = [(-0.18, 1.1), (0.18, 1.1), (0.11, 1.26)] + arc_points(0.0, lathe_spindle_z, 0.09, -0.4, math.pi + 0.4, 12) + [(-0.11, 1.26)]
    for bearing_y in (headstock_y - 0.3, headstock_y + 0.3):
        make_prism(name_prefix + "headstock_bearing", bearing_outline, "Y", bearing_y - 0.05, bearing_y + 0.05, center_x, 0.0, iron, 0.008)
        make_rod_between(name_prefix + "bearing_oil_cup", (center_x, bearing_y, 1.38), (center_x, bearing_y, 1.45), 0.015, steel, 12)
        make_box(name_prefix + "back_gear_bracket", (center_x - 0.19, bearing_y, lathe_spindle_z), (0.14, 0.06, 0.06), iron)
    make_rod_between(name_prefix + "spindle", (center_x, headstock_y - 0.48, lathe_spindle_z), (center_x, headstock_y + 0.45, lathe_spindle_z), 0.035, steel)
    make_lathe(name_prefix + "step_cone_pulley", step_cone_profile, (center_x, headstock_y, lathe_spindle_z), "Y", 40, iron)
    make_gear(name_prefix + "bull_gear", (center_x, headstock_y + 0.225, lathe_spindle_z), 0.16, 44, 0.04, iron)
    make_gear(name_prefix + "back_gear_pinion", (center_x - 0.25, headstock_y + 0.225, lathe_spindle_z), 0.065, 16, 0.045, steel)
    make_rod_between(name_prefix + "back_gear_shaft", (center_x - 0.25, headstock_y - 0.33, lathe_spindle_z), (center_x - 0.25, headstock_y + 0.33, lathe_spindle_z), 0.022, steel)

    # chuck with 3 jaws on the spindle nose
    chuck_start_y = headstock_y + 0.4
    make_lathe(name_prefix + "chuck", chuck_profile, (center_x, chuck_start_y, lathe_spindle_z), "Y", 32, steel)
    for jaw_angle in (math.radians(90), math.radians(210), math.radians(330)):
        chuck_jaw = make_box(name_prefix + "chuck_jaw", (center_x + 0.08 * math.cos(jaw_angle), chuck_start_y + 0.135, lathe_spindle_z + 0.08 * math.sin(jaw_angle)), (0.07, 0.05, 0.035), steel, 0.004)
        chuck_jaw.rotation_euler = (0, -jaw_angle, 0)

    # change gears at the near end: spindle gear, idler gear and lead screw gear on a banjo plate
    change_gear_y = center_y - 1.52
    make_gear(name_prefix + "change_gear_spindle", (center_x, change_gear_y, lathe_spindle_z), 0.1, 30, 0.03, iron)
    make_gear(name_prefix + "change_gear_idler", (center_x + 0.1, change_gear_y, 1.08), 0.1, 30, 0.03, iron)
    make_gear(name_prefix + "change_gear_lead_screw", (center_x + 0.25, change_gear_y, 0.82), 0.16, 46, 0.03, iron)
    make_bar_between(name_prefix + "change_gear_banjo", (center_x, change_gear_y + 0.03, lathe_spindle_z), (center_x + 0.25, change_gear_y + 0.03, 0.82), 0.08, 0.02, iron)

    # lead screw along the front of the bed
    make_rod_between(name_prefix + "lead_screw", (center_x + 0.25, change_gear_y, 0.82), (center_x + 0.25, center_y + 1.45, 0.82), 0.018, steel)

    # carriage: saddle, apron with handwheel, cross slide with feed screw, compound rest, tool post and tool bit
    carriage_y = center_y + 0.15
    make_box(name_prefix + "carriage_saddle", (center_x, carriage_y, 1.05), (0.52, 0.32, 0.06), iron)
    make_box(name_prefix + "carriage_apron", (center_x + 0.25, carriage_y, 0.88), (0.05, 0.42, 0.3), iron)
    make_handwheel(name_prefix + "apron_handwheel", (center_x + 0.32, carriage_y - 0.08, 0.9), "X", 0.1, steel)
    make_box(name_prefix + "cross_slide", (center_x, carriage_y, 1.105), (0.4, 0.17, 0.05), iron)
    make_rod_between(name_prefix + "cross_feed_screw", (center_x + 0.2, carriage_y, 1.105), (center_x + 0.36, carriage_y, 1.105), 0.012, steel, 12)
    make_handwheel(name_prefix + "cross_feed_handwheel", (center_x + 0.37, carriage_y, 1.105), "X", 0.06, steel)
    make_box(name_prefix + "compound_rest", (center_x, carriage_y, 1.155), (0.22, 0.13, 0.05), iron)
    make_rod_between(name_prefix + "tool_post", (center_x + 0.04, carriage_y, 1.18), (center_x + 0.04, carriage_y, 1.3), 0.025, steel)
    make_box(name_prefix + "tool_bit", (center_x + 0.02, carriage_y, 1.27), (0.12, 0.02, 0.02), steel, 0.003)

    # T-shaped tool rest clamped to the bed
    tool_rest_y = center_y + 0.6
    make_box(name_prefix + "tool_rest_base", (center_x + 0.05, tool_rest_y, 1.05), (0.34, 0.12, 0.06), iron)
    make_rod_between(name_prefix + "tool_rest_post", (center_x + 0.12, tool_rest_y, 1.08), (center_x + 0.12, tool_rest_y, 1.26), 0.025, iron)
    make_box(name_prefix + "tool_rest_bar", (center_x + 0.1, tool_rest_y, 1.275), (0.03, 0.3, 0.03), iron, 0.006)

    # tailstock: body, quill, dead center and handwheel
    tailstock_y = center_y + 1.15
    tailstock_outline = [(-0.17, 1.02), (0.17, 1.02), (0.12, 1.22)] + arc_points(0.0, lathe_spindle_z, 0.07, -0.3, math.pi + 0.3, 10) + [(-0.12, 1.22)]
    make_prism(name_prefix + "tailstock_body", tailstock_outline, "Y", tailstock_y - 0.17, tailstock_y + 0.17, center_x, 0.0, iron, 0.01)
    make_rod_between(name_prefix + "tailstock_quill", (center_x, tailstock_y - 0.35, lathe_spindle_z), (center_x, tailstock_y + 0.2, lathe_spindle_z), 0.035, steel)
    make_lathe(name_prefix + "tailstock_dead_center", [(0.0, 0.0), (0.032, 0.06), (0.0, 0.06)], (center_x, tailstock_y - 0.41, lathe_spindle_z), "Y", 20, steel)
    make_handwheel(name_prefix + "tailstock_handwheel", (center_x, tailstock_y + 0.25, lathe_spindle_z), "Y", 0.11, steel)

    # the pulley above this lathe on the line shaft and the slack leather belt hanging off the step cone
    build_shaft_pulley(headstock_y)
    make_slack_belt(name_prefix + "slack_leather_belt", headstock_y, line_shaft_x, line_shaft_z, 0.312, center_x + 0.36, 1.2, 0.12, 0.08, 0.09, slack_leather_material)

for lathe_index, lathe_center_y in enumerate(lathe_center_y_list):
    build_lathe(lathe_index + 1, lathe_row_x, lathe_center_y)

# ---------- the empty iron motor mount in the aisle (1 m long, along y) ----------

mount_x, mount_y, mount_z = motor_mount_center

# base plate with chamfered top edges
mount_base_outline = [(-0.34, 0.0), (0.34, 0.0), (0.34, 0.03), (0.3, 0.06), (-0.3, 0.06), (-0.34, 0.03)]
make_prism("motor_mount_base_plate", mount_base_outline, "Y", mount_y - 0.5, mount_y + 0.5, mount_x, mount_z, cast_iron_material, 0.005)

# two raised rails with 2 bolt holes each (4 holes for the missing motor)
mount_rail_outline = [(-0.05, 0.0), (0.05, 0.0), (0.05, 0.02), (0.03, 0.04), (0.03, 0.1), (0.045, 0.1), (0.045, 0.14), (-0.045, 0.14), (-0.045, 0.1), (-0.03, 0.1), (-0.03, 0.04), (-0.05, 0.02)]
for rail_offset_x in (-0.16, 0.16):
    mount_rail = make_prism("motor_mount_raised_rail", mount_rail_outline, "Y", mount_y - 0.45, mount_y + 0.45, mount_x + rail_offset_x, mount_z + 0.06, cast_iron_material, 0.0)
    for hole_offset_y in (-0.25, 0.25):
        bpy.ops.mesh.primitive_cylinder_add(vertices=24, radius=0.018, depth=0.3, location=(mount_x + rail_offset_x, mount_y + hole_offset_y, mount_z + 0.15))
        bolt_hole_cutter = bpy.context.object
        bolt_hole_cutter.name = "motor_mount_bolt_hole_cutter"
        bolt_hole_cutter.hide_render = True
        bolt_hole_cutter.display_type = "WIRE"
        bolt_hole_modifier = mount_rail.modifiers.new("bolt_hole", "BOOLEAN")
        bolt_hole_modifier.object = bolt_hole_cutter
        bolt_hole_modifier.operation = "DIFFERENCE"
    add_bevel(mount_rail, 0.004)

# cross ribs tie the two rails together
for rib_offset_y in (-0.4, 0.4):
    make_box("motor_mount_cross_rib", (mount_x, mount_y + rib_offset_y, mount_z + 0.09), (0.28, 0.05, 0.06), cast_iron_material, 0.006)

# 4 anchor bolts hold the plate down to the floor planks
for anchor_offset_x in (-0.27, 0.27):
    for anchor_offset_y in (-0.42, 0.42):
        make_hex_nut_with_washer("motor_mount_floor_anchor", (mount_x + anchor_offset_x, mount_y + anchor_offset_y, mount_z + 0.06), cast_iron_material)

# ---------- sunbeams through the windows, with dust motes drifting inside them ----------

bpy.ops.mesh.primitive_ico_sphere_add(radius=1.0, subdivisions=2, location=(0.0, 0.0, -30.0))
dust_mote_template = bpy.context.object
dust_mote_template.name = "dust_mote_template"
dust_mote_template.data.materials.append(dust_mote_material)

def build_sunbeam(window_center_y):
    # a closed light shaft from the window opening down to the sunlit patch on the floor, following the sun direction
    window_corners = [
        mathutils.Vector((hall_right_wall_x, window_center_y - window_half_width, window_sill_z)),
        mathutils.Vector((hall_right_wall_x, window_center_y + window_half_width, window_sill_z)),
        mathutils.Vector((hall_right_wall_x, window_center_y + window_half_width, window_head_z)),
        mathutils.Vector((hall_right_wall_x, window_center_y - window_half_width, window_head_z)),
    ]
    floor_corners = []
    for window_corner in window_corners:
        travel_distance = (window_corner.z - 0.01) / -sun_travel_direction.z
        floor_corners.append(window_corner + sun_travel_direction * travel_distance)
    vertices = [tuple(corner) for corner in window_corners + floor_corners]
    faces = [(0, 1, 2, 3), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
    sunbeam = object_from_mesh_data("sunbeam_haze", vertices, faces, sunbeam_material)
    sunbeam.visible_shadow = False

    # dust motes float slowly inside the beam: a tiny upward drift and gentle random wandering, no gravity
    dust_particle_modifier = sunbeam.modifiers.new("dust_motes", "PARTICLE_SYSTEM")
    dust_settings = dust_particle_modifier.particle_system.settings
    dust_settings.count = 700
    dust_settings.frame_start = 1
    dust_settings.frame_end = 2
    dust_settings.lifetime = total_frame_count + 50
    dust_settings.emit_from = "VOLUME"
    dust_settings.normal_factor = 0.0
    dust_settings.object_align_factor = (0.0, 0.0, 0.01)
    dust_settings.factor_random = 0.01
    dust_settings.brownian_factor = 0.02
    dust_settings.effector_weights.gravity = 0.0
    dust_settings.render_type = "OBJECT"
    dust_settings.instance_object = dust_mote_template
    dust_settings.particle_size = 0.003
    dust_settings.size_random = 0.6

for window_center_y in window_center_y_list:
    build_sunbeam(window_center_y)

# ---------- sepia look: every surface material gets a low saturation ----------

for material in bpy.data.materials:
    if material.use_nodes and material.node_tree.nodes.get("Principled BSDF") is not None:
        lower_material_saturation(material, 0.3)

# ---------- world: a dim warm color ----------

world = bpy.data.worlds.new("dim_warm_factory_air")
scene.world = world
world.use_nodes = True
world.node_tree.nodes["Background"].inputs["Color"].default_value = (0.045, 0.035, 0.024, 1.0)
world.node_tree.nodes["Background"].inputs["Strength"].default_value = 1.0

# ---------- lights: low warm sun through the right windows plus soft warm fill ----------

sun_data = bpy.data.lights.new("late_afternoon_sun", "SUN")
sun_data.color = (1.0, 0.66, 0.36)
sun_data.energy = 6.0
sun_data.angle = math.radians(1.0)
late_afternoon_sun = bpy.data.objects.new("late_afternoon_sun", sun_data)
late_afternoon_sun.rotation_euler = sun_travel_direction.to_track_quat("-Z", "Y").to_euler()
scene.collection.objects.link(late_afternoon_sun)

# soft skylight spilling in from each window
for window_center_y in window_center_y_list:
    window_fill_data = bpy.data.lights.new("window_skylight_fill", "AREA")
    window_fill_data.shape = "RECTANGLE"
    window_fill_data.size = 2 * window_half_width
    window_fill_data.size_y = window_head_z - window_sill_z
    window_fill_data.color = (1.0, 0.76, 0.5)
    window_fill_data.energy = 120
    window_fill = bpy.data.objects.new("window_skylight_fill", window_fill_data)
    window_fill.location = (hall_right_wall_x - 0.3, window_center_y, (window_sill_z + window_head_z) / 2)
    window_fill.rotation_euler = mathutils.Vector((-1.0, 0.0, -0.2)).to_track_quat("-Z", "Y").to_euler()
    scene.collection.objects.link(window_fill)

# very soft warm bounce light from the ceiling so the shadows are not pure black
bounce_fill_data = bpy.data.lights.new("warm_ceiling_bounce_fill", "AREA")
bounce_fill_data.size = 10.0
bounce_fill_data.color = (1.0, 0.8, 0.6)
bounce_fill_data.energy = 250
bounce_fill = bpy.data.objects.new("warm_ceiling_bounce_fill", bounce_fill_data)
bounce_fill.location = (0.0, 13.0, hall_ceiling_z - 0.6)
scene.collection.objects.link(bounce_fill)

# ---------- camera: 1.6 m high at the start of the aisle, 35 mm lens, pushes in from 6 m to 4 m from the mount ----------

# the camera aims a little above the mount so the line shaft and lathes are in frame too, the focus stays on the mount
camera_aim_point = bpy.data.objects.new("camera_aim_point", None)
camera_aim_point.location = (mount_x, mount_y, 0.9)
scene.collection.objects.link(camera_aim_point)
mount_focus_point = bpy.data.objects.new("motor_mount_focus_point", None)
mount_focus_point.location = (mount_x, mount_y, 0.12)
scene.collection.objects.link(mount_focus_point)

camera_data = bpy.data.cameras.new("aisle_push_in_camera")
camera_data.lens = 35
camera_data.dof.use_dof = True
camera_data.dof.focus_object = mount_focus_point
camera_data.dof.aperture_fstop = 2.8
camera = bpy.data.objects.new("aisle_push_in_camera", camera_data)
scene.collection.objects.link(camera)
scene.camera = camera

aim_constraint = camera.constraints.new("TRACK_TO")
aim_constraint.target = camera_aim_point
aim_constraint.track_axis = "TRACK_NEGATIVE_Z"
aim_constraint.up_axis = "UP_Y"

camera.location = (mount_x, camera_start_y, camera_height)
camera.keyframe_insert("location", frame=1)
camera.location = (mount_x, camera_end_y, camera_height)
camera.keyframe_insert("location", frame=total_frame_count)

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
    # step through every frame up to the middle one so the dust particles are simulated correctly
    for frame_number in range(1, middle_frame_number + 1):
        scene.frame_set(frame_number)
    scene.render.image_settings.media_type = "IMAGE"
    scene.render.image_settings.file_format = "JPEG"
    scene.render.image_settings.quality = 92
    scene.render.filepath = still_image_path
    bpy.ops.render.render(write_still=True)
