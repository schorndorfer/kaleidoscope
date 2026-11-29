"""Import the space glTF into a new level and print how its axes came in (run once)."""

import os

import unreal

glb = os.environ["PL_GLB"]
level = "/Game/Spike/Space"
# A fresh level each run (the import adds to whatever level is open).
if unreal.EditorAssetLibrary.does_asset_exist(level):
    unreal.EditorAssetLibrary.delete_asset(level)
unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).new_level(level)
manager = unreal.InterchangeManager.get_interchange_manager_scripted()
source = unreal.InterchangeManager.create_source_data(glb)
params = unreal.ImportAssetParameters()
params.is_automated = True
print("PL import_scene:", manager.import_scene("/Game/Space", source, params))
actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem).get_all_level_actors()
print("PL actors:", len(actors))
print("PL labels:", sorted(a.get_actor_label() for a in actors)[:60])
for a in actors:
    label = a.get_actor_label()
    if "floor" in label and any(k in label for k in ("vestibule", "hall", "hammam", "court")):
        origin, extent = a.get_actor_bounds(False)
        print("PL", label, "origin", origin, "extent", extent)
unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).save_current_level()
