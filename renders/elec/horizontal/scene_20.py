# Scene 20: bare stone prison cell in 1890, empty oak chair with leather straps, one cold beam through a barred window
# Still (middle frame):  blender --background --python scene_20.py
# Video:                 blender --background --python scene_20.py -- video <output path>.mp4
# Blender 5.x uses the engine name BLENDER_EEVEE, Blender 4.2 to 4.5 uses BLENDER_EEVEE_NEXT

import bpy
import bmesh
import math
import os
import sys
import json
import random
import urllib.request
import mathutils

output_folder = "/Users/nimstay/Desktop/DEV/documentary_app/documentary-content/renders/elec/horizontal"
scene_name = "scene_20"
polyhaven_cache_folder = output_folder + "/polyhaven_cache"
duration_seconds = 18.56
frames_per_second = 24

# ---------- mode: still by default, video when the arguments after "--" are: video <output path> ----------

extra_arguments = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
video_mode = len(extra_arguments) >= 2 and extra_arguments[0] == "video"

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

    # object coordinates with box projection, so the shapes need no UV maps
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

def apply_procedural_variation(material, noise_scale, bump_strength):
    # for materials without a Poly Haven texture: noise based color, roughness and bump variation (scuffs, cracks)
    nodes = material.node_tree.nodes
    links = material.node_tree.links
    principled_node = nodes.get("Principled BSDF")

    noise_node = nodes.new("ShaderNodeTexNoise")
    noise_node.inputs["Scale"].default_value = noise_scale
    noise_node.inputs["Detail"].default_value = 8.0

    color_mix_node = nodes.new("ShaderNodeMixRGB")
    color_mix_node.blend_type = "MULTIPLY"
    color_mix_node.inputs["Fac"].default_value = 0.35
    color_mix_node.inputs["Color1"].default_value = principled_node.inputs["Base Color"].default_value
    links.new(noise_node.outputs["Fac"], color_mix_node.inputs["Color2"])
    links.new(color_mix_node.outputs["Color"], principled_node.inputs["Base Color"])

    base_roughness = principled_node.inputs["Roughness"].default_value
    roughness_map_node = nodes.new("ShaderNodeMapRange")
    roughness_map_node.inputs["To Min"].default_value = max(base_roughness - 0.2, 0.0)
    roughness_map_node.inputs["To Max"].default_value = min(base_roughness + 0.2, 1.0)
    links.new(noise_node.outputs["Fac"], roughness_map_node.inputs["Value"])
    links.new(roughness_map_node.outputs["Result"], principled_node.inputs["Roughness"])

    bump_node = nodes.new("ShaderNodeBump")
    bump_node.inputs["Strength"].default_value = bump_strength
    links.new(noise_node.outputs["Fac"], bump_node.inputs["Height"])
    links.new(bump_node.outputs["Normal"], principled_node.inputs["Normal"])

def lower_color_saturation(material, saturation):
    # faded vintage photo look: only the saturation is lowered, the value (brightness) stays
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

# ---------- light ray helper function ----------

def make_air_volume_box(center, size, density, noise_scale):
    # a big invisible box of dusty air: the spot light shining through it shows up as a real soft light ray,
    # and the window bars and the chair cut shadows into the ray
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

    air_material = bpy.data.materials.new("dusty_air")
    air_material.use_nodes = True
    nodes = air_material.node_tree.nodes
    links = air_material.node_tree.links
    nodes.clear()
    output_node = nodes.new("ShaderNodeOutputMaterial")
    scatter_node = nodes.new("ShaderNodeVolumeScatter")
    scatter_node.inputs["Anisotropy"].default_value = 0.6
    coordinate_node = nodes.new("ShaderNodeTexCoord")
    noise_node = nodes.new("ShaderNodeTexNoise")
    noise_node.name = "dust_noise"
    noise_node.noise_dimensions = "4D"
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

# ---------- shape helper functions (all geometry is built in world coordinates, object origin stays at 0,0,0) ----------

