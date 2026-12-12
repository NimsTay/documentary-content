# Scene 10 of "elec": an 1869 American passenger train braking on the golden prairie at sunset.
# A steam locomotive (the user's locomotive.zip) and 3 wooden passenger cars stand side-on on a single track running left to right.
# Under the nearest car hangs a black iron air brake cylinder, a black rubber air hose loops between the nearest 2 cars,
# and orange sparks spray from the brake shoes. The camera, 0.6 m high and 4 m from the car side, slides 4 m to the right.
#
# Still (middle frame):  blender --background --python scene_10.py
# Video (all frames):    blender --background --python scene_10.py -- video /Users/nimstay/Desktop/DEV/documentary_app/documentary-content/renders/elec/horizontal/scene_10.mp4

import bpy
import sys
import os
import math
import json
import random
import zipfile
import urllib.request
import bmesh
import mathutils

# ---------- paths and timing ----------

output_folder = "/Users/nimstay/Desktop/DEV/documentary_app/documentary-content/renders/elec/horizontal"
assets_folder = "/Users/nimstay/Desktop/DEV/documentary_app/documentary-content/assets/elec/horizontal"
polyhaven_cache_folder = output_folder + "/polyhaven_cache"
still_image_path = output_folder + "/scene_10.jpg"

locomotive_zip_path = assets_folder + "/locomotive.zip"
locomotive_folder = assets_folder + "/locomotive"
locomotive_blend_path = locomotive_folder + "/source/A10 Class Locomotive Sketchfab.blend"
locomotive_textures_folder = locomotive_folder + "/textures"

# set to True if the locomotive ends up facing away from the train (its front must point to +x, to the right)
locomotive_turn_around = False
# turn the sunset sky picture so its bright sun side sits on the left of the frame
sky_rotation_degrees = 0

scene_duration_seconds = 16.0
frames_per_second = 24
total_frame_count = math.ceil(scene_duration_seconds * frames_per_second)
middle_frame_number = round(total_frame_count / 2)

# arguments after "--": nothing means still mode, "video <path>" means video mode
script_arguments = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
is_video_mode = len(script_arguments) >= 2 and script_arguments[0] == "video"

random.seed(10)

# ---------- layout (meters): track along x, +y goes away from the camera, the featured car is centered on x = 0 ----------

track_gauge = 1.435
rail_top_z = 0.525
wheel_radius = 0.42
axle_z = rail_top_z + wheel_radius
car_body_half_length = 6.5
car_half_width = 1.5
car_spacing = 15.2
truck_center_offset_x = 5.0
axle_half_spacing = 0.8
locomotive_rear_x = car_spacing + 7.8
locomotive_height = 4.3

camera_y = -car_half_width - 4.0
camera_height = 0.6
camera_tilt_up_degrees = 12
camera_start_x = 3.0
camera_end_x = 7.0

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
    # downloads the 2k sky picture and returns its file path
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

    # roughness: a multiplier below 1 makes the surface look varnished or polished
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

def add_emission(material, emission_color, emission_strength):
    principled_node = material.node_tree.nodes["Principled BSDF"]
    principled_node.inputs["Emission Color"].default_value = (emission_color[0], emission_color[1], emission_color[2], 1.0)
    principled_node.inputs["Emission Strength"].default_value = emission_strength

def make_cracked_rubber_material():
    # black rubber with a network of fine dried cracks from a voronoi edge pattern
    material = make_material("cracked_black_rubber", (0.018, 0.017, 0.016), 0.8, 0.0)
    nodes = material.node_tree.nodes
    links = material.node_tree.links
    principled_node = nodes["Principled BSDF"]

    crack_pattern_node = nodes.new("ShaderNodeTexVoronoi")
    crack_pattern_node.feature = "DISTANCE_TO_EDGE"
    crack_pattern_node.inputs["Scale"].default_value = 70.0

    crack_sharpen_node = nodes.new("ShaderNodeMapRange")
    crack_sharpen_node.inputs["From Min"].default_value = 0.0
    crack_sharpen_node.inputs["From Max"].default_value = 0.05
    links.new(crack_pattern_node.outputs["Distance"], crack_sharpen_node.inputs["Value"])

    # the cracks are a little lighter and grayer than the rubber around them
    crack_color_node = nodes.new("ShaderNodeMixRGB")
    crack_color_node.inputs["Color1"].default_value = (0.07, 0.065, 0.06, 1.0)
    crack_color_node.inputs["Color2"].default_value = (0.018, 0.017, 0.016, 1.0)
    links.new(crack_sharpen_node.outputs["Result"], crack_color_node.inputs["Fac"])
    links.new(crack_color_node.outputs["Color"], principled_node.inputs["Base Color"])

    crack_bump_node = nodes.new("ShaderNodeBump")
    crack_bump_node.inputs["Strength"].default_value = 0.7
    links.new(crack_sharpen_node.outputs["Result"], crack_bump_node.inputs["Height"])
    links.new(crack_bump_node.outputs["Normal"], principled_node.inputs["Normal"])
    return material

def make_grass_blade_material():
    # dry golden grass: large noise patches shift the blades between pale straw and deep gold
    material = make_material("dry_golden_grass_blades", (0.62, 0.45, 0.18), 0.6, 0.0)
    nodes = material.node_tree.nodes
    links = material.node_tree.links
    texture_coordinate_node = nodes.new("ShaderNodeTexCoord")
    patch_noise_node = nodes.new("ShaderNodeTexNoise")
    patch_noise_node.inputs["Scale"].default_value = 0.6
    patch_noise_node.inputs["Detail"].default_value = 4.0
    links.new(texture_coordinate_node.outputs["Object"], patch_noise_node.inputs["Vector"])
    straw_mix_node = nodes.new("ShaderNodeMixRGB")
    straw_mix_node.inputs["Color1"].default_value = (0.40, 0.26, 0.09, 1.0)
    straw_mix_node.inputs["Color2"].default_value = (0.85, 0.66, 0.32, 1.0)
    links.new(patch_noise_node.outputs["Fac"], straw_mix_node.inputs["Fac"])
    links.new(straw_mix_node.outputs["Color"], nodes["Principled BSDF"].inputs["Base Color"])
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
    # a flat iron bar from one point to another, its height stays vertical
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

def make_polyline_bar(name, points, width, height, material):
    # a bent bar made of straight pieces through the given points
    for point_index in range(len(points) - 1):
        make_bar_between(name, points[point_index], points[point_index + 1], width, height, material)

