# zd-render

A small, free engine for 3D story Shorts (1080x1920, 30 fps), built on Blender's Python module (`bpy`) and Cycles on the CPU.

- **People:** Microsoft Rocketbox avatars and motion clips, fetched at build time.
- **Sets and props:** built in code.
- **Camera:** one continuous take that flies between framings.
- **Finish:** one caption per framing, a voice track, a light music bed and event sounds, normalised to -14 LUFS.

## How a video is made

1. Each video lives in `videos/<name>/`:
   - `video.py` is the scene, the people and the camera table;
   - `vo.wav` and `timing.json` are the voice and the caption timing (made locally with `voice.py`);
   - `post.json` holds the captions, sounds and music settings;
   - `assets.txt` lists the Rocketbox files the scene needs.
2. To render one, set `render.json` and push it:

   ```json
   {"video": "mariner1", "parts": 20, "res": 1080, "samples": 8}
   ```

   Add `"f0"` and `"f1"` to render only a frame range.

3. The `render` workflow then:
   - splits the frames into `parts` ranges and renders them on parallel runners;
   - joins the parts and runs `engine/zd3post.py`;
   - attaches the finished MP4 to a release tagged `r-<commit>-<video>`.

## Running it locally

```bash
pip install -r requirements-render.txt
bash scripts/fetch_assets.sh rbx
RBX=$PWD/rbx ZD_OUT=$PWD/work python3 videos/mariner1/video.py --chunks --res 540   # one preview still per caption
RBX=$PWD/rbx ZD_OUT=$PWD/work python3 videos/mariner1/video.py --anim --res 1080    # all frames
```

## Third-party material

These keep their own licences.

| Material | Licence | Notes |
|---|---|---|
| Microsoft Rocketbox avatars and animations | MIT | Downloaded at build time, not stored here. Source: https://github.com/microsoft/Microsoft-Rocketbox |
| Open Sans | SIL Open Font License | See `fonts/OpenSans-OFL.txt` |
| Voices | Apache-2.0 | Made with the Kokoro text-to-speech model |
