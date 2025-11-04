# Walk the Mix

An open-source real-time 3D spatial audio mixing application in Python. Move through a virtual space where each audio stem is positioned at a 3D location, and experience a live remix as you navigate.

## Features

- **Real-time 3D Spatial Audio**: Uses OpenAL Soft for HRTF-based spatialization
- **Scene-based Configuration**: Load speaker layouts from JSON files
- **Pluggable Distance Models**: Customizable distance attenuation curves
- **Per-Bus Group Gains**: Control groups of speakers (rhythm, melody, vocal, etc.)
- **Offline Rendering**: Export mixes to WAV files without OpenAL
- **Headless Mode**: Run without visual display for automation

## Requirements

- Python 3.10+
- OpenAL Soft (system library)
- Virtual environment (recommended)

## Installation

1. Clone the repository:
```bash
git clone <repository-url>
cd spatial-audio-game
```

2. Create and activate a virtual environment:
```bash
python3 -m venv .venv
source .venv/bin/activate  # On Windows: .venv\Scripts\activate
```

3. Install dependencies:
```bash
pip install -r requirements.txt
```

## Quick Start

1. Place your audio files in the `stems/` directory (mono WAV files recommended)

2. Create or edit `scenes/scene.json` to configure your layout:
```json
{
  "listener": {
    "start_pos": [0.0, 1.6, 0.0],
    "start_yaw_deg": 0.0
  },
  "speakers": [
    {
      "name": "drums",
      "file": "stems/drums.wav",
      "pos": [-6, 1.6, 8],
      "gain": 1.0,
      "group": "rhythm"
    }
  ],
  "audio": {
    "use_custom_distance": true,
    "hrtf": "auto"
  },
  "controls": {
    "move_speed": 0.3,
    "turn_deg": 3.0
  }
}
```

3. Run the application:
```bash
python walk_the_mix.py --scene scenes/scene.json
```

## Usage

### Interactive Mode

Run with visual display:
```bash
python walk_the_mix.py --scene scenes/scene.json
```

Run headless (no UI):
```bash
python walk_the_mix.py --scene scenes/scene.json --no-ui
```

### Offline Rendering

Render a mix to a WAV file:
```bash
python walk_the_mix.py --scene scenes/scene.json --render out_mix.wav
```

Render with specific duration:
```bash
python walk_the_mix.py --scene scenes/scene.json --render out_mix.wav --seconds 30
```

## Controls

- **WASD** or **Arrow Keys**: Move player
- **Q/E** or **Left/Right Arrows**: Rotate player
- **ESC** or **Close Window**: Quit

## Scene File Format

The scene file (`scene.json`) defines:
- **listener**: Starting position and yaw angle
- **speakers**: List of audio sources with positions, gains, and optional bus groups
- **audio**: Audio system settings (distance model, HRTF, etc.)
- **controls**: Player movement parameters

See `scenes/scene.json` for a complete example.

## HRTF (Head-Related Transfer Function)

HRTF enables realistic 3D audio spatialization. To enable:
- Set `"hrtf": "on"` in `scene.json`, or
- Set environment variable: `export AL_SOFT_HRTF=1`

Note: HRTF support depends on your OpenAL Soft installation and system audio drivers.

## Distance Models

The default distance model provides:
- Full gain for distances < 0.5m
- Smooth inverse-square rolloff for distances >= 0.5m

You can switch between custom and OpenAL's built-in distance model via `audio.use_custom_distance` in the scene file.

## Bus Groups

Speakers can be assigned to bus groups (e.g., "rhythm", "melody", "vocal") for collective gain control. Set the `group` field in speaker definitions.

## Architecture

The project is organized into modular components:

- `mix/audio.py`: OpenAL initialization and source management
- `mix/scene.py`: Scene file loading and validation
- `mix/spatial.py`: 3D transformations and distance models
- `mix/control.py`: Keyboard/gamepad input handling
- `mix/ui.py`: Visual display and HUD
- `mix/render.py`: Offline WAV rendering

## Testing

Run unit tests:
```bash
python -m pytest tests/
```

## Platform Notes

### macOS
- OpenAL Soft should be available via Homebrew: `brew install openal-soft`
- HRTF should work out of the box

### Linux
- Install OpenAL Soft: `sudo apt-get install libopenal-dev` (Debian/Ubuntu)
- HRTF support depends on ALSA/PulseAudio configuration

### Windows
- OpenAL Soft can be installed from [openal.org](https://www.openal.org/)
- HRTF may require additional driver support

## Troubleshooting

**No audio device found:**
- Ensure OpenAL Soft is properly installed
- Check system audio settings

**Audio files not found:**
- Verify file paths in `scene.json` are relative to the scene file directory
- Ensure all audio files exist in the `stems/` directory

**HRTF not working:**
- Check OpenAL Soft version and system drivers
- Try setting `AL_SOFT_HRTF=1` explicitly in environment

## License

Open source - see LICENSE file for details.

## Contributing

Contributions welcome! Please ensure code follows the project's style and includes tests for new features.

