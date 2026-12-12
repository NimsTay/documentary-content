# Scene 28: close-up of a dark 1890s office desk at night, lit by an oil lamp, sepia look, slow push in with a left arc
# Still (middle frame):  blender --background --python scene_28.py
# Video:                 blender --background --python scene_28.py -- video /path/to/scene_28.mp4
# Notes: the lamp comes from the user's fbx, the document, coins, desk and wall are built here.
# The camera and light animation run over the whole scene length (the prompt says 120 frames, the scene is longer).
# At 85 mm the frame is only about 0.4 m wide at 1 m, so the coins and lamp sit near the frame edges at the start.

import bpy
import math
import os
import sys
import json
import random
import urllib.request
import mathutils

output_folder = "/Users/nimstay/Desktop/DEV/documentary_app/documentary-content/renders/elec/horizontal"
assets_folder = "/Users/nimstay/Desktop/DEV/documentary_app/documentary-content/assets/elec/horizontal"
scene_name = "scene_28"
lamp_fbx_path = assets_folder + "/antique-oil-lamp/source/oil_lamp.fbx"
polyhaven_cache_folder = output_folder + "/polyhaven_cache"

frames_per_second = 24
duration_seconds = 16.08
total_frames = math.ceil(duration_seconds * frames_per_second)
print(f"Total frames: {total_frames}")

# mode comes from the arguments after "--"
extra_arguments = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
is_video_mode = len(extra_arguments) >= 2 and extra_arguments[0] == "video"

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

    # object coordinates with box projection, so the shapes do not need UV maps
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

    bump_node = nodes.new("ShaderNodeBump")
    bump_node.inputs["Strength"].default_value = 0.2
    links.new(noise_node.outputs["Fac"], bump_node.inputs["Height"])
    links.new(bump_node.outputs["Normal"], principled_node.inputs["Normal"])

# ---------- shape and material helper functions ----------

def make_material(material_name, base_color, roughness, metallic):
    material = bpy.data.materials.new(material_name)
    material.use_nodes = True
    principled_node = material.node_tree.nodes["Principled BSDF"]
    principled_node.inputs["Base Color"].default_value = base_color
    principled_node.inputs["Roughness"].default_value = roughness
    principled_node.inputs["Metallic"].default_value = metallic
    return material

def finish_shape(shape, material, bevel_width):
    # smooth shading, a small bevel so edges catch light, and the material
    for polygon in shape.data.polygons:
        polygon.use_smooth = True
    if bevel_width > 0:
        bevel_modifier = shape.modifiers.new("edge_bevel", "BEVEL")
        bevel_modifier.width = bevel_width
        bevel_modifier.segments = 3
    shape.data.materials.append(material)
    return shape

def make_box(shape_name, size_xyz, location_xyz, material, bevel_width, rotation_z=0.0):
    bpy.ops.mesh.primitive_cube_add(size=1, location=location_xyz, rotation=(0, 0, rotation_z))
    box = bpy.context.object
    box.name = shape_name
    box.scale = size_xyz
    # apply the scale so the bevel is the same width on every side
    bpy.ops.object.transform_apply(scale=True)
    return finish_shape(box, material, bevel_width)

def make_torus(shape_name, major_radius, minor_radius, location_xyz, material, rotation_z=0.0):
    bpy.ops.mesh.primitive_torus_add(major_radius=major_radius, minor_radius=minor_radius, location=location_xyz, rotation=(0, 0, rotation_z))
    torus = bpy.context.object
    torus.name = shape_name
    return finish_shape(torus, material, 0)

def get_mesh_bounding_corners(mesh_objects):
    corners = []
    for mesh_object in mesh_objects:
        for corner in mesh_object.bound_box:
            corners.append(mesh_object.matrix_world @ mathutils.Vector(corner))
    return corners

# ---------- start from an empty scene ----------

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
random.seed(28)

# ---------- materials ----------

dark_walnut = make_material("dark_walnut", (0.12, 0.06, 0.03, 1), 0.45, 0.0)
dark_green_leather = make_material("dark_green_leather", (0.03, 0.09, 0.05, 1), 0.5, 0.0)
cream_paper = make_material("cream_paper", (0.9, 0.84, 0.66, 1), 0.85, 0.0)
yellowed_paper_edge = make_material("yellowed_paper_edge", (0.75, 0.6, 0.32, 1), 0.9, 0.0)
polished_gold = make_material("polished_gold", (1.0, 0.77, 0.25, 1), 0.2, 1.0)
ribbon_red = make_material("ribbon_red", (0.3, 0.03, 0.04, 1), 0.5, 0.0)