def make_lathe(name, profile_points, center, axis, segment_count, material):
    # spins a profile of (radius, position along the axis) points around an axis ("X", "Y" or "Z") like a lathe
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

def make_extruded_profile(name, profile_points_yz, x_start, x_end, offset_y, offset_z, material):
    # pushes a closed (y, z) cross section along the x axis, used for rails, ballast and the clerestory roof
    vertices = []
    for x_position in (x_start, x_end):
        for profile_y, profile_z in profile_points_yz:
            vertices.append((x_position, profile_y + offset_y, profile_z + offset_z))
    point_count = len(profile_points_yz)
    faces = []
    for point_index in range(point_count):
        next_point_index = (point_index + 1) % point_count
        faces.append((point_index, next_point_index, point_count + next_point_index, point_count + point_index))
    faces.append(tuple(range(point_count)))
    faces.append(tuple(range(point_count, 2 * point_count)))
    extruded_object = object_from_mesh_data(name, vertices, faces, material)
    add_bevel(extruded_object, 0.004)
    return extruded_object

def make_arc_block(name, center_x, center_z, y_min, y_max, inner_radius, outer_radius, start_angle, end_angle, step_count, material):
    # a curved block hugging a wheel, like a brake shoe (angles are measured in the x-z plane from +x toward +z)
    vertices = []
    faces = []
    for step_index in range(step_count + 1):
        angle = start_angle + (end_angle - start_angle) * step_index / step_count
        for radius, y_position in ((inner_radius, y_min), (outer_radius, y_min), (outer_radius, y_max), (inner_radius, y_max)):
            vertices.append((center_x + radius * math.cos(angle), y_position, center_z + radius * math.sin(angle)))
    for step_index in range(step_count):
        for corner_index in range(4):
            this_corner = step_index * 4 + corner_index
            next_corner = step_index * 4 + (corner_index + 1) % 4
            faces.append((this_corner, next_corner, next_corner + 4, this_corner + 4))
    faces.append((0, 1, 2, 3))
    faces.append((step_count * 4, step_count * 4 + 1, step_count * 4 + 2, step_count * 4 + 3))
    arc_block = object_from_mesh_data(name, vertices, faces, material)
    add_bevel(arc_block, 0.004)
    return arc_block

def make_pipe(name, points, radius, material):
    # a smooth round pipe or hose through the given points
    curve_data = bpy.data.curves.new(name, "CURVE")
    curve_data.dimensions = "3D"
    curve_data.bevel_depth = radius
    curve_data.bevel_resolution = 4
    curve_data.use_fill_caps = True
    spline = curve_data.splines.new("BEZIER")
    spline.bezier_points.add(len(points) - 1)
    for bezier_point, point in zip(spline.bezier_points, points):
        bezier_point.co = point
        bezier_point.handle_left_type = "AUTO"
        bezier_point.handle_right_type = "AUTO"
    pipe = bpy.data.objects.new(name, curve_data)
    bpy.context.collection.objects.link(pipe)
    curve_data.materials.append(material)
    return pipe

def make_torus(name, location, rotation, major_radius, minor_radius, material):
    bpy.ops.mesh.primitive_torus_add(major_radius=major_radius, minor_radius=minor_radius, major_segments=32, minor_segments=10, location=location, rotation=rotation)
    ring = bpy.context.object
    ring.name = name
    ring.data.materials.append(material)
    smooth_by_angle(ring)
    return ring

def arch_outline(width, straight_height, arc_step_count):
    # outline of an arched window: the bottom edge, then up the right side, over the round top and down the left side
    half_width = width / 2
    points = [(-half_width, 0.0), (half_width, 0.0)]
    for step_index in range(arc_step_count + 1):
        angle = math.pi * step_index / arc_step_count
        points.append((half_width * math.cos(angle), straight_height + half_width * math.sin(angle)))
    return points

# ---------- start from an empty scene ----------

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene

# ---------- materials ----------

varnished_wood_siding = make_textured_material("varnished_wood_siding", (0.55, 0.33, 0.12), 0.35, 0.0, ["wood_plank_wall", "wooden_planks", "wood_planks"], 0.7, (0.95, 0.62, 0.28, 1), 0.8, 0.45)
dark_wood = make_textured_material("dark_wood_deck", (0.25, 0.15, 0.08), 0.7, 0.0, ["wooden_rough_planks", "rough_wood", "old_planks_02"], 1.0, (0.55, 0.42, 0.32, 1), 0.7, 1.0)
black_iron_rust = make_textured_material("black_iron_rust", (0.05, 0.045, 0.04), 0.6, 0.5, ["rusty_metal_02", "rusty_metal"], 1.2, (0.12, 0.10, 0.09, 1), 0.85, 1.0)
gravel_ballast = make_textured_material("gravel_ballast", (0.35, 0.3, 0.25), 0.9, 0.0, ["gravel_floor", "gravel_ground_01", "gravel"], 1.0, (1.0, 0.85, 0.7, 1), 0.4, 1.0)
dry_golden_grass_ground = make_textured_material("dry_golden_grass_ground", (0.6, 0.45, 0.2), 0.9, 0.0, ["withered_grass", "sparse_grass", "grass_ground"], 0.4, (1.0, 0.78, 0.45, 1), 0.5, 1.0)

dark_red_trim = make_material("dark_red_trim", (0.22, 0.025, 0.02), 0.4, 0.0)
apply_procedural_variation(dark_red_trim)
black_roof_canvas = make_material("black_roof_canvas", (0.05, 0.045, 0.04), 0.8, 0.0)
apply_procedural_variation(black_roof_canvas)
polished_steel_rail = make_material("polished_steel_rail", (0.62, 0.58, 0.54), 0.22, 1.0)
apply_procedural_variation(polished_steel_rail)
polished_steel_rod = make_material("polished_steel_rod", (0.7, 0.68, 0.65), 0.2, 1.0)
brass_fittings = make_material("brass_fittings", (0.6, 0.42, 0.18), 0.35, 1.0)
apply_procedural_variation(brass_fittings)
window_glass = make_material("window_glass", (0.02, 0.018, 0.015), 0.05, 0.0)
cracked_black_rubber = make_cracked_rubber_material()
dry_golden_grass_blades = make_grass_blade_material()

