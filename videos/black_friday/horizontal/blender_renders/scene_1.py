# Scene 1 - Black Friday
# Pre-dawn winter night. A quiet line of people in winter coats waits outside a dark
# big-box store. The camera slowly pushes down the line toward the single glowing entrance.
# Built for Blender 5.3 + Eevee. Everything is made from code (no external files).

import bpy
import bmesh
import math
import random
from mathutils import Vector, noise

# start from a completely empty file
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
random.seed(11)

SIDEWALK_TOP_HEIGHT = 0.15     # people and the storefront stand on this height
FACADE_X = 2.6                 # x position of the storefront wall (sidewalk runs along +Y)
DOOR_FRONT_Y = 17.5            # y position of the glowing entrance doors
NORMAL_EXPOSURE = 0.5          # exposure after the fade in


# ------------------------------------------------------------------
# Render settings
# ------------------------------------------------------------------

def set_eevee_option(option_name, option_value):
    # only set an Eevee option if this Blender build has it
    if hasattr(scene.eevee, option_name):
        setattr(scene.eevee, option_name, option_value)


def setup_render_settings():
    scene.render.engine = "BLENDER_EEVEE"
    scene.render.resolution_x = 1920
    scene.render.resolution_y = 1080
    scene.render.resolution_percentage = 100
    scene.render.fps = 24
    scene.frame_start = 1
    scene.frame_end = 120

    set_eevee_option("taa_render_samples", 96)
    set_eevee_option("use_raytracing", True)
    set_eevee_option("ray_tracing_method", "SCREEN")
    set_eevee_option("use_shadows", True)
    set_eevee_option("shadow_ray_count", 2)
    set_eevee_option("shadow_step_count", 8)
    set_eevee_option("use_fast_gi", True)
    set_eevee_option("volumetric_start", 0.3)
    set_eevee_option("volumetric_end", 160.0)
    set_eevee_option("volumetric_tile_size", "8")
    set_eevee_option("volumetric_samples", 64)
    set_eevee_option("use_volumetric_shadows", True)

    scene.view_settings.view_transform = "AgX"
    scene.view_settings.exposure = NORMAL_EXPOSURE


# ------------------------------------------------------------------
# Procedural materials
# ------------------------------------------------------------------

def make_pattern_socket(nodes, links, texture_vector, pattern_name, pattern_scale):
    # builds a small pattern (weave, quilting, cracks, tiles...) and returns its 0..1 output socket
    if pattern_name == "weave":
        # two crossing wave bands multiplied together look like woven fabric
        wave_across = nodes.new("ShaderNodeTexWave")
        wave_across.bands_direction = "X"
        wave_across.inputs["Scale"].default_value = pattern_scale
        wave_up = nodes.new("ShaderNodeTexWave")
        wave_up.bands_direction = "Z"
        wave_up.inputs["Scale"].default_value = pattern_scale
        links.new(texture_vector, wave_across.inputs["Vector"])
        links.new(texture_vector, wave_up.inputs["Vector"])
        weave_multiply = nodes.new("ShaderNodeMath")
        weave_multiply.operation = "MULTIPLY"
        links.new(wave_across.outputs["Fac"], weave_multiply.inputs[0])
        links.new(wave_up.outputs["Fac"], weave_multiply.inputs[1])
        return weave_multiply.outputs[0]

    if pattern_name in ("quilt", "ribs", "strands"):
        # horizontal channels for puffer coats, vertical ribs for knit hats, fine strands for hair
        wave_bands = nodes.new("ShaderNodeTexWave")
        wave_bands.wave_profile = "SIN"
        wave_bands.bands_direction = "Z" if pattern_name in ("quilt", "strands") else "X"
        wave_bands.inputs["Scale"].default_value = pattern_scale
        wave_bands.inputs["Distortion"].default_value = 1.5
        links.new(texture_vector, wave_bands.inputs["Vector"])
        return wave_bands.outputs["Fac"]

    if pattern_name == "cracks":
        # voronoi cell edges become thin dark recessed cracks
        voronoi = nodes.new("ShaderNodeTexVoronoi")
        voronoi.feature = "DISTANCE_TO_EDGE"
        voronoi.inputs["Scale"].default_value = pattern_scale
        links.new(texture_vector, voronoi.inputs["Vector"])
        crack_map = nodes.new("ShaderNodeMapRange")
        crack_map.inputs["From Min"].default_value = 0.0
        crack_map.inputs["From Max"].default_value = 0.04
        links.new(voronoi.outputs["Distance"], crack_map.inputs["Value"])
        return crack_map.outputs["Result"]

    if pattern_name in ("tiles", "panels", "brick"):
        # brick texture gives joints between slabs, panels or bricks
        brick = nodes.new("ShaderNodeTexBrick")
        brick.inputs["Scale"].default_value = pattern_scale
        brick.inputs["Mortar Size"].default_value = 0.015
        brick.inputs["Brick Width"].default_value = 1.0
        if pattern_name == "tiles":
            brick.offset = 0.0
            brick.inputs["Row Height"].default_value = 1.0
        elif pattern_name == "panels":
            brick.offset = 0.0
            brick.inputs["Row Height"].default_value = 0.5
        else:
            brick.offset = 0.5
            brick.inputs["Row Height"].default_value = 0.33
        links.new(texture_vector, brick.inputs["Vector"])
        # brick Fac is 1 in the joints, flip it so joints are low (dark and recessed)
        joint_invert = nodes.new("ShaderNodeMath")
        joint_invert.operation = "SUBTRACT"
        joint_invert.inputs[0].default_value = 1.0
        links.new(brick.outputs["Fac"], joint_invert.inputs[1])
        return joint_invert.outputs[0]

    return None


def make_material(material_name, dark_color, light_color, roughness_range=(0.5, 0.8),
                  noise_scale=5.0, bump_strength=0.2, pattern=None, pattern_scale=10.0,
                  pattern_weight=0.4, axis="Z", metallic=0.0, sheen=0.0, coat=0.0,
                  emission_color=None, emission_strength=0.0):
    # every material: noise driven color variation + roughness variation + bump,
    # optionally mixed with a pattern like weave, cracks or tile joints
    material = bpy.data.materials.new(material_name)
    material.use_nodes = True
    nodes = material.node_tree.nodes
    links = material.node_tree.links
    nodes.clear()

    material_output = nodes.new("ShaderNodeOutputMaterial")
    principled = nodes.new("ShaderNodeBsdfPrincipled")
    links.new(principled.outputs["BSDF"], material_output.inputs["Surface"])

    # texture coordinates, remapped so 2D patterns lie flat on walls facing X or Y
    texture_coordinates = nodes.new("ShaderNodeTexCoord")
    if axis == "Z":
        texture_vector = texture_coordinates.outputs["Object"]
    else:
        separate_xyz = nodes.new("ShaderNodeSeparateXYZ")
        combine_xyz = nodes.new("ShaderNodeCombineXYZ")
        links.new(texture_coordinates.outputs["Object"], separate_xyz.inputs[0])
        if axis == "X":
            axis_order = ("Y", "Z", "X")
        else:
            axis_order = ("X", "Z", "Y")
        links.new(separate_xyz.outputs[axis_order[0]], combine_xyz.inputs["X"])
        links.new(separate_xyz.outputs[axis_order[1]], combine_xyz.inputs["Y"])
        links.new(separate_xyz.outputs[axis_order[2]], combine_xyz.inputs["Z"])
        texture_vector = combine_xyz.outputs[0]

    # base noise for color, roughness and bump variation
    color_noise = nodes.new("ShaderNodeTexNoise")
    color_noise.inputs["Scale"].default_value = noise_scale
    color_noise.inputs["Detail"].default_value = 8.0
    color_noise.inputs["Roughness"].default_value = 0.6
    links.new(texture_vector, color_noise.inputs["Vector"])

    # blend the noise with the pattern
    pattern_socket = make_pattern_socket(nodes, links, texture_vector, pattern, pattern_scale)
    if pattern_socket is None:
        surface_value = color_noise.outputs["Fac"]
    else:
        noise_part = nodes.new("ShaderNodeMath")
        noise_part.operation = "MULTIPLY"
        noise_part.inputs[1].default_value = 1.0 - pattern_weight
        links.new(color_noise.outputs["Fac"], noise_part.inputs[0])
        pattern_mix = nodes.new("ShaderNodeMath")
        pattern_mix.operation = "MULTIPLY_ADD"
        links.new(pattern_socket, pattern_mix.inputs[0])
        pattern_mix.inputs[1].default_value = pattern_weight
        links.new(noise_part.outputs[0], pattern_mix.inputs[2])
        surface_value = pattern_mix.outputs[0]

    # color variation between a dark and a light tone
    color_ramp = nodes.new("ShaderNodeValToRGB")
    color_ramp.color_ramp.elements[0].position = 0.3
    color_ramp.color_ramp.elements[0].color = (*dark_color, 1.0)
    color_ramp.color_ramp.elements[1].position = 0.75
    color_ramp.color_ramp.elements[1].color = (*light_color, 1.0)
    links.new(surface_value, color_ramp.inputs["Fac"])
    links.new(color_ramp.outputs["Color"], principled.inputs["Base Color"])

    # roughness variation
    roughness_map = nodes.new("ShaderNodeMapRange")
    roughness_map.inputs["To Min"].default_value = roughness_range[0]
    roughness_map.inputs["To Max"].default_value = roughness_range[1]
    links.new(surface_value, roughness_map.inputs["Value"])
    links.new(roughness_map.outputs["Result"], principled.inputs["Roughness"])

    # bump from the same value
    bump = nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = bump_strength
    links.new(surface_value, bump.inputs["Height"])
    links.new(bump.outputs["Normal"], principled.inputs["Normal"])

    principled.inputs["Metallic"].default_value = metallic
    principled.inputs["Sheen Weight"].default_value = sheen
    principled.inputs["Coat Weight"].default_value = coat
    if emission_color is not None:
        principled.inputs["Emission Color"].default_value = (*emission_color, 1.0)
        principled.inputs["Emission Strength"].default_value = emission_strength
    return material


def make_breath_material():
    # soft cloud of breath: noise density that fades out toward the edge of the puff
    material = bpy.data.materials.new("breath_fog")
    material.use_nodes = True
    nodes = material.node_tree.nodes
    links = material.node_tree.links
    nodes.clear()

    material_output = nodes.new("ShaderNodeOutputMaterial")
    volume = nodes.new("ShaderNodeVolumePrincipled")
    volume.inputs["Color"].default_value = (0.85, 0.88, 0.93, 1.0)
    volume.inputs["Anisotropy"].default_value = 0.3
    links.new(volume.outputs["Volume"], material_output.inputs["Volume"])

    texture_coordinates = nodes.new("ShaderNodeTexCoord")
    puff_noise = nodes.new("ShaderNodeTexNoise")
    puff_noise.inputs["Scale"].default_value = 2.5
    puff_noise.inputs["Detail"].default_value = 6.0
    links.new(texture_coordinates.outputs["Object"], puff_noise.inputs["Vector"])

    distance_from_center = nodes.new("ShaderNodeVectorMath")
    distance_from_center.operation = "LENGTH"
    links.new(texture_coordinates.outputs["Object"], distance_from_center.inputs[0])
    edge_falloff = nodes.new("ShaderNodeMapRange")
    edge_falloff.inputs["From Min"].default_value = 0.0
    edge_falloff.inputs["From Max"].default_value = 1.0
    edge_falloff.inputs["To Min"].default_value = 1.0
    edge_falloff.inputs["To Max"].default_value = 0.0
    links.new(distance_from_center.outputs["Value"], edge_falloff.inputs["Value"])

    noise_times_falloff = nodes.new("ShaderNodeMath")
    noise_times_falloff.operation = "MULTIPLY"
    links.new(puff_noise.outputs["Fac"], noise_times_falloff.inputs[0])
    links.new(edge_falloff.outputs["Result"], noise_times_falloff.inputs[1])
    density_scale = nodes.new("ShaderNodeMath")
    density_scale.operation = "MULTIPLY"
    density_scale.inputs[1].default_value = 4.0
    links.new(noise_times_falloff.outputs[0], density_scale.inputs[0])
    links.new(density_scale.outputs[0], volume.inputs["Density"])
    return material


