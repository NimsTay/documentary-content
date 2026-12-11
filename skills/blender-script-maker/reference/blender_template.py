# Blender script for the 1960s Philadelphia street: imports scene_philly.glb made by Forma, downloads Poly Haven textures and models,
# adds overcast lighting, a push-in camera and exhaust smoke, renders ONE still, then turns it black and white with film grain
# Run with: blender --background --python render_philly.py
# Blender 5.x uses the engine name BLENDER_EEVEE, Blender 4.2 to 4.5 uses BLENDER_EEVEE_NEXT

import bpy
import bmesh
import math
import os
import json
import urllib.request
import numpy
import mathutils

project_folder = "/Users/nimstay/Desktop/DEV/documentary_app/forma_test"
assets_folder = project_folder + "/assets/"

# 100 for the real render, a smaller number gives a quick low resolution test
render_size_percent = 100
glb_path = project_folder + "/scene_philly.glb"
blend_path = project_folder + "/scene_philly.blend"
still_image_path = project_folder + "/philly_frame.png"
grain_image_path = project_folder + "/philly_frame_bw_grain.png"
polyhaven_cache_folder = project_folder + "/polyhaven_cache"

fade_in_end_frame = 24
last_frame = 120

# Frame 1 is fully black because of the fade in, so the still is taken after the fade finishes
still_frame_number = 24

# ---------- Poly Haven helper functions ----------

# Poly Haven asks API users to send a User-Agent header
request_headers = {"User-Agent": "forma-blender-test-script"}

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

def download_model(asset_id):
    # downloads the gltf file and the bin and texture files it needs, returns the gltf path
    files = fetch_json("https://api.polyhaven.com/files/" + asset_id)
    gltf_info = files["gltf"]["1k"]["gltf"]
    model_folder = polyhaven_cache_folder + "/" + asset_id
    gltf_path = model_folder + "/" + os.path.basename(gltf_info["url"])
    download_file(gltf_info["url"], gltf_path)
    for relative_path, included_file in gltf_info["include"].items():
        download_file(included_file["url"], model_folder + "/" + relative_path)
    return gltf_path

def import_model_at(gltf_path, x, y, z, rotation_z):
    # imports the model and moves every top level object of it to the given spot
    objects_before_import = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=gltf_path)
    for imported_object in bpy.data.objects:
        if imported_object not in objects_before_import and imported_object.parent is None:
            imported_object.location = (x, y, z)
            imported_object.rotation_euler = (0, 0, rotation_z)

def remove_objects_starting_with(name_start):
    # used to delete the Forma stand-in shapes once a Poly Haven model replaces them
    for scene_object in list(bpy.data.objects):
        if scene_object.name.startswith(name_start):
            bpy.data.objects.remove(scene_object)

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

    # object coordinates with box projection, so the Forma shapes do not need UV maps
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

def remove_color_from_material(material):
    # saturation zero: a Hue/Saturation node with saturation 0 sits between the color and the base color input
    nodes = material.node_tree.nodes
    links = material.node_tree.links
    principled_node = nodes.get("Principled BSDF")
    base_color_links = principled_node.inputs["Base Color"].links

    saturation_node = nodes.new("ShaderNodeHueSaturation")
    saturation_node.inputs["Saturation"].default_value = 0.0
    if base_color_links:
        links.new(base_color_links[0].from_socket, saturation_node.inputs["Color"])
    else:
        saturation_node.inputs["Color"].default_value = principled_node.inputs["Base Color"].default_value
    links.new(saturation_node.outputs["Color"], principled_node.inputs["Base Color"])

# ---------- light ray helper function ----------

def make_air_volume_box(center, size, density, noise_scale):
    # a big invisible box of dusty air: any spot or sun light shining through it shows up as a real soft light ray,
    # and objects such as chairs and window bars cut shadows into the ray. Never fake a ray with a glowing mesh.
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
    # slow noise makes the dust uneven; the density is the noise times the base density (keep it low, 0.02 to 0.05)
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

# ---------- Mixamo character helper functions ----------

def find_pose_bone(armature, bone_name_without_prefix):
    # Mixamo bone names look like "mixamorig:LeftArm", this finds a bone by the part after the colon
    for pose_bone in armature.pose.bones:
        if pose_bone.name.split(":")[-1] == bone_name_without_prefix:
            return pose_bone