def make_box(name, center, size, material, tilt_x=0.0, tilt_y=0.0):
    # a bevelled box; tilt_x and tilt_y (radians) swing it around its own center, used for loose hanging straps
    box_mesh = bpy.data.meshes.new(name)
    box_editor = bmesh.new()
    bmesh.ops.create_cube(box_editor, size=1.0)
    bmesh.ops.scale(box_editor, vec=size, verts=box_editor.verts)
    bmesh.ops.translate(box_editor, vec=center, verts=box_editor.verts)
    tilt_matrix = mathutils.Euler((tilt_x, tilt_y, 0.0)).to_matrix()
    bmesh.ops.rotate(box_editor, cent=center, matrix=tilt_matrix, verts=box_editor.verts)
    box_editor.to_mesh(box_mesh)
    box_editor.free()
    box_object = bpy.data.objects.new(name, box_mesh)
    bpy.context.collection.objects.link(box_object)
    box_object.data.materials.append(material)
    bevel_modifier = box_object.modifiers.new("edge_bevel", "BEVEL")
    bevel_modifier.width = min(0.008, min(size) * 0.3)
    bevel_modifier.segments = 2
    return box_object

def make_vertical_cylinder(name, center, radius, height, material):
    # a smooth round bar standing upright
    cylinder_mesh = bpy.data.meshes.new(name)
    cylinder_editor = bmesh.new()
    bmesh.ops.create_cone(cylinder_editor, cap_ends=True, segments=16, radius1=radius, radius2=radius, depth=height)
    bmesh.ops.translate(cylinder_editor, vec=center, verts=cylinder_editor.verts)
    cylinder_editor.to_mesh(cylinder_mesh)
    cylinder_editor.free()
    for polygon in cylinder_mesh.polygons:
        polygon.use_smooth = True
    cylinder_object = bpy.data.objects.new(name, cylinder_mesh)
    bpy.context.collection.objects.link(cylinder_object)
    cylinder_object.data.materials.append(material)
    return cylinder_object

def make_buckle(name, location, material):
    # a small brass ring facing sideways (ring axis along x)
    bpy.ops.mesh.primitive_torus_add(major_radius=0.022, minor_radius=0.005, major_segments=16, minor_segments=8, location=location, rotation=(0, math.pi / 2, 0))
    buckle_object = bpy.context.object
    buckle_object.name = name
    buckle_object.data.materials.append(material)
    for polygon in buckle_object.data.polygons:
        polygon.use_smooth = True
    return buckle_object

def make_material(name, base_color, roughness, metallic):
    material = bpy.data.materials.new(name)
    material.use_nodes = True
    principled_node = material.node_tree.nodes["Principled BSDF"]
    principled_node.inputs["Base Color"].default_value = base_color
    principled_node.inputs["Roughness"].default_value = roughness
    principled_node.inputs["Metallic"].default_value = metallic
    return material

# ---------- start from an empty scene ----------

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene

# ---------- materials ----------

dark_oak = make_material("dark_oak", (0.13, 0.075, 0.04, 1), 0.6, 0.0)
cracked_leather = make_material("cracked_leather", (0.22, 0.12, 0.07, 1), 0.55, 0.0)
dull_brass = make_material("dull_brass", (0.45, 0.32, 0.12, 1), 0.45, 1.0)
black_iron = make_material("black_iron", (0.09, 0.09, 0.1, 1), 0.5, 0.8)
cracked_rubber = make_material("cracked_rubber", (0.07, 0.07, 0.075, 1), 0.7, 0.0)
damp_stone_wall = make_material("damp_stone_wall", (0.3, 0.3, 0.3, 1), 0.9, 0.0)
damp_stone_floor = make_material("damp_stone_floor", (0.3, 0.3, 0.3, 1), 0.85, 0.0)
dust_speck_material = make_material("dust_speck", (0.8, 0.8, 0.8, 1), 1.0, 0.0)

# Poly Haven textures: material, keywords, tiles per meter, cold gray tint, tint amount
polyhaven_texture_plan = [
    (damp_stone_wall, ["rock_wall", "stone_wall", "brick_wall"], 0.5, (0.7, 0.75, 0.8, 1), 0.7),
    (damp_stone_floor, ["stone_floor", "cobblestone_floor", "stone_tiles", "floor_tiles"], 0.5, (0.65, 0.7, 0.75, 1), 0.7),
    (cracked_leather, ["leather"], 3.0, (0.6, 0.38, 0.22, 1), 1.0),
]
for plan_material, plan_keywords, plan_tiles, plan_tint, plan_tint_amount in polyhaven_texture_plan:
    plan_asset_id = find_asset_id("textures", plan_keywords)
    if plan_asset_id is None:
        apply_procedural_variation(plan_material, 6.0, 0.5)
    else:
        apply_polyhaven_texture(plan_material, plan_asset_id, plan_tiles, plan_tint, plan_tint_amount)