def create_all_materials():
    materials = {}
    # ground and building
    materials["asphalt"] = make_material("cracked_asphalt", (0.025, 0.025, 0.028), (0.08, 0.08, 0.085), (0.35, 0.95), 2.5, 0.45, "cracks", 0.5, 0.35)
    materials["sidewalk"] = make_material("sidewalk_concrete", (0.16, 0.16, 0.16), (0.3, 0.29, 0.28), (0.55, 0.9), 6.0, 0.3, "tiles", 1.0 / 1.5, 0.45)
    materials["curb"] = make_material("curb_concrete", (0.2, 0.2, 0.19), (0.34, 0.33, 0.31), (0.6, 0.9), 9.0, 0.4)
    materials["facade_panel"] = make_material("facade_panels", (0.12, 0.12, 0.13), (0.22, 0.22, 0.23), (0.6, 0.85), 4.0, 0.25, "panels", 1.0 / 3.0, 0.4, axis="X")
    materials["vestibule_panel"] = make_material("vestibule_panels", (0.13, 0.13, 0.14), (0.24, 0.24, 0.25), (0.6, 0.85), 4.0, 0.25, "panels", 1.0 / 1.2, 0.4, axis="Y")
    materials["glass"] = make_material("storefront_glass", (0.004, 0.005, 0.007), (0.018, 0.02, 0.025), (0.02, 0.14), 1.5, 0.02)
    materials["aluminum"] = make_material("brushed_aluminum", (0.22, 0.23, 0.25), (0.42, 0.43, 0.45), (0.25, 0.45), 30.0, 0.05, metallic=1.0)
    materials["dark_metal"] = make_material("dark_painted_metal", (0.03, 0.03, 0.035), (0.08, 0.08, 0.085), (0.35, 0.6), 12.0, 0.1, metallic=0.6)
    materials["sign_blank"] = make_material("blank_sign_panel", (0.05, 0.05, 0.055), (0.09, 0.09, 0.1), (0.3, 0.5), 3.0, 0.05)
    materials["door_glow"] = make_material("glowing_door", (0.9, 0.78, 0.6), (1.0, 0.88, 0.7), (0.1, 0.2), 3.0, 0.02, emission_color=(1.0, 0.86, 0.66), emission_strength=9.0)
    materials["canopy_light"] = make_material("canopy_downlight", (0.9, 0.85, 0.75), (1.0, 0.92, 0.8), (0.1, 0.2), 3.0, 0.0, emission_color=(1.0, 0.9, 0.75), emission_strength=20.0)
    materials["lamp_lens"] = make_material("parking_lamp_lens", (0.9, 0.5, 0.2), (1.0, 0.6, 0.25), (0.1, 0.2), 3.0, 0.0, emission_color=(1.0, 0.55, 0.2), emission_strength=40.0)
    materials["wall_pack_lens"] = make_material("wall_pack_lens", (0.9, 0.65, 0.4), (1.0, 0.72, 0.45), (0.1, 0.2), 3.0, 0.0, emission_color=(1.0, 0.7, 0.45), emission_strength=15.0)
    materials["distant_window"] = make_material("distant_window_glow", (0.8, 0.6, 0.35), (1.0, 0.8, 0.55), (0.2, 0.3), 8.0, 0.0, emission_color=(1.0, 0.78, 0.5), emission_strength=4.0)
    materials["line_paint"] = make_material("worn_line_paint", (0.35, 0.35, 0.33), (0.6, 0.6, 0.58), (0.5, 0.8), 14.0, 0.2, "cracks", 3.0, 0.3)
    materials["bollard_paint"] = make_material("worn_yellow_paint", (0.35, 0.25, 0.03), (0.6, 0.45, 0.06), (0.35, 0.7), 12.0, 0.25)
    materials["galvanized"] = make_material("galvanized_steel", (0.25, 0.26, 0.27), (0.45, 0.46, 0.47), (0.3, 0.6), 20.0, 0.1, metallic=1.0)
    materials["snow"] = make_material("dirty_snow", (0.45, 0.47, 0.52), (0.8, 0.83, 0.9), (0.25, 0.7), 10.0, 0.5)
    materials["tree"] = make_material("dark_conifer", (0.006, 0.01, 0.008), (0.02, 0.03, 0.022), (0.7, 0.95), 6.0, 0.6)
    materials["distant_building"] = make_material("distant_building_wall", (0.04, 0.04, 0.045), (0.08, 0.08, 0.085), (0.7, 0.9), 3.0, 0.2, "panels", 0.5, 0.3, axis="Y")
    materials["rubber"] = make_material("black_rubber", (0.015, 0.015, 0.015), (0.04, 0.04, 0.04), (0.65, 0.9), 25.0, 0.3)
    materials["car_glass"] = make_material("car_window_glass", (0.005, 0.006, 0.008), (0.02, 0.022, 0.026), (0.03, 0.1), 2.0, 0.02)
    materials["chrome"] = make_material("wheel_rim_metal", (0.35, 0.36, 0.38), (0.6, 0.61, 0.63), (0.15, 0.35), 20.0, 0.05, metallic=1.0)
    materials["headlight"] = make_material("headlight_lens", (0.25, 0.26, 0.28), (0.5, 0.5, 0.52), (0.05, 0.15), 10.0, 0.02, metallic=0.3)
    materials["taillight"] = make_material("taillight_lens", (0.12, 0.005, 0.005), (0.3, 0.01, 0.01), (0.05, 0.15), 10.0, 0.02)
    materials["car_paints"] = [
        make_material("car_paint_dark_red", (0.12, 0.01, 0.015), (0.25, 0.03, 0.035), (0.2, 0.35), 4.0, 0.03, metallic=0.6, coat=0.8),
        make_material("car_paint_silver", (0.3, 0.31, 0.33), (0.5, 0.51, 0.53), (0.2, 0.35), 4.0, 0.03, metallic=0.8, coat=0.8),
        make_material("car_paint_black", (0.008, 0.008, 0.01), (0.03, 0.03, 0.035), (0.15, 0.3), 4.0, 0.03, metallic=0.5, coat=0.9),
        make_material("car_paint_white", (0.6, 0.6, 0.6), (0.8, 0.8, 0.8), (0.2, 0.35), 4.0, 0.03, metallic=0.2, coat=0.8),
        make_material("car_paint_navy", (0.01, 0.02, 0.06), (0.03, 0.05, 0.13), (0.2, 0.35), 4.0, 0.03, metallic=0.6, coat=0.8),
    ]

    # clothing for people
    materials["coats"] = [
        make_material("coat_navy_wool", (0.012, 0.016, 0.035), (0.04, 0.05, 0.09), (0.75, 0.95), 25.0, 0.25, "weave", 120.0, 0.3, sheen=0.4),
        make_material("coat_burgundy_puffer", (0.1, 0.012, 0.018), (0.24, 0.04, 0.05), (0.35, 0.55), 18.0, 0.6, "quilt", 9.0, 0.45, sheen=0.2),
        make_material("coat_olive_parka", (0.045, 0.055, 0.028), (0.1, 0.11, 0.055), (0.7, 0.9), 22.0, 0.3, "weave", 90.0, 0.3, sheen=0.3),
        make_material("coat_charcoal_puffer", (0.018, 0.018, 0.02), (0.06, 0.06, 0.065), (0.3, 0.5), 18.0, 0.6, "quilt", 8.0, 0.45, sheen=0.2),
        make_material("coat_tan_canvas", (0.17, 0.11, 0.06), (0.32, 0.22, 0.13), (0.7, 0.9), 20.0, 0.3, "weave", 100.0, 0.3, sheen=0.3),
        make_material("coat_black_wool", (0.01, 0.01, 0.012), (0.035, 0.035, 0.04), (0.75, 0.95), 25.0, 0.25, "weave", 120.0, 0.3, sheen=0.4),
        make_material("coat_forest_puffer", (0.01, 0.04, 0.03), (0.03, 0.09, 0.06), (0.3, 0.5), 18.0, 0.6, "quilt", 10.0, 0.45, sheen=0.2),
    ]
    materials["pants"] = [
        make_material("pants_denim", (0.02, 0.03, 0.06), (0.06, 0.08, 0.14), (0.7, 0.9), 30.0, 0.3, "weave", 150.0, 0.35),
        make_material("pants_black", (0.01, 0.01, 0.012), (0.03, 0.03, 0.035), (0.7, 0.9), 30.0, 0.3, "weave", 150.0, 0.35),
        make_material("pants_khaki_dark", (0.08, 0.065, 0.04), (0.16, 0.13, 0.08), (0.7, 0.9), 30.0, 0.3, "weave", 150.0, 0.35),
    ]
    materials["boots"] = [
        make_material("boots_brown_leather", (0.05, 0.025, 0.012), (0.14, 0.075, 0.035), (0.35, 0.7), 30.0, 0.35),
        make_material("boots_black_rubber", (0.01, 0.01, 0.01), (0.04, 0.04, 0.04), (0.4, 0.75), 30.0, 0.35),
        make_material("boots_tan_suede", (0.2, 0.12, 0.06), (0.32, 0.21, 0.11), (0.75, 0.95), 40.0, 0.4),
    ]
    materials["hair"] = [
        make_material("hair_dark_brown", (0.015, 0.009, 0.006), (0.06, 0.035, 0.02), (0.35, 0.6), 20.0, 0.3, "strands", 300.0, 0.4, sheen=0.3),
        make_material("hair_blond", (0.2, 0.13, 0.06), (0.4, 0.28, 0.14), (0.35, 0.6), 20.0, 0.3, "strands", 300.0, 0.4, sheen=0.3),
        make_material("hair_black", (0.006, 0.005, 0.005), (0.025, 0.02, 0.018), (0.3, 0.55), 20.0, 0.3, "strands", 300.0, 0.4, sheen=0.3),
    ]
    materials["beanies"] = [
        make_material("beanie_black_knit", (0.01, 0.01, 0.012), (0.04, 0.04, 0.045), (0.8, 0.95), 40.0, 0.5, "ribs", 70.0, 0.5, sheen=0.5),
        make_material("beanie_gray_knit", (0.12, 0.12, 0.13), (0.25, 0.25, 0.26), (0.8, 0.95), 40.0, 0.5, "ribs", 70.0, 0.5, sheen=0.5),
        make_material("beanie_mustard_knit", (0.3, 0.18, 0.03), (0.5, 0.33, 0.06), (0.8, 0.95), 40.0, 0.5, "ribs", 70.0, 0.5, sheen=0.5),
        make_material("beanie_red_knit", (0.2, 0.02, 0.02), (0.38, 0.05, 0.04), (0.8, 0.95), 40.0, 0.5, "ribs", 70.0, 0.5, sheen=0.5),
        make_material("beanie_navy_knit", (0.015, 0.02, 0.05), (0.04, 0.06, 0.12), (0.8, 0.95), 40.0, 0.5, "ribs", 70.0, 0.5, sheen=0.5),
    ]
    materials["accents"] = [
        make_material("accent_fur_trim", (0.22, 0.18, 0.13), (0.4, 0.33, 0.25), (0.85, 1.0), 90.0, 0.8, sheen=0.8),
        make_material("accent_plaid_scarf", (0.15, 0.02, 0.02), (0.05, 0.12, 0.06), (0.8, 0.95), 15.0, 0.3, "weave", 25.0, 0.6, sheen=0.5),
        make_material("accent_black_nylon", (0.012, 0.012, 0.014), (0.04, 0.04, 0.045), (0.3, 0.5), 20.0, 0.2, "weave", 200.0, 0.2),
        make_material("accent_gray_scarf", (0.15, 0.15, 0.16), (0.3, 0.3, 0.31), (0.8, 0.95), 25.0, 0.4, "ribs", 40.0, 0.4, sheen=0.5),
    ]
    materials["breath"] = make_breath_material()
    return materials