def lower_arms_and_hide_hands(armature):
    # Mixamo characters are downloaded in a T-pose, so each upper arm is rotated 75 degrees down around the shoulder
    # (armature space axis 0,0,-1 is the world Y axis, because the imported armature is turned 90 degrees)
    for bone_name, side_sign in [("LeftArm", 1), ("RightArm", -1)]:
        arm_bone = find_pose_bone(armature, bone_name)
        shoulder_point = arm_bone.head.copy()
        rotation_around_shoulder = mathutils.Matrix.Translation(shoulder_point) @ mathutils.Matrix.Rotation(side_sign * math.radians(75), 4, (0, 0, -1)) @ mathutils.Matrix.Translation(-shoulder_point)
        arm_bone.matrix = rotation_around_shoulder @ arm_bone.matrix
        bpy.context.view_layer.update()

    # hands are shrunk to nothing, so no hands are visible
    for hand_name in ["LeftHand", "RightHand"]:
        find_pose_bone(armature, hand_name).scale = (0.01, 0.01, 0.01)

def get_mesh_bounding_corners(mesh_objects):
    corners = []
    for mesh_object in mesh_objects:
        for corner in mesh_object.bound_box:
            corners.append(mesh_object.matrix_world @ mathutils.Vector(corner))
    return corners

def place_mixamo_character(file_name, x, y, ground_z, target_height, face_x, face_y):
    # imports a Mixamo fbx, poses it, scales it to the target height, stands it at x, y and turns it to face the direction face_x, face_y
    objects_before_import = set(bpy.data.objects)
    bpy.ops.import_scene.fbx(filepath=assets_folder + file_name)
    new_objects = [new_object for new_object in bpy.data.objects if new_object not in objects_before_import]
    armature = [new_object for new_object in new_objects if new_object.type == "ARMATURE"][0]
    mesh_objects = [new_object for new_object in new_objects if new_object.type == "MESH"]

    # remove the T-pose animation so the pose set below is kept, then pose the arms
    armature.animation_data_clear()
    lower_arms_and_hide_hands(armature)
    bpy.context.view_layer.update()

    # some characters are twice as big as others, so scale every one to the wanted height
    corners = get_mesh_bounding_corners(mesh_objects)
    character_height = max(corner.z for corner in corners) - min(corner.z for corner in corners)
    armature.scale = armature.scale * (target_height / character_height)
    bpy.context.view_layer.update()

    # find which way the character faces: the toes are in front of the ankle
    ankle_y = (armature.matrix_world @ find_pose_bone(armature, "LeftFoot").head).y
    toe_y = (armature.matrix_world @ find_pose_bone(armature, "LeftToeBase").head).y
    facing_sign_y = 1 if toe_y > ankle_y else -1

    # move the armature so the hips are over the origin and the feet are on the ground, then hang it on a pivot empty
    hips_world = armature.matrix_world @ find_pose_bone(armature, "Hips").head
    lowest_z = min(corner.z for corner in get_mesh_bounding_corners(mesh_objects))
    armature.location = armature.location - mathutils.Vector((hips_world.x, hips_world.y, lowest_z))
    pivot_empty = bpy.data.objects.new("character_pivot", None)
    bpy.context.scene.collection.objects.link(pivot_empty)
    armature.parent = pivot_empty

    # place and turn the pivot
    pivot_empty.location = (x, y, ground_z)
    pivot_empty.rotation_euler = (0, 0, math.atan2(face_y, face_x) - math.atan2(facing_sign_y, 0))

# ---------- start from an empty scene and import the Forma model ----------

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=glb_path)
scene = bpy.context.scene

# ---------- soften shapes ----------

soft_shape_words = ["officer_", "pedestrian_", "_body", "_greenhouse", "_roof", "_fin", "_bumper"]

for scene_object in scene.objects:
    if scene_object.type != "MESH":
        continue
    if any(word in scene_object.name for word in soft_shape_words):
        # soft shapes (people and car parts): smooth shading and one subdivision level
        for polygon in scene_object.data.polygons:
            polygon.use_smooth = True
        scene_object.modifiers.new("soft_subdivision", "SUBSURF").levels = 1
    else:
        # hard shapes: small bevel so edges catch light
        bevel_modifier = scene_object.modifiers.new("hard_edge_bevel", "BEVEL")
        bevel_modifier.width = 0.01
        bevel_modifier.segments = 2

# ---------- Mixamo characters ----------

materials_before_characters = set(bpy.data.materials)

# the police officer: a suit character facing away from the camera (+Y), the Forma cap sits on his head
place_mixamo_character("man_in_suit.fbx", -3.0, 3.5, 0.0, 1.85, 0, 1)

# ten pedestrians on the far sidewalk, all facing the buildings on the right (+X)
pedestrian_list = [
    ("white_man.fbx", 11.6, 23.5, 1.78),
    ("white_girl_karen.fbx", 12.0, 24.4, 1.68),
    ("black_man.fbx", 11.4, 25.0, 1.80),
    ("man_in_suit.fbx", 12.1, 25.8, 1.76),
    ("black_girl_2.fbx", 11.7, 26.3, 1.65),
    ("bald_man.fbx", 11.3, 27.0, 1.82),
    ("white_dude_business_casual.fbx", 12.0, 27.6, 1.78),
    ("younger_girl.fbx", 11.6, 28.2, 1.55),
    ("lightskin_unisex.fbx", 12.2, 28.9, 1.70),
    ("man_in_suit.fbx", 11.5, 29.5, 1.72),
]
for pedestrian_file_name, pedestrian_x, pedestrian_y, pedestrian_height in pedestrian_list:
    place_mixamo_character(pedestrian_file_name, pedestrian_x, pedestrian_y, 0.15, pedestrian_height, 1, 0)