# the brake shoes are iron with a faint orange heat glow from the friction
hot_iron_brake_shoe = make_material("hot_iron_brake_shoe", (0.08, 0.06, 0.05), 0.5, 0.6)
add_emission(hot_iron_brake_shoe, (1.0, 0.3, 0.05), 0.8)

spark_glow = make_material("spark_glow", (1.0, 0.45, 0.08), 0.5, 0.0)
add_emission(spark_glow, (1.0, 0.4, 0.06), 60.0)

dust_mote = make_material("sunlit_dust_mote", (0.9, 0.7, 0.45), 0.8, 0.0)
add_emission(dust_mote, (1.0, 0.7, 0.4), 2.0)

# ---------- ground: flat prairie plane to the horizon ----------

bpy.ops.mesh.primitive_plane_add(size=4000, location=(0, 0, 0))
prairie_ground = bpy.context.object
prairie_ground.name = "ground_prairie"
prairie_ground.data.materials.append(dry_golden_grass_ground)

# ---------- track: gravel ballast, wooden ties and two steel rails ----------

track_start_x = -45.0
track_end_x = 75.0

ballast_profile = [(-1.9, 0.0), (1.9, 0.0), (1.35, 0.25), (-1.35, 0.25)]
make_extruded_profile("track_ballast", ballast_profile, track_start_x, track_end_x, 0.0, 0.0, gravel_ballast)

tie_spacing = 0.55
tie_count = int((track_end_x - track_start_x) / tie_spacing)
for tie_index in range(tie_count):
    tie_x = track_start_x + tie_index * tie_spacing + random.uniform(-0.03, 0.03)
    tie = make_box("track_tie", (tie_x, random.uniform(-0.04, 0.04), 0.30), (0.22, 2.6, 0.16), dark_wood, 0.015)
    tie.rotation_euler.z = math.radians(random.uniform(-1.5, 1.5))

# rail cross section: wide foot, thin web, rounded head (y, z)
rail_profile = [(-0.06, 0.0), (0.06, 0.0), (0.06, 0.01), (0.01, 0.025), (0.008, 0.1), (0.03, 0.108), (0.03, 0.145),
                (-0.03, 0.145), (-0.03, 0.108), (-0.008, 0.1), (-0.01, 0.025), (-0.06, 0.01)]
for rail_side_sign in (-1, 1):
    make_extruded_profile("track_rail", rail_profile, track_start_x, track_end_x, rail_side_sign * track_gauge / 2, 0.38, polished_steel_rail)

# ---------- dry golden grass blades behind the train and a short strip in front of it ----------

def make_grass_field(name, blade_count, x_min, x_max, y_min, y_max, min_height, max_height):
    # many thin bent blades in one mesh, packed more densely near y_min, leaning right as if in a light wind
    vertices = []
    faces = []
    for blade_index in range(blade_count):
        base_x = random.uniform(x_min, x_max)
        base_y = y_min + (y_max - y_min) * random.random() ** 2
        facing_angle = random.uniform(0, math.pi)
        half_width = random.uniform(0.005, 0.009)
        blade_height = random.uniform(min_height, max_height)
        lean_x = random.uniform(0.02, 0.15)
        lean_y = random.uniform(-0.06, 0.06)
        side_x = math.cos(facing_angle) * half_width
        side_y = math.sin(facing_angle) * half_width
        first_index = len(vertices)
        vertices.append((base_x - side_x, base_y - side_y, 0.0))
        vertices.append((base_x + side_x, base_y + side_y, 0.0))
        vertices.append((base_x + side_x * 0.7 + lean_x * 0.35, base_y + side_y * 0.7 + lean_y * 0.35, blade_height * 0.55))
        vertices.append((base_x - side_x * 0.7 + lean_x * 0.35, base_y - side_y * 0.7 + lean_y * 0.35, blade_height * 0.55))
        vertices.append((base_x + lean_x, base_y + lean_y, blade_height))
        faces.append((first_index, first_index + 1, first_index + 2, first_index + 3))
        faces.append((first_index + 3, first_index + 2, first_index + 4))
    return object_from_mesh_data(name, vertices, faces, dry_golden_grass_blades)

make_grass_field("grass_behind_track", 90000, -35.0, 50.0, 2.0, 45.0, 0.25, 0.55)
make_grass_field("grass_in_front_of_track", 6000, -3.0, 12.0, -3.6, -2.0, 0.1, 0.35)

# ---------- passenger car: built once in its own collection, then shown 2 more times as collection instances ----------

car_collection = bpy.data.collections.new("car_featured_parts")
scene.collection.children.link(car_collection)
bpy.context.view_layer.active_layer_collection = bpy.context.view_layer.layer_collection.children[car_collection.name]

# wheel cross section (radius, distance inward from the outer face): hub, dished plate, tread and flange
wheel_profile = [(0.0, -0.07), (0.1, -0.07), (0.12, -0.04), (0.13, 0.02), (0.33, 0.03), (0.37, 0.0), (0.418, 0.0), (0.42, 0.01),
                 (0.42, 0.1), (0.43, 0.11), (0.452, 0.118), (0.458, 0.13), (0.45, 0.142), (0.4, 0.148), (0.36, 0.13),
                 (0.15, 0.11), (0.12, 0.15), (0.1, 0.18), (0.0, 0.18)]

