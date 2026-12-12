# Scene 3 of "elec": a small 1860s American railway telegraph office at night.
# A dark oak desk holds a brass telegraph key (the user's telegraph_key.glb), an assembled brass sounder,
# the 4 loose parts of a second sounder laid in a row, and a brass oil lamp (the user's antique-oil-lamp.zip).
# A plank wall behind the desk holds 2 coiled black wires on iron hooks. The lamp flickers while the camera pushes in.
#
# Still (middle frame):  blender --background --python scene_3.py
# Video (all frames):    blender --background --python scene_3.py -- video /Users/nimstay/Desktop/DEV/documentary_app/documentary-content/renders/elec/horizontal/scene_3.mp4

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

output_folder = "/Users/nimstay/Desktop/DEV/documentary_app/documentary-content/renders/elec/horizontal"
assets_folder = "/Users/nimstay/Desktop/DEV/documentary_app/documentary-content/assets/elec/horizontal"
polyhaven_cache_folder = output_folder + "/polyhaven_cache"
still_image_path = output_folder + "/scene_3.jpg"

telegraph_key_path = assets_folder + "/telegraph_key.glb"
oil_lamp_zip_path = assets_folder + "/antique-oil-lamp.zip"
oil_lamp_folder = assets_folder + "/antique-oil-lamp"
oil_lamp_fbx_path = oil_lamp_folder + "/source/oil_lamp.fbx"
oil_lamp_textures_folder = oil_lamp_folder + "/textures"

# change to 180 if the telegraph key knob ends up pointing away from the camera
telegraph_key_extra_rotation_degrees = 0

scene_duration_seconds = 15.68
frames_per_second = 24
total_frame_count = math.ceil(scene_duration_seconds * frames_per_second)
middle_frame_number = round(total_frame_count / 2)

# arguments after "--": nothing means still mode, "video <path>" means video mode
script_arguments = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
is_video_mode = len(script_arguments) >= 2 and script_arguments[0] == "video"

# ---------- layout (meters): desk centered on x = 0, its front edge at y = -0.35, +y goes away from the camera ----------

desk_width = 1.4
desk_depth = 0.7
desk_top_z = 0.80
desk_front_y = -desk_depth / 2
wall_front_y = desk_depth / 2 + 1.0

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
    bpy.ops.mesh.primitive_cylinder_add(vertices=40, radius=radius, depth=height, location=location, rotation=rotation)
    cylinder_object = bpy.context.object
    cylinder_object.name = cylinder_name
    return finish_object(cylinder_object, material, bevel_width, parent_object)

def make_ring(ring_name, ring_radius, wire_radius, location, rotation, material, parent_object):
    bpy.ops.mesh.primitive_torus_add(major_radius=ring_radius, minor_radius=wire_radius, major_segments=48, minor_segments=12, location=location, rotation=rotation)
    ring_object = bpy.context.object
    ring_object.name = ring_name
    return finish_object(ring_object, material, 0, parent_object)

def make_wire_from_points(wire_name, point_list, wire_radius, material, parent_object):
    # a round wire (curve with a bevel) that follows the given points
    curve_data = bpy.data.curves.new(wire_name, "CURVE")
    curve_data.dimensions = "3D"
    curve_data.bevel_depth = wire_radius
    curve_data.bevel_resolution = 3
    curve_data.use_fill_caps = True
    spline = curve_data.splines.new("POLY")
    spline.points.add(len(point_list) - 1)
    for spline_point, point_position in zip(spline.points, point_list):
        spline_point.co = (point_position[0], point_position[1], point_position[2], 1.0)
    wire_object = bpy.data.objects.new(wire_name, curve_data)
    bpy.context.scene.collection.objects.link(wire_object)
    wire_object.data.materials.append(material)
    wire_object.parent = parent_object
    return wire_object