# the character materials keep their own textures, so they get no procedural variation below
character_material_names = [material.name for material in bpy.data.materials if material not in materials_before_characters]

# ---------- materials: Poly Haven textures where possible, procedural variation for the rest ----------

# material name: (search keywords, texture repeats per meter, tint color, tint amount)
wool_keywords = ["wool", "felt", "fabric_pattern"]
stone_keywords = ["limestone", "stone_wall", "sandstone", "stone_tiles"]
texture_plan = {
    "limestone": (stone_keywords, 0.4, (0.9, 0.88, 0.85, 1), 0.6),
    "limestone_pavement": (["concrete_floor", "concrete"], 0.5, (1, 1, 1, 1), 0.0),
    "asphalt": (["asphalt"], 0.5, (1, 1, 1, 1), 0.0),
    "asphalt_patch": (["asphalt"], 0.5, (0.5, 0.5, 0.5, 1), 1.0),
    "backdrop_brick": (["brick_wall", "brick"], 0.4, (0.8, 0.8, 0.8, 1), 0.5),
    "uniform_wool": (wool_keywords, 3.0, (0.06, 0.06, 0.07, 1), 1.0),
    "cap_wool": (wool_keywords, 3.0, (0.05, 0.05, 0.06, 1), 1.0),
    "wool_dark": (wool_keywords, 3.0, (0.07, 0.07, 0.08, 1), 1.0),
    "wool_mid": (wool_keywords, 3.0, (0.2, 0.2, 0.21, 1), 1.0),
    "wool_light": (wool_keywords, 3.0, (0.4, 0.4, 0.41, 1), 1.0),
    "awning_canvas": (wool_keywords, 2.0, (0.6, 0.6, 0.58, 1), 1.0),
}

for material in bpy.data.materials:
    material.use_nodes = True
    texture_asset_id = None
    if material.name in texture_plan:
        keywords, tiles_per_meter, tint_color, tint_amount = texture_plan[material.name]
        texture_asset_id = find_asset_id("textures", keywords)
    if texture_asset_id is None:
        if material.name not in character_material_names:
            apply_procedural_variation(material)
    else:
        apply_polyhaven_texture(material, texture_asset_id, tiles_per_meter, tint_color, tint_amount)
    remove_color_from_material(material)

# ---------- Poly Haven models replace the Forma stand-ins when a matching model is found ----------

hydrant_asset_id = find_asset_id("models", ["hydrant"])
if hydrant_asset_id is not None:
    remove_objects_starting_with("hydrant_")
    import_model_at(download_model(hydrant_asset_id), 8.6, 8.0, 0.15, 0)

street_lamp_asset_id = find_asset_id("models", ["street_lamp", "streetlight", "street_light", "lamp_post", "light_pole"])
if street_lamp_asset_id is not None:
    remove_objects_starting_with("lamp_")
    street_lamp_gltf_path = download_model(street_lamp_asset_id)
    # lamps on the left sidewalk are turned around to face the street (change the rotation here if they face the wrong way)
    for lamp_x, lamp_y, lamp_rotation in [(-8.5, 10.0, math.pi), (-8.5, 24.0, math.pi), (8.5, 16.0, 0), (8.5, 30.0, 0)]:
        import_model_at(street_lamp_gltf_path, lamp_x, lamp_y, 0.15, lamp_rotation)

# ---------- world: soft flat gray overcast sky ----------
# A world haze volume made the whole render black in a test (even at tiny densities), so it is left out

world = bpy.data.worlds.new("overcast_sky")
scene.world = world
world.use_nodes = True
world_background_node = world.node_tree.nodes["Background"]
world_background_node.inputs["Color"].default_value = (0.55, 0.55, 0.55, 1.0)

# ---------- soft sun behind the clouds: low strength and a wide angle gives gentle shadows ----------

bpy.ops.object.light_add(type="SUN", rotation=(math.radians(50), 0, math.radians(30)))
cloud_sun = bpy.context.object
cloud_sun.data.color = (1.0, 1.0, 1.0)
cloud_sun.data.angle = math.radians(25)
cloud_sun.data.energy = 1.5

# ---------- fade in from black over the first second ----------