# Poly Haven textures: material: (search keywords, texture repeats per meter, tint color, tint amount)
texture_plan = {
    dark_walnut: (["walnut", "dark_wood", "wood_table", "wood"], 1.5, (0.5, 0.35, 0.28, 1), 1.0),
    dark_green_leather: (["leather"], 3.0, (0.08, 0.3, 0.14, 1), 1.0),
    cream_paper: (["paper", "cardboard"], 4.0, (1.0, 0.93, 0.75, 1), 1.0),
    yellowed_paper_edge: (["paper", "cardboard"], 4.0, (0.9, 0.7, 0.35, 1), 1.0),
}
for material, (keywords, tiles_per_meter, tint_color, tint_amount) in texture_plan.items():
    texture_asset_id = find_asset_id("textures", keywords)
    if texture_asset_id is None:
        apply_procedural_variation(material)
    else:
        apply_polyhaven_texture(material, texture_asset_id, tiles_per_meter, tint_color, tint_amount)

# ---------- desk: walnut top with beveled edges, leather inlay, body below ----------

desk_top_height = 0.75
leather_top_height = desk_top_height + 0.004
make_box("desk_top", (1.6, 0.8, 0.06), (0, 0, desk_top_height - 0.03), dark_walnut, 0.012)
make_box("desk_leather_inlay", (1.2, 0.6, 0.004), (0, 0, desk_top_height + 0.002), dark_green_leather, 0.0012)
make_box("desk_body", (1.5, 0.7, 0.62), (0, 0, 0.38), dark_walnut, 0.01)

# ---------- dark wood paneling 1 m behind the document ----------

make_box("wall_backing", (6.0, 0.05, 3.0), (0, 1.0, 1.4), dark_walnut, 0.0)
for panel_index in range(9):
    panel_x = -2.0 + panel_index * 0.5
    make_box("wall_panel_" + str(panel_index), (0.4, 0.03, 1.4), (panel_x, 0.96, 1.3), dark_walnut, 0.01)

# ---------- contract document: stacked page edges, curled top page, ribbon tie ----------

page_width = 0.21
page_length = 0.30
page_thickness = 0.0025
lower_page_count = 11
stack_height = (lower_page_count + 1) * page_thickness

# lower pages are slightly shifted and turned, so the page edges look layered; yellowed edges
for page_index in range(lower_page_count):
    page_z = leather_top_height + (page_index + 0.5) * page_thickness
    page_offset_x = random.uniform(-0.0015, 0.0015)
    page_offset_y = random.uniform(-0.0015, 0.0015)
    page_turn = random.uniform(-0.01, 0.01)
    make_box("document_page_" + str(page_index), (page_width, page_length, page_thickness * 0.95), (page_offset_x, page_offset_y, page_z), yellowed_paper_edge, 0.0003, page_turn)

# top page: a grid whose right side curls up a little, thickened with a solidify modifier
bpy.ops.mesh.primitive_grid_add(x_subdivisions=24, y_subdivisions=34, size=1, location=(0, 0, leather_top_height + stack_height - 0.001))
top_page = bpy.context.object
top_page.name = "document_top_page"
top_page.scale = (page_width, page_length, 1)
bpy.ops.object.transform_apply(scale=True)
for vertex in top_page.data.vertices:
    curl_distance = max(vertex.co.x - 0.03, 0.0) / (page_width / 2 - 0.03)
    vertex.co.z += 0.014 * curl_distance * curl_distance
top_page.modifiers.new("page_thickness", "SOLIDIFY").thickness = 0.0015
finish_shape(top_page, cream_paper, 0)

# ribbon tie: a strip over the top, strips down the front and back edges, a small bow
ribbon_x = -0.045
ribbon_top_z = leather_top_height + stack_height + 0.001
make_box("ribbon_top_strip", (0.014, page_length + 0.004, 0.0015), (ribbon_x, 0, ribbon_top_z), ribbon_red, 0.0003)
make_box("ribbon_front_strip", (0.014, 0.0015, stack_height), (ribbon_x, -page_length / 2 - 0.001, leather_top_height + stack_height / 2), ribbon_red, 0.0003)
make_box("ribbon_back_strip", (0.014, 0.0015, stack_height), (ribbon_x, page_length / 2 + 0.001, leather_top_height + stack_height / 2), ribbon_red, 0.0003)
make_torus("ribbon_bow_left_loop", 0.011, 0.0028, (ribbon_x - 0.011, 0, ribbon_top_z + 0.003), ribbon_red)
make_torus("ribbon_bow_right_loop", 0.011, 0.0028, (ribbon_x + 0.011, 0, ribbon_top_z + 0.003), ribbon_red)
make_box("ribbon_bow_knot", (0.01, 0.01, 0.006), (ribbon_x, 0, ribbon_top_z + 0.003), ribbon_red, 0.002)
make_box("ribbon_tail_one", (0.005, 0.035, 0.0012), (ribbon_x - 0.006, -0.025, ribbon_top_z + 0.001), ribbon_red, 0.0002, 0.3)
make_box("ribbon_tail_two", (0.005, 0.035, 0.0012), (ribbon_x + 0.006, -0.025, ribbon_top_z + 0.001), ribbon_red, 0.0002, -0.3)