def make_helix_points(helix_radius, turn_count, pitch_per_turn, points_per_turn, radius_wobble):
    # points of a spiral around the local Z axis, centered on z = 0
    # radius_wobble makes the loops slightly uneven like a hand wound or hand coiled wire
    helix_points = []
    total_point_count = int(turn_count * points_per_turn)
    for point_index in range(total_point_count + 1):
        angle = 2 * math.pi * point_index / points_per_turn
        wobbly_radius = helix_radius * (1 + radius_wobble * math.sin(point_index * 0.37))
        height = point_index / points_per_turn * pitch_per_turn - turn_count * pitch_per_turn / 2
        helix_points.append((wobbly_radius * math.cos(angle), wobbly_radius * math.sin(angle), height))
    return helix_points

# ---------- imported model helper ----------

def get_mesh_bounding_corners(mesh_objects):
    corners = []
    for mesh_object in mesh_objects:
        for corner in mesh_object.bound_box:
            corners.append(mesh_object.matrix_world @ mathutils.Vector(corner))
    return corners

def place_imported_model(new_objects, model_name, target_x, target_y, base_z, target_size, measure_height, align_long_side_to_y, extra_rotation_degrees):
    # hangs the imported objects on one empty, turns, scales and moves it so the model stands on base_z at target_x, target_y
    model_empty = new_empty(model_name, (0, 0, 0), (0, 0, 0), None)
    for new_object in new_objects:
        new_object.name = model_name + "_" + new_object.name
        if new_object.parent is None:
            new_object.parent = model_empty
    mesh_objects = [new_object for new_object in new_objects if new_object.type == "MESH"]
    bpy.context.view_layer.update()

    # turn the long side of the model toward the camera (along y) when asked
    corners = get_mesh_bounding_corners(mesh_objects)
    size_x = max(corner.x for corner in corners) - min(corner.x for corner in corners)
    size_y = max(corner.y for corner in corners) - min(corner.y for corner in corners)
    if align_long_side_to_y and size_x > size_y:
        model_empty.rotation_euler.z = math.pi / 2
    model_empty.rotation_euler.z += math.radians(extra_rotation_degrees)
    bpy.context.view_layer.update()

    # scale to the wanted height or the wanted length
    corners = get_mesh_bounding_corners(mesh_objects)
    if measure_height:
        current_size = max(corner.z for corner in corners) - min(corner.z for corner in corners)
    else:
        current_size = max(max(corner.x for corner in corners) - min(corner.x for corner in corners), max(corner.y for corner in corners) - min(corner.y for corner in corners))
    scale_factor = target_size / current_size
    model_empty.scale = (scale_factor, scale_factor, scale_factor)
    bpy.context.view_layer.update()

    # move so the model is centered on the target spot with its base on base_z
    corners = get_mesh_bounding_corners(mesh_objects)
    center_x = (max(corner.x for corner in corners) + min(corner.x for corner in corners)) / 2
    center_y = (max(corner.y for corner in corners) + min(corner.y for corner in corners)) / 2
    lowest_z = min(corner.z for corner in corners)
    model_empty.location = (target_x - center_x, target_y - center_y, base_z - lowest_z)
    bpy.context.view_layer.update()
    return mesh_objects

# ---------- telegraph sounder part builders ----------

def make_sounder_coil(coil_name, location, rotation, parent_object):
    # one electromagnet coil with its axis along local Z: iron core, black end discs and visible copper windings
    coil_empty = new_empty(coil_name, location, rotation, parent_object)
    make_cylinder(coil_name + "_iron_core", 0.0045, 0.056, (0, 0, 0), (0, 0, 0), rough_iron, 0.0008, coil_empty)
    for end_disc_z in [-0.0245, 0.0245]:
        make_cylinder(coil_name + "_end_disc", 0.0145, 0.003, (0, 0, end_disc_z), (0, 0, 0), black_hard_rubber, 0.0006, coil_empty)
    # a filled copper body under the outer winding so no gaps show between the turns
    make_cylinder(coil_name + "_inner_winding", 0.0105, 0.046, (0, 0, 0), (0, 0, 0), copper_winding, 0, coil_empty)
    outer_winding_points = make_helix_points(0.0115, 23, 0.0019, 24, 0.01)
    make_wire_from_points(coil_name + "_outer_winding", outer_winding_points, 0.0009, copper_winding, coil_empty)
    return coil_empty