def build_truck(truck_x):
    # a 4-wheel arch bar truck: 2 axles, iron brake shoes pressed on every wheel, side frames, springs and a bolster
    for axle_offset in (-axle_half_spacing, axle_half_spacing):
        axle_x = truck_x + axle_offset
        # the shoes sit on the side of each wheel that faces the truck center
        toward_center_sign = 1 if axle_offset < 0 else -1
        shoe_angle = 0.0 if axle_offset < 0 else math.pi
        make_rod_between("car_axle", (axle_x, -0.86, axle_z), (axle_x, 0.86, axle_z), 0.065, black_iron_rust)
        for side_sign in (-1, 1):
            rail_y = side_sign * track_gauge / 2
            wheel_outer_face_y = rail_y + side_sign * 0.07
            inward_sign = -side_sign
            mirrored_wheel_profile = [(radius, along_axis * inward_sign) for radius, along_axis in wheel_profile]
            make_lathe("car_wheel", mirrored_wheel_profile, (axle_x, wheel_outer_face_y, axle_z), "Y", 40, black_iron_rust)

            # brake shoe on the tread and the brake head behind it
            shoe_y_values = [rail_y + side_sign * 0.055, rail_y - side_sign * 0.025]
            make_arc_block("car_brake_shoe", axle_x, axle_z, min(shoe_y_values), max(shoe_y_values), wheel_radius + 0.002, wheel_radius + 0.05, shoe_angle - math.radians(22), shoe_angle + math.radians(22), 8, hot_iron_brake_shoe)
            make_arc_block("car_brake_head", axle_x, axle_z, min(shoe_y_values) + 0.01, max(shoe_y_values) - 0.01, wheel_radius + 0.05, wheel_radius + 0.1, shoe_angle - math.radians(14), shoe_angle + math.radians(14), 6, black_iron_rust)
            make_rod_between("car_brake_hanger", (axle_x + toward_center_sign * 0.5, rail_y, axle_z), (axle_x + toward_center_sign * 0.42, rail_y, 1.15), 0.015, black_iron_rust)

            # journal box holding the axle end, with its lid and tie bolts
            journal_box_y = rail_y + side_sign * 0.25
            make_box("car_journal_box", (axle_x, journal_box_y, axle_z), (0.26, 0.2, 0.24), black_iron_rust, 0.02)
            make_box("car_journal_box_lid", (axle_x, journal_box_y + side_sign * 0.11, axle_z + 0.02), (0.18, 0.03, 0.16), black_iron_rust, 0.008)
            for bolt_offset in (-0.16, 0.16):
                make_rod_between("car_truck_tie_bolt", (axle_x + bolt_offset, journal_box_y, 0.8), (axle_x + bolt_offset, journal_box_y, 1.12), 0.012, black_iron_rust, 6)

        # brake beam across the truck joining the near and far brake heads
        make_rod_between("car_brake_beam", (axle_x + toward_center_sign * 0.5, -0.76, axle_z), (axle_x + toward_center_sign * 0.5, 0.76, axle_z), 0.035, black_iron_rust)

    for side_sign in (-1, 1):
        frame_y = side_sign * (track_gauge / 2 + 0.25)
        # top arch bar over the journal boxes and the lower arch bar dipping under them
        top_arch_points = [(-1.05, 1.08), (-0.8, 1.085), (-0.5, 1.16), (0.5, 1.16), (0.8, 1.085), (1.05, 1.08)]
        bottom_arch_points = [(-1.0, 0.84), (-0.8, 0.82), (-0.5, 0.66), (0.5, 0.66), (0.8, 0.82), (1.0, 0.84)]
        make_polyline_bar("car_truck_top_arch_bar", [(truck_x + px, frame_y, pz) for px, pz in top_arch_points], 0.035, 0.07, black_iron_rust)
        make_polyline_bar("car_truck_bottom_arch_bar", [(truck_x + px, frame_y, pz) for px, pz in bottom_arch_points], 0.035, 0.07, black_iron_rust)
        for column_offset in (-0.45, 0.45):
            make_bar_between("car_truck_column", (truck_x + column_offset, frame_y, 0.64), (truck_x + column_offset, frame_y, 1.18), 0.05, 0.08, black_iron_rust)
        # 2 coil springs under each bolster end
        for spring_offset in (-0.1, 0.1):
            for coil_index in range(5):
                make_torus("car_truck_spring_coil", (truck_x + spring_offset, frame_y, 0.73 + coil_index * 0.05), (0, 0, 0), 0.055, 0.012, black_iron_rust)

    make_box("car_truck_spring_plank", (truck_x, 0, 0.68), (0.34, 2.1, 0.05), black_iron_rust)
    make_box("car_truck_bolster", (truck_x, 0, 1.04), (0.3, 2.2, 0.16), dark_wood, 0.015)
    make_box("car_truck_center_plate", (truck_x, 0, 1.26), (0.5, 0.5, 0.28), black_iron_rust)
    make_box("car_body_bolster", (truck_x, 0, 1.35), (0.3, 3.0, 0.1), dark_red_trim)

def make_arched_window(center_x, bottom_z, side_y, glass_width, straight_height):
    # a dark red arched frame ring with dark glass set just behind it and a sash bar where the arch starts
    frame_margin = 0.06
    arc_step_count = 12
    inner_points = arch_outline(glass_width, straight_height, arc_step_count)
    outer_points = arch_outline(glass_width + 2 * frame_margin, straight_height + frame_margin, arc_step_count)
    frame_y = side_y - 0.02
    vertices = [(center_x + px, frame_y, bottom_z - frame_margin + pz) for px, pz in outer_points]
    vertices += [(center_x + px, frame_y, bottom_z + pz) for px, pz in inner_points]
    point_count = len(inner_points)
    faces = [(i, (i + 1) % point_count, point_count + (i + 1) % point_count, point_count + i) for i in range(point_count)]
    window_frame = object_from_mesh_data("car_window_frame", vertices, faces, dark_red_trim)
    frame_thickness_modifier = window_frame.modifiers.new("frame_thickness", "SOLIDIFY")
    frame_thickness_modifier.thickness = 0.03
    frame_thickness_modifier.offset = 0.0
    add_bevel(window_frame, 0.004)
    glass_vertices = [(center_x + px, side_y - 0.004, bottom_z + pz) for px, pz in inner_points]
    object_from_mesh_data("car_window_glass", glass_vertices, [tuple(range(point_count))], window_glass)
    make_box("car_window_sash", (center_x, side_y - 0.012, bottom_z + straight_height), (glass_width, 0.015, 0.03), dark_red_trim, 0.004)

