# FFmpeg guide

## Overview
FFmpeg converts media. You never write ffmpeg commands: choose a template and give file references and numbers. It works only on files the app already has. Typical use: video export assembles rendered frames and the narration audio into an MP4; speech input converts a recording to 16 kHz WAV before transcription.

## Action process
Makes one file. Every input is a file reference from an earlier job (`{"artifact": "<64 char hash>", "name": "x.mp4"}`) or an upload (`{"upload": "rec.m4a"}`); never a path or a web address. It is refused when the file is not found.

## Template framesToMp4
Params: `frames` 2 to 600 references to PNG or JPG files in the order to show, `fps` frames per second (1 to 60), `audio` optional reference. With audio the video ends with the shorter of the two. For a slideshow use `fps` 1 or less per slide by repeating a frame.

## Template trimClip
Params: `input`, `start` seconds from the beginning, `seconds` how long. Good: `{"input": {...}, "start": 12.5, "seconds": 30}`.

## Template toWav16k
Params: `input` only. The result is `audio.wav`.

## Template gifPreview
Params: `input` a video, `fps` 4 to 20, `width` in pixels 160 to 960. Keep the source under 15 seconds.

## Template posterFrame
Params: `input`, `at` seconds. The result is `poster.png`.

## Mistakes
1. Giving a web address or a path as an input: only references are accepted.
2. Mixing png and jpg frames in one video.
3. A start or length beyond the file: ffmpeg makes an empty clip and the job fails.
4. Very long videos: they run as slow background jobs, keep clips under a few minutes.