# ------------------------------------------------------------------
# World: cold pre-dawn sky + thin atmospheric fog
# ------------------------------------------------------------------

def setup_world():
    world = bpy.data.worlds.new("pre_dawn_sky")
    scene.world = world
    world.use_nodes = True
    nodes = world.node_tree.nodes
    links = world.node_tree.links
    nodes.clear()

    world_output = nodes.new("ShaderNodeOutputWorld")
    background = nodes.new("ShaderNodeBackground")
    background.inputs["Strength"].default_value = 1.0
    links.new(background.outputs["Background"], world_output.inputs["Surface"])

    # sky gradient from a glowing blue horizon to a deep navy zenith
    texture_coordinates = nodes.new("ShaderNodeTexCoord")
    separate_direction = nodes.new("ShaderNodeSeparateXYZ")
    links.new(texture_coordinates.outputs["Generated"], separate_direction.inputs[0])
    sky_ramp = nodes.new("ShaderNodeValToRGB")
    sky_ramp.color_ramp.elements[0].position = 0.0
    sky_ramp.color_ramp.elements[0].color = (0.11, 0.14, 0.22, 1.0)
    middle_element = sky_ramp.color_ramp.elements.new(0.12)
    middle_element.color = (0.04, 0.07, 0.16, 1.0)
    sky_ramp.color_ramp.elements[2].position = 0.6
    sky_ramp.color_ramp.elements[2].color = (0.008, 0.015, 0.05, 1.0)
    links.new(separate_direction.outputs["Z"], sky_ramp.inputs["Fac"])
    links.new(sky_ramp.outputs["Color"], background.inputs["Color"])

    # thin cold haze filling the air so the lamps get light cones
    world_fog = nodes.new("ShaderNodeVolumePrincipled")
    world_fog.inputs["Color"].default_value = (0.65, 0.72, 0.85, 1.0)
    world_fog.inputs["Density"].default_value = 0.012
    world_fog.inputs["Anisotropy"].default_value = 0.4
    links.new(world_fog.outputs["Volume"], world_output.inputs["Volume"])


# ------------------------------------------------------------------
# Mesh helpers
# ------------------------------------------------------------------

def add_object(object_name, mesh, location, rotation=(0.0, 0.0, 0.0), scale=(1.0, 1.0, 1.0)):
    # wraps mesh data (which can be shared) in a new object linked to the scene
    new_object = bpy.data.objects.new(object_name, mesh)
    scene.collection.objects.link(new_object)
    new_object.location = location
    new_object.rotation_euler = rotation
    new_object.scale = scale
    return new_object


def add_empty(empty_name, location, rotation=(0.0, 0.0, 0.0)):
    new_empty = bpy.data.objects.new(empty_name, None)
    scene.collection.objects.link(new_empty)
    new_empty.location = location
    new_empty.rotation_euler = rotation
    return new_empty


def set_object_material(target_object, material, slot_index=0):
    # gives one object its own material while it still shares mesh data with others
    target_object.material_slots[slot_index].link = "OBJECT"
    target_object.material_slots[slot_index].material = material


def add_bevel(target_object, bevel_width, segment_count=3):
    bevel_modifier = target_object.modifiers.new("Bevel", "BEVEL")
    bevel_modifier.width = bevel_width
    bevel_modifier.segments = segment_count
    bevel_modifier.limit_method = "ANGLE"
    bevel_modifier.harden_normals = True
    return bevel_modifier


def add_subdivision(target_object, level_count):
    subdivision_modifier = target_object.modifiers.new("Subdivision", "SUBSURF")
    subdivision_modifier.levels = level_count
    subdivision_modifier.render_levels = level_count
    return subdivision_modifier


def make_box_mesh(mesh_name, size_x, size_y, size_z, material=None):
    # box mesh made with bmesh, meant to get a bevel modifier on its object
    box_bmesh = bmesh.new()
    bmesh.ops.create_cube(box_bmesh, size=1.0)
    for vertex in box_bmesh.verts:
        vertex.co.x *= size_x
        vertex.co.y *= size_y
        vertex.co.z *= size_z
    box_mesh = bpy.data.meshes.new(mesh_name)
    box_bmesh.to_mesh(box_mesh)
    box_bmesh.free()
    box_mesh.shade_smooth()
    if material is not None:
        box_mesh.materials.append(material)
    return box_mesh


def make_rounded_object(object_name, size, location, material, bevel_width, rotation=(0.0, 0.0, 0.0)):
    # one-off box with rounded edges
    box_mesh = make_box_mesh(object_name + "_mesh", size[0], size[1], size[2], material)
    rounded_object = add_object(object_name, box_mesh, location, rotation)
    add_bevel(rounded_object, bevel_width, 3)
    return rounded_object


def make_lathe_mesh(mesh_name, profile_points, segment_count, material=None):
    # spins a (radius, height) profile around the Z axis, like a turned part on a lathe
    vertex_positions = []
    face_indices = []
    ring_count = len(profile_points)
    for radius, height in profile_points:
        for segment_index in range(segment_count):
            angle = 2.0 * math.pi * segment_index / segment_count
            vertex_positions.append((radius * math.cos(angle), radius * math.sin(angle), height))
    for ring_index in range(ring_count - 1):
        for segment_index in range(segment_count):
            corner_a = ring_index * segment_count + segment_index
            corner_b = ring_index * segment_count + (segment_index + 1) % segment_count
            face_indices.append((corner_a, corner_b, corner_b + segment_count, corner_a + segment_count))
    # caps at the bottom and the top
    face_indices.append(tuple(reversed(range(segment_count))))
    face_indices.append(tuple(range((ring_count - 1) * segment_count, ring_count * segment_count)))

    lathe_mesh = bpy.data.meshes.new(mesh_name)
    lathe_mesh.from_pydata(vertex_positions, [], face_indices)
    lathe_mesh.shade_smooth()
    lathe_mesh.set_sharp_from_angle(angle=math.radians(40.0))
    if material is not None:
        lathe_mesh.materials.append(material)
    return lathe_mesh


def make_lumpy_blob_mesh(mesh_name, subdivisions, lumpiness, noise_frequency, flatten_bottom, seed_offset, material=None):
    # icosphere pushed in and out with noise: used for snow piles, breath puffs and pom-poms
    blob_bmesh = bmesh.new()
    bmesh.ops.create_icosphere(blob_bmesh, subdivisions=subdivisions, radius=1.0)
    for vertex in blob_bmesh.verts:
        noise_value = noise.noise(vertex.co * noise_frequency + Vector((seed_offset, seed_offset * 0.7, 0.0)))
        vertex.co *= 1.0 + lumpiness * noise_value
        if flatten_bottom and vertex.co.z < 0.0:
            vertex.co.z = 0.0
    blob_mesh = bpy.data.meshes.new(mesh_name)
    blob_bmesh.to_mesh(blob_mesh)
    blob_bmesh.free()
    blob_mesh.shade_smooth()
    if material is not None:
        blob_mesh.materials.append(material)
    return blob_mesh


def make_skin_object(object_name, vertex_positions, edge_pairs, vertex_radii, subdivision_levels,
                     fold_strength=0.0, root_index=0):
    # a stick skeleton turned into a smooth continuous body with the skin modifier
    skeleton_mesh = bpy.data.meshes.new(object_name + "_skeleton")
    skeleton_mesh.from_pydata(vertex_positions, edge_pairs, [])
    skin_object = add_object(object_name, skeleton_mesh, (0.0, 0.0, 0.0))
    skin_modifier = skin_object.modifiers.new("Skin", "SKIN")
    skin_modifier.use_smooth_shade = True
    for vertex_index, radius in enumerate(vertex_radii):
        if isinstance(radius, (int, float)):
            radius = (radius, radius)
        skin_vertex = skeleton_mesh.skin_vertices[0].data[vertex_index]
        skin_vertex.radius = radius
        skin_vertex.use_root = (vertex_index == root_index)
    add_subdivision(skin_object, subdivision_levels)
    if fold_strength > 0.0:
        # soft random displacement reads as cloth folds and creases
        fold_modifier = skin_object.modifiers.new("ClothFolds", "DISPLACE")
        fold_modifier.texture = cloth_folds_texture
        fold_modifier.texture_coords = "LOCAL"
        fold_modifier.strength = fold_strength
    return skin_object


def make_ring_skeleton(center, radius_x, radius_y, point_count):
    # closed loop of points, used with the skin modifier for collars, cuffs and scarves
    ring_points = []
    ring_edges = []
    for point_index in range(point_count):
        angle = 2.0 * math.pi * point_index / point_count
        ring_points.append((center[0] + radius_x * math.cos(angle), center[1] + radius_y * math.sin(angle), center[2]))
        ring_edges.append((point_index, (point_index + 1) % point_count))
    return ring_points, ring_edges


def bake_parts_into_mesh(mesh_name, parts_with_material_index, material_list):
    # evaluates every part (with its modifiers) and merges them into one shared mesh
    depsgraph = bpy.context.evaluated_depsgraph_get()
    all_vertex_positions = []
    all_faces = []
    all_face_material_indices = []
    for part_object, material_index in parts_with_material_index:
        evaluated_part = part_object.evaluated_get(depsgraph)
        temporary_mesh = bpy.data.meshes.new_from_object(evaluated_part)
        temporary_mesh.transform(evaluated_part.matrix_world)
        index_offset = len(all_vertex_positions)
        all_vertex_positions.extend([vertex.co.copy() for vertex in temporary_mesh.vertices])
        for polygon in temporary_mesh.polygons:
            all_faces.append([index_offset + vertex_index for vertex_index in polygon.vertices])
            all_face_material_indices.append(material_index)
        bpy.data.meshes.remove(temporary_mesh)
        part_mesh = part_object.data
        bpy.data.objects.remove(part_object)
        bpy.data.meshes.remove(part_mesh)

    merged_mesh = bpy.data.meshes.new(mesh_name)
    merged_mesh.from_pydata(all_vertex_positions, [], all_faces)
    merged_mesh.polygons.foreach_set("material_index", all_face_material_indices)
    merged_mesh.shade_smooth()
    for material in material_list:
        merged_mesh.materials.append(material)
    return merged_mesh


