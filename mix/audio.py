"""
Audio module for OpenAL initialization, buffer management, and source handling.
"""

import os
from typing import List, Optional
import soundfile as sf
import numpy as np
from openal import oalInit, oalQuit, Listener, Buffer, Source
from openal.al import AL_FORMAT_MONO16


def init_openal(hrtf_mode: str = "auto") -> None:
    """
    Initialize OpenAL Soft backend.
    
    Args:
        hrtf_mode: "on" | "off" | "auto" - HRTF mode setting
    """
    if hrtf_mode == "on":
        os.environ["AL_SOFT_HRTF"] = "1"
    elif hrtf_mode == "off":
        os.environ["AL_SOFT_HRTF"] = "0"
    # "auto" leaves environment as-is
    
    oalInit()


def cleanup_openal() -> None:
    """Clean up OpenAL resources."""
    oalQuit()


def load_mono_buffer(path: str) -> Buffer:
    """
    Load a WAV file and convert to mono OpenAL buffer.
    
    Positional sources MUST be mono for proper 3D spatialization.
    Stereo files are downmixed to mono.
    
    Args:
        path: Path to WAV file
        
    Returns:
        OpenAL Buffer with mono audio data
        
    Raises:
        FileNotFoundError: If file doesn't exist
        ValueError: If file can't be read
    """
    if not os.path.exists(path):
        raise FileNotFoundError(f"Audio file not found: {path}")
    
    try:
        data, sr = sf.read(path, dtype="float32", always_2d=True)
        # Convert to mono by averaging channels
        if data.ndim == 2:
            mono = data.mean(axis=1)
        else:
            mono = data
            
        # Ensure mono data is 1D
        if mono.ndim > 1:
            mono = mono.flatten()
        
        # Convert float32 to int16 for OpenAL (clamp to [-1, 1] range)
        mono_int16 = np.clip(mono, -1.0, 1.0)
        mono_int16 = (mono_int16 * 32767).astype(np.int16)
            
        # Buffer constructor: format, data, size, frequency
        return Buffer(AL_FORMAT_MONO16, mono_int16.tobytes(), len(mono_int16), sr)
    except Exception as e:
        raise ValueError(f"Failed to load audio file {path}: {e}")


class AudioSource:
    """Wrapper for an OpenAL Source with metadata."""
    
    def __init__(self, name: str, source: Source, position: np.ndarray, gain: float = 1.0):
        self.name = name
        self.source = source
        self.position = np.array(position, dtype=np.float32)
        self.gain = gain
        self.group = None  # Optional bus group
        
    def set_position(self, pos: np.ndarray) -> None:
        """Update source position."""
        self.position = np.array(pos, dtype=np.float32)
        self.source.set_position(tuple(self.position))
        
    def set_gain(self, gain: float) -> None:
        """Set source gain (0.0 to 1.0)."""
        self.gain = max(0.0, min(1.0, gain))
        self.source.set_gain(self.gain)
        
    def play(self) -> None:
        """Start playback."""
        self.source.play()
        
    def stop(self) -> None:
        """Stop playback."""
        self.source.stop()


class AudioManager:
    """Manages all audio sources and listener."""
    
    def __init__(self, use_custom_distance: bool = True, 
                 reference_distance: float = 1.0,
                 rolloff_factor: float = 1.0,
                 max_distance: float = 50.0):
        self.use_custom_distance = use_custom_distance
        self.reference_distance = reference_distance
        self.rolloff_factor = rolloff_factor
        self.max_distance = max_distance
        self.sources: List[AudioSource] = []
        self.listener_pos = np.array([0.0, 1.6, 0.0], dtype=np.float32)
        self.listener_yaw = 0.0
        self.bus_gains = {}  # bus_name -> gain multiplier
        self.master_gain = 1.0
        
    def add_source(self, name: str, file_path: str, position: np.ndarray, 
                   gain: float = 1.0, group: Optional[str] = None) -> AudioSource:
        """
        Load audio file and create a positional source.
        
        Args:
            name: Source name
            file_path: Path to WAV file
            position: 3D position [x, y, z]
            gain: Initial gain (0.0 to 1.0)
            group: Optional bus group name
            
        Returns:
            AudioSource instance
        """
        buffer = load_mono_buffer(file_path)
        source = Source(buffer)
        source.set_looping(True)
        source.set_position(tuple(position))
        
        if not self.use_custom_distance:
            source.set_reference_distance(self.reference_distance)
            source.set_rolloff_factor(self.rolloff_factor)
            source.set_max_distance(self.max_distance)
            
        source.play()
        
        audio_source = AudioSource(name, source, position, gain)
        audio_source.group = group
        self.sources.append(audio_source)
        
        return audio_source
        
    def update_listener(self, position: np.ndarray, yaw_deg: float, 
                       forward: np.ndarray) -> None:
        """
        Update listener position and orientation.
        
        Args:
            position: 3D position [x, y, z]
            yaw_deg: Yaw angle in degrees
            forward: Forward direction vector [x, y, z]
        """
        self.listener_pos = np.array(position, dtype=np.float32)
        self.listener_yaw = yaw_deg
        # OpenAL Listener uses property assignment, not method calls
        Listener.position = tuple(self.listener_pos)
        # Orientation is (at_x, at_y, at_z, up_x, up_y, up_z) as 6-tuple
        Listener.orientation = tuple(forward) + (0.0, 1.0, 0.0)
        
    def update_source_gains(self, distance_model) -> None:
        """
        Update all source gains based on distance model.
        
        Args:
            distance_model: Callable(distance_meters) -> gain [0..1]
        """
        if not self.use_custom_distance:
            return  # OpenAL handles distance automatically
            
        for source in self.sources:
            # Calculate distance
            distance = np.linalg.norm(source.position - self.listener_pos)
            
            # Apply distance model
            base_gain = distance_model(distance)
            
            # Apply per-source gain, group gain, and master gain
            group_gain = self.bus_gains.get(source.group, 1.0) if source.group else 1.0
            final_gain = base_gain * source.gain * group_gain * self.master_gain
            
            source.set_gain(final_gain)
            
    def set_bus_gain(self, group: str, gain: float) -> None:
        """Set gain multiplier for a bus group."""
        self.bus_gains[group] = max(0.0, min(1.0, gain))
        
    def set_master_gain(self, gain: float) -> None:
        """Set master gain multiplier."""
        self.master_gain = max(0.0, min(1.0, gain))
        
    def cleanup(self) -> None:
        """Stop all sources and clean up."""
        for source in self.sources:
            source.stop()
        self.sources.clear()