# ---------- stack of 3 gold coins on the left, edges aligned, raised rims, no lettering ----------

coin_x = -0.165
coin_y = 0.0
coin_radius = 0.022
coin_thickness = 0.003
for coin_index in range(3):
    coin_z = leather_top_height + coin_thickness / 2 + coin_index * (coin_thickness + 0.0004)
    bpy.ops.mesh.primitive_cylinder_add(radius=coin_radius, depth=coin_thickness, vertices=48, location=(coin_x, coin_y, coin_z))
    coin_disc = bpy.context.object
    coin_disc.name = "coin_disc_" + str(coin_index)
    finish_shape(coin_disc, polished_gold, 0.0004)
    # raised rim rings on the top and bottom faces
    make_torus("coin_rim_top_" + str(coin_index), coin_radius - 0.0015, 0.0011, (coin_x, coin_y, coin_z + coin_thickness / 2), polished_gold)
    make_torus("coin_rim_bottom_" + str(coin_index), coin_radius - 0.0015, 0.0011, (coin_x, coin_y, coin_z - coin_thickness / 2), polished_gold)

# ---------- brass oil lamp on the right (user's fbx), scaled to 0.3 m tall and stood on the desk ----------

lamp_x = 0.17
lamp_y = 0.06
lamp_height = 0.30
objects_before_lamp_import = set(bpy.data.objects)
bpy.ops.import_scene.fbx(filepath=lamp_fbx_path)
lamp_objects = [new_object for new_object in bpy.data.objects if new_object not in objects_before_lamp_import]
lamp_pivot = bpy.data.objects.new("lamp_pivot", None)
scene.collection.objects.link(lamp_pivot)
for lamp_object in lamp_objects:
    lamp_object.name = "lamp_" + lamp_object.name
    if lamp_object.parent is None:
        lamp_object.parent = lamp_pivot
lamp_meshes = [lamp_object for lamp_object in lamp_objects if lamp_object.type == "MESH"]
bpy.context.view_layer.update()

# scale the pivot so the lamp is 0.3 m tall, then move it so its base center sits at the lamp spot on the leather
lamp_corners = get_mesh_bounding_corners(lamp_meshes)
imported_lamp_height = max(corner.z for corner in lamp_corners) - min(corner.z for corner in lamp_corners)
lamp_pivot.scale = (lamp_height / imported_lamp_height,) * 3
bpy.context.view_layer.update()
lamp_corners = get_mesh_bounding_corners(lamp_meshes)
lamp_center_x = (max(corner.x for corner in lamp_corners) + min(corner.x for corner in lamp_corners)) / 2
lamp_center_y = (max(corner.y for corner in lamp_corners) + min(corner.y for corner in lamp_corners)) / 2
lamp_lowest_z = min(corner.z for corner in lamp_corners)
lamp_pivot.location = (lamp_x - lamp_center_x, lamp_y - lamp_center_y, leather_top_height - lamp_lowest_z)

# the lamp light sits inside the chimney, so the lamp itself must not block it
for lamp_mesh in lamp_meshes:
    lamp_mesh.visible_shadow = False

# ---------- lights ----------

flame_position = (lamp_x, lamp_y, leather_top_height + 0.14)
lamp_full_strength = 120.0
fill_start_strength = 15.0
fill_end_strength = 70.0

# warm orange point light inside the chimney: the main light, fading to half over the scene
bpy.ops.object.light_add(type="POINT", location=flame_position)
lamp_light = bpy.context.object
lamp_light.name = "lamp_flame_light"
lamp_light.data.color = (1.0, 0.5, 0.15)
lamp_light.data.shadow_soft_size = 0.03
lamp_light.data.energy = lamp_full_strength
lamp_light.data.keyframe_insert("energy", frame=1)
lamp_light.data.energy = lamp_full_strength / 2
lamp_light.data.keyframe_insert("energy", frame=total_frames)