def make_sounder_lever(lever_name, location, rotation, parent_object):
    # the brass lever arm along local X with the iron armature bar under it and the pivot axle through its back end
    lever_empty = new_empty(lever_name, location, rotation, parent_object)
    make_box(lever_name + "_brass_arm", 0.12, 0.008, 0.007, (0, 0, 0), (0, 0, 0), polished_brass, 0.0015, lever_empty)
    make_box(lever_name + "_iron_armature", 0.012, 0.045, 0.006, (-0.015, 0, -0.0065), (0, 0, 0), rough_iron, 0.0012, lever_empty)
    make_cylinder(lever_name + "_pivot_axle", 0.002, 0.068, (0.045, 0, 0), (math.pi / 2, 0, 0), polished_brass, 0.0004, lever_empty)
    make_cylinder(lever_name + "_striker_tip", 0.0045, 0.012, (-0.058, 0, 0), (0, 0, 0), polished_brass, 0.0008, lever_empty)
    return lever_empty

def make_sounder_base(base_name, location, rotation, parent_object):
    # a small waxed oak base along local X, origin on its bottom, with 2 brass terminal screws at the front
    base_empty = new_empty(base_name, location, rotation, parent_object)
    make_box(base_name + "_oak_block", 0.15, 0.08, 0.018, (0, 0, 0.009), (0, 0, 0), oak_small_parts, 0.003, base_empty)
    for terminal_x in [-0.06, 0.06]:
        make_cylinder(base_name + "_terminal_screw", 0.005, 0.006, (terminal_x, -0.03, 0.021), (0, 0, 0), polished_brass, 0.001, base_empty)
    return base_empty

def make_assembled_sounder(sounder_name, center_x, center_y, base_z):
    # the complete sounder: base, iron yoke, 2 upright coils, lever on pivot posts, stop stirrup and return spring
    sounder_empty = new_empty(sounder_name, (center_x, center_y, base_z), (0, 0, 0), None)
    base_top_z = 0.018
    make_sounder_base(sounder_name + "_base", (0, 0, 0), (0, 0, 0), sounder_empty)
    make_box(sounder_name + "_iron_yoke", 0.03, 0.065, 0.004, (-0.015, 0, base_top_z + 0.002), (0, 0, 0), rough_iron, 0.001, sounder_empty)
    for coil_y in [-0.018, 0.018]:
        make_sounder_coil(sounder_name + "_coil", (-0.015, coil_y, base_top_z + 0.004 + 0.028), (0, 0, 0), sounder_empty)

    # the lever rests just above the coil tops
    lever_z = base_top_z + 0.004 + 0.056 + 0.0095 + 0.003
    make_sounder_lever(sounder_name + "_lever", (0, 0, lever_z), (0, 0, 0), sounder_empty)

    # 2 pivot posts holding the axle at the back of the lever
    pivot_post_height = lever_z - base_top_z + 0.008
    for pivot_post_y in [-0.03, 0.03]:
        make_cylinder(sounder_name + "_pivot_post", 0.004, pivot_post_height, (0.045, pivot_post_y, base_top_z + pivot_post_height / 2), (0, 0, 0), polished_brass, 0.0008, sounder_empty)

    # the stop stirrup at the front end: 2 posts, a cross bar over the lever and a stop screw with a knurled head
    stirrup_top_z = lever_z + 0.014
    for stirrup_post_y in [-0.012, 0.012]:
        make_cylinder(sounder_name + "_stirrup_post", 0.003, stirrup_top_z - base_top_z, (-0.058, stirrup_post_y, (stirrup_top_z + base_top_z) / 2), (0, 0, 0), polished_brass, 0.0006, sounder_empty)
    make_box(sounder_name + "_stirrup_bar", 0.01, 0.032, 0.005, (-0.058, 0, stirrup_top_z), (0, 0, 0), polished_brass, 0.001, sounder_empty)
    make_cylinder(sounder_name + "_stop_screw", 0.0022, 0.014, (-0.058, 0, stirrup_top_z + 0.006), (0, 0, 0), polished_brass, 0.0004, sounder_empty)
    make_cylinder(sounder_name + "_stop_screw_head", 0.006, 0.004, (-0.058, 0, stirrup_top_z + 0.014), (0, 0, 0), polished_brass, 0.0008, sounder_empty)

    # the steel return spring between the base and the lever
    spring_length = lever_z - base_top_z - 0.004
    spring_points = make_helix_points(0.003, spring_length / 0.0018, 0.0018, 16, 0.0)
    make_wire_from_points(sounder_name + "_return_spring", spring_points, 0.0005, rough_iron, new_empty(sounder_name + "_spring_pivot", (0.025, 0, base_top_z + spring_length / 2), (0, 0, 0), sounder_empty))
    return sounder_empty

