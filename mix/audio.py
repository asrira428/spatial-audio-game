"""
Audio module for OpenAL initialization, buffer management, and source handling.
"""

import os
from typing import List, Optional
import soundfile as sf
import numpy as np
from openal import oalInit, oalQuit, Listener, Buffer, Source
from openal.al import AL_FORMAT_MONO16, AL_PLAYING


def init_openal(hrtf_mode: str = "auto", device_name: Optional[str] = None) -> None:
    """
    Initialize OpenAL Soft backend with 3D spatial audio support.
    
    Args:
        hrtf_mode: "on" | "off" | "auto" - HRTF mode setting for spatial audio
                  "on" = Force HRTF on (best for headphones)
                  "off" = Disable HRTF
                  "auto" = Let OpenAL decide (default)
        device_name: Optional device name to use. If None, uses default device.
    """
    # Configure HRTF for spatial audio (critical for headphones)
    if hrtf_mode == "on":
        os.environ["AL_SOFT_HRTF"] = "1"
        print("HRTF enabled for spatial audio (headphones)", file=__import__('sys').stderr)
    elif hrtf_mode == "off":
        os.environ["AL_SOFT_HRTF"] = "0"
        print("HRTF disabled", file=__import__('sys').stderr)
    else:
        # "auto" - enable HRTF by default for best spatial audio experience
        # On macOS, OpenAL Soft typically has HRTF available
        # CRITICAL: AL_SOFT_HRTF must be set BEFORE oalInit() for HRTF to work
        os.environ["AL_SOFT_HRTF"] = "1"  # Force enable HRTF for spatial audio
        print("HRTF enabled (auto mode) for spatial audio (headphones)", file=__import__('sys').stderr)
    
    # Note: pyopenal's oalInit() doesn't support device selection directly
    # Device selection would require reinitializing OpenAL, which is complex
    # For now, we'll use the default device and document this limitation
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
        self.base_gain = gain  # Per-source gain multiplier from scene.json (preserved)
        self.current_gain = 0.0  # Current calculated gain (distance-based, updated every frame)
        self.group = None  # Optional bus group
        
    def set_position(self, pos: np.ndarray) -> None:
        """Update source position."""
        self.position = np.array(pos, dtype=np.float32)
        self.source.set_position(tuple(self.position))
        
    def set_gain(self, gain: float) -> None:
        """Set source gain (0.0 to 1.0)."""
        self.current_gain = max(0.0, min(1.0, gain))
        self.source.set_gain(self.current_gain)
    
    @property
    def gain(self) -> float:
        """Get current gain (for backwards compatibility)."""
        return self.current_gain
        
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
        
        # Configure source for 3D spatial audio
        source.set_looping(True)
        source.set_position(tuple(position))
        
        # CRITICAL: Set source_relative=False for 3D spatialization
        # This enables OpenAL to calculate 3D position and panning for headphones
        source.set_source_relative(False)
        
        # Ensure velocity is set (can help with spatialization)
        source.set_velocity((0.0, 0.0, 0.0))
        
        # Configure distance model for spatial audio
        # Even with custom distance, we need OpenAL's distance model for panning
        # Set reference distance and rolloff so OpenAL can calculate spatialization
        source.set_reference_distance(self.reference_distance)
        source.set_rolloff_factor(self.rolloff_factor)
        source.set_max_distance(self.max_distance)
        
        # Set initial gain
        if self.use_custom_distance:
            # For custom distance, we'll calculate gain in update_source_gains every frame
            # Set a reasonable initial gain - will be updated immediately after all sources load
            initial_distance = np.linalg.norm(np.array(position) - self.listener_pos)
            # Use improved formula: 2.5 / (distance + 0.5) matches DefaultDistanceModel
            # Ensure minimum gain so sources are audible even at distance
            initial_gain = min(1.0, max(0.1, 2.5 / (initial_distance + 0.5))) * gain
            source.set_gain(initial_gain)
        else:
            source.set_gain(gain)
        
        # Start playing
        source.play()
        
        audio_source = AudioSource(name, source, position, gain)
        audio_source.group = group
        # Set initial current_gain to match the initial gain we set on the source
        if self.use_custom_distance:
            audio_source.current_gain = initial_gain
        else:
            audio_source.current_gain = gain
        self.sources.append(audio_source)
        
        return audio_source
        
    def update_listener(self, position: np.ndarray, yaw_deg: float, 
                       forward: np.ndarray) -> None:
        """
        Update listener position and orientation for 3D spatial audio.
        
        Args:
            position: 3D position [x, y, z]
            yaw_deg: Yaw angle in degrees
            forward: Forward direction vector [x, y, z]
        """
        self.listener_pos = np.array(position, dtype=np.float32)
        self.listener_yaw = yaw_deg
        
        # OpenAL Listener uses property assignment for 3D spatialization
        # Position is critical for distance and direction calculations
        Listener.position = tuple(self.listener_pos)
        
        # Orientation is critical for spatial panning - tells OpenAL which way "forward" is
        # Format: (at_x, at_y, at_z, up_x, up_y, up_z) - 6-tuple
        # This enables HRTF to calculate left/right panning based on azimuth
        # The forward vector determines which direction the listener is facing
        # This is used by OpenAL to calculate azimuth (left/right angle) for spatial panning
        orientation_tuple = tuple(forward) + (0.0, 1.0, 0.0)  # (at_x, at_y, at_z, up_x, up_y, up_z)
        Listener.orientation = orientation_tuple
        
        # Set velocity to 0 (can help with spatialization accuracy)
        try:
            Listener.velocity = (0.0, 0.0, 0.0)
        except:
            pass  # Some OpenAL implementations may not support velocity
        
    def update_source_gains(self, distance_model) -> None:
        """
        Update all source gains based on distance model.
        Also ensures sources are playing and looping.
        
        Args:
            distance_model: Callable(distance_meters) -> gain [0..1]
        """
        for source in self.sources:
            # Ensure source is looping (re-set every frame to be safe)
            source.source.set_looping(True)
            
            # CRITICAL: Ensure source is set to absolute positioning for 3D spatialization
            source.source.set_source_relative(False)
            
            # Update source position in 3D space (even if unchanged, keeps OpenAL active)
            # This is critical for spatial audio - OpenAL calculates panning based on position
            # OpenAL will automatically pan the sound left/right based on source position
            # relative to listener position and orientation
            source.source.set_position(tuple(source.position))
            
            # Keep distance model parameters updated (helps with spatialization)
            source.source.set_reference_distance(self.reference_distance)
            source.source.set_rolloff_factor(self.rolloff_factor)
            source.source.set_max_distance(self.max_distance)
            
            # Check if source stopped and restart if needed
            source_state = source.source.get_state()
            if source_state != AL_PLAYING:
                # Source stopped - ensure looping is set and restart it
                source.source.set_looping(True)
                source.source.set_position(tuple(source.position))
                source.source.set_gain(source.current_gain)  # Set gain before playing
                source.source.play()
            
            if not self.use_custom_distance:
                continue  # OpenAL handles distance automatically
            
            # Calculate distance from listener to source
            distance = np.linalg.norm(source.position - self.listener_pos)
            
            # Apply distance model - this gives gain based on distance (higher when closer)
            distance_gain = distance_model(distance)
            
            # Apply per-source base gain (from scene.json), group gain, and master gain
            # source.base_gain is the per-source gain multiplier from scene.json (typically 1.0)
            group_gain = self.bus_gains.get(source.group, 1.0) if source.group else 1.0
            final_gain = distance_gain * source.base_gain * group_gain * self.master_gain
            
            # Clamp gain to valid range [0.0, 1.0]
            final_gain = max(0.0, min(1.0, final_gain))
            
            # Update the source's current gain and set it on the OpenAL source
            # This will increase as player gets closer to the source
            # IMPORTANT: Set both the internal value and the OpenAL source gain
            source.current_gain = final_gain
            source.source.set_gain(final_gain)
            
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

