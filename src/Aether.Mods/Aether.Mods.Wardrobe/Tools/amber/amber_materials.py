"""
Shared Single-Source PBR Materials for the Amber Armor Set (Blender 4.5+)
=========================================================================
All 4 Amber armor builders (Helmet, Torso/Armor, Pants+Belt, Boots) import
`get_amber_armor_materials()` from this module so every piece shares the exact
same faceted crystalline amber, burnished antique bronze, smoked dark bronze,
quilted charcoal-espresso gambeson, and oiled dark leather shaders.

Inspired directly by:
  - Approved turnaround `amber_turnaround_v1_refined_1796852315992.jpg`
  - Crystalline faceted amber reference textures in `~/Downloads/blockSt/`
"""
import bpy


def _make_amber_crystal_mat(name="Amber_Crystal", bake_mode=False):
    mat = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    out.location = (950, 0)
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.location = (640, 0)
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    tc = nt.nodes.new("ShaderNodeTexCoord")
    tc.location = (-1150, 0)

    # Slight organic warp on coordinates so crystal facets feel hand-chiseled, not CG grid
    n_warp = nt.nodes.new("ShaderNodeTexNoise")
    n_warp.location = (-920, 160)
    n_warp.inputs["Scale"].default_value = 18.0
    n_warp.inputs["Detail"].default_value = 6.0
    n_warp.inputs["Roughness"].default_value = 0.60
    nt.links.new(tc.outputs["Object"], n_warp.inputs["Vector"])

    warp_mix = nt.nodes.new("ShaderNodeMix")
    warp_mix.data_type = "VECTOR"
    warp_mix.location = (-720, 100)
    warp_mix.inputs["Factor"].default_value = 0.018
    nt.links.new(tc.outputs["Object"], warp_mix.inputs["A"])
    nt.links.new(n_warp.outputs["Color"], warp_mix.inputs["B"])

    # Primary & secondary overlapping Voronoi F1 shards (high-density shattered amber crystal)
    vor_f1 = nt.nodes.new("ShaderNodeTexVoronoi")
    vor_f1.location = (-500, 260)
    vor_f1.feature = "F1"
    vor_f1.inputs["Scale"].default_value = 54.0
    vor_f1.inputs["Randomness"].default_value = 0.96
    nt.links.new(warp_mix.outputs["Result"], vor_f1.inputs["Vector"])

    vor_f2 = nt.nodes.new("ShaderNodeTexVoronoi")
    vor_f2.location = (-500, 60)
    vor_f2.feature = "F1"
    vor_f2.inputs["Scale"].default_value = 92.0
    vor_f2.inputs["Randomness"].default_value = 0.92
    nt.links.new(warp_mix.outputs["Result"], vor_f2.inputs["Vector"])

    # Razor-thin internal crystal fracture veins via Voronoi DISTANCE_TO_EDGE
    vor_edge = nt.nodes.new("ShaderNodeTexVoronoi")
    vor_edge.location = (-500, -140)
    vor_edge.feature = "DISTANCE_TO_EDGE"
    vor_edge.inputs["Scale"].default_value = 46.0
    vor_edge.inputs["Randomness"].default_value = 0.95
    nt.links.new(warp_mix.outputs["Result"], vor_edge.inputs["Vector"])

    # Internal fiery amber luminescence / smoky depth inclusions
    n_fire = nt.nodes.new("ShaderNodeTexNoise")
    n_fire.location = (-500, -340)
    n_fire.inputs["Scale"].default_value = 22.0
    n_fire.inputs["Detail"].default_value = 8.0
    n_fire.inputs["Roughness"].default_value = 0.68
    nt.links.new(tc.outputs["Object"], n_fire.inputs["Vector"])

    # Combine two Voronoi facet IDs + internal fire for rich shattered crystal depth
    sep_col = nt.nodes.new("ShaderNodeSeparateColor")
    sep_col.location = (-280, 280)
    nt.links.new(vor_f1.outputs["Color"], sep_col.inputs["Color"])

    sep_col2 = nt.nodes.new("ShaderNodeSeparateColor")
    sep_col2.location = (-280, 80)
    nt.links.new(vor_f2.outputs["Color"], sep_col2.inputs["Color"])

    mix_facets = nt.nodes.new("ShaderNodeMix")
    mix_facets.data_type = "FLOAT"
    mix_facets.location = (-130, 260)
    mix_facets.inputs["Factor"].default_value = 0.45
    nt.links.new(sep_col.outputs["Red"], mix_facets.inputs["A"])
    nt.links.new(sep_col2.outputs["Red"], mix_facets.inputs["B"])

    mix_seed = nt.nodes.new("ShaderNodeMix")
    mix_seed.data_type = "FLOAT"
    mix_seed.location = (20, 220)
    mix_seed.inputs["Factor"].default_value = 0.45
    nt.links.new(mix_facets.outputs["Result"], mix_seed.inputs["A"])
    nt.links.new(n_fire.outputs["Fac"], mix_seed.inputs["B"])

    ramp_body = nt.nodes.new("ShaderNodeValToRGB")
    ramp_body.location = (180, 260)
    cr = ramp_body.color_ramp
    cr.elements[0].position = 0.14
    cr.elements[0].color = (0.16, 0.016, 0.001, 1.0)   # deep ruby-amber shard
    cr.elements[1].position = 0.88
    cr.elements[1].color = (1.00, 0.42, 0.012, 1.0)    # fiery molten amber core
    e_mid = cr.elements.new(0.45)
    e_mid.color = (0.52, 0.085, 0.002, 1.0)            # rich burnt orange-amber
    e_hi = cr.elements.new(0.70)
    e_hi.color = (0.86, 0.24, 0.006, 1.0)
    nt.links.new(mix_seed.outputs["Result"], ramp_body.inputs["Fac"])

    # Ultra-crisp hairline crystal fractures (only 0..0.016, modulated by fire noise!)
    ramp_vein = nt.nodes.new("ShaderNodeValToRGB")
    ramp_vein.location = (-220, -140)
    vr = ramp_vein.color_ramp
    vr.elements[0].position = 0.0
    vr.elements[0].color = (1.0, 1.0, 1.0, 1.0)
    vr.elements[1].position = 0.016
    vr.elements[1].color = (0.0, 0.0, 0.0, 1.0)
    nt.links.new(vor_edge.outputs["Distance"], ramp_vein.inputs["Fac"])

    # Modulate fracture intensity with internal fire noise so veins flicker organically
    math_vein_var = nt.nodes.new("ShaderNodeMath")
    math_vein_var.operation = "MULTIPLY"
    math_vein_var.location = (-20, -140)
    nt.links.new(ramp_vein.outputs["Color"], math_vein_var.inputs[0])
    nt.links.new(n_fire.outputs["Fac"], math_vein_var.inputs[1])

    math_vein_fac = nt.nodes.new("ShaderNodeMath")
    math_vein_fac.operation = "MULTIPLY"
    math_vein_fac.location = (150, -80)
    math_vein_fac.inputs[1].default_value = 0.36
    nt.links.new(math_vein_var.outputs["Value"], math_vein_fac.inputs[0])

    # Add warm golden-orange internal sparkle along hairline fractures
    mix_vein = nt.nodes.new("ShaderNodeMix")
    mix_vein.data_type = "RGBA"
    mix_vein.blend_type = "ADD"
    mix_vein.location = (360, 180)
    nt.links.new(ramp_body.outputs["Color"], mix_vein.inputs["A"])
    mix_vein.inputs["B"].default_value = (1.00, 0.56, 0.05, 1.0)
    nt.links.new(math_vein_fac.outputs["Value"], mix_vein.inputs["Factor"])

    # Rich Contact AO so amber crystal darkens deeply along every golden bronze border!
    ao = nt.nodes.new("ShaderNodeAmbientOcclusion")
    ao.location = (80, -200)
    ao.samples = 12
    ao.inputs["Distance"].default_value = 0.048
    ao_gamma = nt.nodes.new("ShaderNodeGamma")
    ao_gamma.location = (260, -200)
    ao_gamma.inputs["Gamma"].default_value = 2.6
    nt.links.new(ao.outputs["AO"], ao_gamma.inputs["Color"])

    mix_ao = nt.nodes.new("ShaderNodeMix")
    mix_ao.data_type = "RGBA"
    mix_ao.blend_type = "MULTIPLY"
    mix_ao.location = (450, 160)
    mix_ao.inputs["Factor"].default_value = 0.86
    nt.links.new(mix_vein.outputs["Result"], mix_ao.inputs["A"])
    nt.links.new(ao_gamma.outputs["Color"], mix_ao.inputs["B"])
    nt.links.new(mix_ao.outputs["Result"], bsdf.inputs["Base Color"])

    # Specular / Roughness: glossy faceted crystal (Smoothness 0.82..0.90 in _ms.png)
    rough_map = nt.nodes.new("ShaderNodeMapRange")
    rough_map.location = (320, -40)
    rough_map.inputs["From Min"].default_value = 0.0
    rough_map.inputs["From Max"].default_value = 1.0
    rough_map.inputs["To Min"].default_value = 0.09
    rough_map.inputs["To Max"].default_value = 0.18
    nt.links.new(sep_col.outputs["Green"], rough_map.inputs["Value"])
    nt.links.new(rough_map.outputs["Result"], bsdf.inputs["Roughness"])

    # Crystal is non-metallic so no-IBL Unity Standard preserves rich saturation
    bsdf.inputs["Metallic"].default_value = 0.06
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = 0.68
    if "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = 0.14
        bsdf.inputs["Coat Roughness"].default_value = 0.08

    # Faceted normal perturbation: crisp crystal shard tilts + hairline fractures
    bump_facet = nt.nodes.new("ShaderNodeBump")
    bump_facet.location = (250, -360)
    bump_facet.inputs["Strength"].default_value = 0.18
    bump_facet.inputs["Distance"].default_value = 0.0025
    nt.links.new(vor_edge.outputs["Distance"], bump_facet.inputs["Height"])

    bump_cell = nt.nodes.new("ShaderNodeBump")
    bump_cell.location = (430, -360)
    bump_cell.inputs["Strength"].default_value = 0.36
    bump_cell.inputs["Distance"].default_value = 0.005
    nt.links.new(sep_col.outputs["Blue"], bump_cell.inputs["Height"])
    nt.links.new(bump_facet.outputs["Normal"], bump_cell.inputs["Normal"])
    nt.links.new(bump_cell.outputs["Normal"], bsdf.inputs["Normal"])

    # Warm internal amber emission glow in preview (in runtime Unity, submesh 1 pulses subtly!)
    if "Emission Color" in bsdf.inputs:
        nt.links.new(mix_vein.outputs["Result"], bsdf.inputs["Emission Color"])
        bsdf.inputs["Emission Strength"].default_value = 0.0 if bake_mode else 0.16

    return mat