# ---------- start from an empty scene ----------

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene

# ---------- materials ----------

oak_desk = make_material("oak_desk", (0.45, 0.30, 0.20, 1), 0.0, 0.45)
oak_small_parts = make_material("oak_small_parts", (0.45, 0.30, 0.20, 1), 0.0, 0.45)
plank_wall = make_material("plank_wall", (0.12, 0.08, 0.05, 1), 0.0, 0.85)
floor_planks = make_material("floor_planks", (0.10, 0.07, 0.05, 1), 0.0, 0.8)
polished_brass = make_material("polished_brass", (0.85, 0.60, 0.28, 1), 1.0, 0.22)
copper_winding = make_material("copper_winding", (0.72, 0.36, 0.20, 1), 1.0, 0.35)
rough_iron = make_material("rough_iron", (0.10, 0.09, 0.085, 1), 0.9, 0.65)
black_hard_rubber = make_material("black_hard_rubber", (0.02, 0.018, 0.016, 1), 0.0, 0.4)
black_cloth_wire = make_material("black_cloth_wire", (0.015, 0.014, 0.013, 1), 0.0, 0.7)

# waxed oak: a thin glossy coat on top of the wood
for waxed_oak_material in [oak_desk, oak_small_parts]:
    waxed_oak_material.node_tree.nodes.get("Principled BSDF").inputs["Coat Weight"].default_value = 0.3
    waxed_oak_material.node_tree.nodes.get("Principled BSDF").inputs["Coat Roughness"].default_value = 0.3

# the little lamp flame glows orange
flame_glow = make_material("flame_glow", (1.0, 0.55, 0.2, 1), 0.0, 0.5)
flame_principled_node = flame_glow.node_tree.nodes.get("Principled BSDF")
flame_principled_node.inputs["Emission Color"].default_value = (1.0, 0.5, 0.15, 1)
flame_base_emission_strength = 25.0
flame_principled_node.inputs["Emission Strength"].default_value = flame_base_emission_strength

# ---------- floor ----------

make_box("floor_planks", 6.0, 6.0, 0.02, (0, 0, -0.01), (0, 0, 0), floor_planks, 0.002, None)

# ---------- dark oak pedestal desk: top, 2 drawer pedestals, a center drawer and ring pulls in brass ----------

desk_top_thickness = 0.035
make_box("desk_top", desk_width, desk_depth, desk_top_thickness, (0, 0, desk_top_z - desk_top_thickness / 2), (0, 0, 0), oak_desk, 0.008, None)

pedestal_width = 0.38
pedestal_depth = 0.62
pedestal_top_z = desk_top_z - desk_top_thickness
plinth_height = 0.06
pedestal_front_y = -pedestal_depth / 2
drawer_front_thickness = 0.022

def make_drawer_front(drawer_name, center_x, center_z, front_width, front_height):
    # a raised drawer front with a brass rosette, knob and hanging ring pull in its middle
    make_box(drawer_name, front_width, drawer_front_thickness, front_height, (center_x, pedestal_front_y - drawer_front_thickness / 2, center_z), (0, 0, 0), oak_desk, 0.005, None)
    drawer_face_y = pedestal_front_y - drawer_front_thickness
    make_cylinder(drawer_name + "_handle_rosette", 0.014, 0.003, (center_x, drawer_face_y - 0.0015, center_z + 0.02), (math.pi / 2, 0, 0), polished_brass, 0.0008, None)
    make_cylinder(drawer_name + "_handle_knob", 0.005, 0.012, (center_x, drawer_face_y - 0.006, center_z + 0.02), (math.pi / 2, 0, 0), polished_brass, 0.001, None)
    make_ring(drawer_name + "_handle_ring", 0.016, 0.0025, (center_x, drawer_face_y - 0.011, center_z + 0.004), (math.pi / 2, 0, 0), polished_brass, None)