world_full_strength = 1.0
world_background_node.inputs["Strength"].default_value = 0.0
world_background_node.inputs["Strength"].keyframe_insert("default_value", frame=1)
world_background_node.inputs["Strength"].default_value = world_full_strength
world_background_node.inputs["Strength"].keyframe_insert("default_value", frame=fade_in_end_frame)

cloud_sun.data.energy = 0.0
cloud_sun.data.keyframe_insert("energy", frame=1)
cloud_sun.data.energy = 1.5
cloud_sun.data.keyframe_insert("energy", frame=fade_in_end_frame)

# ---------- camera: 1.7 m high behind the officer's right shoulder, 40 mm lens, slow push in from 3.5 m to 2.5 m ----------

# the officer stands at x = -3, y = 3.5, the camera is 0.5 m to the right of him and turned slightly toward the street center
bpy.ops.object.camera_add(location=(-2.5, 0, 1.7), rotation=(math.pi / 2, 0, -0.125))
camera = bpy.context.object
scene.camera = camera
camera.data.lens = 40
camera.data.dof.use_dof = True
camera.data.dof.aperture_fstop = 1.8

camera.location = (-2.5, 0, 1.7)
camera.keyframe_insert("location", frame=1)
camera.location = (-2.5, 1.0, 1.7)
camera.keyframe_insert("location", frame=last_frame)

# keep the focus on the officer while the camera moves in
camera.data.dof.focus_distance = 3.5
camera.data.dof.keyframe_insert("focus_distance", frame=1)
camera.data.dof.focus_distance = 2.5
camera.data.dof.keyframe_insert("focus_distance", frame=last_frame)

# ---------- faint exhaust smoke rising from the tailpipe of the nearest car (its rear faces the camera) ----------

smoke_material = bpy.data.materials.new("exhaust_smoke")
smoke_material.use_nodes = True
smoke_material.surface_render_method = "BLENDED"
smoke_material.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.6, 0.6, 0.6, 1.0)
smoke_material.node_tree.nodes["Principled BSDF"].inputs["Alpha"].default_value = 0.1
smoke_material.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 1.0

smoke_start_positions = [(0.5, 3.2, 0.35), (0.5, 3.0, 0.7), (0.5, 2.8, 1.05)]
for smoke_start_position in smoke_start_positions:
    bpy.ops.mesh.primitive_ico_sphere_add(radius=0.1, subdivisions=3, location=smoke_start_position)
    smoke_puff = bpy.context.object
    smoke_puff.data.materials.append(smoke_material)
    for polygon in smoke_puff.data.polygons:
        polygon.use_smooth = True

    smoke_puff.scale = (0.5, 0.5, 0.5)
    smoke_puff.keyframe_insert("location", frame=1)
    smoke_puff.keyframe_insert("scale", frame=1)

    smoke_puff.location = (smoke_start_position[0], smoke_start_position[1] - 0.5, smoke_start_position[2] + 0.9)
    smoke_puff.scale = (3.0, 3.0, 3.0)
    smoke_puff.keyframe_insert("location", frame=last_frame)
    smoke_puff.keyframe_insert("scale", frame=last_frame)

# ---------- render settings: one still image ----------

scene.render.engine = "BLENDER_EEVEE"
# volume settings for light rays (only set when this Blender version has them)
scene.eevee.use_volumetric_shadows = True
if hasattr(scene.eevee, "volumetric_tile_size"):
    scene.eevee.volumetric_tile_size = "2"
if hasattr(scene.eevee, "volumetric_samples"):
    scene.eevee.volumetric_samples = 64
scene.render.resolution_x = 1920
scene.render.resolution_y = 1080
scene.render.resolution_percentage = render_size_percent
scene.render.fps = 24
scene.frame_start = 1
scene.frame_end = last_frame
scene.frame_set(still_frame_number)
scene.render.image_settings.media_type = "IMAGE"
scene.render.image_settings.file_format = "PNG"
scene.render.filepath = still_image_path

bpy.ops.wm.save_as_mainfile(filepath=blend_path)
bpy.ops.render.render(write_still=True)

# ---------- film grain and pure black and white on the finished still ----------

rendered_image = bpy.data.images.load(still_image_path)
pixel_values = numpy.array(rendered_image.pixels[:]).reshape(-1, 4)
gray_values = pixel_values[:, :3].mean(axis=1)
grain_values = numpy.random.normal(0.0, 0.06, gray_values.shape)
grainy_gray_values = numpy.clip(gray_values + grain_values, 0.0, 1.0)
pixel_values[:, 0] = grainy_gray_values
pixel_values[:, 1] = grainy_gray_values
pixel_values[:, 2] = grainy_gray_values
rendered_image.pixels = pixel_values.flatten().tolist()
rendered_image.filepath_raw = grain_image_path
rendered_image.file_format = "PNG"
rendered_image.save()