def _make_bronze_mat(name="Amber_AgedBronze", dark=False, bake_mode=False):
    mat = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    out.location = (700, 0)
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.location = (400, 0)
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    tc = nt.nodes.new("ShaderNodeTexCoord")
    tc.location = (-850, 0)

    mapping = nt.nodes.new("ShaderNodeMapping")
    mapping.location = (-650, 120)
    mapping.inputs["Scale"].default_value = (16.0, 16.0, 56.0)
    nt.links.new(tc.outputs["Object"], mapping.inputs["Vector"])

    n_brush = nt.nodes.new("ShaderNodeTexNoise")
    n_brush.location = (-430, 140)
    n_brush.inputs["Scale"].default_value = 4.5
    n_brush.inputs["Detail"].default_value = 8.0
    n_brush.inputs["Roughness"].default_value = 0.62
    nt.links.new(mapping.outputs["Vector"], n_brush.inputs["Vector"])

    n_patina = nt.nodes.new("ShaderNodeTexNoise")
    n_patina.location = (-430, -100)
    n_patina.inputs["Scale"].default_value = 11.0
    n_patina.inputs["Detail"].default_value = 5.0
    n_patina.inputs["Roughness"].default_value = 0.55
    nt.links.new(tc.outputs["Object"], n_patina.inputs["Vector"])

    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.location = (-180, 150)
    if dark:
        # Cool blackened obsidian-gunmetal / smoked iron — crisp high contrast against BOTH warm brown leather AND antique gold!
        ramp.color_ramp.elements[0].color = (0.014, 0.016, 0.022, 1.0)
        ramp.color_ramp.elements[1].color = (0.048, 0.052, 0.066, 1.0)
    else:
        ramp.color_ramp.elements[0].color = (0.28, 0.17, 0.055, 1.0)
        ramp.color_ramp.elements[1].color = (0.76, 0.50, 0.17, 1.0)
        em = ramp.color_ramp.elements.new(0.55)
        em.color = (0.54, 0.34, 0.10, 1.0)
    nt.links.new(n_brush.outputs["Fac"], ramp.inputs["Fac"])

    ao = nt.nodes.new("ShaderNodeAmbientOcclusion")
    ao.location = (-180, -90)
    ao.samples = 8
    ao.inputs["Distance"].default_value = 0.032

    ao_gamma = nt.nodes.new("ShaderNodeGamma")
    ao_gamma.location = (0, -90)
    ao_gamma.inputs["Gamma"].default_value = 1.95
    nt.links.new(ao.outputs["AO"], ao_gamma.inputs["Color"])

    mix_ao = nt.nodes.new("ShaderNodeMix")
    mix_ao.data_type = "RGBA"
    mix_ao.blend_type = "MULTIPLY"
    mix_ao.location = (170, 120)
    mix_ao.inputs["Factor"].default_value = 0.74
    nt.links.new(ramp.outputs["Color"], mix_ao.inputs["A"])
    nt.links.new(ao_gamma.outputs["Color"], mix_ao.inputs["B"])
    nt.links.new(mix_ao.outputs["Result"], bsdf.inputs["Base Color"])

    rough_map = nt.nodes.new("ShaderNodeMapRange")
    rough_map.location = (120, -140)
    rough_map.inputs["From Min"].default_value = 0.25
    rough_map.inputs["From Max"].default_value = 0.75
    rough_map.inputs["To Min"].default_value = 0.20 if not dark else 0.32
    rough_map.inputs["To Max"].default_value = 0.36 if not dark else 0.50
    nt.links.new(n_patina.outputs["Fac"], rough_map.inputs["Value"])
    nt.links.new(rough_map.outputs["Result"], bsdf.inputs["Roughness"])

    # No-IBL safe metallic ceiling (<= 0.26) on bake, slightly punchier in viewport
    bsdf.inputs["Metallic"].default_value = (0.26 if not dark else 0.22) if bake_mode else (0.58 if not dark else 0.42)

    bump = nt.nodes.new("ShaderNodeBump")
    bump.location = (170, -320)
    bump.inputs["Strength"].default_value = 0.07
    bump.inputs["Distance"].default_value = 0.002
    nt.links.new(n_brush.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])

    return mat