for pedestal_x in [-desk_width / 2 + pedestal_width / 2 + 0.03, desk_width / 2 - pedestal_width / 2 - 0.03]:
    make_box("desk_pedestal", pedestal_width, pedestal_depth, pedestal_top_z - plinth_height, (pedestal_x, 0, plinth_height + (pedestal_top_z - plinth_height) / 2), (0, 0, 0), oak_desk, 0.006, None)
    make_box("desk_plinth", pedestal_width + 0.02, pedestal_depth + 0.02, plinth_height, (pedestal_x, 0, plinth_height / 2), (0, 0, 0), oak_desk, 0.006, None)
    # 3 drawers stacked in each pedestal
    drawer_slot_height = (pedestal_top_z - plinth_height) / 3
    for drawer_index in range(3):
        make_drawer_front("desk_drawer", pedestal_x, plinth_height + drawer_slot_height * (drawer_index + 0.5), pedestal_width - 0.04, drawer_slot_height - 0.02)

# the wide center drawer over the knee space and the back panel behind the knee space
knee_space_width = desk_width - 2 * (pedestal_width + 0.03)
center_drawer_height = 0.1
make_box("desk_center_drawer_box", knee_space_width, pedestal_depth, center_drawer_height, (0, 0, pedestal_top_z - center_drawer_height / 2), (0, 0, 0), oak_desk, 0.004, None)
make_drawer_front("desk_center_drawer", 0, pedestal_top_z - center_drawer_height / 2, knee_space_width - 0.04, center_drawer_height - 0.02)
make_box("desk_back_panel", knee_space_width, 0.02, pedestal_top_z - center_drawer_height, (0, pedestal_depth / 2 - 0.01, (pedestal_top_z - center_drawer_height) / 2), (0, 0, 0), oak_desk, 0.004, None)

# ---------- plank wall 1 m behind the desk: separate vertical boards joined into one object ----------

random.seed(3)
wall_board_objects = []
board_width = 0.14
board_count = 24
for board_index in range(board_count):
    board_x = -board_count * board_width / 2 + board_width * (board_index + 0.5)
    # each board sits a few millimeters in or out so the wall looks hand built
    board_y = wall_front_y + 0.0125 + random.uniform(-0.003, 0.003)
    wall_board_objects.append(make_box("wall_plank_board", board_width - 0.004, 0.025, 2.8, (board_x, board_y, 1.4), (0, 0, 0), plank_wall, 0.003, None))

bpy.ops.object.select_all(action="DESELECT")
for wall_board_object in wall_board_objects:
    wall_board_object.select_set(True)
bpy.context.view_layer.objects.active = wall_board_objects[0]
bpy.ops.object.join()
bpy.context.object.name = "wall_planks"

# ---------- 2 iron hooks on the wall, each holding a coiled black wire ----------

hook_z = 1.12
coiled_wire_radius = 0.085
for hook_index, hook_x in enumerate([-0.35, 0.30]):
    # round iron plate on the wall and a bent iron arm sticking out toward the camera
    make_cylinder("hook_wall_plate", 0.018, 0.006, (hook_x, wall_front_y - 0.003, hook_z), (math.pi / 2, 0, 0), rough_iron, 0.0015, None)
    hook_arm_points = [(hook_x, wall_front_y, hook_z), (hook_x, wall_front_y - 0.04, hook_z), (hook_x, wall_front_y - 0.07, hook_z + 0.004), (hook_x, wall_front_y - 0.082, hook_z + 0.016), (hook_x, wall_front_y - 0.086, hook_z + 0.03)]
    make_wire_from_points("hook_iron_arm", hook_arm_points, 0.0045, rough_iron, None)

    # the coil: about 7 uneven loops hanging over the hook arm, its axis pointing from the wall toward the camera
    wire_loop_points = make_helix_points(coiled_wire_radius, 7, 0.0065, 32, 0.04 + 0.02 * hook_index)
    wire_coil_pivot = new_empty("wire_coil_" + str(hook_index), (hook_x, wall_front_y - 0.045, hook_z - coiled_wire_radius + 0.0045), (-math.pi / 2, 0, 0), None)
    make_wire_from_points("wire_coil_black_" + str(hook_index), wire_loop_points, 0.0035, black_cloth_wire, wire_coil_pivot)