# displacement texture shared by all clothing for folds and creases
cloth_folds_texture = bpy.data.textures.new("cloth_folds", type="CLOUDS")
cloth_folds_texture.noise_scale = 0.12


# ------------------------------------------------------------------
# People (seen only from behind, hands always in coat pockets)
# ------------------------------------------------------------------

# material slot order on every person mesh
COAT_SLOT, PANTS_SLOT, BOOTS_SLOT, HAIR_SLOT, BEANIE_SLOT, ACCENT_SLOT = 0, 1, 2, 3, 4, 5


def build_person_mesh(mesh_name, height, build, subdivision_levels, style, material_list):
    # builds a full person out of skin-modifier body parts, then bakes them into one mesh.
    # the person stands at the origin facing +Y (so the camera behind them sees their back).
    h = height
    b = build
    puff = style["puff"]                # extra thickness for puffy coats
    lean = style["lean"]                # upper body leans forward by this many meters
    hip_shift = style["hip_shift"]      # weight on one leg
    parts = []

    # --- coat: torso with arms bent so the hands sit inside the front pockets ---
    hem_height = (0.5 - style["coat_length"]) * h
    coat_points = [
        (hip_shift, 0.0, hem_height),                     # 0 coat hem
        (hip_shift, 0.0, 0.50 * h),                       # 1 pelvis
        (hip_shift * 0.5, lean * 0.3, 0.61 * h),          # 2 waist
        (0.0, lean * 0.7, 0.72 * h),                      # 3 chest
        (0.0, lean, 0.815 * h),                           # 4 neck base
        (-0.19 * b, lean, 0.795 * h),                     # 5 left shoulder
        (-0.25 * b, lean - 0.04, 0.64 * h),               # 6 left elbow
        (-0.16 * b, 0.09, 0.53 * h),                      # 7 left hand hidden in pocket
        (0.19 * b, lean, 0.795 * h),                      # 8 right shoulder
        (0.25 * b, lean - 0.04, 0.64 * h),                # 9 right elbow
        (0.16 * b, 0.09, 0.53 * h),                       # 10 right hand hidden in pocket
    ]
    coat_edges = [(0, 1), (1, 2), (2, 3), (3, 4), (4, 5), (5, 6), (6, 7), (4, 8), (8, 9), (9, 10)]
    coat_radii = [
        (0.20 * b + puff, 0.155 * b + puff),
        (0.185 * b + puff, 0.14 * b + puff),
        (0.175 * b + puff, 0.13 * b + puff),
        (0.20 * b + puff, 0.14 * b + puff),
        (0.08, 0.075),
        (0.075 + puff, 0.075 + puff),
        (0.062 + puff, 0.062 + puff),
        (0.056, 0.056),
        (0.075 + puff, 0.075 + puff),
        (0.062 + puff, 0.062 + puff),
        (0.056, 0.056),
    ]
    coat_object = make_skin_object(mesh_name + "_coat", coat_points, coat_edges, coat_radii, subdivision_levels, 0.012, root_index=1)
    parts.append((coat_object, COAT_SLOT))

    # --- legs in trousers ---
    knee_bend = style["knee_bend"]
    step = style["step"]
    foot_spread = 0.11 * b
    leg_points = [
        (hip_shift, 0.0, 0.50 * h),                                                    # 0 pelvis
        (hip_shift - 0.09 * b, 0.0, 0.46 * h),                                         # 1 left hip
        (-foot_spread * 0.95, step * 0.5 + knee_bend, 0.27 * h - knee_bend * 0.3),     # 2 left knee
        (-foot_spread, step, 0.10 * h),                                                # 3 left ankle
        (hip_shift + 0.09 * b, 0.0, 0.46 * h),                                         # 4 right hip
        (foot_spread * 0.95, -step * 0.5, 0.27 * h),                                   # 5 right knee
        (foot_spread, -step, 0.10 * h),                                                # 6 right ankle
    ]
    leg_edges = [(0, 1), (1, 2), (2, 3), (0, 4), (4, 5), (5, 6)]
    leg_radii = [(0.16 * b, 0.12 * b), 0.095 * b, (0.064, 0.07), 0.06, 0.095 * b, (0.064, 0.07), 0.06]
    legs_object = make_skin_object(mesh_name + "_legs", leg_points, leg_edges, leg_radii, subdivision_levels, 0.007)
    parts.append((legs_object, PANTS_SLOT))

    # --- boots: shaft, heel and toe for each foot ---
    for side_sign, foot_offset in ((-1.0, step), (1.0, -step)):
        foot_x = side_sign * foot_spread
        boot_points = [
            (foot_x, foot_offset, 0.21),            # 0 top of boot shaft
            (foot_x, foot_offset - 0.005, 0.08),    # 1 ankle
            (foot_x, foot_offset - 0.05, 0.045),    # 2 heel
            (foot_x, foot_offset + 0.15, 0.04),     # 3 toe
        ]
        boot_edges = [(0, 1), (1, 2), (1, 3)]
        boot_radii = [0.064, (0.06, 0.066), (0.05, 0.045), (0.05, 0.036)]
        boot_object = make_skin_object(mesh_name + "_boot", boot_points, boot_edges, boot_radii, subdivision_levels, 0.004)
        parts.append((boot_object, BOOTS_SLOT))

    # --- head (back of the head only ever shows, covered in hair) ---
    head_y = lean * 1.1
    head_points = [
        (0.0, head_y, 0.82 * h),
        (0.0, head_y + 0.01, 0.875 * h),
        (0.0, head_y, 0.915 * h),
        (0.0, head_y - 0.005, 0.94 * h),
    ]
    head_edges = [(0, 1), (1, 2), (2, 3)]
    head_radii = [0.05, (0.072, 0.082), (0.083, 0.095), (0.07, 0.08)]
    head_object = make_skin_object(mesh_name + "_head", head_points, head_edges, head_radii, subdivision_levels)
    parts.append((head_object, HAIR_SLOT))

    if style["ponytail"]:
        ponytail_points = [(0.0, head_y - 0.08, 0.9 * h), (0.0, head_y - 0.115, 0.845 * h), (0.0, head_y - 0.12, 0.785 * h)]
        ponytail_object = make_skin_object(mesh_name + "_ponytail", ponytail_points, [(0, 1), (1, 2)], [0.03, 0.025, 0.012], subdivision_levels)
        parts.append((ponytail_object, HAIR_SLOT))

    # --- knit beanie: open dome with a rolled cuff and an optional pom-pom ---
    beanie_center = Vector((0.0, head_y - 0.005, 0.935 * h))
    beanie_radius_x = 0.1
    beanie_radius_y = 0.11
    beanie_radius_z = 0.115 * style["beanie_tall"]
    dome_bmesh = bmesh.new()
    bmesh.ops.create_uvsphere(dome_bmesh, u_segments=20, v_segments=12, radius=1.0)
    lower_vertices = [vertex for vertex in dome_bmesh.verts if vertex.co.z < -0.35]
    bmesh.ops.delete(dome_bmesh, geom=lower_vertices, context="VERTS")
    for vertex in dome_bmesh.verts:
        vertex.co.x *= beanie_radius_x
        vertex.co.y *= beanie_radius_y
        vertex.co.z *= beanie_radius_z
        vertex.co += beanie_center
    dome_mesh = bpy.data.meshes.new(mesh_name + "_beanie_dome")
    dome_bmesh.to_mesh(dome_mesh)
    dome_bmesh.free()
    dome_object = add_object(mesh_name + "_beanie", dome_mesh, (0.0, 0.0, 0.0))
    add_subdivision(dome_object, subdivision_levels + 1)
    parts.append((dome_object, BEANIE_SLOT))

    cuff_center = (beanie_center.x, beanie_center.y, beanie_center.z - 0.3 * beanie_radius_z)
    cuff_points, cuff_edges = make_ring_skeleton(cuff_center, beanie_radius_x * 0.97, beanie_radius_y * 0.97, 16)
    cuff_object = make_skin_object(mesh_name + "_beanie_cuff", cuff_points, cuff_edges, [(0.024, 0.02)] * 16, subdivision_levels)
    parts.append((cuff_object, BEANIE_SLOT))

    if style["pompom"]:
        pompom_mesh = make_lumpy_blob_mesh(mesh_name + "_pompom_mesh", 2, 0.35, 6.0, False, random.random() * 10.0)
        pompom_object = add_object(mesh_name + "_pompom", pompom_mesh, beanie_center + Vector((0.0, 0.0, beanie_radius_z + 0.02)), scale=(0.04, 0.04, 0.035))
        add_subdivision(pompom_object, 1)
        parts.append((pompom_object, BEANIE_SLOT))

    # --- hood lying on the shoulders, or a simple stand-up collar ---
    if style["hood"]:
        hood_points = [
            (-0.12 * b, lean - 0.06, 0.815 * h),
            (0.0, lean - 0.11, 0.83 * h),
            (0.12 * b, lean - 0.06, 0.815 * h),
            (0.0, lean - 0.125, 0.885 * h),
        ]
        hood_radii = [0.045, (0.07, 0.06), 0.045, (0.06, 0.045)]
        hood_object = make_skin_object(mesh_name + "_hood", hood_points, [(0, 1), (1, 2), (1, 3)], hood_radii, subdivision_levels, 0.01, root_index=1)
        parts.append((hood_object, ACCENT_SLOT if style["fur_hood"] else COAT_SLOT))
    else:
        collar_points, collar_edges = make_ring_skeleton((0.0, lean, 0.835 * h), 0.085, 0.08, 12)
        collar_object = make_skin_object(mesh_name + "_collar", collar_points, collar_edges, [(0.03, 0.035)] * 12, subdivision_levels)
        parts.append((collar_object, COAT_SLOT))

    # --- scarf wrapped at the neck with one tail hanging down the back ---
    if style["scarf"]:
        scarf_points, scarf_edges = make_ring_skeleton((0.0, lean, 0.845 * h), 0.08, 0.075, 12)
        scarf_object = make_skin_object(mesh_name + "_scarf", scarf_points, scarf_edges, [(0.035, 0.03)] * 12, subdivision_levels, 0.006)
        parts.append((scarf_object, ACCENT_SLOT))
        scarf_tail_points = [(0.05, lean - 0.09, 0.83 * h), (0.06, lean - 0.15, 0.74 * h), (0.065, lean - 0.17, 0.65 * h)]
        scarf_tail_object = make_skin_object(mesh_name + "_scarf_tail", scarf_tail_points, [(0, 1), (1, 2)], [(0.06, 0.015), (0.06, 0.014), (0.055, 0.012)], subdivision_levels, 0.004)
        parts.append((scarf_tail_object, ACCENT_SLOT))

    # --- backpack with shoulder straps ---
    if style["backpack"]:
        backpack_back_y = lean - (0.14 * b + puff) - 0.075
        backpack_mesh = make_box_mesh(mesh_name + "_backpack_mesh", 0.3 * b, 0.15, 0.4)
        backpack_object = add_object(mesh_name + "_backpack", backpack_mesh, (0.0, backpack_back_y, 0.67 * h))
        add_bevel(backpack_object, 0.04, 2)
        add_subdivision(backpack_object, subdivision_levels)
        parts.append((backpack_object, ACCENT_SLOT))
        for side_sign in (-1.0, 1.0):
            strap_points = [
                (side_sign * 0.09, backpack_back_y + 0.05, 0.79 * h),
                (side_sign * 0.11, lean - 0.03, 0.83 * h + puff),
                (side_sign * 0.12, lean + 0.12, 0.76 * h),
            ]
            strap_object = make_skin_object(mesh_name + "_strap", strap_points, [(0, 1), (1, 2)], [(0.025, 0.008)] * 3, subdivision_levels)
            parts.append((strap_object, ACCENT_SLOT))

    return bake_parts_into_mesh(mesh_name, parts, material_list)