def _make_gambeson_mat(name="Amber_Gambeson"):
    mat = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    out.location = (720, 0)
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.location = (420, 0)
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    tc = nt.nodes.new("ShaderNodeTexCoord")
    tc.location = (-860, 0)

    # Vertical / quilted rib wave
    wave = nt.nodes.new("ShaderNodeTexWave")
    wave.location = (-580, 140)
    wave.wave_type = "BANDS"
    wave.bands_direction = "X"
    wave.wave_profile = "SIN"
    wave.inputs["Scale"].default_value = 26.0
    wave.inputs["Distortion"].default_value = 1.4
    wave.inputs["Detail"].default_value = 2.0
    nt.links.new(tc.outputs["Object"], wave.inputs["Vector"])

    n_weave = nt.nodes.new("ShaderNodeTexNoise")
    n_weave.location = (-580, -100)
    n_weave.inputs["Scale"].default_value = 140.0
    n_weave.inputs["Detail"].default_value = 8.0
    n_weave.inputs["Roughness"].default_value = 0.72
    nt.links.new(tc.outputs["Object"], n_weave.inputs["Vector"])

    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.location = (-260, 140)
    ramp.color_ramp.elements[0].position = 0.15
    ramp.color_ramp.elements[0].color = (0.042, 0.032, 0.028, 1.0)
    ramp.color_ramp.elements[1].position = 0.82
    ramp.color_ramp.elements[1].color = (0.105, 0.082, 0.070, 1.0)
    nt.links.new(wave.outputs["Fac"], ramp.inputs["Fac"])

    ao = nt.nodes.new("ShaderNodeAmbientOcclusion")
    ao.location = (-240, -120)
    ao.samples = 8
    ao.inputs["Distance"].default_value = 0.032

    ao_g = nt.nodes.new("ShaderNodeGamma")
    ao_g.location = (-40, -120)
    ao_g.inputs["Gamma"].default_value = 2.0
    nt.links.new(ao.outputs["AO"], ao_g.inputs["Color"])

    mix_ao = nt.nodes.new("ShaderNodeMix")
    mix_ao.data_type = "RGBA"
    mix_ao.blend_type = "MULTIPLY"
    mix_ao.location = (180, 110)
    mix_ao.inputs["Factor"].default_value = 0.80
    nt.links.new(ramp.outputs["Color"], mix_ao.inputs["A"])
    nt.links.new(ao_g.outputs["Color"], mix_ao.inputs["B"])
    nt.links.new(mix_ao.outputs["Result"], bsdf.inputs["Base Color"])

    bsdf.inputs["Metallic"].default_value = 0.0
    bsdf.inputs["Roughness"].default_value = 0.78

    bump_w = nt.nodes.new("ShaderNodeBump")
    bump_w.location = (40, -280)
    bump_w.inputs["Strength"].default_value = 0.16
    bump_w.inputs["Distance"].default_value = 0.003
    nt.links.new(wave.outputs["Fac"], bump_w.inputs["Height"])

    bump_f = nt.nodes.new("ShaderNodeBump")
    bump_f.location = (220, -280)
    bump_f.inputs["Strength"].default_value = 0.08
    bump_f.inputs["Distance"].default_value = 0.0015
    nt.links.new(n_weave.outputs["Fac"], bump_f.inputs["Height"])
    nt.links.new(bump_w.outputs["Normal"], bump_f.inputs["Normal"])
    nt.links.new(bump_f.outputs["Normal"], bsdf.inputs["Normal"])

    return mat


