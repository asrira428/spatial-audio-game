"""
Render module for offline WAV recording/rendering.
"""

import os
import soundfile as sf
import numpy as np
from typing import List, Dict, Callable, Optional


def render_offline_mix(scene_file: str, output_path: str, 
                      duration_seconds: Optional[float] = None,
                      sample_rate: int = 44100,
                      distance_model: Callable[[float], float] = None) -> None:
    """
    Render an offline mix by applying distance/position calculations
    to audio stems without OpenAL.
    
    Args:
        scene_file: Path to scene.json
        output_path: Path to output WAV file
        duration_seconds: Duration to render (None = longest loop)
        sample_rate: Output sample rate
        distance_model: Callable(distance_m) -> gain [0..1]
        
    Raises:
        FileNotFoundError: If scene or audio files are missing
        ValueError: If rendering fails
    """
    from mix.scene import Scene
    from mix.spatial import DefaultDistanceModel, yaw_to_forward_right
    
    # Load scene
    scene = Scene.load(scene_file)
    
    # Use default distance model if none provided
    if distance_model is None:
        dist_model = DefaultDistanceModel()
        distance_model = lambda d: dist_model(d)
    
    # Load all audio files
    scene_dir = os.path.dirname(os.path.abspath(scene_file))
    audio_data = []
    max_samples = 0
    
    for speaker in scene.speakers:
        file_path = os.path.join(scene_dir, speaker.file)
        if not os.path.exists(file_path):
            file_path = speaker.file  # Try absolute path
            
        if not os.path.exists(file_path):
            raise FileNotFoundError(f"Audio file not found: {speaker.file}")
        
        data, sr = sf.read(file_path, dtype="float32", always_2d=True)
        
        # Convert to mono
        if data.ndim == 2:
            mono = data.mean(axis=1)
        else:
            mono = data.flatten()
            
        # Resample if needed (simple linear interpolation for now)
        if sr != sample_rate:
            indices = np.linspace(0, len(mono) - 1, int(len(mono) * sample_rate / sr))
            mono = np.interp(indices, np.arange(len(mono)), mono)
            
        audio_data.append({
            'name': speaker.name,
            'data': mono,
            'position': np.array(speaker.pos, dtype=np.float32),
            'gain': speaker.gain,
            'sample_rate': sample_rate
        })
        
        max_samples = max(max_samples, len(mono))
    
    # Determine duration
    if duration_seconds is None:
        duration_samples = max_samples
    else:
        duration_samples = int(duration_seconds * sample_rate)
        
    duration_samples = max(duration_samples, max_samples)  # At least one loop
    
    # Initialize output buffer (stereo)
    output = np.zeros((duration_samples, 2), dtype=np.float32)
    
    # Simulate listener movement (fixed position for now - can be enhanced)
    listener_pos = np.array(scene.listener.start_pos, dtype=np.float32)
    listener_yaw = scene.listener.start_yaw_deg
    
    # Render each source
    for audio in audio_data:
        # Calculate distance
        distance = np.linalg.norm(audio['position'] - listener_pos)
        
        # Apply distance model
        distance_gain = distance_model(distance)
        
        # Calculate azimuth for stereo panning
        relative_pos = audio['position'] - listener_pos
        forward, right = yaw_to_forward_right(listener_yaw)
        
        # Project onto listener's forward/right plane
        forward_dist = np.dot(relative_pos, forward)
        right_dist = np.dot(relative_pos, right)
        
        # Calculate azimuth angle
        azimuth_rad = np.arctan2(right_dist, forward_dist)
        
        # Panning: -90° (left) to +90° (right)
        # Simple sine/cosine panning
        left_gain = np.cos(azimuth_rad + np.pi/2)  # 0 to 1
        right_gain = np.sin(azimuth_rad + np.pi/2)  # 0 to 1
        
        # Normalize to ensure total power
        pan_norm = np.sqrt(left_gain**2 + right_gain**2)
        if pan_norm > 0:
            left_gain /= pan_norm
            right_gain /= pan_norm
            
        left_gain = max(0.0, min(1.0, left_gain))
        right_gain = max(0.0, min(1.0, right_gain))
        
        # Apply gains
        final_gain = distance_gain * audio['gain']
        
        # Loop the audio data
        audio_samples = audio['data']
        for i in range(duration_samples):
            idx = i % len(audio_samples)
            sample = audio_samples[idx] * final_gain
            
            output[i, 0] += sample * left_gain
            output[i, 1] += sample * right_gain
    
    # Normalize to prevent clipping
    max_amp = np.max(np.abs(output))
    if max_amp > 1.0:
        output = output / max_amp
        
    # Write output file
    try:
        sf.write(output_path, output, sample_rate)
        print(f"Rendered mix to: {output_path}")
        print(f"Duration: {duration_samples / sample_rate:.2f} seconds")
        print(f"Sample rate: {sample_rate} Hz")
    except Exception as e:
        raise ValueError(f"Failed to write output file: {e}")