# materials without a texture get scuffs, cracks and wear from noise
apply_procedural_variation(dark_oak, 30.0, 0.4)
apply_procedural_variation(cracked_rubber, 60.0, 0.8)
apply_procedural_variation(dull_brass, 50.0, 0.2)
apply_procedural_variation(black_iron, 40.0, 0.3)

# vintage faded color on every material (saturation only)
for vintage_material in [dark_oak, cracked_leather, dull_brass, black_iron, cracked_rubber, damp_stone_wall, damp_stone_floor]:
    lower_color_saturation(vintage_material, 0.35)

# ---------- room: floor, ceiling, side walls, front wall, back wall with a deep window recess ----------
# the chair stands at x=0, y=0. The camera starts at y=-4 and looks toward +y. The back wall is at y=2 and is 0.6 m thick.

make_box("floor_stone", (0, -1.7, -0.1), (8.4, 9.2, 0.2), damp_stone_floor)
make_box("ceiling_stone", (0, -1.7, 3.6), (8.6, 9.2, 0.2), damp_stone_wall)
make_box("left_wall_stone", (-4.15, -1.7, 1.75), (0.3, 9.2, 3.5), damp_stone_wall)
make_box("right_wall_stone", (4.15, -1.7, 1.75), (0.3, 9.2, 3.5), damp_stone_wall)
make_box("front_wall_stone", (0, -6.15, 1.75), (8.6, 0.3, 3.5), damp_stone_wall)

# back wall in four pieces around the window opening (x from -0.18 to 0.42, z from 1.65 to 2.5), the pieces make the deep recess
make_box("back_wall_left_stone", (-2.09, 2.3, 1.75), (3.82, 0.6, 3.5), damp_stone_wall)
make_box("back_wall_right_stone", (2.21, 2.3, 1.75), (3.58, 0.6, 3.5), damp_stone_wall)
make_box("back_wall_below_window_stone", (0.12, 2.3, 0.825), (0.6, 0.6, 1.65), damp_stone_wall)
make_box("back_wall_above_window_stone", (0.12, 2.3, 3.0), (0.6, 0.6, 1.0), damp_stone_wall)

# three iron bars inside the recess, ends sunk into the stone
for bar_x in [-0.08, 0.12, 0.32]:
    make_vertical_cylinder("window_bar_iron", (bar_x, 2.3, 2.075), 0.012, 1.0, black_iron)

# ---------- the heavy oak chair (faces the camera, which is toward -y) ----------

# four thick square legs: front legs end at the arms, back legs rise into the tall back posts
for leg_x in [-0.27, 0.27]:
    make_box("chair_front_leg_oak", (leg_x, -0.27, 0.4), (0.08, 0.08, 0.8), dark_oak)
    make_box("chair_back_post_oak", (leg_x, 0.27, 0.7), (0.08, 0.08, 1.4), dark_oak)

# thick seat
make_box("chair_seat_oak", (0, 0, 0.5), (0.6, 0.6, 0.07), dark_oak)

# wooden crossbars between the legs
make_box("chair_front_crossbar_oak", (0, -0.27, 0.2), (0.46, 0.05, 0.05), dark_oak)
make_box("chair_back_crossbar_oak", (0, 0.27, 0.2), (0.46, 0.05, 0.05), dark_oak)
for side_x in [-0.27, 0.27]:
    make_box("chair_side_crossbar_oak", (side_x, 0, 0.2), (0.05, 0.46, 0.05), dark_oak)

# tall straight back: top rail, middle rail and upright slats
make_box("chair_top_rail_oak", (0, 0.27, 1.32), (0.5, 0.07, 0.16), dark_oak)
make_box("chair_middle_rail_oak", (0, 0.27, 0.95), (0.5, 0.05, 0.08), dark_oak)
for slat_x in [-0.12, 0, 0.12]:
    make_box("chair_back_slat_oak", (slat_x, 0.27, 1.12), (0.06, 0.04, 0.45), dark_oak)

# broad flat arms
for arm_x in [-0.27, 0.27]:
    make_box("chair_arm_oak", (arm_x, 0, 0.825), (0.13, 0.7, 0.05), dark_oak)

