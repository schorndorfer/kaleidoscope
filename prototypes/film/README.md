# Films

Tools for turning rendered frames into a film with sound. macOS only (AVFoundation; there's
no ffmpeg here).

- `frames_to_mp4.swift <dir> <out.mp4> <fps>`: a folder's PNGs, in name order, to H.264 at
  24 Mbit/s.
- `mux.swift <video.mp4> <audio.m4a> <out.mp4>`: puts the audio on the video, cut to the
  shorter one.

## The Cycles hero-shot film

Five shots of the tour (`godot/tours/nasir-al-mulk.json`: 2, 4, 6, 8, 9; 9 + 7 + 7 + 7 + 6
seconds, 864 frames at 24 fps), path-traced by `blender/render_tour.py` (about 40 s a frame
on this Mac, so about 9.5 hours; it resumes if stopped):

    blender -b -P blender/render_tour.py -- \
        --glb web/public/assets/persia/spaces/nasir-al-mulk.glb \
        --layout web/public/assets/persia/layouts/nasir-al-mulk.json \
        --tour godot/tours/nasir-al-mulk.json --shots 2,4,6,8,9 --samples 48 \
        --out ~/Desktop/persian-light-cycles-final > ~/Desktop/persian-light-cycles-final/render.log 2>&1

Then:

    swift prototypes/film/frames_to_mp4.swift ~/Desktop/persian-light-cycles-final video.mp4 24
    uv run python prototypes/music/nava_ambient.py \
        --ir web/public/assets/persia/acoustics/nasir-al-mulk-ir.wav --out music.wav \
        --shots 2,4,6,8,9 --cuts 9,16,23,30,36
    afconvert -f m4af -d aac -b 192000 music.wav music.m4a
    swift prototypes/film/mux.swift video.mp4 music.m4a ~/Desktop/persian-light-cycles.mp4

Rebuild the assets first (`uv run persian-light build-assets`): the render reads the glTF
once, at its start.