def person_materials(materials, coat_index, pants_index, boots_index, hair_index, beanie_index, accent_index):
    # material list in slot order for one person
    return [
        materials["coats"][coat_index],
        materials["pants"][pants_index],
        materials["boots"][boots_index],
        materials["hair"][hair_index],
        materials["beanies"][beanie_index],
        materials["accents"][accent_index],
    ]


def build_people(materials):
    people_positions = []   # (location, height) used for breath puffs

    # --- foreground: 3 unique, highly detailed people, 1 meter apart ---
    foreground_people = [
        dict(height=1.84, build=1.12, location=(1.85, 0.0, SIDEWALK_TOP_HEIGHT), turn=0.04,
             materials=person_materials(materials, 0, 0, 0, 0, 0, 2),
             style=dict(puff=0.01, lean=0.02, hip_shift=0.015, coat_length=0.14, knee_bend=0.03, step=0.03,
                        ponytail=False, beanie_tall=1.0, pompom=False, hood=True, fur_hood=False, scarf=False, backpack=True)),
        dict(height=1.66, build=0.95, location=(1.8, 1.0, SIDEWALK_TOP_HEIGHT), turn=-0.06,
             materials=person_materials(materials, 1, 1, 1, 1, 1, 1),
             style=dict(puff=0.035, lean=0.01, hip_shift=-0.02, coat_length=0.06, knee_bend=0.0, step=-0.04,
                        ponytail=True, beanie_tall=1.15, pompom=True, hood=False, fur_hood=False, scarf=True, backpack=False)),
        dict(height=1.76, build=1.05, location=(1.9, 2.0, SIDEWALK_TOP_HEIGHT), turn=0.08,
             materials=person_materials(materials, 2, 2, 2, 2, 4, 0),
             style=dict(puff=0.02, lean=0.03, hip_shift=0.01, coat_length=0.17, knee_bend=0.04, step=0.05,
                        ponytail=False, beanie_tall=0.95, pompom=False, hood=True, fur_hood=True, scarf=False, backpack=False)),
    ]
    for person_index, person in enumerate(foreground_people):
        person_mesh = build_person_mesh("foreground_person_%d" % person_index, person["height"], person["build"], 2, person["style"], person["materials"])
        add_object("foreground_person_%d" % person_index, person_mesh, person["location"], (0.0, 0.0, person["turn"]))
        people_positions.append((Vector(person["location"]), person["height"]))

    # --- midground: 3 lower-detail body types, reused for 8 people along the wall ---
    midground_variants = [
        build_person_mesh("midground_body_a", 1.78, 1.08, 1,
                          dict(puff=0.03, lean=0.02, hip_shift=0.02, coat_length=0.05, knee_bend=0.03, step=0.02,
                               ponytail=False, beanie_tall=1.0, pompom=False, hood=True, fur_hood=False, scarf=False, backpack=False),
                          person_materials(materials, 3, 0, 1, 2, 0, 2)),
        build_person_mesh("midground_body_b", 1.68, 0.96, 1,
                          dict(puff=0.01, lean=0.01, hip_shift=-0.015, coat_length=0.16, knee_bend=0.0, step=-0.03,
                               ponytail=True, beanie_tall=1.1, pompom=True, hood=False, fur_hood=False, scarf=True, backpack=False),
                          person_materials(materials, 4, 1, 2, 1, 2, 3)),
        build_person_mesh("midground_body_c", 1.86, 1.15, 1,
                          dict(puff=0.015, lean=0.035, hip_shift=0.0, coat_length=0.12, knee_bend=0.02, step=0.04,
                               ponytail=False, beanie_tall=0.95, pompom=False, hood=True, fur_hood=True, scarf=False, backpack=True),
                          person_materials(materials, 5, 2, 0, 0, 3, 0)),
    ]
    for line_index in range(8):
        variant_mesh = midground_variants[line_index % 3]
        line_y = 4.4 + line_index * 1.55 + random.uniform(-0.15, 0.15)
        line_x = 2.0 + random.uniform(-0.1, 0.1)
        body_scale = random.uniform(0.95, 1.04)
        person_object = add_object("midground_person_%d" % line_index, variant_mesh, (line_x, line_y, SIDEWALK_TOP_HEIGHT),
                                   (0.0, 0.0, random.uniform(-0.15, 0.15)), (body_scale, body_scale, body_scale))
        # different coat, hat and accent colors on the shared body meshes
        set_object_material(person_object, random.choice(materials["coats"]), COAT_SLOT)
        set_object_material(person_object, random.choice(materials["beanies"]), BEANIE_SLOT)
        set_object_material(person_object, random.choice(materials["accents"]), ACCENT_SLOT)
        set_object_material(person_object, random.choice(materials["pants"]), PANTS_SLOT)
        if line_index % 2 == 0:
            people_positions.append((Vector((line_x, line_y, SIDEWALK_TOP_HEIGHT)), 1.78 * body_scale))
    return people_positions


def build_breath_fog(materials, people_positions):
    # drifting puffs of breath beside each head, rising slowly over the shot
    puff_mesh = make_lumpy_blob_mesh("breath_puff_mesh", 2, 0.3, 2.0, False, 3.0, materials["breath"])
    for person_index, (person_location, person_height) in enumerate(people_positions):
        for puff_index in range(2):
            side_sign = 1.0 if (person_index + puff_index) % 2 == 0 else -1.0
            mouth_height = person_location.z + 0.9 * person_height
            start_location = person_location + Vector((side_sign * 0.14, 0.22, 0.9 * person_height - 0.02 * puff_index))
            end_location = start_location + Vector((side_sign * random.uniform(0.12, 0.25), random.uniform(-0.15, 0.05), random.uniform(0.25, 0.4)))
            start_scale = random.uniform(0.1, 0.14)
            end_scale = start_scale * random.uniform(1.8, 2.4)
            puff_object = add_object("breath_puff", puff_mesh, start_location, scale=(start_scale, start_scale * 1.3, start_scale * 0.8))
            # later puffs start a little later so the breath feels staggered
            start_frame = 1 + puff_index * 40
            puff_object.keyframe_insert(data_path="location", frame=start_frame)
            puff_object.keyframe_insert(data_path="scale", frame=start_frame)
            puff_object.location = end_location
            puff_object.scale = (end_scale, end_scale * 1.2, end_scale)
            puff_object.keyframe_insert(data_path="location", frame=120)
            puff_object.keyframe_insert(data_path="scale", frame=120)


# ------------------------------------------------------------------
# Ground: parking lot, sidewalk, curb, paint lines, snow
# ------------------------------------------------------------------

def build_ground(materials):
    # slightly uneven asphalt for the whole parking lot
    ground_bmesh = bmesh.new()
    bmesh.ops.create_grid(ground_bmesh, x_segments=90, y_segments=140, size=1.0)
    for vertex in ground_bmesh.verts:
        vertex.co.x = -78.0 + vertex.co.x * 81.0
        vertex.co.y = 70.0 + vertex.co.y * 140.0
        vertex.co.z = 0.03 * noise.noise(Vector((vertex.co.x * 0.15, vertex.co.y * 0.15, 0.0)))
    ground_mesh = bpy.data.meshes.new("parking_lot_mesh")
    ground_bmesh.to_mesh(ground_bmesh_mesh := ground_mesh) if False else ground_bmesh.to_mesh(ground_mesh)
    ground_bmesh.free()
    ground_mesh.shade_smooth()
    ground_mesh.materials.append(materials["asphalt"])
    add_object("parking_lot", ground_mesh, (0.0, 0.0, 0.0))

    # sidewalk slab with tile joints, and the rounded curb along its edge
    make_rounded_object("sidewalk", (4.4, 105.0, 0.3), (0.7, 22.5, 0.0), materials["sidewalk"], 0.03)
    make_rounded_object("curb", (0.25, 105.0, 0.34), (-1.55, 22.5, 0.0), materials["curb"], 0.05)

    # painted parking stall lines, all sharing one mesh
    line_mesh = make_box_mesh("stall_line_mesh", 5.2, 0.1, 0.01, materials["line_paint"])
    for row_center_x in (-4.6, -16.4):
        stall_y = -20.0
        while stall_y < 62.0:
            add_object("stall_line", line_mesh, (row_center_x, stall_y, 0.03))
            stall_y += 2.75

    # concrete wheel stops in front of the first row of stalls
    wheel_stop_mesh = make_box_mesh("wheel_stop_mesh", 0.22, 1.8, 0.12, materials["curb"])
    stall_y = -20.0 + 1.375
    while stall_y < 62.0:
        wheel_stop = add_object("wheel_stop", wheel_stop_mesh, (-2.6, stall_y, 0.08))
        add_bevel(wheel_stop, 0.03, 2)
        stall_y += 2.75

    # plowed snow piles, reusing two lumpy shapes
    snow_meshes = [
        make_lumpy_blob_mesh("snow_pile_mesh_a", 3, 0.35, 1.8, True, 1.0, materials["snow"]),
        make_lumpy_blob_mesh("snow_pile_mesh_b", 3, 0.4, 2.3, True, 7.0, materials["snow"]),
    ]
    snow_piles = [((-2.4, 25.5, 0.0), (1.2, 2.2, 0.5)), ((-9.3, 14.0, 0.0), (1.5, 1.2, 0.6)), ((-30.0, 34.0, 0.0), (3.0, 4.0, 1.2)),
                  ((-21.0, -8.0, 0.0), (2.0, 2.5, 0.8)), ((-2.3, -9.0, 0.0), (0.9, 1.6, 0.4)), ((-44.0, 60.0, 0.0), (4.0, 6.0, 1.5))]
    for pile_index, (pile_location, pile_scale) in enumerate(snow_piles):
        snow_pile = add_object("snow_pile", snow_meshes[pile_index % 2], pile_location, (0.0, 0.0, random.uniform(0.0, 3.0)), pile_scale)
        add_subdivision(snow_pile, 1)


# ------------------------------------------------------------------
# The big-box store: glass storefront, upper wall, entrance vestibule
# ------------------------------------------------------------------