def build_end_platform(end_sign):
    # open end platform with a plank deck, side steps, iron railings, a hand brake wheel and a coupler
    platform_x = end_sign * 6.95
    end_x = end_sign * 7.33
    make_box("car_platform_deck", (platform_x, 0, 1.44), (0.9, 2.7, 0.08), dark_wood, 0.01)
    make_box("car_platform_end_beam", (end_sign * 7.36, 0, 1.33), (0.08, 2.8, 0.22), dark_red_trim)
    for beam_y in (-0.6, 0.6):
        make_box("car_platform_under_beam", (platform_x, beam_y, 1.33), (0.9, 0.12, 0.14), black_iron_rust)

    # end door with a small window
    door_x = end_sign * 6.512
    make_box("car_end_door_frame", (end_sign * 6.505, 0, 2.645), (0.02, 0.95, 2.05), dark_red_trim, 0.005)
    make_box("car_end_door", (door_x, 0, 2.595), (0.025, 0.8, 1.95), varnished_wood_siding, 0.006)
    make_box("car_end_door_glass", (end_sign * 6.522, 0, 3.05), (0.01, 0.45, 0.55), window_glass, 0.003)

    for step_side_sign in (-1, 1):
        for step_z in (1.02, 0.66):
            make_box("car_platform_step", (platform_x, step_side_sign * 1.25, step_z), (0.62, 0.3, 0.04), dark_wood, 0.008)
        for hanger_offset in (-0.3, 0.3):
            make_rod_between("car_step_hanger", (platform_x + hanger_offset, step_side_sign * 1.38, 1.40), (platform_x + hanger_offset, step_side_sign * 1.38, 0.64), 0.015, black_iron_rust)

    # railing: 4 posts, top and middle rails with a gap in the middle for the walkway, and side rails back to the car
    for post_y in (-1.3, -0.42, 0.42, 1.3):
        make_rod_between("car_railing_post", (end_x, post_y, 1.48), (end_x, post_y, 2.45), 0.02, black_iron_rust)
    for rail_z in (1.95, 2.45):
        make_rod_between("car_railing_rail", (end_x, -1.3, rail_z), (end_x, -0.42, rail_z), 0.016, black_iron_rust)
        make_rod_between("car_railing_rail", (end_x, 0.42, rail_z), (end_x, 1.3, rail_z), 0.016, black_iron_rust)
    for side_sign in (-1, 1):
        make_rod_between("car_railing_side_rail", (end_x, side_sign * 1.3, 2.45), (end_sign * 6.55, side_sign * 1.3, 2.45), 0.016, black_iron_rust)
        make_rod_between("car_railing_grab_post", (end_sign * 6.55, side_sign * 1.3, 1.48), (end_sign * 6.55, side_sign * 1.3, 2.6), 0.018, black_iron_rust)

    # hand brake staff with its spoked wheel on top
    brake_staff_x = end_sign * 7.2
    make_rod_between("car_hand_brake_staff", (brake_staff_x, -0.95, 1.48), (brake_staff_x, -0.95, 2.75), 0.018, black_iron_rust)
    make_torus("car_hand_brake_wheel", (brake_staff_x, -0.95, 2.75), (0, 0, 0), 0.2, 0.014, black_iron_rust)
    for spoke_index in range(3):
        spoke_angle = spoke_index * math.pi / 3
        spoke_offset = (0.19 * math.cos(spoke_angle), 0.19 * math.sin(spoke_angle))
        make_rod_between("car_hand_brake_spoke", (brake_staff_x - spoke_offset[0], -0.95 - spoke_offset[1], 2.75), (brake_staff_x + spoke_offset[0], -0.95 + spoke_offset[1], 2.75), 0.01, black_iron_rust, 8)

    # link-and-pin coupler draw bar and the air brake train pipe end with its brass angle cock
    make_box("car_coupler_drawbar", (end_sign * 7.5, 0, 1.25), (0.3, 0.14, 0.12), black_iron_rust, 0.015)
    make_lathe("car_angle_cock", [(0.0, -0.05), (0.035, -0.05), (0.04, -0.02), (0.04, 0.02), (0.035, 0.05), (0.0, 0.05)], (end_sign * 7.25, -1.0, 1.31), "X", 16, brass_fittings)
    make_bar_between("car_angle_cock_handle", (end_sign * 7.25, -1.0, 1.35), (end_sign * 7.25, -1.0, 1.45), 0.012, 0.03, brass_fittings)