# loose leather straps with brass buckles: over each arm and hanging down its outer side, two per arm
for side_sign in [-1, 1]:
    for strap_y in [-0.18, 0.12]:
        make_box("chair_arm_strap_leather", (side_sign * 0.27, strap_y, 0.857), (0.15, 0.05, 0.012), cracked_leather)
        make_box("chair_arm_hanging_strap_leather", (side_sign * 0.345, strap_y, 0.68), (0.012, 0.05, 0.3), cracked_leather, 0.0, side_sign * 0.12)
        make_buckle("chair_arm_buckle_brass", (side_sign * 0.352, strap_y, 0.57), dull_brass)
    # a band around each front leg with a loose strap hanging from it
    make_box("chair_leg_band_leather", (side_sign * 0.27, -0.27, 0.32), (0.1, 0.1, 0.045), cracked_leather)
    make_box("chair_leg_hanging_strap_leather", (side_sign * 0.325, -0.27, 0.18), (0.012, 0.045, 0.28), cracked_leather, 0.0, side_sign * 0.1)
    make_buckle("chair_leg_buckle_brass", (side_sign * 0.33, -0.27, 0.3), dull_brass)

# ---------- thick black cable: from the back of the chair, across the floor, off the right side ----------

cable_curve = bpy.data.curves.new("cable_curve", "CURVE")
cable_curve.dimensions = "3D"
cable_curve.bevel_depth = 0.03
cable_curve.bevel_resolution = 4
cable_points = [(0, 0.32, 0.5), (0, 0.6, 0.03), (1.2, 0.5, 0.03), (2.6, 0.1, 0.03), (4.0, -0.2, 0.03)]
cable_spline = cable_curve.splines.new("BEZIER")
cable_spline.bezier_points.add(len(cable_points) - 1)
for cable_point, cable_location in zip(cable_spline.bezier_points, cable_points):
    cable_point.co = cable_location
    cable_point.handle_left_type = "AUTO"
    cable_point.handle_right_type = "AUTO"
cable_object = bpy.data.objects.new("cable_rubber", cable_curve)
bpy.context.collection.objects.link(cable_object)
cable_curve.materials.append(cracked_rubber)

# ---------- camera target: an empty at the chair, used for tracking and for the depth of field focus ----------

chair_target = bpy.data.objects.new("chair_target", None)
bpy.context.collection.objects.link(chair_target)
chair_target.location = (0, 0, 0.95)

# ---------- lights ----------

def make_light(name, light_type, location, energy, color):
    light_data = bpy.data.lights.new(name, light_type)
    light_data.energy = energy
    light_data.color = color
    light_object = bpy.data.objects.new(name, light_data)
    bpy.context.collection.objects.link(light_object)
    light_object.location = location
    return light_object

def aim_light_at(light_object, target_object):
    track_constraint = light_object.constraints.new("TRACK_TO")
    track_constraint.target = target_object
    track_constraint.track_axis = "TRACK_NEGATIVE_Z"
    track_constraint.up_axis = "UP_Y"

# key: a hard cold white spot far outside the window, shining through the bars onto the chair
beam_target = bpy.data.objects.new("beam_target", None)
bpy.context.collection.objects.link(beam_target)
window_beam = make_light("window_beam", "SPOT", (0.6, 10, 7.2), 12000, (0.85, 0.92, 1.0))
window_beam.data.spot_size = math.radians(14)
window_beam.data.spot_blend = 0.1
window_beam.data.shadow_soft_size = 0.02
if hasattr(window_beam.data, "volume_factor"):
    window_beam.data.volume_factor = 1.5
aim_light_at(window_beam, beam_target)

# the beam must always pass the window center (x=0.12 at y=2), so the light x follows the target x: light_x = 0.6 - 4 * target_x
# it slides from the left of the chair to the right across floor and chair, brightening then dimming
beam_slide_keys = [(1, -0.6, 6000), (middle_frame, 0.0, 14000), (total_frames, 0.6, 4500)]
for key_frame, target_x, beam_energy in beam_slide_keys:
    beam_target.location = (target_x, 0, 0.8)
    beam_target.keyframe_insert("location", frame=key_frame)
    window_beam.location = (0.6 - 4 * target_x, 10, 7.2)
    window_beam.keyframe_insert("location", frame=key_frame)
    window_beam.data.energy = beam_energy
    window_beam.data.keyframe_insert("energy", frame=key_frame)

# very faint cold blue fill from the ceiling
make_light("cold_fill", "AREA", (0, -1, 3.3), 350, (0.45, 0.6, 1.0)).data.size = 4.0

# dim cold rim light from behind-left to keep the outline of the chair
rim_light = make_light("cold_rim", "SPOT", (-1.5, 1.4, 2.6), 150, (0.6, 0.75, 1.0))
rim_light.data.spot_size = math.radians(40)
aim_light_at(rim_light, chair_target)

# ---------- dusty air and dust specks drifting in the beam ----------

