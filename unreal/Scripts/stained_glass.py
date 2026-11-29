"""Replace the imported glass (glTF alpha-masked, so opaque wherever the glass is) with a
translucent stained-glass material using the same texture: the spike's test of whether
Unreal passes coloured sunlight through glass on this Mac (pl-ocm). Run after explore.py:

    UnrealEditor-Cmd PersianLight.uproject -run=pythonscript -script=Scripts/stained_glass.py
"""

import unreal

lib = unreal.EditorAssetLibrary
mel = unreal.MaterialEditingLibrary
MAT = "/Game/Spike/M_StainedGlass"
GLASS_MESHES = {
    "/Game/Space/nasir-al-mulk/StaticMeshes/hall-east-glass": "glass-hall-8fold-shiraz",
}

if lib.does_asset_exist(MAT):
    lib.delete_asset(MAT)
tools = unreal.AssetToolsHelpers.get_asset_tools()
folder, name = MAT.rsplit("/", 1)
material = tools.create_asset(name, folder, unreal.Material, unreal.MaterialFactoryNew())
material.set_editor_property("blend_mode", unreal.BlendMode.BLEND_TRANSLUCENT)
material.set_editor_property("two_sided", True)
texture = mel.create_material_expression(
    material, unreal.MaterialExpressionTextureSampleParameter2D, -500, 0
)
texture.set_editor_property("parameter_name", "Glass")
# Colour where the glass is; its alpha says where the glass is (clear outside the windows).
mel.connect_material_property(texture, "RGB", unreal.MaterialProperty.MP_BASE_COLOR)
mel.connect_material_property(texture, "RGB", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
mel.connect_material_property(texture, "A", unreal.MaterialProperty.MP_OPACITY)
mel.recompile_material(material)
lib.save_loaded_asset(material)

for mesh_path, texture_name in GLASS_MESHES.items():
    mesh = lib.load_asset(mesh_path)
    # The texture the import gave the original material (its textures are numbered).
    source = lib.load_asset(f"/Game/Space/nasir-al-mulk/Materials/{texture_name}")
    tex_asset = None
    for param in mel.get_texture_parameter_names(source):
        value = mel.get_material_instance_texture_parameter_value(source, param)
        if value is not None:
            tex_asset = value
            break
    instance_path = f"{folder}/MI_{texture_name}"
    if lib.does_asset_exist(instance_path):  # a previous run's (create_asset won't overwrite)
        lib.delete_asset(instance_path)
    if tex_asset:  # the base's own default too, so it never compiles without one
        texture.set_editor_property("texture", tex_asset)
        mel.recompile_material(material)
        lib.save_loaded_asset(material)
    instance = tools.create_asset(
        f"MI_{texture_name}",
        folder,
        unreal.MaterialInstanceConstant,
        unreal.MaterialInstanceConstantFactoryNew(),
    )
    mel.set_material_instance_parent(instance, material)
    if tex_asset:
        mel.set_material_instance_texture_parameter_value(instance, "Glass", tex_asset)
    lib.save_loaded_asset(instance)
    mesh.set_material(0, instance)
    lib.save_loaded_asset(mesh)
    print("PL glass", mesh_path, "texture", tex_asset.get_path_name() if tex_asset else None)