def build_passenger_car():
    # body: dark red sill and varnished yellow-brown wooden sides
    make_box("car_sill_trim", (0, 0, 1.51), (13.06, 3.06, 0.22), dark_red_trim)
    make_box("car_body_siding", (0, 0, 2.635), (13.0, 3.0, 2.03), varnished_wood_siding, 0.015)
    for side_sign in (-1, 1):
        side_y = side_sign * (car_half_width + 0.015)
        make_box("car_belt_rail_trim", (0, side_y, 2.12), (13.0, 0.04, 0.08), dark_red_trim, 0.008)
        make_box("car_letterboard_trim", (0, side_y, 3.42), (13.0, 0.03, 0.3), dark_red_trim, 0.008)
        for end_sign in (-1, 1):
            make_box("car_corner_post_trim", (end_sign * 6.5, side_sign * car_half_width, 2.635), (0.1, 0.1, 2.05), dark_red_trim)
    make_box("car_eave_trim", (0, 0, 3.66), (13.2, 3.2, 0.06), dark_red_trim)

    # 12 arched windows along the side that faces the camera
    for window_index in range(12):
        make_arched_window(-5.775 + window_index * 1.05, 2.25, -car_half_width, 0.5, 0.55)

    # clerestory roof: low side roofs, a raised middle with small windows and an arched top roof, overhanging the platforms
    clerestory_roof_profile = [(-1.62, 3.62), (-1.62, 3.68), (-1.3, 3.78), (-0.95, 3.86), (-0.95, 4.24), (-1.02, 4.26), (-0.6, 4.38), (0.0, 4.44),
                               (0.6, 4.38), (1.02, 4.26), (0.95, 4.24), (0.95, 3.86), (1.3, 3.78), (1.62, 3.68), (1.62, 3.62)]
    make_extruded_profile("car_clerestory_roof", clerestory_roof_profile, -7.4, 7.4, 0.0, 0.0, black_roof_canvas)
    for side_sign in (-1, 1):
        make_box("car_clerestory_wall_trim", (0, side_sign * 0.955, 4.05), (13.0, 0.012, 0.36), dark_red_trim, 0.004)
        for clerestory_window_index in range(18):
            make_box("car_clerestory_window", (-5.95 + clerestory_window_index * 0.7, side_sign * 0.965, 4.05), (0.35, 0.01, 0.18), window_glass, 0.003)

    # end platforms and trucks
    for end_sign in (-1, 1):
        build_end_platform(end_sign)
        build_truck(end_sign * truck_center_offset_x)

    # queen post truss rods that hold the long wooden body straight
    for side_sign in (-1, 1):
        truss_y = side_sign * 1.25
        truss_points = [(-6.3, 1.42), (-2.0, 1.0), (2.0, 1.0), (6.3, 1.42)]
        for point_index in range(3):
            make_rod_between("car_truss_rod", (truss_points[point_index][0], truss_y, truss_points[point_index][1]), (truss_points[point_index + 1][0], truss_y, truss_points[point_index + 1][1]), 0.016, black_iron_rust, 8)
        for queen_post_x in (-2.0, 2.0):
            make_bar_between("car_queen_post", (queen_post_x, truss_y, 0.98), (queen_post_x, truss_y, 1.4), 0.06, 0.06, dark_wood)
        make_box("car_truss_turnbuckle", (0, truss_y, 1.0), (0.25, 0.05, 0.05), black_iron_rust, 0.01)

    # air brake train pipe running the length of the car
    make_rod_between("car_air_train_pipe", (-7.2, -1.0, 1.31), (7.2, -1.0, 1.31), 0.02, black_iron_rust, 12)

    # air brake cylinder under the car: flanged iron body with bolted end caps, piston rod, lever, pull rods and piping
    cylinder_start_x = 2.7
    cylinder_y = -0.55
    cylinder_z = 1.12
    brake_cylinder_profile = [(0.0, -0.07), (0.12, -0.065), (0.2, -0.04), (0.26, -0.03), (0.26, 0.03), (0.2, 0.03), (0.2, 0.55),
                              (0.26, 0.55), (0.26, 0.61), (0.2, 0.62), (0.12, 0.645), (0.0, 0.65)]
    make_lathe("car_air_brake_cylinder", brake_cylinder_profile, (cylinder_start_x, cylinder_y, cylinder_z), "X", 40, black_iron_rust)
    for flange_x in (cylinder_start_x, cylinder_start_x + 0.58):
        for bolt_index in range(12):
            bolt_angle = 2 * math.pi * bolt_index / 12
            bolt_center = (flange_x, cylinder_y + 0.235 * math.cos(bolt_angle), cylinder_z + 0.235 * math.sin(bolt_angle))
            make_rod_between("car_brake_cylinder_bolt", (bolt_center[0] - 0.05, bolt_center[1], bolt_center[2]), (bolt_center[0] + 0.05, bolt_center[1], bolt_center[2]), 0.017, black_iron_rust, 6)
    for bracket_x in (cylinder_start_x + 0.12, cylinder_start_x + 0.46):
        make_box("car_brake_cylinder_bracket", (bracket_x, cylinder_y, 1.36), (0.06, 0.55, 0.08), black_iron_rust)
        for bracket_side in (-1, 1):
            make_bar_between("car_brake_cylinder_strap", (bracket_x, cylinder_y + bracket_side * 0.24, 1.36), (bracket_x, cylinder_y + bracket_side * 0.2, 1.08), 0.05, 0.015, black_iron_rust)
    make_rod_between("car_brake_piston_rod", (cylinder_start_x - 0.07, cylinder_y, cylinder_z), (2.05, cylinder_y, cylinder_z), 0.035, polished_steel_rod)
    make_bar_between("car_brake_lever", (2.0, cylinder_y, 0.94), (2.0, cylinder_y, 1.38), 0.04, 0.1, black_iron_rust)
    make_rod_between("car_brake_pull_rod", (2.0, cylinder_y, 0.98), (truck_center_offset_x - axle_half_spacing - 0.1, -0.3, axle_z), 0.018, black_iron_rust, 8)
    make_rod_between("car_brake_pull_rod", (2.0, cylinder_y, 1.36), (-truck_center_offset_x + axle_half_spacing + 0.1, -0.3, axle_z), 0.018, black_iron_rust, 8)
    make_pipe("car_brake_cylinder_pipe", [(cylinder_start_x + 0.64, cylinder_y, cylinder_z + 0.05), (cylinder_start_x + 0.8, cylinder_y, cylinder_z + 0.1), (cylinder_start_x + 0.95, -0.8, 1.28), (cylinder_start_x + 1.05, -1.0, 1.31)], 0.018, black_iron_rust)
    make_lathe("car_brake_pipe_valve", [(0.0, -0.04), (0.03, -0.04), (0.04, 0.0), (0.03, 0.04), (0.0, 0.04)], (cylinder_start_x + 0.8, cylinder_y, cylinder_z + 0.1), "Z", 16, brass_fittings)

    # link between this car and the next one, and the black rubber air hose hanging in a loop between their train pipes
    make_torus("car_coupler_link", (7.6, 0, 1.25), (0, 0, 0), 0.12, 0.022, black_iron_rust).scale = (1.6, 0.6, 1.0)
    air_hose_points = [(7.27, -1.0, 1.29), (7.36, -1.0, 1.06), (7.6, -1.02, 0.84), (7.84, -1.0, 1.06), (7.93, -1.0, 1.29)]
    make_pipe("car_air_hose", air_hose_points, 0.028, cracked_black_rubber)
    make_box("car_air_hose_glad_hands", (7.6, -1.02, 0.84), (0.12, 0.07, 0.07), brass_fittings, 0.01)

build_passenger_car()

# back to the main scene collection
bpy.context.view_layer.active_layer_collection = bpy.context.view_layer.layer_collection

# the second car (toward the locomotive) and the third car (at the back) show the same car parts
for car_name, car_center_x in (("car_second_instance", car_spacing), ("car_third_instance", -car_spacing)):
    car_instance = bpy.data.objects.new(car_name, None)
    car_instance.instance_type = "COLLECTION"
    car_instance.instance_collection = car_collection
    car_instance.location = (car_center_x, 0, 0)
    scene.collection.objects.link(car_instance)

# ---------- locomotive: the user's locomotive.zip, placed at the front (right end) of the train ----------

def get_mesh_bounding_corners(mesh_objects):
    corners = []
    for mesh_object in mesh_objects:
        for corner in mesh_object.bound_box:
            corners.append(mesh_object.matrix_world @ mathutils.Vector(corner))
    return corners