def build_store(materials):
    store_start_y = -30.0
    store_end_y = 75.0
    store_length = store_end_y - store_start_y
    store_center_y = (store_start_y + store_end_y) / 2.0

    # main building mass behind the storefront
    make_rounded_object("store_building_mass", (60.0, store_length, 8.6), (FACADE_X + 30.6, store_center_y, 4.3), materials["facade_panel"], 0.1)

    # concrete kick plate under the glass
    make_rounded_object("storefront_kick_plate", (0.35, store_length, 0.42), (FACADE_X + 0.15, store_center_y, 0.36), materials["facade_panel"], 0.02)

    # dark storefront glass
    make_rounded_object("storefront_glass", (0.04, store_length, 4.7), (FACADE_X + 0.1, store_center_y, 2.92), materials["glass"], 0.005)

    # vertical mullions, one shared mesh
    mullion_mesh = make_box_mesh("mullion_mesh", 0.14, 0.09, 4.75, materials["aluminum"])
    mullion_y = store_start_y
    while mullion_y <= store_end_y:
        mullion = add_object("storefront_mullion", mullion_mesh, (FACADE_X + 0.05, mullion_y, 2.92))
        add_bevel(mullion, 0.012, 2)
        mullion_y += 1.6

    # horizontal transoms
    for transom_height in (0.58, 2.7, 5.25):
        make_rounded_object("storefront_transom", (0.16, store_length, 0.1), (FACADE_X + 0.05, store_center_y, transom_height), materials["aluminum"], 0.012)

    # upper wall with panel joints, shadow ledge and the metal coping on top
    make_rounded_object("upper_wall_panels", (0.5, store_length, 3.3), (FACADE_X + 0.3, store_center_y, 6.95), materials["facade_panel"], 0.03)
    make_rounded_object("shadow_ledge", (0.3, store_length, 0.14), (FACADE_X - 0.05, store_center_y, 5.4), materials["dark_metal"], 0.03)
    make_rounded_object("roof_coping", (0.7, store_length + 0.3, 0.16), (FACADE_X + 0.25, store_center_y, 8.68), materials["aluminum"], 0.03)

    # large blank sign panel above the entrance (no lettering)
    make_rounded_object("blank_store_sign", (0.14, 9.0, 1.7), (FACADE_X - 0.05, DOOR_FRONT_Y + 2.25, 6.9), materials["sign_blank"], 0.05)

    # wall-pack security lights along the upper wall
    wall_pack_mesh = make_box_mesh("wall_pack_mesh", 0.3, 0.35, 0.25, materials["dark_metal"])
    wall_pack_lens_mesh = make_box_mesh("wall_pack_lens_mesh", 0.22, 0.28, 0.02, materials["wall_pack_lens"])
    for wall_pack_y in (-14.0, 0.0, 34.0, 48.0, 62.0):
        wall_pack = add_object("wall_pack", wall_pack_mesh, (FACADE_X - 0.15, wall_pack_y, 6.0))
        add_bevel(wall_pack, 0.03, 2)
        add_object("wall_pack_lens", wall_pack_lens_mesh, (FACADE_X - 0.17, wall_pack_y, 5.87))
        add_spot_light("wall_pack_light", (FACADE_X - 0.25, wall_pack_y, 5.8), (FACADE_X - 3.0, wall_pack_y, 0.0), 120.0, (1.0, 0.7, 0.42), 110.0, 0.15)

    # rooftop units peeking over the parapet far down the building
    roof_unit_mesh = make_box_mesh("roof_unit_mesh", 2.2, 3.0, 1.4, materials["galvanized"])
    for roof_unit_y in (30.0, 41.0, 55.0, 66.0):
        roof_unit = add_object("roof_unit", roof_unit_mesh, (FACADE_X + random.uniform(4.0, 9.0), roof_unit_y, 8.6 + 0.7))
        add_bevel(roof_unit, 0.06, 2)

    build_entrance_vestibule(materials)


def build_entrance_vestibule(materials):
    # the vestibule sticks out from the storefront; its glowing doors face the line
    vestibule_center_x = 1.65
    vestibule_depth = 4.5
    make_rounded_object("vestibule_body", (1.9, vestibule_depth, 3.9), (vestibule_center_x, DOOR_FRONT_Y + vestibule_depth / 2.0, SIDEWALK_TOP_HEIGHT + 1.95), materials["vestibule_panel"], 0.04)

    door_frame_y = DOOR_FRONT_Y - 0.06
    # door frame: two jambs, header, center mullion, top frame
    make_rounded_object("door_jamb_left", (0.1, 0.14, 3.1), (0.8, door_frame_y, SIDEWALK_TOP_HEIGHT + 1.55), materials["aluminum"], 0.012)
    make_rounded_object("door_jamb_right", (0.1, 0.14, 3.1), (2.5, door_frame_y, SIDEWALK_TOP_HEIGHT + 1.55), materials["aluminum"], 0.012)
    make_rounded_object("door_header", (1.8, 0.14, 0.12), (vestibule_center_x, door_frame_y, SIDEWALK_TOP_HEIGHT + 2.48), materials["aluminum"], 0.012)
    make_rounded_object("door_top_frame", (1.8, 0.14, 0.1), (vestibule_center_x, door_frame_y, SIDEWALK_TOP_HEIGHT + 3.08), materials["aluminum"], 0.012)
    make_rounded_object("door_center_mullion", (0.08, 0.14, 2.4), (vestibule_center_x, door_frame_y, SIDEWALK_TOP_HEIGHT + 1.2), materials["aluminum"], 0.01)

    # glowing blank transom panel above the doors
    make_rounded_object("door_transom_glow", (1.6, 0.03, 0.48), (vestibule_center_x, DOOR_FRONT_Y - 0.02, SIDEWALK_TOP_HEIGHT + 2.78), materials["door_glow"], 0.005)

    # two glowing door leaves with metal rails and pull handles
    leaf_mesh = make_box_mesh("door_leaf_glow_mesh", 0.74, 0.03, 2.3, materials["door_glow"])
    rail_mesh = make_box_mesh("door_rail_mesh", 0.78, 0.06, 0.1, materials["aluminum"])
    kick_rail_mesh = make_box_mesh("door_kick_rail_mesh", 0.78, 0.06, 0.26, materials["aluminum"])
    stile_mesh = make_box_mesh("door_stile_mesh", 0.06, 0.06, 2.4, materials["aluminum"])
    for leaf_center_x in (1.25, 2.05):
        add_object("door_leaf", leaf_mesh, (leaf_center_x, DOOR_FRONT_Y - 0.02, SIDEWALK_TOP_HEIGHT + 1.18))
        for rail_height, rail_shape in ((2.36, rail_mesh), (0.15, kick_rail_mesh)):
            door_rail = add_object("door_rail", rail_shape, (leaf_center_x, DOOR_FRONT_Y - 0.07, SIDEWALK_TOP_HEIGHT + rail_height))
            add_bevel(door_rail, 0.01, 2)
        for stile_offset in (-0.36, 0.36):
            door_stile = add_object("door_stile", stile_mesh, (leaf_center_x + stile_offset, DOOR_FRONT_Y - 0.07, SIDEWALK_TOP_HEIGHT + 1.2))
            add_bevel(door_stile, 0.01, 2)

    for handle_x in (1.55, 1.75):
        handle_points = [
            (handle_x, DOOR_FRONT_Y - 0.08, SIDEWALK_TOP_HEIGHT + 0.75),
            (handle_x, DOOR_FRONT_Y - 0.16, SIDEWALK_TOP_HEIGHT + 0.78),
            (handle_x, DOOR_FRONT_Y - 0.16, SIDEWALK_TOP_HEIGHT + 1.62),
            (handle_x, DOOR_FRONT_Y - 0.08, SIDEWALK_TOP_HEIGHT + 1.65),
        ]
        door_handle = make_skin_object("door_pull_handle", handle_points, [(0, 1), (1, 2), (2, 3)], [0.016] * 4, 1)
        door_handle.data.materials.append(materials["aluminum"])

    # metal threshold on the ground
    make_rounded_object("door_threshold", (1.7, 0.3, 0.025), (vestibule_center_x, DOOR_FRONT_Y - 0.12, SIDEWALK_TOP_HEIGHT + 0.012), materials["aluminum"], 0.008)

    # canopy above the doors with two glowing downlights
    make_rounded_object("entrance_canopy", (2.6, 1.5, 0.18), (vestibule_center_x, DOOR_FRONT_Y - 0.6, SIDEWALK_TOP_HEIGHT + 3.35), materials["dark_metal"], 0.03)
    downlight_mesh = make_lathe_mesh("canopy_downlight_mesh", [(0.001, 0.0), (0.09, 0.0), (0.11, 0.02), (0.11, 0.05), (0.001, 0.05)], 20, materials["canopy_light"])
    for downlight_x in (1.05, 2.25):
        add_object("canopy_downlight", downlight_mesh, (downlight_x, DOOR_FRONT_Y - 0.8, SIDEWALK_TOP_HEIGHT + 3.21))

    # blank fascia sign panel on the vestibule front
    make_rounded_object("vestibule_blank_fascia", (1.7, 0.08, 0.42), (vestibule_center_x, DOOR_FRONT_Y - 0.04, SIDEWALK_TOP_HEIGHT + 3.72), materials["sign_blank"], 0.02)


# ------------------------------------------------------------------
# Parking lot details: lamps, cars, carts, bollards, trash can
# ------------------------------------------------------------------

def build_parking_lamps(materials):
    # tall poles on concrete bases, each with two shoebox heads that cast orange light
    pole_mesh = make_lathe_mesh("lamp_pole_mesh", [(0.001, 0.6), (0.15, 0.6), (0.15, 0.72), (0.11, 0.78), (0.08, 1.2), (0.06, 8.6), (0.075, 8.68), (0.001, 8.72)], 20, materials["dark_metal"])
    base_mesh = make_lathe_mesh("lamp_base_mesh", [(0.001, 0.0), (0.4, 0.0), (0.42, 0.05), (0.4, 0.55), (0.34, 0.62), (0.001, 0.62)], 24, materials["curb"])
    arm_mesh = make_box_mesh("lamp_arm_mesh", 0.7, 0.08, 0.08, materials["dark_metal"])
    head_mesh = make_box_mesh("lamp_head_mesh", 0.9, 0.45, 0.18, materials["dark_metal"])
    lens_mesh = make_box_mesh("lamp_lens_mesh", 0.75, 0.32, 0.02, materials["lamp_lens"])

    lamp_positions = [(-9.5, -6.0), (-9.5, 14.0), (-9.5, 34.0), (-9.5, 54.0), (-31.0, 4.0), (-31.0, 24.0), (-31.0, 44.0)]
    for pole_x, pole_y in lamp_positions:
        add_object("lamp_base", base_mesh, (pole_x, pole_y, 0.0))
        add_object("lamp_pole", pole_mesh, (pole_x, pole_y, 0.0))
        for direction_sign in (-1.0, 1.0):
            lamp_arm = add_object("lamp_arm", arm_mesh, (pole_x + direction_sign * 0.38, pole_y, 8.6))
            add_bevel(lamp_arm, 0.015, 2)
            lamp_head = add_object("lamp_head", head_mesh, (pole_x + direction_sign * 0.95, pole_y, 8.6))
            add_bevel(lamp_head, 0.04, 3)
            add_object("lamp_lens", lens_mesh, (pole_x + direction_sign * 0.95, pole_y, 8.5))
            head_light_location = (pole_x + direction_sign * 0.95, pole_y, 8.45)
            add_spot_light("parking_lamp_light", head_light_location, (head_light_location[0] + direction_sign * 1.5, pole_y, 0.0), 3200.0, (1.0, 0.5, 0.18), 115.0, 0.3)