def _make_leather_mat(name="Amber_DarkLeather"):
    """Smooth, supple oiled espresso leather (NO coarse Voronoi dimpling!) with subtle micro-grain & rich AO."""
    mat = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    out.location = (700, 0)
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.location = (400, 0)
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    tc = nt.nodes.new("ShaderNodeTexCoord")
    tc.location = (-820, 0)

    n_grain = nt.nodes.new("ShaderNodeTexNoise")
    n_grain.location = (-560, 120)
    n_grain.inputs["Scale"].default_value = 140.0
    n_grain.inputs["Detail"].default_value = 8.0
    n_grain.inputs["Roughness"].default_value = 0.65
    nt.links.new(tc.outputs["Object"], n_grain.inputs["Vector"])

    n_wear = nt.nodes.new("ShaderNodeTexNoise")
    n_wear.location = (-560, -100)
    n_wear.inputs["Scale"].default_value = 10.0
    n_wear.inputs["Detail"].default_value = 6.0
    n_wear.inputs["Roughness"].default_value = 0.56
    nt.links.new(tc.outputs["Object"], n_wear.inputs["Vector"])

    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.location = (-260, 120)
    ramp.color_ramp.elements[0].position = 0.22
    ramp.color_ramp.elements[0].color = (0.052, 0.027, 0.015, 1.0)
    ramp.color_ramp.elements[1].position = 0.80
    ramp.color_ramp.elements[1].color = (0.140, 0.078, 0.044, 1.0)
    nt.links.new(n_wear.outputs["Fac"], ramp.inputs["Fac"])

    ao = nt.nodes.new("ShaderNodeAmbientOcclusion")
    ao.location = (-240, -110)
    ao.samples = 12
    ao.inputs["Distance"].default_value = 0.042

    ao_g = nt.nodes.new("ShaderNodeGamma")
    ao_g.location = (-40, -110)
    ao_g.inputs["Gamma"].default_value = 2.25
    nt.links.new(ao.outputs["AO"], ao_g.inputs["Color"])

    mix_ao = nt.nodes.new("ShaderNodeMix")
    mix_ao.data_type = "RGBA"
    mix_ao.blend_type = "MULTIPLY"
    mix_ao.location = (170, 110)
    mix_ao.inputs["Factor"].default_value = 0.84
    nt.links.new(ramp.outputs["Color"], mix_ao.inputs["A"])
    nt.links.new(ao_g.outputs["Color"], mix_ao.inputs["B"])
    nt.links.new(mix_ao.outputs["Result"], bsdf.inputs["Base Color"])

    bsdf.inputs["Metallic"].default_value = 0.0
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = 0.45
    rough_map = nt.nodes.new("ShaderNodeMapRange")
    rough_map.location = (120, -130)
    rough_map.inputs["From Min"].default_value = 0.25
    rough_map.inputs["From Max"].default_value = 0.75
    rough_map.inputs["To Min"].default_value = 0.40
    rough_map.inputs["To Max"].default_value = 0.58
    nt.links.new(n_wear.outputs["Fac"], rough_map.inputs["Value"])
    nt.links.new(rough_map.outputs["Result"], bsdf.inputs["Roughness"])

    bump = nt.nodes.new("ShaderNodeBump")
    bump.location = (170, -300)
    bump.inputs["Strength"].default_value = 0.12
    bump.inputs["Distance"].default_value = 0.0016
    nt.links.new(n_grain.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])

    return mat


def get_amber_armor_materials(bake_mode=False):
    """Single source of truth for all Amber Set pieces."""
    return {
        "amber_crystal": _make_amber_crystal_mat(bake_mode=bake_mode),
        "bronze": _make_bronze_mat("Amber_AgedBronze", dark=False, bake_mode=bake_mode),
        "dark_bronze": _make_bronze_mat("Amber_DarkBronze", dark=True, bake_mode=bake_mode),
        "gambeson": _make_gambeson_mat("Amber_Gambeson"),
        "leather": _make_leather_mat("Amber_DarkLeather"),
    }
