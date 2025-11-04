"""
Unit tests for scene loading and validation.
"""

import pytest
import json
import tempfile
import os
from mix.scene import Scene, ListenerConfig, SpeakerConfig, AudioConfig, ControlsConfig


class TestSceneValidation:
    """Tests for scene file validation."""
    
    def test_missing_required_field(self):
        """Should raise error for missing required fields."""
        data = {
            "listener": {"start_pos": [0, 1.6, 0], "start_yaw_deg": 0.0},
            "speakers": [],
            # Missing "audio" and "controls"
        }
        with pytest.raises(ValueError, match="Missing required field"):
            Scene.from_dict(data)
            
    def test_invalid_listener_pos(self):
        """Should raise error for invalid listener position."""
        data = {
            "listener": {"start_pos": [0, 1.6], "start_yaw_deg": 0.0},  # Only 2D
            "speakers": [],
            "audio": {"use_custom_distance": True},
            "controls": {"move_speed": 0.3}
        }
        with pytest.raises(ValueError, match="start_pos must be"):
            Scene.from_dict(data)
            
    def test_invalid_speaker_pos(self):
        """Should raise error for invalid speaker position."""
        data = {
            "listener": {"start_pos": [0, 1.6, 0], "start_yaw_deg": 0.0},
            "speakers": [
                {"name": "test", "file": "test.wav", "pos": [0, 1.6]}  # Only 2D
            ],
            "audio": {"use_custom_distance": True},
            "controls": {"move_speed": 0.3}
        }
        with pytest.raises(ValueError, match="pos must be"):
            Scene.from_dict(data)
            
    def test_missing_speaker_fields(self):
        """Should raise error for missing speaker fields."""
        data = {
            "listener": {"start_pos": [0, 1.6, 0], "start_yaw_deg": 0.0},
            "speakers": [
                {"name": "test"}  # Missing file and pos
            ],
            "audio": {"use_custom_distance": True},
            "controls": {"move_speed": 0.3}
        }
        with pytest.raises(ValueError, match="missing 'file'"):
            Scene.from_dict(data)
            
    def test_invalid_hrtf(self):
        """Should raise error for invalid HRTF setting."""
        data = {
            "listener": {"start_pos": [0, 1.6, 0], "start_yaw_deg": 0.0},
            "speakers": [],
            "audio": {"use_custom_distance": True, "hrtf": "invalid"},
            "controls": {"move_speed": 0.3}
        }
        with pytest.raises(ValueError, match="hrtf must be"):
            Scene.from_dict(data)
            
    def test_valid_scene(self):
        """Should load valid scene successfully."""
        data = {
            "listener": {
                "start_pos": [0.0, 1.6, 0.0],
                "start_yaw_deg": 0.0
            },
            "speakers": [
                {
                    "name": "test",
                    "file": "test.wav",
                    "pos": [1.0, 1.6, 2.0],
                    "gain": 0.8,
                    "group": "rhythm"
                }
            ],
            "audio": {
                "use_custom_distance": True,
                "reference_distance": 1.0,
                "rolloff_factor": 1.0,
                "max_distance": 50.0,
                "hrtf": "auto"
            },
            "controls": {
                "move_speed": 0.3,
                "turn_deg": 3.0
            }
        }
        scene = Scene.from_dict(data)
        assert scene.listener.start_pos == [0.0, 1.6, 0.0]
        assert len(scene.speakers) == 1
        assert scene.speakers[0].name == "test"
        assert scene.speakers[0].gain == 0.8
        assert scene.speakers[0].group == "rhythm"
        assert scene.audio.hrtf == "auto"


class TestSceneLoading:
    """Tests for scene file loading."""
    
    def test_load_from_file(self):
        """Should load scene from JSON file."""
        scene_data = {
            "listener": {
                "start_pos": [0.0, 1.6, 0.0],
                "start_yaw_deg": 0.0
            },
            "speakers": [
                {
                    "name": "test",
                    "file": "test.wav",
                    "pos": [1.0, 1.6, 2.0]
                }
            ],
            "audio": {
                "use_custom_distance": True
            },
            "controls": {
                "move_speed": 0.3
            }
        }
        
        with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False) as f:
            json.dump(scene_data, f)
            temp_path = f.name
            
        try:
            scene = Scene.load(temp_path)
            assert scene.listener.start_pos == [0.0, 1.6, 0.0]
            assert len(scene.speakers) == 1
        finally:
            os.unlink(temp_path)
            
    def test_file_not_found(self):
        """Should raise error for missing file."""
        with pytest.raises(FileNotFoundError):
            Scene.load("nonexistent.json")
            
    def test_invalid_json(self):
        """Should raise error for invalid JSON."""
        with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False) as f:
            f.write("{ invalid json }")
            temp_path = f.name
            
        try:
            with pytest.raises(ValueError, match="Invalid JSON"):
                Scene.load(temp_path)
        finally:
            os.unlink(temp_path)


class TestDefaultValues:
    """Tests for default value handling."""
    
    def test_default_gain(self):
        """Should use default gain of 1.0 if not specified."""
        data = {
            "listener": {"start_pos": [0, 1.6, 0], "start_yaw_deg": 0.0},
            "speakers": [
                {"name": "test", "file": "test.wav", "pos": [1, 1.6, 2]}
                # No gain specified
            ],
            "audio": {"use_custom_distance": True},
            "controls": {"move_speed": 0.3}
        }
        scene = Scene.from_dict(data)
        assert scene.speakers[0].gain == 1.0
        
    def test_default_audio_settings(self):
        """Should use default audio settings if not specified."""
        data = {
            "listener": {"start_pos": [0, 1.6, 0], "start_yaw_deg": 0.0},
            "speakers": [],
            "audio": {},  # Empty
            "controls": {"move_speed": 0.3}
        }
        scene = Scene.from_dict(data)
        assert scene.audio.use_custom_distance == True
        assert scene.audio.reference_distance == 1.0
        assert scene.audio.hrtf == "auto"
        
    def test_default_controls(self):
        """Should use default control settings if not specified."""
        data = {
            "listener": {"start_pos": [0, 1.6, 0], "start_yaw_deg": 0.0},
            "speakers": [],
            "audio": {"use_custom_distance": True},
            "controls": {}  # Empty
        }
        scene = Scene.from_dict(data)
        assert scene.controls.move_speed == 0.3
        assert scene.controls.turn_deg == 3.0