def make_car_body_mesh(mesh_name, body_stations, paint_material, glass_material):
    # lofts a car body from cross sections along its length (front of the car is +X)
    # each station: (x, bottom z, beltline z, roof z, body half width, roof half width)
    vertex_positions = []
    face_indices = []
    face_material_indices = []
    for station_x, bottom_z, belt_z, roof_z, half_width, roof_half_width in body_stations:
        cross_section = [
            (-half_width * 0.92, bottom_z), (-half_width, bottom_z + 0.18), (-half_width, belt_z), (-roof_half_width, roof_z),
            (roof_half_width, roof_z), (half_width, belt_z), (half_width, bottom_z + 0.18), (half_width * 0.92, bottom_z),
        ]
        for section_y, section_z in cross_section:
            vertex_positions.append((station_x, section_y, section_z))

    for station_index in range(len(body_stations) - 1):
        this_station = body_stations[station_index]
        next_station = body_stations[station_index + 1]
        both_have_cabin = (this_station[3] - this_station[2] > 0.25) and (next_station[3] - next_station[2] > 0.25)
        roof_is_sloped = abs(this_station[3] - next_station[3]) > 0.15
        for ring_index in range(8):
            corner_a = station_index * 8 + ring_index
            corner_b = station_index * 8 + (ring_index + 1) % 8
            face_indices.append((corner_a, corner_a + 8, corner_b + 8, corner_b))
            # side windows on cabin sections, windshield / rear window on sloped sections
            is_window = (both_have_cabin and ring_index in (2, 4)) or (roof_is_sloped and ring_index in (2, 3, 4))
            face_material_indices.append(1 if is_window else 0)

    # rear and front caps
    face_indices.append(tuple(range(8)))
    face_material_indices.append(0)
    last_start = (len(body_stations) - 1) * 8
    face_indices.append(tuple(range(last_start, last_start + 8)))
    face_material_indices.append(0)

    body_mesh = bpy.data.meshes.new(mesh_name)
    body_mesh.from_pydata(vertex_positions, [], face_indices)
    body_mesh.polygons.foreach_set("material_index", face_material_indices)
    # make all faces point outward
    body_bmesh = bmesh.new()
    body_bmesh.from_mesh(body_mesh)
    bmesh.ops.recalc_face_normals(body_bmesh, faces=body_bmesh.faces)
    body_bmesh.to_mesh(body_mesh)
    body_bmesh.free()
    body_mesh.shade_smooth()
    body_mesh.materials.append(paint_material)
    body_mesh.materials.append(glass_material)
    return body_mesh


def build_cars(materials):
    sedan_stations = [
        (-2.35, 0.32, 0.78, 0.84, 0.84, 0.78),
        (-2.15, 0.28, 0.92, 0.97, 0.88, 0.84),
        (-1.55, 0.26, 0.96, 1.02, 0.9, 0.82),
        (-1.05, 0.26, 0.97, 1.42, 0.9, 0.66),
        (0.25, 0.26, 0.96, 1.45, 0.9, 0.66),
        (0.95, 0.26, 0.92, 0.98, 0.9, 0.84),
        (1.85, 0.28, 0.82, 0.86, 0.88, 0.82),
        (2.35, 0.34, 0.7, 0.74, 0.82, 0.74),
    ]
    suv_stations = [
        (-2.4, 0.38, 1.0, 1.06, 0.92, 0.88),
        (-2.3, 0.36, 1.08, 1.72, 0.95, 0.8),
        (-1.2, 0.36, 1.1, 1.8, 0.96, 0.78),
        (0.5, 0.36, 1.1, 1.8, 0.96, 0.78),
        (1.1, 0.36, 1.06, 1.12, 0.96, 0.9),
        (2.0, 0.38, 1.0, 1.04, 0.94, 0.86),
        (2.4, 0.42, 0.92, 0.95, 0.88, 0.8),
    ]
    # shared car parts
    car_types = {
        "sedan": dict(body=make_car_body_mesh("sedan_body_mesh", sedan_stations, materials["car_paints"][0], materials["car_glass"]),
                      wheel_x=1.42, wheel_y=0.84, wheel_scale=1.0, belt_z=0.94, half_width=0.9, front_x=2.33, light_z=0.66),
        "suv": dict(body=make_car_body_mesh("suv_body_mesh", suv_stations, materials["car_paints"][0], materials["car_glass"]),
                    wheel_x=1.5, wheel_y=0.9, wheel_scale=1.12, belt_z=1.08, half_width=0.96, front_x=2.38, light_z=0.88),
    }
    tire_mesh = make_lathe_mesh("tire_mesh", [(0.21, -0.1), (0.29, -0.112), (0.325, -0.095), (0.34, -0.05), (0.342, 0.0), (0.34, 0.05), (0.325, 0.095), (0.29, 0.112), (0.21, 0.1)], 28, materials["rubber"])
    rim_mesh = make_lathe_mesh("rim_mesh", [(0.001, 0.0), (0.22, 0.0), (0.22, 0.095), (0.19, 0.075), (0.1, 0.075), (0.08, 0.09), (0.001, 0.092)], 24, materials["chrome"])
    mirror_mesh = make_box_mesh("side_mirror_mesh", 0.12, 0.16, 0.11, materials["car_paints"][0])
    door_handle_mesh = make_box_mesh("car_door_handle_mesh", 0.18, 0.03, 0.035, materials["chrome"])
    headlight_mesh = make_box_mesh("headlight_mesh", 0.06, 0.32, 0.12, materials["headlight"])
    taillight_mesh = make_box_mesh("taillight_mesh", 0.06, 0.3, 0.12, materials["taillight"])
    grille_mesh = make_box_mesh("grille_mesh", 0.05, 0.7, 0.18, materials["dark_metal"])

    parked_cars = [
        ("sedan", -5.3, -7.0, 0.0), ("suv", -5.3, -1.5, 0.0), ("sedan", -5.3, 6.8, math.pi), ("suv", -5.3, 12.3, 0.0),
        ("sedan", -5.3, 23.3, 0.0), ("suv", -5.3, 31.5, math.pi), ("sedan", -5.3, 42.6, 0.0),
        ("suv", -15.8, -4.2, math.pi), ("sedan", -15.8, 4.0, 0.0), ("sedan", -15.8, 17.8, math.pi), ("suv", -15.8, 28.8, 0.0),
        ("sedan", -15.8, 45.3, math.pi),
    ]
    for car_index, (car_type_name, car_x, car_y, car_heading) in enumerate(parked_cars):
        car_type = car_types[car_type_name]
        paint = materials["car_paints"][car_index % len(materials["car_paints"])]
        car_root = add_empty("parked_car_%d" % car_index, (car_x, car_y, 0.0), (0.0, 0.0, car_heading + random.uniform(-0.04, 0.04)))

        car_body = add_object("car_body", car_type["body"], (0.0, 0.0, 0.0))
        car_body.parent = car_root
        set_object_material(car_body, paint, 0)
        add_bevel(car_body, 0.05, 2)
        add_subdivision(car_body, 2)

        wheel_radius = 0.34 * car_type["wheel_scale"]
        for wheel_x_sign in (-1.0, 1.0):
            for wheel_y_sign in (-1.0, 1.0):
                wheel_location = (wheel_x_sign * car_type["wheel_x"], wheel_y_sign * car_type["wheel_y"], wheel_radius)
                # tires spin around the Y axis; rims face outward on each side
                wheel_rotation = (wheel_y_sign * -math.pi / 2.0, 0.0, 0.0)
                wheel_scale = (car_type["wheel_scale"],) * 3
                tire = add_object("car_tire", tire_mesh, wheel_location, wheel_rotation, wheel_scale)
                tire.parent = car_root
                rim = add_object("car_rim", rim_mesh, wheel_location, wheel_rotation, wheel_scale)
                rim.parent = car_root

        for side_sign in (-1.0, 1.0):
            mirror = add_object("car_mirror", mirror_mesh, (0.8, side_sign * (car_type["half_width"] + 0.08), car_type["belt_z"] + 0.06))
            mirror.parent = car_root
            set_object_material(mirror, paint, 0)
            add_bevel(mirror, 0.03, 3)
            for handle_x in (-0.45, 0.4):
                car_door_handle = add_object("car_door_handle", door_handle_mesh, (handle_x, side_sign * (car_type["half_width"] + 0.01), car_type["belt_z"] - 0.1))
                car_door_handle.parent = car_root
                add_bevel(car_door_handle, 0.01, 2)
            headlight = add_object("car_headlight", headlight_mesh, (car_type["front_x"] - 0.04, side_sign * 0.58, car_type["light_z"]))
            headlight.parent = car_root
            add_bevel(headlight, 0.02, 2)
            taillight = add_object("car_taillight", taillight_mesh, (-car_type["front_x"] + 0.02, side_sign * 0.6, car_type["light_z"] + 0.1))
            taillight.parent = car_root
            add_bevel(taillight, 0.02, 2)
        grille = add_object("car_grille", grille_mesh, (car_type["front_x"] - 0.03, 0.0, car_type["light_z"] - 0.08))
        grille.parent = car_root
        add_bevel(grille, 0.02, 2)