# ---------- assembled brass sounder 20 cm right of the key ----------

make_assembled_sounder("prop_sounder", 0.20, 0.0, desk_top_z)

# ---------- 4 loose sounder parts in a neat row on the left third, 6 cm apart ----------

parts_row_y = -0.02
parts_gap = 0.06
# each part with the width it takes along x when laid flat
loose_part_list = [("base", 0.08), ("coil_a", 0.056), ("coil_b", 0.056), ("lever", 0.068)]
row_start_x = -0.67
running_x = row_start_x
for part_kind, part_width in loose_part_list:
    part_center_x = running_x + part_width / 2
    if part_kind == "base":
        # base turned so its long side points at the camera
        make_sounder_base("prop_loose_base", (part_center_x, parts_row_y, desk_top_z), (0, 0, math.pi / 2), None)
    elif part_kind.startswith("coil"):
        # coil lying on its side, axis along x, so the windings face the camera
        make_sounder_coil("prop_loose_" + part_kind, (part_center_x, parts_row_y, desk_top_z + 0.0145), (0, math.pi / 2, 0), None)
    else:
        # lever lying flat on its armature, pointing at the camera
        make_sounder_lever("prop_loose_lever", (part_center_x, parts_row_y, desk_top_z + 0.0095), (0, 0, math.pi / 2), None)
    running_x = running_x + part_width + parts_gap
parts_row_center_x = (row_start_x + running_x - parts_gap) / 2

# ---------- the user's telegraph key: 15 cm long, flat in the desk center, pointing at the camera ----------

objects_before_key = set(bpy.data.objects)
bpy.ops.import_scene.gltf(filepath=telegraph_key_path)
telegraph_key_objects = [new_object for new_object in bpy.data.objects if new_object not in objects_before_key]
place_imported_model(telegraph_key_objects, "prop_telegraph_key", 0.0, -0.03, desk_top_z, 0.15, False, True, telegraph_key_extra_rotation_degrees)

# ---------- the user's antique oil lamp: upright on the right edge of the desk ----------

# extract the zip once into a folder next to it
if not os.path.exists(oil_lamp_folder):
    zipfile.ZipFile(oil_lamp_zip_path).extractall(oil_lamp_folder)

objects_before_lamp = set(bpy.data.objects)
bpy.ops.import_scene.fbx(filepath=oil_lamp_fbx_path)
oil_lamp_objects = [new_object for new_object in bpy.data.objects if new_object not in objects_before_lamp]
lamp_x = 0.56
lamp_y = 0.12
lamp_height = 0.45
oil_lamp_mesh_objects = place_imported_model(oil_lamp_objects, "lamp_oil_lamp", lamp_x, lamp_y, desk_top_z, lamp_height, True, False, 0)

def setup_oil_lamp_material(material):
    # rebuilds the lamp material from the texture files that came in the zip (brass, sooty glass with opacity)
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
world.node_tree.nodes["Background"].inputs["Color"].default_value = (0.003, 0.0035, 0.005, 1.0)
world.node_tree.nodes["Background"].inputs["Strength"].default_value = 1.0

# ---------- lights ----------

# main light: a warm orange point light inside the lamp chimney, a wide radius keeps the shadows soft
bpy.ops.object.light_add(type="POINT", location=(chimney_center_x, chimney_center_y, flame_z + 0.012))
lamp_light = bpy.context.object
lamp_light.name = "lamp_chimney_light"
lamp_light.data.color = (1.0, 0.55, 0.22)
lamp_base_energy = 18.0
lamp_light.data.energy = lamp_base_energy
lamp_light.data.shadow_soft_size = 0.04

# the desk center is the point the camera and the moonlight look at
desk_look_target = new_empty("desk_look_target", (0, 0, 0.84), (0, 0, 0), None)