air_volume_box = make_air_volume_box((0, -1.7, 1.75), (8.0, 8.6, 3.5), 0.03, 1.5)
dust_noise_node = air_volume_box.data.materials[0].node_tree.nodes["dust_noise"]
dust_noise_node.inputs["W"].default_value = 0.0
dust_noise_node.inputs["W"].keyframe_insert("default_value", frame=1)
dust_noise_node.inputs["W"].default_value = 3.0
dust_noise_node.inputs["W"].keyframe_insert("default_value", frame=total_frames)

# 250 tiny non-glowing specks scattered around the beam line from the window to the chair, they only show where light hits them
speck_mesh = bpy.data.meshes.new("dust_speck")
speck_editor = bmesh.new()
bmesh.ops.create_icosphere(speck_editor, subdivisions=1, radius=0.005)
speck_editor.to_mesh(speck_mesh)
speck_editor.free()
speck_mesh.materials.append(dust_speck_material)

random.seed(7)
beam_start_point = mathutils.Vector((0.12, 2.0, 2.08))
beam_end_point = mathutils.Vector((0.0, 0.0, 0.8))
for speck_index in range(250):
    along_beam = random.uniform(0.0, 1.0)
    speck_start = beam_start_point.lerp(beam_end_point, along_beam) + mathutils.Vector((random.uniform(-0.35, 0.35), random.uniform(-0.35, 0.35), random.uniform(-0.35, 0.35)))
    speck_object = bpy.data.objects.new("dust_speck_" + str(speck_index), speck_mesh)
    bpy.context.collection.objects.link(speck_object)
    speck_object.location = speck_start
    speck_object.keyframe_insert("location", frame=1)
    speck_object.location = speck_start + mathutils.Vector((random.uniform(0.05, 0.25), random.uniform(-0.15, 0.1), random.uniform(-0.3, -0.05)))
    speck_object.keyframe_insert("location", frame=total_frames)

# ---------- world: nearly black ----------

world = bpy.data.worlds.new("black_world")
scene.world = world
world.use_nodes = True
world.node_tree.nodes["Background"].inputs["Color"].default_value = (0.01, 0.015, 0.03, 1.0)
world.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.02

# ---------- camera: 50 mm lens, push in 4 m to 2.5 m, arc 25 degrees to the right, rise 1.1 m to 1.4 m, eased ----------

camera_data = bpy.data.cameras.new("camera")
camera = bpy.data.objects.new("camera", camera_data)
bpy.context.collection.objects.link(camera)
scene.camera = camera
camera_data.lens = 50
camera_data.dof.use_dof = True
camera_data.dof.focus_object = chair_target
camera_data.dof.aperture_fstop = 2.8
aim_light_at(camera, chair_target)

camera_key_count = 30
for key_index in range(camera_key_count + 1):
    progress = key_index / camera_key_count
    # smoothstep gives the ease in and ease out
    eased_progress = progress * progress * (3 - 2 * progress)
    distance_from_chair = 4.0 + (2.5 - 4.0) * eased_progress
    arc_angle = math.radians(25) * eased_progress
    camera_height = 1.1 + (1.4 - 1.1) * eased_progress
    camera.location = (distance_from_chair * math.sin(arc_angle), -distance_from_chair * math.cos(arc_angle), camera_height)
    camera.keyframe_insert("location", frame=round(1 + progress * (total_frames - 1)))

# ---------- render settings ----------

scene.render.engine = "BLENDER_EEVEE"
if hasattr(scene.eevee, "use_raytracing"):
    scene.eevee.use_raytracing = True
scene.eevee.use_volumetric_shadows = True
if hasattr(scene.eevee, "volumetric_tile_size"):
    scene.eevee.volumetric_tile_size = "2"
if hasattr(scene.eevee, "volumetric_samples"):
    scene.eevee.volumetric_samples = 64
if hasattr(scene.eevee, "volumetric_end"):
    scene.eevee.volumetric_end = 20.0
scene.eevee.taa_render_samples = 64
scene.view_settings.view_transform = "AgX"
scene.view_settings.exposure = 1.0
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
    scene.render.filepath = extra_arguments[1]
    bpy.app.handlers.render_post.append(lambda scene, *args: print(f"Rendered frame {scene.frame_current}/{total_frames}"))
    bpy.ops.render.render(animation=True)
else:
    scene.render.image_settings.media_type = "IMAGE"
    scene.render.image_settings.file_format = "JPEG"
    scene.render.filepath = output_folder + "/" + scene_name + ".jpg"
    scene.frame_set(middle_frame)
    bpy.ops.render.render(write_still=True)
