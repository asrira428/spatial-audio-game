"""
Spatial module for 3D transformations, distance models, and occlusion handling.
"""

import math
from typing import Callable, Optional
import numpy as np


def yaw_to_forward_right(yaw_deg: float):
    """
    Convert yaw angle to forward and right direction vectors.
    
    Args:
        yaw_deg: Yaw angle in degrees (0 = +Z direction)
        
    Returns:
        Tuple of (forward, right) vectors as numpy arrays
    """
    r = math.radians(yaw_deg)
    forward = np.array([math.sin(r), 0.0, math.cos(r)], dtype=np.float32)
    right = np.array([math.cos(r), 0.0, -math.sin(r)], dtype=np.float32)
    return forward, right


class DistanceModel:
    """
    Strategy pattern for distance-based gain calculation.
    Callable that takes distance in meters and returns gain [0..1].
    """
    
    def __call__(self, distance_m: float) -> float:
        """
        Calculate gain based on distance.
        
        Args:
            distance_m: Distance in meters
            
        Returns:
            Gain factor [0.0 to 1.0]
        """
        raise NotImplementedError


class DefaultDistanceModel(DistanceModel):
    """
    Default distance model: near-field cap + smooth rolloff.
    - Full gain for d < 0.5m
    - Inverse-square-ish rolloff for d >= 0.5m
    """
    
    def __init__(self, near_field_m: float = 1.0, rolloff_factor: float = 2.5):
        """
        Initialize distance model.
        
        Args:
            near_field_m: Distance in meters where full gain is applied (default: 1.0m)
            rolloff_factor: Controls how quickly gain drops with distance (default: 2.5)
                           Higher values = louder at distance, slower falloff
        """
        self.near_field_m = near_field_m
        self.rolloff_factor = rolloff_factor
        
    def __call__(self, distance_m: float) -> float:
        """
        Calculate gain based on distance.
        - Full gain (1.0) when very close (< near_field_m)
        - Smooth rolloff as distance increases
        - Gain increases as distance decreases (you get closer)
        """
        if distance_m < self.near_field_m:
            return 1.0
        # Inverse distance model: gain increases as distance decreases
        # rolloff_factor controls how quickly gain drops with distance
        gain = self.rolloff_factor / (distance_m + 0.5)
        return float(np.clip(gain, 0.0, 1.0))


class InverseSquareDistanceModel(DistanceModel):
    """Inverse square law distance model."""
    
    def __init__(self, reference_distance: float = 1.0):
        self.reference_distance = reference_distance
        
    def __call__(self, distance_m: float) -> float:
        if distance_m <= 0.0:
            return 1.0
        gain = (self.reference_distance / distance_m) ** 2
        return float(np.clip(gain, 0.0, 1.0))


class LinearDistanceModel(DistanceModel):
    """Linear rolloff distance model."""
    
    def __init__(self, max_distance: float = 50.0):
        self.max_distance = max_distance
        
    def __call__(self, distance_m: float) -> float:
        if distance_m >= self.max_distance:
            return 0.0
        return float(np.clip(1.0 - (distance_m / self.max_distance), 0.0, 1.0))


class OcclusionModel:
    """
    Strategy pattern for occlusion handling.
    Returns LPF cutoff (Hz) and extra attenuation (dB) based on occlusion state.
    """
    
    def __call__(self, has_occlusion: bool, occluder_count: int = 0):
        """
        Calculate occlusion effects.
        
        Args:
            has_occlusion: Whether line-of-sight is blocked
            occluder_count: Number of occluders (future enhancement)
            
        Returns:
            Tuple of (lpf_cutoff_hz, attenuation_db)
        """
        raise NotImplementedError


class DefaultOcclusionModel(OcclusionModel):
    """
    Default occlusion model (stub - no occlusion effects yet).
    """
    
    def __call__(self, has_occlusion: bool, occluder_count: int = 0):
        # No occlusion effects yet
        return (22000.0, 0.0)  # Full bandwidth, no attenuation


def calculate_spatial_params(speaker_pos: np.ndarray, listener_pos: np.ndarray,
                              listener_yaw_deg: float) -> dict:
    """
    Calculate azimuth, elevation, and distance of speaker relative to listener.
    
    Args:
        speaker_pos: Speaker position [x, y, z]
        listener_pos: Listener position [x, y, z]
        listener_yaw_deg: Listener yaw angle in degrees (0 = +Z direction)
        
    Returns:
        Dictionary with 'azimuth', 'elevation', 'distance', 'relative_pos'
    """
    # Calculate relative position
    relative_pos = speaker_pos - listener_pos
    
    # Calculate distance
    distance = np.linalg.norm(relative_pos)
    
    if distance < 0.001:  # Very close to listener
        return {
            'azimuth': 0.0,
            'elevation': 0.0,
            'distance': distance,
            'relative_pos': relative_pos
        }
    
    # Get listener's forward and right vectors
    forward, right = yaw_to_forward_right(listener_yaw_deg)
    up = np.array([0.0, 1.0, 0.0], dtype=np.float32)
    
    # Project relative position onto listener's local coordinate system
    forward_dist = np.dot(relative_pos, forward)
    right_dist = np.dot(relative_pos, right)
    up_dist = np.dot(relative_pos, up)
    
    # Calculate horizontal distance (x-z plane)
    horizontal_dist = np.sqrt(forward_dist**2 + right_dist**2)
    
    # Calculate azimuth (angle from forward direction, -180 to +180)
    # Positive = right, negative = left
    azimuth_rad = np.arctan2(right_dist, forward_dist)
    azimuth_deg = np.degrees(azimuth_rad)
    
    # Calculate elevation (angle from horizontal, -90 to +90)
    # Positive = up, negative = down
    elevation_rad = np.arctan2(up_dist, horizontal_dist)
    elevation_deg = np.degrees(elevation_rad)
    
    return {
        'azimuth': azimuth_deg,
        'elevation': elevation_deg,
        'distance': distance,
        'relative_pos': relative_pos
    }


def create_distance_model(model_type: str = "default", **kwargs) -> DistanceModel:
    """
    Factory function to create distance models.
    
    Args:
        model_type: "default" | "inverse_square" | "linear"
        **kwargs: Model-specific parameters
        
    Returns:
        DistanceModel instance
    """
    if model_type == "default":
        return DefaultDistanceModel(**kwargs)
    elif model_type == "inverse_square":
        return InverseSquareDistanceModel(**kwargs)
    elif model_type == "linear":
        return LinearDistanceModel(**kwargs)
    else:
        raise ValueError(f"Unknown distance model type: {model_type}")

