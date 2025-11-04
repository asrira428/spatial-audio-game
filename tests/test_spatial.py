"""
Unit tests for spatial transformations and distance models.
"""

import pytest
import numpy as np
from mix.spatial import (
    yaw_to_forward_right,
    DefaultDistanceModel,
    InverseSquareDistanceModel,
    LinearDistanceModel,
    create_distance_model
)


class TestYawToForwardRight:
    """Tests for yaw to forward/right vector conversion."""
    
    def test_yaw_zero(self):
        """Yaw 0° should point forward (+Z)."""
        forward, right = yaw_to_forward_right(0.0)
        assert np.allclose(forward, [0.0, 0.0, 1.0])
        assert np.allclose(right, [1.0, 0.0, 0.0])
        
    def test_yaw_90(self):
        """Yaw 90° should point right (+X)."""
        forward, right = yaw_to_forward_right(90.0)
        assert np.allclose(forward, [1.0, 0.0, 0.0], atol=1e-6)
        assert np.allclose(right, [0.0, 0.0, -1.0], atol=1e-6)
        
    def test_yaw_180(self):
        """Yaw 180° should point backward (-Z)."""
        forward, right = yaw_to_forward_right(180.0)
        assert np.allclose(forward, [0.0, 0.0, -1.0], atol=1e-6)
        assert np.allclose(right, [-1.0, 0.0, 0.0], atol=1e-6)
        
    def test_yaw_270(self):
        """Yaw 270° should point left (-X)."""
        forward, right = yaw_to_forward_right(270.0)
        assert np.allclose(forward, [-1.0, 0.0, 0.0], atol=1e-6)
        assert np.allclose(right, [0.0, 0.0, 1.0], atol=1e-6)
        
    def test_yaw_360(self):
        """Yaw 360° should equal 0°."""
        forward_360, right_360 = yaw_to_forward_right(360.0)
        forward_0, right_0 = yaw_to_forward_right(0.0)
        assert np.allclose(forward_360, forward_0)
        assert np.allclose(right_360, right_0)
        
    def test_orthogonal(self):
        """Forward and right vectors should be orthogonal."""
        for yaw in [0.0, 45.0, 90.0, 135.0, 180.0, 225.0, 270.0, 315.0]:
            forward, right = yaw_to_forward_right(yaw)
            dot_product = np.dot(forward, right)
            assert abs(dot_product) < 1e-6, f"Vectors not orthogonal at yaw {yaw}"


class TestDefaultDistanceModel:
    """Tests for default distance model."""
    
    def test_near_field(self):
        """Near field should have full gain."""
        model = DefaultDistanceModel()
        assert model(0.0) == 1.0
        assert model(0.25) == 1.0
        assert model(0.49) == 1.0
        
    def test_rolloff(self):
        """Should rolloff smoothly beyond near field."""
        model = DefaultDistanceModel()
        gain_1m = model(1.0)
        gain_5m = model(5.0)
        gain_10m = model(10.0)
        
        assert 0.0 < gain_10m < gain_5m < gain_1m < 1.0
        
    def test_never_negative(self):
        """Gain should never be negative."""
        model = DefaultDistanceModel()
        for distance in [0.0, 0.5, 1.0, 5.0, 10.0, 50.0, 100.0]:
            assert model(distance) >= 0.0
            
    def test_never_above_one(self):
        """Gain should never exceed 1.0."""
        model = DefaultDistanceModel()
        for distance in [0.0, 0.5, 1.0, 5.0, 10.0, 50.0, 100.0]:
            assert model(distance) <= 1.0


class TestInverseSquareDistanceModel:
    """Tests for inverse square distance model."""
    
    def test_reference_distance(self):
        """At reference distance, gain should be 1.0."""
        model = InverseSquareDistanceModel(reference_distance=1.0)
        assert abs(model(1.0) - 1.0) < 1e-6
        
    def test_inverse_square_law(self):
        """Should follow inverse square law."""
        model = InverseSquareDistanceModel(reference_distance=1.0)
        gain_2m = model(2.0)
        gain_4m = model(4.0)
        
        # At 2m: gain = (1/2)^2 = 0.25
        # At 4m: gain = (1/4)^2 = 0.0625
        assert abs(gain_2m - 0.25) < 1e-6
        assert abs(gain_4m - 0.0625) < 1e-6
        
    def test_zero_distance(self):
        """Zero distance should return 1.0 (not infinity)."""
        model = InverseSquareDistanceModel()
        assert model(0.0) == 1.0


class TestLinearDistanceModel:
    """Tests for linear distance model."""
    
    def test_zero_distance(self):
        """Zero distance should have full gain."""
        model = LinearDistanceModel(max_distance=50.0)
        assert model(0.0) == 1.0
        
    def test_max_distance(self):
        """At max distance, gain should be 0.0."""
        model = LinearDistanceModel(max_distance=50.0)
        assert abs(model(50.0) - 0.0) < 1e-6
        
    def test_beyond_max_distance(self):
        """Beyond max distance, gain should be 0.0."""
        model = LinearDistanceModel(max_distance=50.0)
        assert model(100.0) == 0.0
        
    def test_linear_interpolation(self):
        """Should interpolate linearly."""
        model = LinearDistanceModel(max_distance=10.0)
        assert abs(model(5.0) - 0.5) < 1e-6


class TestDistanceModelFactory:
    """Tests for distance model factory."""
    
    def test_create_default(self):
        """Factory should create default model."""
        model = create_distance_model("default")
        assert isinstance(model, DefaultDistanceModel)
        
    def test_create_inverse_square(self):
        """Factory should create inverse square model."""
        model = create_distance_model("inverse_square", reference_distance=2.0)
        assert isinstance(model, InverseSquareDistanceModel)
        assert model.reference_distance == 2.0
        
    def test_create_linear(self):
        """Factory should create linear model."""
        model = create_distance_model("linear", max_distance=100.0)
        assert isinstance(model, LinearDistanceModel)
        assert model.max_distance == 100.0
        
    def test_invalid_type(self):
        """Factory should raise error for invalid type."""
        with pytest.raises(ValueError):
            create_distance_model("invalid_type")