def import_locomotive():
    # extract the zip once, then append every object from the .blend file inside it
    if not os.path.exists(locomotive_folder):
        zipfile.ZipFile(locomotive_zip_path).extractall(locomotive_folder)
    with bpy.data.libraries.load(locomotive_blend_path, link=False) as (data_from, data_to):
        data_to.objects = list(data_from.objects)
    locomotive_collection = bpy.data.collections.new("locomotive_parts")
    scene.collection.children.link(locomotive_collection)
    locomotive_objects = []
    for appended_object in data_to.objects:
        if appended_object.type in ("CAMERA", "LIGHT"):
            bpy.data.objects.remove(appended_object)
            continue
        locomotive_collection.objects.link(appended_object)
        appended_object.name = "loco_" + appended_object.name
        locomotive_objects.append(appended_object)
    bpy.context.view_layer.update()

    # remove a flat ground plane if the model came with one (perfectly flat and as wide and long as the whole model)
    locomotive_meshes = [loco_object for loco_object in locomotive_objects if loco_object.type == "MESH"]
    all_corners = get_mesh_bounding_corners(locomotive_meshes)
    overall_x_range = max(c.x for c in all_corners) - min(c.x for c in all_corners)
    overall_y_range = max(c.y for c in all_corners) - min(c.y for c in all_corners)
    for loco_mesh in list(locomotive_meshes):
        mesh_corners = get_mesh_bounding_corners([loco_mesh])
        x_range = max(c.x for c in mesh_corners) - min(c.x for c in mesh_corners)
        y_range = max(c.y for c in mesh_corners) - min(c.y for c in mesh_corners)
        z_range = max(c.z for c in mesh_corners) - min(c.z for c in mesh_corners)
        if z_range < 0.001 * max(x_range, y_range) and x_range > 0.6 * overall_x_range and y_range > 0.6 * overall_y_range:
            locomotive_meshes.remove(loco_mesh)
            locomotive_objects.remove(loco_mesh)
            bpy.data.objects.remove(loco_mesh)

    # point images whose files are missing to the textures folder from the zip
    for image in bpy.data.images:
        if image.source == "FILE" and image.packed_file is None and not os.path.exists(bpy.path.abspath(image.filepath)):
            image.filepath = locomotive_textures_folder + "/" + os.path.basename(image.filepath.replace("\\", "/"))

    # hang every top level part on one pivot empty, so the whole locomotive turns, scales and moves together
    locomotive_pivot = bpy.data.objects.new("loco_pivot", None)
    locomotive_collection.objects.link(locomotive_pivot)
    for loco_object in locomotive_objects:
        if loco_object.parent is None:
            loco_object.parent = locomotive_pivot
    bpy.context.view_layer.update()

    # turn it so it runs along the track (x axis), and scale it to a real locomotive height
    corners = get_mesh_bounding_corners(locomotive_meshes)
    if max(c.y for c in corners) - min(c.y for c in corners) > max(c.x for c in corners) - min(c.x for c in corners):
        locomotive_pivot.rotation_euler.z = math.pi / 2
    if locomotive_turn_around:
        locomotive_pivot.rotation_euler.z += math.pi
    bpy.context.view_layer.update()
    corners = get_mesh_bounding_corners(locomotive_meshes)
    model_height = max(c.z for c in corners) - min(c.z for c in corners)
    locomotive_pivot.scale = (locomotive_height / model_height,) * 3
    bpy.context.view_layer.update()

    # move it so its rear touches the second car, it is centered on the track and its wheels stand on the rails
    corners = get_mesh_bounding_corners(locomotive_meshes)
    center_y = (max(c.y for c in corners) + min(c.y for c in corners)) / 2
    locomotive_pivot.location = (locomotive_rear_x - min(c.x for c in corners), -center_y, rail_top_z - min(c.z for c in corners))
    bpy.context.view_layer.update()
    return max(c.x for c in get_mesh_bounding_corners(locomotive_meshes))

locomotive_front_x = import_locomotive()

# cowcatcher on the front: a red pilot beam and iron slats sloping forward to a point just above the rails
make_box("loco_pilot_beam", (locomotive_front_x + 0.06, 0, 1.05), (0.12, 2.4, 0.22), dark_red_trim)
cowcatcher_tip_x = locomotive_front_x + 1.0
for slat_index in range(11):
    slat_y = -1.1 + slat_index * 0.22
    slat_bottom_x = locomotive_front_x + 0.15 + 0.85 * (1 - abs(slat_y) / 1.1)
    make_bar_between("loco_cowcatcher_slat", (locomotive_front_x + 0.1, slat_y, 0.98), (slat_bottom_x, slat_y * 0.85, 0.6), 0.05, 0.05, black_iron_rust)
for side_sign in (-1, 1):
    make_bar_between("loco_cowcatcher_edge", (cowcatcher_tip_x, 0, 0.6), (locomotive_front_x + 0.15, side_sign * 1.1 * 0.85, 0.6), 0.06, 0.06, black_iron_rust)

# ---------- sparks spraying from the brake shoes of the nearest wheels ----------

# small hidden templates far under the ground: a stretched spark streak and a round dust speck
bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=1, radius=1.0, location=(0, 0, -50))
spark_template = bpy.context.object
spark_template.name = "spark_streak_template"
spark_template.scale = (3.0, 0.5, 0.5)
spark_template.data.materials.append(spark_glow)

bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2, radius=1.0, location=(0, 0, -55))
dust_template = bpy.context.object
dust_template.name = "dust_speck_template"
dust_template.data.materials.append(dust_mote)
smooth_by_angle(dust_template)

def add_spark_spray(contact_point):
    # a tiny hidden emitter at the shoe that throws short-lived glowing streaks down, back and toward the camera
    bpy.ops.mesh.primitive_plane_add(size=0.05, location=contact_point)
    spark_emitter = bpy.context.object
    spark_emitter.name = "sparks_emitter"
    spark_emitter.show_instancer_for_render = False
    spark_emitter.show_instancer_for_viewport = False
    spark_particle_modifier = spark_emitter.modifiers.new("spark_particles", "PARTICLE_SYSTEM")
    spark_particle_modifier.particle_system.seed = random.randint(0, 9999)
    spark_settings = spark_particle_modifier.particle_system.settings
    spark_settings.count = 3000
    spark_settings.frame_start = 1
    spark_settings.frame_end = total_frame_count
    spark_settings.lifetime = 10
    spark_settings.lifetime_random = 0.6
    spark_settings.emit_from = "FACE"
    spark_settings.normal_factor = 0.0
    spark_settings.object_align_factor = (-1.2, -1.4, -0.4)
    spark_settings.factor_random = 1.6
    spark_settings.render_type = "OBJECT"
    spark_settings.instance_object = spark_template
    spark_settings.particle_size = 0.008
    spark_settings.size_random = 0.6
    spark_settings.use_rotations = True
    spark_settings.rotation_mode = "VEL"

    # a flickering orange point light makes the sparks glow on the wheel, rail and gravel
    spark_light_data = bpy.data.lights.new("spark_glow_light", "POINT")
    spark_light_data.color = (1.0, 0.45, 0.1)
    spark_light_data.shadow_soft_size = 0.03
    spark_light = bpy.data.objects.new("spark_glow_light", spark_light_data)
    spark_light.location = (contact_point[0], contact_point[1] - 0.1, contact_point[2])
    scene.collection.objects.link(spark_light)
    for flicker_frame in range(1, total_frame_count + 1, 3):
        spark_light_data.energy = random.uniform(10.0, 35.0)
        spark_light_data.keyframe_insert("energy", frame=flicker_frame)

