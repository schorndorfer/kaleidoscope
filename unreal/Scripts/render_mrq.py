"""Render a layout view with Movie Render Queue, which waits for shaders and warms up Lumen
before writing a frame (an editor screenshot catches materials still compiling).

Run in the editor kept open (``-ExecCmds="py ..."``; ``-ExecutePythonScript`` closes it a few
frames after the script returns), with the same PL_* variables as Scripts/render_view.py:

    PL_LAYOUT=... PL_VIEW=glass PL_HOUR=9.5 PL_DAY=355 PL_OUT=/tmp/glass.png \\
        UnrealEditor PersianLight.uproject -ExecCmds="py Scripts/render_mrq.py"

It saves the scene into the level and a one-frame sequence on the camera (Movie Render
Queue renders a saved map and sequence), renders, copies the frame to PL_OUT and quits.
"""

import glob
import os
import shutil
import sys

import unreal

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import render_view  # noqa: E402

LEVEL = "/Game/Spike/Space"
SHOT = "/Game/Spike/Shot"
FRAMES = os.path.join(unreal.Paths.project_saved_dir(), "MovieRenders", "spike")


def sequence_on(camera):
    """A one-frame level sequence cutting to ``camera``."""
    tools = unreal.AssetToolsHelpers.get_asset_tools()
    if unreal.EditorAssetLibrary.does_asset_exist(SHOT):
        unreal.EditorAssetLibrary.delete_asset(SHOT)
    folder, name = SHOT.rsplit("/", 1)
    seq = tools.create_asset(name, folder, unreal.LevelSequence, unreal.LevelSequenceFactoryNew())
    seq.set_playback_start(0)
    seq.set_playback_end(1)
    binding = seq.add_possessable(camera)
    cut = seq.add_track(unreal.MovieSceneCameraCutTrack)
    section = cut.add_section()
    section.set_range(0, 1)
    section.set_camera_binding_id(seq.get_portable_binding_id(seq, binding))
    unreal.EditorAssetLibrary.save_loaded_asset(seq)
    return seq


def main():
    camera, out, w, h = render_view.setup_scene()
    world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
    unreal.EditorLoadingAndSavingUtils.save_map(world, LEVEL)
    seq = sequence_on(camera)

    shutil.rmtree(FRAMES, ignore_errors=True)
    queue_system = unreal.get_editor_subsystem(unreal.MoviePipelineQueueSubsystem)
    queue = queue_system.get_queue()
    queue.delete_all_jobs()
    job = queue.allocate_new_job(unreal.MoviePipelineExecutorJob)
    job.sequence = unreal.SoftObjectPath(seq.get_path_name())
    job.map = unreal.SoftObjectPath(f"{LEVEL}.{LEVEL.rsplit('/', 1)[1]}")
    config = job.get_configuration()
    output = config.find_or_add_setting_by_class(unreal.MoviePipelineOutputSetting)
    output.output_resolution = unreal.IntPoint(w, h)
    output.output_directory = unreal.DirectoryPath(FRAMES)
    output.file_name_format = "{frame_number}"
    config.find_or_add_setting_by_class(unreal.MoviePipelineDeferredPassBase)
    config.find_or_add_setting_by_class(unreal.MoviePipelineImageSequenceOutput_PNG)
    aa = config.find_or_add_setting_by_class(unreal.MoviePipelineAntiAliasingSetting)
    aa.engine_warm_up_count = 64  # frames for Lumen to settle before the one we keep
    aa.render_warm_up_count = 64

    executor = unreal.MoviePipelinePIEExecutor()

    def finished(_executor, success):
        frames = sorted(glob.glob(os.path.join(FRAMES, "*.png")))
        if frames:
            shutil.copyfile(frames[-1], out)
        print("PL mrq finished", success, "wrote" if frames else "no frame", out)
        unreal.SystemLibrary.quit_editor()

    executor.on_executor_finished_delegate.add_callable_unique(finished)
    unreal.PL_EXECUTOR = executor  # keep it alive until it reports back
    queue_system.render_queue_with_executor_instance(executor)
    print("PL mrq queued", w, "x", h)


main()