# very faint cool blue moonlight from a window on the left
bpy.ops.object.light_add(type="AREA", location=(-2.2, -0.4, 1.7))
moon_window_light = bpy.context.object
moon_window_light.name = "moon_window_light"
moon_window_light.data.shape = "RECTANGLE"
moon_window_light.data.size = 0.6
moon_window_light.data.size_y = 1.0
moon_window_light.data.color = (0.5, 0.65, 1.0)
moon_window_light.data.energy = 6.0
moon_track_constraint = moon_window_light.constraints.new("TRACK_TO")
moon_track_constraint.target = desk_look_target
moon_track_constraint.track_axis = "TRACK_NEGATIVE_Z"
moon_track_constraint.up_axis = "UP_Y"

# the lamp flickers slightly: a new random brightness every 2 frames for the light and the flame
random.seed(11)
flame_strength_input = flame_principled_node.inputs["Emission Strength"]
for flicker_frame in range(1, total_frame_count + 1, 2):
    flicker_factor = random.uniform(0.86, 1.08)
    lamp_light.data.energy = lamp_base_energy * flicker_factor
    lamp_light.data.keyframe_insert("energy", frame=flicker_frame)
    flame_strength_input.default_value = flame_base_emission_strength * flicker_factor
    flame_strength_input.keyframe_insert("default_value", frame=flicker_frame)

# ---------- camera: 0.95 m high, 50 mm lens, push in from 1.2 m to 0.8 m from the desk front ----------

bpy.ops.object.camera_add(location=(0, desk_front_y - 1.2, 0.95))
camera = bpy.context.object
scene.camera = camera
camera.data.lens = 50
camera_track_constraint = camera.constraints.new("TRACK_TO")
camera_track_constraint.target = desk_look_target
camera_track_constraint.track_axis = "TRACK_NEGATIVE_Z"
camera_track_constraint.up_axis = "UP_Y"

camera.location = (0, desk_front_y - 1.2, 0.95)
camera.keyframe_insert("location", frame=1)
camera.location = (0, desk_front_y - 0.8, 0.95)
camera.keyframe_insert("location", frame=total_frame_count)

# shallow depth of field, focused on the row of loose sounder parts
parts_focus_target = new_empty("parts_focus_target", (parts_row_center_x, parts_row_y, desk_top_z + 0.01), (0, 0, 0), None)
camera.data.dof.use_dof = True
camera.data.dof.focus_object = parts_focus_target
camera.data.dof.aperture_fstop = 2.0

# ---------- Poly Haven textures: oak for the desk and sounder bases, planks for the wall and floor ----------

oak_asset_id = find_asset_id("textures", ["oak_veneer", "oak", "fine_grained_wood", "wood_table"])
planks_asset_id = find_asset_id("textures", ["weathered_planks", "old_planks", "wood_planks", "planks"])

# dark stained waxed oak
if oak_asset_id is not None:
    apply_polyhaven_texture(oak_desk, oak_asset_id, 1.5, (0.35, 0.21, 0.13, 1), 0.85)
    apply_polyhaven_texture(oak_small_parts, oak_asset_id, 4.0, (0.40, 0.25, 0.15, 1), 0.8)
else:
    apply_procedural_variation(oak_desk, 40.0, 4.0)
    apply_procedural_variation(oak_small_parts, 80.0, 4.0)

# rough dark stained planks
if planks_asset_id is not None:
    apply_polyhaven_texture(plank_wall, planks_asset_id, 0.5, (0.25, 0.17, 0.12, 1), 1.0)
    apply_polyhaven_texture(floor_planks, planks_asset_id, 0.6, (0.18, 0.13, 0.09, 1), 1.0)
else:
    apply_procedural_variation(plank_wall, 10.0, 0.2)
    apply_procedural_variation(floor_planks, 10.0, 4.0)

# scratched polished brass, slightly tarnished copper and worn iron get fine procedural streaks and spots
apply_procedural_variation(polished_brass, 300.0, 20.0)
apply_procedural_variation(copper_winding, 200.0, 1.0)
apply_procedural_variation(rough_iron, 120.0, 1.0)
apply_procedural_variation(black_cloth_wire, 300.0, 1.0)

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