# small glowing flame so the chimney looks lit (fades with the light)
flame_material = make_material("lamp_flame_glow", (1.0, 0.5, 0.1, 1), 0.5, 0.0)
flame_principled = flame_material.node_tree.nodes["Principled BSDF"]
flame_principled.inputs["Emission Color"].default_value = (1.0, 0.45, 0.1, 1)
flame_principled.inputs["Emission Strength"].default_value = 30.0
flame_principled.inputs["Emission Strength"].keyframe_insert("default_value", frame=1)
flame_principled.inputs["Emission Strength"].default_value = 15.0
flame_principled.inputs["Emission Strength"].keyframe_insert("default_value", frame=total_frames)
bpy.ops.mesh.primitive_uv_sphere_add(radius=0.008, location=flame_position)
flame_shape = bpy.context.object
flame_shape.name = "lamp_flame"
flame_shape.scale = (1, 1, 2)
flame_shape.visible_shadow = False
finish_shape(flame_shape, flame_material, 0)

# the camera looks at this empty, which sits on the document
look_target = bpy.data.objects.new("document_focus_target", None)
look_target.location = (0, 0, leather_top_height + stack_height)
scene.collection.objects.link(look_target)

# faint cool fill from the left that slowly rises
bpy.ops.object.light_add(type="AREA", location=(-1.0, -0.6, desk_top_height + 0.5))
cool_fill_light = bpy.context.object
cool_fill_light.name = "cool_fill_light"
cool_fill_light.data.color = (0.5, 0.65, 1.0)
cool_fill_light.data.size = 0.8
cool_fill_light.data.energy = fill_start_strength
cool_fill_light.data.keyframe_insert("energy", frame=1)
cool_fill_light.data.energy = fill_end_strength
cool_fill_light.data.keyframe_insert("energy", frame=total_frames)
fill_track = cool_fill_light.constraints.new("TRACK_TO")
fill_track.target = look_target
fill_track.track_axis = "TRACK_NEGATIVE_Z"
fill_track.up_axis = "UP_Y"

# near-black world
world = bpy.data.worlds.new("night_world")
scene.world = world
world.use_nodes = True
world.node_tree.nodes["Background"].inputs["Color"].default_value = (0.002, 0.002, 0.003, 1.0)

# ---------- camera: 85 mm, 0.3 m above the desk, push in 1 m to 0.6 m, arc 20 degrees left, drop 0.05 m ----------

bpy.ops.object.camera_add()
camera = bpy.context.object
camera.name = "main_camera"
scene.camera = camera
camera.data.lens = 85
camera.data.dof.use_dof = True
camera.data.dof.aperture_fstop = 1.8
camera.data.dof.focus_object = look_target

camera_track = camera.constraints.new("TRACK_TO")
camera_track.target = look_target
camera_track.track_axis = "TRACK_NEGATIVE_Z"
camera_track.up_axis = "UP_Y"

# a key every 4 frames with smoothstep easing; the camera is to the left of the document when x is negative
keyed_frames = list(range(1, total_frames, 4)) + [total_frames]
for keyed_frame in keyed_frames:
    progress = (keyed_frame - 1) / (total_frames - 1)
    eased_progress = progress * progress * (3 - 2 * progress)
    distance_to_document = 1.0 - 0.4 * eased_progress
    arc_angle = math.radians(20) * eased_progress
    camera_height = desk_top_height + 0.3 - 0.05 * eased_progress
    camera.location = (-distance_to_document * math.sin(arc_angle), -distance_to_document * math.cos(arc_angle), camera_height)
    camera.keyframe_insert("location", frame=keyed_frame)

# ---------- sepia look: warm the red channel and cool the blue channel with a color management curve ----------

scene.view_settings.use_curve_mapping = True
color_curves = scene.view_settings.curve_mapping.curves
color_curves[0].points.new(0.5, 0.57)
color_curves[2].points.new(0.5, 0.38)
scene.view_settings.curve_mapping.update()

# ---------- render settings ----------

scene.render.engine = "BLENDER_EEVEE"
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
    scene.render.filepath = extra_arguments[1]
    bpy.app.handlers.render_post.append(lambda scene, *args: print(f"Rendered frame {scene.frame_current}/{total_frames}"))
    bpy.ops.render.render(animation=True)
else:
    scene.frame_set(round(total_frames / 2))
    scene.render.image_settings.media_type = "IMAGE"
    scene.render.image_settings.file_format = "JPEG"
    scene.render.filepath = output_folder + "/" + scene_name + ".jpg"
    bpy.ops.render.render(write_still=True)
