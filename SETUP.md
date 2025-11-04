# Setup Instructions

## Audio File Setup

The application expects `stems/whitenoise.wav` to be present. Currently, all 8 speakers in `scenes/scene.json` are configured to use this file.

If you have `audiocheck.net_whitenoisegaussian.m4a` in the repository root, you can convert it to WAV using:

### Using ffmpeg (recommended):
```bash
ffmpeg -i audiocheck.net_whitenoisegaussian.m4a -ar 44100 -ac 1 stems/whitenoise.wav
```

### Using Python (if ffmpeg not available):
```python
from pydub import AudioSegment
audio = AudioSegment.from_file("audiocheck.net_whitenoisegaussian.m4a", format="m4a")
audio = audio.set_frame_rate(44100).set_channels(1)
audio.export("stems/whitenoise.wav", format="wav")
```

Note: You may need to install `pydub` and `ffmpeg` for the Python method.

## Quick Start

1. Ensure `stems/whitenoise.wav` exists (see above for conversion)
2. Activate your virtual environment:
   ```bash
   source .venv/bin/activate
   ```
3. Run the application:
   ```bash
   python walk_the_mix.py --scene scenes/scene.json
   ```

## Testing

Run unit tests:
```bash
pytest tests/
```

If pytest is not installed:
```bash
pip install pytest
```