# the 2 near side wheels of the featured car's front truck, the ones in view; their shoes face the truck center
near_shoe_y = -track_gauge / 2 - 0.075
add_spark_spray((truck_center_offset_x - axle_half_spacing + wheel_radius + 0.01, near_shoe_y, axle_z))
add_spark_spray((truck_center_offset_x + axle_half_spacing - wheel_radius - 0.01, near_shoe_y, axle_z))

# ---------- light dust floating in the low sunlight ----------

bpy.ops.mesh.primitive_cube_add(size=1, location=(5.0, -3.0, 1.4), scale=(12.0, 5.0, 2.6))
dust_emitter = bpy.context.object
dust_emitter.name = "dust_emitter"
bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
dust_emitter.show_instancer_for_render = False
dust_emitter.show_instancer_for_viewport = False
dust_particle_modifier = dust_emitter.modifiers.new("dust_particles", "PARTICLE_SYSTEM")
dust_settings = dust_particle_modifier.particle_system.settings
dust_settings.count = 2500
dust_settings.frame_start = 1
dust_settings.frame_end = 2
dust_settings.lifetime = total_frame_count + 50
dust_settings.emit_from = "VOLUME"
dust_settings.normal_factor = 0.0
dust_settings.object_align_factor = (0.03, 0.0, 0.01)
dust_settings.factor_random = 0.02
dust_settings.brownian_factor = 0.03
dust_settings.effector_weights.gravity = 0.0
dust_settings.render_type = "OBJECT"
dust_settings.instance_object = dust_template
dust_settings.particle_size = 0.0018
dust_settings.size_random = 0.6

# ---------- world: Poly Haven sunset sky ----------

world = bpy.data.worlds.new("sunset_prairie_sky")
scene.world = world
world.use_nodes = True
world_nodes = world.node_tree.nodes
world_links = world.node_tree.links
world_background_node = world_nodes["Background"]
sky_texture_coordinate_node = world_nodes.new("ShaderNodeTexCoord")
sky_mapping_node = world_nodes.new("ShaderNodeMapping")
sky_mapping_node.inputs["Rotation"].default_value = (0, 0, math.radians(sky_rotation_degrees))
sky_image_node = world_nodes.new("ShaderNodeTexEnvironment")
sky_image_node.image = bpy.data.images.load(download_hdri(find_asset_id("hdris", ["plains_sunset", "grasslands_sunset", "dry_hay_field", "sunset_meadow_path", "farm_sunset"])))
world_links.new(sky_texture_coordinate_node.outputs["Generated"], sky_mapping_node.inputs["Vector"])
world_links.new(sky_mapping_node.outputs["Vector"], sky_image_node.inputs["Vector"])
world_links.new(sky_image_node.outputs["Color"], world_background_node.inputs["Color"])

# ---------- lights: low orange sun from the left and a soft purple sky fill ----------

sun_data = bpy.data.lights.new("low_sunset_sun", "SUN")
sun_data.color = (1.0, 0.55, 0.25)
sun_data.angle = math.radians(0.6)
low_sunset_sun = bpy.data.objects.new("low_sunset_sun", sun_data)
scene.collection.objects.link(low_sunset_sun)
# the light travels to the right, slightly away from the camera and just 6 degrees down, so shadows are long
sun_travel_direction = mathutils.Vector((1.0, 0.45, -0.11)).normalized()
low_sunset_sun.rotation_euler = sun_travel_direction.to_track_quat("-Z", "Y").to_euler()

fill_data = bpy.data.lights.new("purple_sky_fill", "AREA")
fill_data.color = (0.65, 0.52, 0.9)
fill_data.energy = 150
fill_data.size = 8.0
purple_sky_fill = bpy.data.objects.new("purple_sky_fill", fill_data)
purple_sky_fill.location = (5.0, -10.0, 4.0)
purple_sky_fill.rotation_euler = (mathutils.Vector((5.0, 0.0, 1.5)) - purple_sky_fill.location).to_track_quat("-Z", "Y").to_euler()
scene.collection.objects.link(purple_sky_fill)

# tense then triumphant: the sun and sky warm up and brighten over the shot
sun_data.energy = 3.2
sun_data.keyframe_insert("energy", frame=1)
sun_data.energy = 4.5
sun_data.keyframe_insert("energy", frame=total_frame_count)
world_background_node.inputs["Strength"].default_value = 0.55
world_background_node.inputs["Strength"].keyframe_insert("default_value", frame=1)
world_background_node.inputs["Strength"].default_value = 0.75
world_background_node.inputs["Strength"].keyframe_insert("default_value", frame=total_frame_count)

# ---------- camera: 0.6 m high, 4 m from the car side, 35 mm lens, slides 4 m to the right ----------

camera_data = bpy.data.cameras.new("side_track_camera")
camera_data.lens = 35
camera_data.dof.use_dof = True
camera_data.dof.focus_distance = 4.1
camera_data.dof.aperture_fstop = 4.0
camera = bpy.data.objects.new("side_track_camera", camera_data)
scene.collection.objects.link(camera)
scene.camera = camera
# looking along +y at the car side, tilted up a little to frame the wheels, brake cylinder and lower windows
camera.rotation_euler = (math.radians(90 + camera_tilt_up_degrees), 0, 0)
camera.location = (camera_start_x, camera_y, camera_height)
camera.keyframe_insert("location", frame=1)
camera.location = (camera_end_x, camera_y, camera_height)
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
    # step through every frame up to the middle one so the spark and dust particles are simulated correctly
    for frame_number in range(1, middle_frame_number + 1):
        scene.frame_set(frame_number)
    scene.render.image_settings.media_type = "IMAGE"
    scene.render.image_settings.file_format = "JPEG"
    scene.render.image_settings.quality = 92
    scene.render.filepath = still_image_path
    bpy.ops.render.render(write_still=True)
