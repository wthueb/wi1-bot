# transcoder

Part of the wi1-bot workspace. See the repo root README.

The `transcode completed` log includes speed fields based on elapsed transcoding time,
including a failed primary attempt when a fallback succeeds:

- `ratio`: source duration from ffprobe divided by elapsed seconds (12 means 12× real time).
- `fps`: the first video stream's frame count divided by elapsed seconds, using ffprobe's
  `nb_frames` or Matroska `NUMBER_OF_FRAMES` tag.

Unavailable or invalid metadata produces a null value for the corresponding field.
Both fields are null if elapsed time is zero. Probing and final file moves are excluded
from elapsed time.