def build_street_props(materials):
    # bollards along the curb and flanking the entrance (shared mesh)
    bollard_mesh = make_lathe_mesh("bollard_mesh", [(0.001, 0.0), (0.11, 0.0), (0.11, 0.9), (0.1, 0.98), (0.065, 1.05), (0.001, 1.08)], 24, materials["bollard_paint"])
    bollard_positions = [(-1.1, y) for y in (-9.0, -3.0, 3.0, 9.0, 15.0)] + [(0.35, DOOR_FRONT_Y - 1.2), (-1.1, 21.0), (-1.1, 27.0)]
    for bollard_x, bollard_y in bollard_positions:
        add_object("bollard", bollard_mesh, (bollard_x, bollard_y, SIDEWALK_TOP_HEIGHT))

    # trash can beside the vestibule
    trash_can_mesh = make_lathe_mesh("trash_can_mesh", [(0.001, 0.0), (0.28, 0.0), (0.3, 0.05), (0.3, 0.92), (0.32, 0.95), (0.32, 1.0), (0.25, 1.06), (0.12, 1.1), (0.001, 1.11)], 28, materials["dark_metal"])
    add_object("trash_can", trash_can_mesh, (0.3, DOOR_FRONT_Y + 1.4, SIDEWALK_TOP_HEIGHT))

    # cart corral made of skinned metal tubes
    corral_points = [
        (0.0, -0.6, 0.0), (0.0, -0.6, 0.9), (2.0, -0.6, 0.9), (4.0, -0.6, 0.9), (4.0, -0.6, 0.0), (2.0, -0.6, 0.0),
        (0.0, 0.6, 0.0), (0.0, 0.6, 0.9), (2.0, 0.6, 0.9), (4.0, 0.6, 0.9), (4.0, 0.6, 0.0), (2.0, 0.6, 0.0),
        (0.0, -0.6, 0.45), (4.0, -0.6, 0.45), (0.0, 0.6, 0.45), (4.0, 0.6, 0.45),
    ]
    corral_edges = [(0, 1), (1, 2), (2, 3), (3, 4), (2, 5), (6, 7), (7, 8), (8, 9), (9, 10), (8, 11), (3, 9),
                    (12, 13), (14, 15)]
    # the lower rails are separate pieces, so give them their own objects
    main_corral = make_skin_object("cart_corral", corral_points[:12], corral_edges[:11], [0.03] * 12, 1)
    main_corral.data.materials.append(materials["galvanized"])
    main_corral.location = (-13.0, 9.5, 0.0)
    for rail_start, rail_end in ((corral_points[12], corral_points[13]), (corral_points[14], corral_points[15])):
        lower_rail = make_skin_object("cart_corral_lower_rail", [rail_start, rail_end], [(0, 1)], [0.022, 0.022], 1)
        lower_rail.data.materials.append(materials["galvanized"])
        lower_rail.location = (-13.0, 9.5, 0.0)

    # shopping carts: skinned wire frame (shared) with small caster wheels
    cart_points = [
        (0.0, -0.27, 0.95), (0.3, -0.265, 0.95), (0.57, -0.26, 0.95), (0.85, -0.25, 0.95),       # 0-3 left top rail
        (0.1, -0.25, 0.5), (0.32, -0.24, 0.48), (0.56, -0.23, 0.465), (0.8, -0.22, 0.45),        # 4-7 left bottom rail
        (0.0, 0.27, 0.95), (0.3, 0.265, 0.95), (0.57, 0.26, 0.95), (0.85, 0.25, 0.95),           # 8-11 right top rail
        (0.1, 0.25, 0.5), (0.32, 0.24, 0.48), (0.56, 0.23, 0.465), (0.8, 0.22, 0.45),            # 12-15 right bottom rail
        (-0.08, -0.27, 1.0), (-0.08, 0.27, 1.0),                                                  # 16-17 handle
        (0.05, -0.25, 0.1), (0.05, 0.25, 0.1), (0.8, -0.2, 0.1), (0.8, 0.2, 0.1),                # 18-21 wheel mounts
    ]
    cart_edges = [
        (0, 1), (1, 2), (2, 3), (4, 5), (5, 6), (6, 7), (8, 9), (9, 10), (10, 11), (12, 13), (13, 14), (14, 15),
        (0, 4), (1, 5), (2, 6), (3, 7), (8, 12), (9, 13), (10, 14), (11, 15),
        (0, 8), (3, 11), (4, 12), (7, 15),
        (0, 16), (8, 17), (16, 17),
        (4, 18), (12, 19), (7, 20), (15, 21), (18, 20), (19, 21),
    ]
    cart_frame = make_skin_object("shopping_cart_frame_source", cart_points, cart_edges, [0.011] * len(cart_points), 1)
    cart_frame_mesh = bake_parts_into_mesh("shopping_cart_frame_mesh", [(cart_frame, 0)], [materials["galvanized"]])
    caster_mesh = make_lathe_mesh("cart_caster_mesh", [(0.02, -0.02), (0.055, -0.022), (0.065, 0.0), (0.055, 0.022), (0.02, 0.02)], 16, materials["rubber"])
    for cart_index, (cart_x, cart_y, cart_heading) in enumerate([(-12.7, 9.5, 0.0), (-11.9, 9.5, 0.0), (-7.4, 18.5, 2.3)]):
        cart_root = add_empty("shopping_cart_%d" % cart_index, (cart_x, cart_y, 0.0), (0.0, 0.0, cart_heading))
        cart_body = add_object("shopping_cart_frame", cart_frame_mesh, (0.0, 0.0, 0.0))
        cart_body.parent = cart_root
        for caster_x, caster_y in ((0.05, -0.25), (0.05, 0.25), (0.8, -0.2), (0.8, 0.2)):
            caster = add_object("cart_caster", caster_mesh, (caster_x, caster_y, 0.065), (math.pi / 2.0, 0.0, 0.0))
            caster.parent = cart_root


# ------------------------------------------------------------------
# Background: distant tree line and low buildings
# ------------------------------------------------------------------

def make_conifer_mesh(mesh_name, seed_offset, material):
    # tiered conifer silhouette from a lathe profile, then roughened with noise
    conifer_mesh = make_lathe_mesh(mesh_name, [(0.001, 0.0), (0.25, 0.0), (0.25, 1.5), (2.2, 1.6), (1.2, 3.5), (1.8, 3.6), (0.9, 5.5), (1.3, 5.6), (0.5, 7.5), (0.001, 9.0)], 18, material)
    for vertex in conifer_mesh.vertices:
        if vertex.co.z > 1.4:
            radial_push = 1.0 + 0.35 * noise.noise(vertex.co * 0.9 + Vector((seed_offset, 0.0, 0.0)))
            vertex.co.x *= radial_push
            vertex.co.y *= radial_push
    conifer_mesh.shade_smooth()
    return conifer_mesh


def build_background(materials):
    conifer_meshes = [make_conifer_mesh("conifer_mesh_%d" % index, index * 5.0, materials["tree"]) for index in range(3)]
    # tree line far behind the store and along the left edge of the lot
    for tree_index in range(46):
        if tree_index < 30:
            tree_location = (random.uniform(-160.0, 60.0), random.uniform(120.0, 150.0), 0.0)
        else:
            tree_location = (random.uniform(-110.0, -95.0), random.uniform(-20.0, 120.0), 0.0)
        tree_scale = random.uniform(0.9, 1.7)
        tree = add_object("distant_conifer", conifer_meshes[tree_index % 3], tree_location, (0.0, 0.0, random.uniform(0.0, 6.28)), (tree_scale, tree_scale, tree_scale * random.uniform(0.9, 1.3)))
        add_subdivision(tree, 1)

    # low distant buildings with a few warm lit windows
    for building_index, (building_center, building_size) in enumerate([((-70.0, 95.0, 4.0), (30.0, 14.0, 8.0)), ((-35.0, 115.0, 3.0), (22.0, 10.0, 6.0))]):
        make_rounded_object("distant_building_%d" % building_index, building_size, building_center, materials["distant_building"], 0.1)
        front_y = building_center[1] - building_size[1] / 2.0 - 0.05
        window_mesh = make_box_mesh("distant_window_mesh_%d" % building_index, 1.4, 0.05, 0.9, materials["distant_window"])
        for window_index in range(5):
            window_x = building_center[0] - building_size[0] / 2.0 + 3.0 + window_index * (building_size[0] - 6.0) / 4.0
            if random.random() < 0.6:
                add_object("distant_window", window_mesh, (window_x, front_y, building_center[2] - 1.0 + random.choice((0.0, 2.2))))


# ------------------------------------------------------------------
# Lights and camera
# ------------------------------------------------------------------

def point_object_at(target_object, target_location):
    # rotate a light so its -Z axis points at the target
    direction = Vector(target_location) - Vector(target_object.location)
    target_object.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()


def add_spot_light(light_name, location, target_location, energy, color, spot_angle_degrees, soft_radius):
    spot_data = bpy.data.lights.new(light_name, type="SPOT")
    spot_data.energy = energy
    spot_data.color = color
    spot_data.spot_size = math.radians(spot_angle_degrees)
    spot_data.spot_blend = 0.6
    spot_data.shadow_soft_size = soft_radius
    spot_object = add_object(light_name, spot_data, location)
    point_object_at(spot_object, target_location)
    return spot_object


def add_area_light(light_name, location, target_location, energy, color, size_x, size_y):
    area_data = bpy.data.lights.new(light_name, type="AREA")
    area_data.energy = energy
    area_data.color = color
    area_data.shape = "RECTANGLE"
    area_data.size = size_x
    area_data.size_y = size_y
    area_object = add_object(light_name, area_data, location)
    point_object_at(area_object, target_location)
    return area_object


def build_lights():
    # cold moon/sky key light from behind and to the left, with soft shadows
    moon_data = bpy.data.lights.new("cold_sky_light", type="SUN")
    moon_data.energy = 0.25
    moon_data.color = (0.55, 0.66, 1.0)
    moon_data.angle = math.radians(4.0)
    moon_object = add_object("cold_sky_light", moon_data, (-20.0, -30.0, 30.0))
    point_object_at(moon_object, (5.0, 20.0, 0.0))

    # warm glow spilling out of the entrance doors toward the line
    add_area_light("entrance_glow", (1.65, DOOR_FRONT_Y + 0.05, SIDEWALK_TOP_HEIGHT + 1.4), (1.65, DOOR_FRONT_Y - 10.0, 1.0), 450.0, (1.0, 0.86, 0.66), 1.6, 2.4)
    add_spot_light("canopy_spot", (1.65, DOOR_FRONT_Y - 0.8, SIDEWALK_TOP_HEIGHT + 3.15), (1.65, DOOR_FRONT_Y - 1.2, 0.0), 200.0, (1.0, 0.88, 0.72), 100.0, 0.1)

    # soft cold fill from behind the camera so the coats are not pure black
    add_area_light("cold_fill", (-2.5, -9.0, 4.0), (1.8, 1.0, 1.2), 160.0, (0.6, 0.7, 1.0), 5.0, 5.0)


def build_camera():
    camera_data = bpy.data.cameras.new("scene_camera")
    camera_data.sensor_width = 36.0
    camera_data.clip_start = 0.1
    camera_data.clip_end = 600.0
    camera_data.dof.use_dof = True
    camera_data.dof.aperture_fstop = 2.2
    camera_object = add_object("scene_camera", camera_data, (1.25, -3.6, 1.66))
    scene.camera = camera_object

    # the camera always looks at an aim point; the focus point drives depth of field
    camera_aim = add_empty("camera_aim", (1.75, 10.0, 1.3))
    look_constraint = camera_object.constraints.new("TRACK_TO")
    look_constraint.target = camera_aim
    look_constraint.track_axis = "TRACK_NEGATIVE_Z"
    look_constraint.up_axis = "UP_Y"
    focus_point = add_empty("camera_focus", (1.85, 0.0, 1.5))
    camera_data.dof.focus_object = focus_point

    # slow push-in: start behind the three people, slide past them and end on the glowing doors
    camera_keys = [
        (1, (1.25, -3.6, 1.66), (1.75, 10.0, 1.3), 32.0, (1.85, 0.0, 1.5)),
        (60, (0.75, -0.6, 1.63), (1.7, 14.0, 1.35), 40.0, (1.8, 6.0, 1.45)),
        (120, (0.25, 2.6, 1.6), (1.65, DOOR_FRONT_Y, 1.45), 60.0, (1.65, DOOR_FRONT_Y - 0.05, 1.3)),
    ]
    for frame_number, camera_location, aim_location, lens_length, focus_location in camera_keys:
        camera_object.location = camera_location
        camera_object.keyframe_insert(data_path="location", frame=frame_number)
        camera_aim.location = aim_location
        camera_aim.keyframe_insert(data_path="location", frame=frame_number)
        camera_data.lens = lens_length
        camera_data.keyframe_insert(data_path="lens", frame=frame_number)
        focus_point.location = focus_location
        focus_point.keyframe_insert(data_path="location", frame=frame_number)

    # fade in from black over the first second
    scene.view_settings.exposure = -10.0
    scene.view_settings.keyframe_insert(data_path="exposure", frame=1)
    scene.view_settings.exposure = NORMAL_EXPOSURE
    scene.view_settings.keyframe_insert(data_path="exposure", frame=24)


# ------------------------------------------------------------------
# Build the scene
# ------------------------------------------------------------------

setup_render_settings()
all_materials = create_all_materials()
setup_world()
build_ground(all_materials)
build_store(all_materials)
build_parking_lamps(all_materials)
build_cars(all_materials)
build_street_props(all_materials)
build_background(all_materials)
people_head_positions = build_people(all_materials)
build_breath_fog(all_materials, people_head_positions)
build_lights()
build_camera()
scene.frame_set(1)
