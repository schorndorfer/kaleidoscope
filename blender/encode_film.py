"""Encode a folder of frames and a soundtrack into an MP4 (H.264, AAC) with Blender's own
FFmpeg, so no separate install is needed: the frames (frame000000.png ...) from a recorded
tour (godot/README.md, --frames_dir), and a WAV such as prototypes/music/shur.py's.

    blender -b --python blender/encode_film.py -- --frames <dir> --audio <wav> \\
        --out film.mp4 [--fps 30] [--quality high]

The picture keeps the frames' size; the film is as long as the frames.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import bpy


def main() -> None:
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--frames", type=Path, required=True)
    ap.add_argument("--audio", type=Path)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--fps", type=int, default=30)
    ap.add_argument("--quality", choices=("high", "medium"), default="high")
    args = ap.parse_args(argv)

    frames = sorted(args.frames.glob("frame*.png"))
    assert frames, f"no frame*.png in {args.frames}"
    scene = bpy.context.scene
    scene.sequence_editor_create()
    strips = (
        scene.sequence_editor.strips
        if hasattr(scene.sequence_editor, "strips")
        else scene.sequence_editor.sequences
    )
    image = strips.new_image("frames", str(frames[0]), channel=1, frame_start=1)
    for f in frames[1:]:
        image.elements.append(f.name)
    if args.audio:
        strips.new_sound("music", str(args.audio), channel=2, frame_start=1)

    width, height = bpy.data.images.load(str(frames[0])).size
    r = scene.render
    r.resolution_x, r.resolution_y, r.resolution_percentage = width, height, 100
    r.fps, r.fps_base = args.fps, 1.0
    scene.frame_start, scene.frame_end = 1, len(frames)
    if hasattr(r.image_settings, "media_type"):  # Blender 5: choose video before its format
        r.image_settings.media_type = "VIDEO"
    r.image_settings.file_format = "FFMPEG"
    r.ffmpeg.format = "MPEG4"
    r.ffmpeg.codec = "H264"
    r.ffmpeg.constant_rate_factor = "PERC_LOSSLESS" if args.quality == "high" else "HIGH"
    r.ffmpeg.ffmpeg_preset = "GOOD"
    r.ffmpeg.gopsize = args.fps
    r.ffmpeg.audio_codec = "AAC" if args.audio else "NONE"
    r.ffmpeg.audio_bitrate = 256
    r.ffmpeg.audio_channels = "STEREO"
    r.ffmpeg.audio_mixrate = 48000
    r.use_sequencer = True
    r.filepath = str(args.out)
    bpy.ops.render.render(animation=True)
    print("wrote", args.out, f"{len(frames)} frames at {args.fps} fps, {width}×{height}")


main()
