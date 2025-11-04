"""
Scene module for loading and validating scene.json files.
"""

import json
import os
from dataclasses import dataclass
from typing import List, Optional, Dict, Any
import numpy as np


@dataclass
class ListenerConfig:
    """Listener starting configuration."""
    start_pos: List[float]
    start_yaw_deg: float


@dataclass
class SpeakerConfig:
    """Speaker/source configuration."""
    name: str
    file: str
    pos: List[float]
    gain: float = 1.0
    group: Optional[str] = None


@dataclass
class AudioConfig:
    """Audio system configuration."""
    use_custom_distance: bool = True
    reference_distance: float = 1.0
    rolloff_factor: float = 1.0
    max_distance: float = 50.0
    hrtf: str = "auto"  # "on" | "off" | "auto"


@dataclass
class ControlsConfig:
    """Player control configuration."""
    move_speed: float = 0.3
    turn_deg: float = 3.0


@dataclass
class Scene:
    """Complete scene configuration."""
    listener: ListenerConfig
    speakers: List[SpeakerConfig]
    audio: AudioConfig
    controls: ControlsConfig
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Scene":
        """Create Scene from dictionary."""
        # Validate required fields
        required_fields = ["listener", "speakers", "audio", "controls"]
        for field in required_fields:
            if field not in data:
                raise ValueError(f"Missing required field: {field}")
        
        # Parse listener
        listener_data = data["listener"]
        if "start_pos" not in listener_data or "start_yaw_deg" not in listener_data:
            raise ValueError("listener must have 'start_pos' and 'start_yaw_deg'")
        if len(listener_data["start_pos"]) != 3:
            raise ValueError("listener.start_pos must be [x, y, z]")
        listener = ListenerConfig(
            start_pos=listener_data["start_pos"],
            start_yaw_deg=float(listener_data["start_yaw_deg"])
        )
        
        # Parse speakers
        speakers = []
        if not isinstance(data["speakers"], list):
            raise ValueError("speakers must be a list")
        for i, spk_data in enumerate(data["speakers"]):
            if "name" not in spk_data:
                raise ValueError(f"speaker[{i}] missing 'name'")
            if "file" not in spk_data:
                raise ValueError(f"speaker[{i}] missing 'file'")
            if "pos" not in spk_data:
                raise ValueError(f"speaker[{i}] missing 'pos'")
            if len(spk_data["pos"]) != 3:
                raise ValueError(f"speaker[{i}].pos must be [x, y, z]")
                
            speakers.append(SpeakerConfig(
                name=str(spk_data["name"]),
                file=str(spk_data["file"]),
                pos=list(spk_data["pos"]),
                gain=float(spk_data.get("gain", 1.0)),
                group=spk_data.get("group")
            ))
        
        # Parse audio config
        audio_data = data["audio"]
        audio = AudioConfig(
            use_custom_distance=bool(audio_data.get("use_custom_distance", True)),
            reference_distance=float(audio_data.get("reference_distance", 1.0)),
            rolloff_factor=float(audio_data.get("rolloff_factor", 1.0)),
            max_distance=float(audio_data.get("max_distance", 50.0)),
            hrtf=str(audio_data.get("hrtf", "auto"))
        )
        if audio.hrtf not in ["on", "off", "auto"]:
            raise ValueError(f"audio.hrtf must be 'on', 'off', or 'auto', got '{audio.hrtf}'")
        
        # Parse controls
        controls_data = data["controls"]
        controls = ControlsConfig(
            move_speed=float(controls_data.get("move_speed", 0.3)),
            turn_deg=float(controls_data.get("turn_deg", 3.0))
        )
        
        return cls(
            listener=listener,
            speakers=speakers,
            audio=audio,
            controls=controls
        )
    
    @classmethod
    def load(cls, path: str) -> "Scene":
        """
        Load scene from JSON file.
        
        Args:
            path: Path to scene.json file
            
        Returns:
            Scene instance
            
        Raises:
            FileNotFoundError: If file doesn't exist
            ValueError: If JSON is invalid or missing required fields
        """
        if not os.path.exists(path):
            raise FileNotFoundError(f"Scene file not found: {path}")
        
        try:
            with open(path, 'r') as f:
                data = json.load(f)
        except json.JSONDecodeError as e:
            raise ValueError(f"Invalid JSON in scene file: {e}")
        
        scene = cls.from_dict(data)
        
        # Validate that audio files exist
        scene_dir = os.path.dirname(os.path.abspath(path))
        for speaker in scene.speakers:
            file_path = os.path.join(scene_dir, speaker.file)
            if not os.path.isabs(speaker.file):
                # Try relative to scene file directory
                file_path = os.path.join(scene_dir, speaker.file)
            else:
                file_path = speaker.file
                
            if not os.path.exists(file_path):
                # Try relative to current working directory
                if not os.path.exists(speaker.file):
                    raise FileNotFoundError(
                        f"Audio file not found for speaker '{speaker.name}': {speaker.file}\n"
                        f"Tried: {file_path}\n"
                        f"Tried: {speaker.file}"
                    )
        
        return scene

