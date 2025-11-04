"""
UI module for debug HUD and minimap rendering.
"""

import os
import pygame
from typing import Optional, List, Dict
import numpy as np
import math

try:
    import sounddevice as sd
    SOUNDDEVICE_AVAILABLE = True
except ImportError:
    SOUNDDEVICE_AVAILABLE = False


class UI:
    """Handles on-screen UI rendering."""
    
    def __init__(self, width: int = 1200, height: int = 600, 
                 headless: bool = False):
        self.headless = headless
        self.screen: Optional[pygame.Surface] = None
        self.font: Optional[pygame.font.Font] = None
        self.font_small: Optional[pygame.font.Font] = None
        self.selected_speaker_idx: int = 0
        self.dropdown_open: bool = False
        self.speaker_names: List[str] = []
        
        # Audio device selection
        self.audio_device_dropdown_open: bool = False
        self.selected_audio_device_idx: int = 0
        self.audio_devices: List[Dict] = []
        self._load_audio_devices()
        
        if not headless:
            self.screen = pygame.display.set_mode((width, height))
            pygame.display.set_caption("Walk the Mix (OpenAL)")
            self.font = pygame.font.SysFont("Menlo", 16)
            self.font_small = pygame.font.SysFont("Menlo", 12)
    
    def _load_audio_devices(self) -> None:
        """Load available audio output devices."""
        self.audio_devices = []
        if SOUNDDEVICE_AVAILABLE:
            try:
                devices = sd.query_devices()
                for i, device in enumerate(devices):
                    if device['max_output_channels'] > 0:
                        self.audio_devices.append({
                            'index': i,
                            'name': device['name'],
                            'hostapi': device['hostapi']
                        })
                # Set default to current default device
                if self.audio_devices:
                    default_idx = sd.default.device[1] if sd.default.device[1] is not None else 0
                    for i, dev in enumerate(self.audio_devices):
                        if dev['index'] == default_idx:
                            self.selected_audio_device_idx = i
                            break
            except Exception as e:
                print(f"Warning: Could not enumerate audio devices: {e}", file=__import__('sys').stderr)
                # Fallback to a single default device
                self.audio_devices = [{'index': None, 'name': 'Default', 'hostapi': 'Unknown'}]
        else:
            # Fallback if sounddevice not available
            self.audio_devices = [{'index': None, 'name': 'Default (sounddevice not installed)', 'hostapi': 'Unknown'}]
    
    def get_selected_audio_device(self) -> Optional[Dict]:
        """Get the currently selected audio device."""
        if self.audio_devices and 0 <= self.selected_audio_device_idx < len(self.audio_devices):
            return self.audio_devices[self.selected_audio_device_idx]
        return None
            
    def handle_event(self, event) -> None:
        """Handle pygame events for UI interactions."""
        if self.headless or self.screen is None:
            return
            
        if event.type == pygame.MOUSEBUTTONDOWN:
            mouse_x, mouse_y = event.pos
            
            # Dropdowns are now in the left pane (game area) at the top
            game_area_width = 800
            
            # Audio device dropdown (left side, top of game area)
            audio_device_dropdown_x = 10
            audio_device_dropdown_y = 10
            audio_device_dropdown_width = 160
            audio_device_dropdown_height = 30
            
            # Speaker dropdown (right side, next to audio device dropdown, top of game area)
            dropdown_x = 180  # Positioned next to audio device dropdown
            dropdown_y = 10   # Same Y position as audio device dropdown
            dropdown_width = 160
            dropdown_height = 30
            
            # Check if clicking on audio device dropdown button
            if (audio_device_dropdown_x <= mouse_x <= audio_device_dropdown_x + audio_device_dropdown_width and 
                audio_device_dropdown_y <= mouse_y <= audio_device_dropdown_y + audio_device_dropdown_height):
                self.audio_device_dropdown_open = not self.audio_device_dropdown_open
                # Close speaker dropdown if opening audio device dropdown
                if self.audio_device_dropdown_open:
                    self.dropdown_open = False
            # Check if clicking on audio device dropdown item
            if self.audio_device_dropdown_open:
                item_y = audio_device_dropdown_y + audio_device_dropdown_height + 2
                max_item_y = item_y + len(self.audio_devices) * 25
                clicked_item = False
                
                # Check if clicking within dropdown menu area
                if (audio_device_dropdown_x <= mouse_x <= audio_device_dropdown_x + audio_device_dropdown_width and
                    item_y <= mouse_y <= max_item_y):
                    for i, device in enumerate(self.audio_devices):
                        item_start_y = audio_device_dropdown_y + audio_device_dropdown_height + 2 + (i * 25)
                        item_end_y = item_start_y + 25
                        if item_start_y <= mouse_y <= item_end_y:
                            self.selected_audio_device_idx = i
                            clicked_item = True
                            break
                
                # Close dropdown if clicked on an item or outside
                if clicked_item:
                    self.audio_device_dropdown_open = False
                elif not (audio_device_dropdown_x <= mouse_x <= audio_device_dropdown_x + audio_device_dropdown_width and
                         audio_device_dropdown_y <= mouse_y <= max_item_y + len(self.audio_devices) * 25):
                    # Clicked outside dropdown area
                    self.audio_device_dropdown_open = False
            
            # Check if clicking on speaker dropdown button
            elif (dropdown_x <= mouse_x <= dropdown_x + dropdown_width and 
                dropdown_y <= mouse_y <= dropdown_y + dropdown_height):
                self.dropdown_open = not self.dropdown_open
                # Close audio device dropdown if opening speaker dropdown
                if self.dropdown_open:
                    self.audio_device_dropdown_open = False
            # Check if clicking on speaker dropdown item
            if self.dropdown_open:
                item_y = dropdown_y + dropdown_height + 2
                max_item_y = item_y + len(self.speaker_names) * 25
                clicked_item = False
                
                # Check if clicking within dropdown menu area
                if (dropdown_x <= mouse_x <= dropdown_x + dropdown_width and
                    item_y <= mouse_y <= max_item_y):
                    for i, name in enumerate(self.speaker_names):
                        item_start_y = dropdown_y + dropdown_height + 2 + (i * 25)
                        item_end_y = item_start_y + 25
                        if item_start_y <= mouse_y <= item_end_y:
                            self.selected_speaker_idx = i
                            clicked_item = True
                            break
                
                # Close dropdown if clicked on an item or outside
                if clicked_item:
                    self.dropdown_open = False
                elif not (dropdown_x <= mouse_x <= dropdown_x + dropdown_width and
                         dropdown_y <= mouse_y <= max_item_y + len(self.speaker_names) * 25):
                    # Clicked outside dropdown area
                    self.dropdown_open = False
            
    def render_frame(self, listener_pos: np.ndarray, listener_yaw: float,
                    speakers: list, forward: np.ndarray,
                    spatial_params: Optional[Dict] = None,
                    selected_gain: float = 0.0,
                    audio_sources: Optional[list] = None) -> None:
        """
        Render one frame of the UI.
        
        Args:
            listener_pos: Listener position [x, y, z]
            listener_yaw: Listener yaw in degrees
            speakers: List of speaker dicts with 'pos', 'name', and 'gain' keys
            forward: Forward direction vector
            spatial_params: Dictionary with 'azimuth', 'elevation', 'distance' for selected speaker
            selected_gain: Current gain value for selected speaker
            audio_sources: Optional list of AudioSource objects for calculating left/right levels
        """
        if self.headless or self.screen is None:
            return
            
        # Clear screen with dark background
        self.screen.fill((10, 12, 16))
        
        # Update speaker names list
        self.speaker_names = [s.get('name', f'Speaker {i}') for i, s in enumerate(speakers)]
        
        # Main game area (left side)
        game_area_width = 800
        
        # Render 3D scene first (fills game area, but we'll reserve space at top for dropdowns)
        self._render_3d_scene(listener_pos, listener_yaw, speakers, forward)
        
        # Render dropdowns at top of game area (AFTER 3D scene so they appear on top)
        self._render_dropdowns_at_top()
        
        # HUD text (moved down to make room for dropdowns)
        hrtf_status = 'ON' if os.environ.get('AL_SOFT_HRTF') == '1' else 'auto'
        pos_text = f"Pos: ({listener_pos[0]:.1f}, {listener_pos[2]:.1f})  " \
                  f"Yaw: {listener_yaw % 360:6.1f}°   HRTF: {hrtf_status}"
        self.screen.blit(self.font.render(pos_text, True, (220, 220, 230)), (12, 50))
        
        controls_text = "WASD/Arrows move, Q/E or ←/→ rotate, ESC to quit"
        self.screen.blit(self.font.render(controls_text, True, (180, 180, 190)), (12, 72))
        
        # Draw divider line
        pygame.draw.line(self.screen, (60, 60, 70), (game_area_width, 0), (game_area_width, 600), 2)
        
        # Draw spatial audio visualization panel (right side)
        panel_x = game_area_width + 20
        panel_y = 20
        panel_width = 350
        panel_height = 560
        
        # Panel background
        pygame.draw.rect(self.screen, (20, 22, 26), 
                        (panel_x, panel_y, panel_width, panel_height))
        pygame.draw.rect(self.screen, (40, 42, 46), 
                        (panel_x, panel_y, panel_width, panel_height), 2)
        
        # Panel title
        title_text = self.font.render("Spatial Audio Monitor", True, (220, 220, 230))
        self.screen.blit(title_text, (panel_x + 10, panel_y + 10))
        
        # Note: Dropdowns are now rendered in _render_dropdowns_at_top() at top of game area
        # Start spatial visualization below where dropdowns used to be
        
        # Spatial visualization circle
        viz_center_x = panel_x + panel_width // 2
        viz_center_y = panel_y + 200
        viz_radius = 120
        
        # Draw circular grid
        for r in range(1, 4):
            radius = viz_radius * r // 4
            pygame.draw.circle(self.screen, (50, 52, 56), (viz_center_x, viz_center_y), radius, 1)
        
        # Draw radial lines
        for angle in range(0, 360, 30):
            rad = math.radians(angle)
            x1 = viz_center_x + viz_radius * math.cos(rad)
            y1 = viz_center_y + viz_radius * math.sin(rad)
            pygame.draw.line(self.screen, (50, 52, 56), 
                           (viz_center_x, viz_center_y), (x1, y1), 1)
        
        # Draw direction labels
        label_font = pygame.font.SysFont("Menlo", 10)
        for label, angle, offset_y in [("FRONT", 0, -viz_radius - 15), 
                                       ("BACK", 180, viz_radius + 5),
                                       ("LEFT", 270, 0),
                                       ("RIGHT", 90, 0)]:
            rad = math.radians(angle)
            label_x = viz_center_x + (viz_radius + 15) * math.cos(rad) if offset_y == 0 else viz_center_x
            label_y = viz_center_y + offset_y
            label_surf = label_font.render(label, True, (150, 150, 160))
            label_rect = label_surf.get_rect(center=(label_x, label_y))
            self.screen.blit(label_surf, label_rect)
        
        # Draw speaker position indicator
        if spatial_params:
            azimuth = spatial_params['azimuth']
            elevation = spatial_params['elevation']
            
            # Convert azimuth to screen coordinates
            # Azimuth: 0° = front, 90° = right, -90° = left
            # Screen: 0° = right (X+), 90° = down (Y+), -90° = up (Y-)
            # Need to rotate: screen_angle = azimuth - 90°
            # This makes: 0° azimuth (front) → -90° screen (up), 90° azimuth (right) → 0° screen (right)
            azimuth_rad = math.radians(azimuth - 90.0)
            
            # Map elevation to distance from center (0° = center, ±90° = edge)
            elevation_factor = 1.0 - abs(elevation) / 90.0
            indicator_radius = viz_radius * 0.8 * elevation_factor
            
            indicator_x = viz_center_x + indicator_radius * math.cos(azimuth_rad)
            indicator_y = viz_center_y + indicator_radius * math.sin(azimuth_rad)
            
            # Draw indicator
            pygame.draw.circle(self.screen, (100, 200, 255), 
                             (int(indicator_x), int(indicator_y)), 8)
            pygame.draw.circle(self.screen, (255, 255, 255), 
                             (int(indicator_x), int(indicator_y)), 8, 2)
        
        # Draw center dot (listener position)
        pygame.draw.circle(self.screen, (200, 200, 200), 
                         (viz_center_x, viz_center_y), 3)
        
        # Draw parameter displays
        param_y = viz_center_y + viz_radius + 40
        
        if spatial_params:
            # Azimuth
            azimuth_text = f"Azimuth: {spatial_params['azimuth']:.2f}°"
            self.screen.blit(self.font_small.render(azimuth_text, True, (100, 200, 255)), 
                           (panel_x + 10, param_y))
            
            # Elevation
            elevation_text = f"Elevation: {spatial_params['elevation']:.2f}°"
            self.screen.blit(self.font_small.render(elevation_text, True, (100, 255, 200)), 
                           (panel_x + 10, param_y + 20))
            
            # Distance
            distance_text = f"Distance: {spatial_params['distance']:.2f}m"
            self.screen.blit(self.font_small.render(distance_text, True, (220, 220, 230)), 
                           (panel_x + 10, param_y + 40))
        
        # Gain/Amplitude
        gain_text = f"Gain: {selected_gain:.3f} ({selected_gain * 100:.1f}%)"
        gain_color = (255, 200, 100) if selected_gain > 0.5 else (255, 150, 100)
        self.screen.blit(self.font_small.render(gain_text, True, gain_color), 
                        (panel_x + 10, param_y + 60))
        
        # Gain bar visualization
        bar_x = panel_x + 10
        bar_y = param_y + 85
        bar_width = panel_width - 40
        bar_height = 20
        
        # Background
        pygame.draw.rect(self.screen, (30, 30, 35), 
                        (bar_x, bar_y, bar_width, bar_height))
        # Filled portion
        fill_width = int(bar_width * selected_gain)
        if fill_width > 0:
            bar_color = (100, 200, 255) if selected_gain > 0.5 else (200, 150, 100)
            pygame.draw.rect(self.screen, bar_color, 
                           (bar_x, bar_y, fill_width, bar_height))
        # Border
        pygame.draw.rect(self.screen, (80, 82, 86), 
                        (bar_x, bar_y, bar_width, bar_height), 1)
        
        # Left/Right Audio Level Visualization
        self._render_left_right_levels(panel_x, panel_y, panel_width, audio_sources, 
                                       listener_pos, listener_yaw, forward)
        
    def _project_3d_to_2d(self, point_3d: np.ndarray, camera_pos: np.ndarray, 
                         camera_yaw: float, fov: float = 70.0, 
                         target_pos: Optional[np.ndarray] = None) -> Optional[tuple[int, int, float]]:
        """
        Project a 3D point to 2D screen coordinates using perspective projection.
        
        Args:
            point_3d: 3D point [x, y, z]
            camera_pos: Camera position [x, y, z]
            camera_yaw: Camera yaw in degrees
            fov: Field of view in degrees
            target_pos: Optional target position to look at (for pitch calculation)
            
        Returns:
            Tuple of (screen_x, screen_y, depth) or None if behind camera
        """
        # Transform point to camera space
        relative = point_3d - camera_pos
        
        # Rotate by camera yaw
        yaw_rad = math.radians(camera_yaw)
        cos_yaw = math.cos(yaw_rad)
        sin_yaw = math.sin(yaw_rad)
        
        # Camera space: x = right, z = forward, y = up
        cam_x = relative[0] * cos_yaw - relative[2] * sin_yaw
        cam_z = relative[0] * sin_yaw + relative[2] * cos_yaw
        cam_y = relative[1]
        
        # Camera pitch (vertical angle) - set to 0 degrees (horizontal)
        # No pitch rotation - camera looks straight ahead horizontally
        pitch = 60.0  # 0 degrees - horizontal view
        
        # Behind camera?
        if cam_z <= 0.1:
            return None
        
        # Perspective projection
        fov_rad = math.radians(fov)
        focal_length = 1.0 / math.tan(fov_rad / 2.0)
        
        # Project to normalized device coordinates
        ndc_x = (cam_x / cam_z) * focal_length
        ndc_y = -(cam_y / cam_z) * focal_length  # Negative Y because screen Y is down
        
        # Convert to screen coordinates
        game_area_width = 800
        screen_width = game_area_width
        screen_height = 600
        
        screen_x = int(screen_width / 2 + ndc_x * screen_width / 2)
        screen_y = int(screen_height / 2 + ndc_y * screen_width / 2)  # Use width for aspect
        
        return (screen_x, screen_y, cam_z)
    
    def _render_dropdowns_at_top(self) -> None:
        """Render the audio device and speaker dropdowns at the top of the game area."""
        # Audio device dropdown (left side, top of game area)
        audio_device_dropdown_x = 10
        audio_device_dropdown_y = 10
        audio_device_dropdown_width = 160
        audio_device_dropdown_height = 30
        
        # Speaker dropdown (right side, next to audio device dropdown, top of game area)
        dropdown_x = 180  # Positioned next to audio device dropdown
        dropdown_y = 10   # Same Y position as audio device dropdown
        dropdown_width = 160
        dropdown_height = 30
        
        # Draw semi-transparent background for dropdown area to make them stand out
        # This ensures they're visible over the 3D scene
        dropdown_area_height = 50  # Height for labels + dropdowns
        dropdown_area_width = dropdown_x + dropdown_width + 10  # Width covering both dropdowns
        background_surface = pygame.Surface((dropdown_area_width, dropdown_area_height))
        background_surface.set_alpha(230)  # Semi-transparent
        background_surface.fill((20, 22, 26))  # Dark background
        self.screen.blit(background_surface, (0, 0))
        
        # Audio device label
        device_label = self.font_small.render("Audio Output:", True, (180, 180, 190))
        self.screen.blit(device_label, (audio_device_dropdown_x, audio_device_dropdown_y - 18))
        
        # Audio device dropdown button
        pygame.draw.rect(self.screen, (40, 44, 48), 
                        (audio_device_dropdown_x, audio_device_dropdown_y, audio_device_dropdown_width, audio_device_dropdown_height))
        pygame.draw.rect(self.screen, (80, 82, 86), 
                        (audio_device_dropdown_x, audio_device_dropdown_y, audio_device_dropdown_width, audio_device_dropdown_height), 1)
        
        selected_device = self.audio_devices[self.selected_audio_device_idx] if self.audio_devices else None
        device_name = selected_device['name'] if selected_device else "No devices"
        # Truncate long device names
        if len(device_name) > 20:
            device_name = device_name[:17] + "..."
        device_text = self.font_small.render(device_name, True, (220, 220, 230))
        self.screen.blit(device_text, (audio_device_dropdown_x + 5, audio_device_dropdown_y + 8))
        
        # Audio device dropdown arrow
        arrow_x = audio_device_dropdown_x + audio_device_dropdown_width - 20
        arrow_y = audio_device_dropdown_y + 15
        pygame.draw.polygon(self.screen, (180, 180, 190), 
                           [(arrow_x, arrow_y), (arrow_x + 10, arrow_y), (arrow_x + 5, arrow_y + 5)])
        
        # Audio device dropdown list
        if self.audio_device_dropdown_open and self.audio_devices:
            list_y = audio_device_dropdown_y + audio_device_dropdown_height + 2
            for i, device in enumerate(self.audio_devices):
                item_height = 25
                color = (50, 52, 56) if i == self.selected_audio_device_idx else (40, 42, 46)
                pygame.draw.rect(self.screen, color, 
                               (audio_device_dropdown_x, list_y, audio_device_dropdown_width, item_height))
                
                # Truncate device name for display
                display_name = device['name']
                if len(display_name) > 20:
                    display_name = display_name[:17] + "..."
                item_text = self.font_small.render(display_name, True, (220, 220, 230))
                self.screen.blit(item_text, (audio_device_dropdown_x + 5, list_y + 5))
                list_y += item_height
        
        # Speaker label
        speaker_label = self.font_small.render("Monitor Speaker:", True, (180, 180, 190))
        self.screen.blit(speaker_label, (dropdown_x, dropdown_y - 18))
        
        # Dropdown button
        pygame.draw.rect(self.screen, (40, 44, 48), 
                        (dropdown_x, dropdown_y, dropdown_width, dropdown_height))
        pygame.draw.rect(self.screen, (80, 82, 86), 
                        (dropdown_x, dropdown_y, dropdown_width, dropdown_height), 1)
        
        selected_name = self.speaker_names[self.selected_speaker_idx] if self.speaker_names else "None"
        # Truncate long names
        if len(selected_name) > 20:
            selected_name = selected_name[:17] + "..."
        name_text = self.font_small.render(selected_name, True, (220, 220, 230))
        self.screen.blit(name_text, (dropdown_x + 5, dropdown_y + 8))
        
        # Dropdown arrow
        arrow_x = dropdown_x + dropdown_width - 20
        arrow_y = dropdown_y + 15
        pygame.draw.polygon(self.screen, (180, 180, 190), 
                           [(arrow_x, arrow_y), (arrow_x + 10, arrow_y), (arrow_x + 5, arrow_y + 5)])
        
        # Dropdown list
        if self.dropdown_open and self.speaker_names:
            list_y = dropdown_y + dropdown_height + 2
            for i, name in enumerate(self.speaker_names):
                item_height = 25
                color = (50, 52, 56) if i == self.selected_speaker_idx else (40, 42, 46)
                pygame.draw.rect(self.screen, color, 
                               (dropdown_x, list_y, dropdown_width, item_height))
                
                # Truncate name for display
                display_name = name
                if len(display_name) > 20:
                    display_name = display_name[:17] + "..."
                item_text = self.font_small.render(display_name, True, (220, 220, 230))
                self.screen.blit(item_text, (dropdown_x + 5, list_y + 5))
                list_y += item_height
    
    def _calculate_left_right_levels(self, audio_sources: list, 
                                     listener_pos: np.ndarray, 
                                     listener_yaw: float,
                                     forward: np.ndarray) -> tuple[float, float]:
        """
        Calculate expected left/right audio levels from all sources.
        
        This simulates how OpenAL's HRTF would pan sounds based on source positions.
        Sources on the left pan to left ear, sources on the right pan to right ear.
        
        Args:
            audio_sources: List of AudioSource objects
            listener_pos: Listener position [x, y, z]
            listener_yaw: Listener yaw in degrees
            forward: Forward direction vector
            
        Returns:
            Tuple of (left_level, right_level) in range [0.0, 1.0]
        """
        if not audio_sources:
            return (0.0, 0.0)
        
        from mix.spatial import calculate_spatial_params
        
        total_left = 0.0
        total_right = 0.0
        
        for source in audio_sources:
            # Calculate spatial parameters for this source
            spatial = calculate_spatial_params(
                source.position,
                listener_pos,
                listener_yaw
            )
            
            azimuth_deg = spatial['azimuth']
            azimuth_rad = math.radians(azimuth_deg)
            
            # Calculate panning based on azimuth
            # -90° (left) = full left, 0° (front) = center, +90° (right) = full right
            # Use cosine panning law for smooth transition
            # Normalize azimuth to [-90, 90] for panning calculation
            normalized_azimuth = max(-90.0, min(90.0, azimuth_deg))
            pan_rad = math.radians(normalized_azimuth)
            
            # Cosine panning: map azimuth from [-90°, +90°] to [0, 1] where 0 = left, 1 = right
            # Then apply cosine panning: left = cos(pan * π/2), right = sin(pan * π/2)
            pan_normalized = (normalized_azimuth + 90.0) / 180.0  # Map to [0, 1]
            pan_rad_normalized = pan_normalized * math.pi / 2  # Map to [0, π/2]
            
            # Cosine panning: left = cos(pan), right = sin(pan)
            # This gives: -90° (left) = (1, 0), 0° (center) = (0.707, 0.707), +90° (right) = (0, 1)
            left_gain = math.cos(pan_rad_normalized)
            right_gain = math.sin(pan_rad_normalized)
            
            # Normalize to ensure total power (constant power panning)
            pan_norm = math.sqrt(left_gain**2 + right_gain**2)
            if pan_norm > 0:
                left_gain /= pan_norm
                right_gain /= pan_norm
            
            # Clamp to [0, 1]
            left_gain = max(0.0, min(1.0, left_gain))
            right_gain = max(0.0, min(1.0, right_gain))
            
            # Weight by source gain (current gain, which includes distance attenuation)
            source_gain = source.current_gain
            
            # Accumulate weighted levels
            total_left += left_gain * source_gain
            total_right += right_gain * source_gain
        
        # Normalize to [0, 1] range (clamp to prevent clipping visualization)
        max_level = max(total_left, total_right, 1.0)
        left_level = min(1.0, total_left / max_level) if max_level > 0 else 0.0
        right_level = min(1.0, total_right / max_level) if max_level > 0 else 0.0
        
        return (left_level, right_level)
    
    def _render_left_right_levels(self, panel_x: int, panel_y: int, panel_width: int,
                                  audio_sources: Optional[list],
                                  listener_pos: np.ndarray,
                                  listener_yaw: float,
                                  forward: np.ndarray) -> None:
        """
        Render left/right audio level meters.
        
        Args:
            panel_x, panel_y: Panel position
            panel_width: Panel width
            audio_sources: List of AudioSource objects
            listener_pos: Listener position
            listener_yaw: Listener yaw in degrees
            forward: Forward direction vector
        """
        if not audio_sources:
            return
        
        # Calculate left/right levels
        left_level, right_level = self._calculate_left_right_levels(
            audio_sources, listener_pos, listener_yaw, forward
        )
        
        # Position below gain bar
        meters_y = panel_y + 500
        meters_width = panel_width - 40
        meters_height = 60
        meters_spacing = 10
        
        # Label
        label_text = self.font_small.render("Audio Output Levels", True, (220, 220, 230))
        self.screen.blit(label_text, (panel_x + 10, meters_y))
        
        # Left meter
        left_meter_x = panel_x + 10
        left_meter_y = meters_y + 25
        left_meter_width = (meters_width - meters_spacing) // 2
        left_meter_height = 25
        
        # Left meter background
        pygame.draw.rect(self.screen, (30, 30, 35), 
                        (left_meter_x, left_meter_y, left_meter_width, left_meter_height))
        
        # Left meter fill
        left_fill_width = int(left_meter_width * left_level)
        if left_fill_width > 0:
            # Color gradient: green at low, yellow at mid, red at high
            if left_level < 0.5:
                left_color = (0, int(255 * left_level * 2), 0)  # Green
            elif left_level < 0.8:
                left_color = (255, 255, 0)  # Yellow
            else:
                left_color = (255, int(255 * (1.0 - (left_level - 0.8) / 0.2)), 0)  # Yellow to red
            pygame.draw.rect(self.screen, left_color, 
                           (left_meter_x, left_meter_y, left_fill_width, left_meter_height))
        
        # Left meter border
        pygame.draw.rect(self.screen, (80, 82, 86), 
                        (left_meter_x, left_meter_y, left_meter_width, left_meter_height), 1)
        
        # Left label
        left_label = self.font_small.render("L", True, (180, 180, 190))
        self.screen.blit(left_label, (left_meter_x + 5, left_meter_y + 5))
        
        # Left level text
        left_level_text = f"{left_level * 100:.0f}%"
        left_level_surf = self.font_small.render(left_level_text, True, (220, 220, 230))
        self.screen.blit(left_level_surf, (left_meter_x + left_meter_width - 40, left_meter_y + 5))
        
        # Right meter
        right_meter_x = left_meter_x + left_meter_width + meters_spacing
        right_meter_y = left_meter_y
        right_meter_width = (meters_width - meters_spacing) // 2
        right_meter_height = left_meter_height
        
        # Right meter background
        pygame.draw.rect(self.screen, (30, 30, 35), 
                        (right_meter_x, right_meter_y, right_meter_width, right_meter_height))
        
        # Right meter fill
        right_fill_width = int(right_meter_width * right_level)
        if right_fill_width > 0:
            # Color gradient: green at low, yellow at mid, red at high
            if right_level < 0.5:
                right_color = (0, int(255 * right_level * 2), 0)  # Green
            elif right_level < 0.8:
                right_color = (255, 255, 0)  # Yellow
            else:
                right_color = (255, int(255 * (1.0 - (right_level - 0.8) / 0.2)), 0)  # Yellow to red
            pygame.draw.rect(self.screen, right_color, 
                           (right_meter_x, right_meter_y, right_fill_width, right_meter_height))
        
        # Right meter border
        pygame.draw.rect(self.screen, (80, 82, 86), 
                        (right_meter_x, right_meter_y, right_meter_width, right_meter_height), 1)
        
        # Right label
        right_label = self.font_small.render("R", True, (180, 180, 190))
        self.screen.blit(right_label, (right_meter_x + 5, right_meter_y + 5))
        
        # Right level text
        right_level_text = f"{right_level * 100:.0f}%"
        right_level_surf = self.font_small.render(right_level_text, True, (220, 220, 230))
        self.screen.blit(right_level_surf, (right_meter_x + right_meter_width - 40, right_meter_y + 5))
    
    def _render_3d_scene(self, listener_pos: np.ndarray, listener_yaw: float,
                        speakers: list, forward: np.ndarray) -> None:
        """Render 3D scene from first-person perspective."""
        game_area_width = 800
        screen_height = 600
        
        # Camera position (third-person view from slightly above)
        # Position camera behind and above the player, looking forward
        camera_distance_back = 3.5  # Distance behind player
        camera_height = 4.0  # Height above ground (1 meter)
        
        # Camera position: behind player, elevated
        camera_offset_back = forward * -camera_distance_back
        camera_pos = listener_pos + camera_offset_back + np.array([0.0, camera_height, 0.0], dtype=np.float32)
        
        # Camera looks forward (same yaw as player) - horizontal (0 degrees pitch)
        camera_yaw = listener_yaw
        
        # Calculate horizon position based on camera height (1 meter)
        # With 0 degree pitch, horizon should be at eye level
        # Project a point far ahead at ground level to find horizon
        horizon_point_3d = camera_pos + forward * 20.0
        horizon_point_3d[1] = 0.0  # Ground level
        horizon_2d = self._project_3d_to_2d(horizon_point_3d, camera_pos, camera_yaw)
        
        if horizon_2d:
            horizon_y = horizon_2d[1]
        else:
            # Default to middle of screen for horizontal view at 1m height
            horizon_y = screen_height * 0.5
        
        # Reserve top area for dropdowns (50 pixels from top)
        dropdown_area_height = 50
        
        # Draw sky (everything above horizon) - clipped to game area, but skip dropdown area
        sky_color = (135, 206, 235)
        # Draw sky in two parts: below dropdown area and above
        if int(horizon_y) > dropdown_area_height:
            pygame.draw.rect(self.screen, sky_color, (0, dropdown_area_height, game_area_width, int(horizon_y) - dropdown_area_height))
        
        # Draw ground plane with perspective - clipped to game area
        ground_color = (200, 200, 200)
        pygame.draw.rect(self.screen, ground_color, 
                        (0, int(horizon_y), game_area_width, screen_height - int(horizon_y)))
        
        # Draw ground grid with perspective
        # Lines going away from camera
        for z_dist in range(0, 100, 5):
            # Grid line extending left-right at distance z_dist
            left_3d = np.array([-50.0, 0.0, z_dist], dtype=np.float32)
            right_3d = np.array([50.0, 0.0, z_dist], dtype=np.float32)
            
            # No pitch - horizontal view
            left_2d = self._project_3d_to_2d(left_3d, camera_pos, camera_yaw)
            right_2d = self._project_3d_to_2d(right_3d, camera_pos, camera_yaw)
            
            if left_2d and right_2d:
                # Only draw if both points are in game area or line crosses boundary
                if left_2d[1] >= horizon_y and right_2d[1] >= horizon_y:
                    x1, y1 = left_2d[0], left_2d[1]
                    x2, y2 = right_2d[0], right_2d[1]
                    
                    # Only draw if line is at least partially visible in game area
                    # Check if line intersects with game area (x between 0 and game_area_width)
                    if not (x1 < 0 and x2 < 0) and not (x1 >= game_area_width and x2 >= game_area_width):
                        # Clip x coordinates to game area
                        if x1 < 0: x1 = 0
                        if x1 >= game_area_width: x1 = game_area_width - 1
                        if x2 < 0: x2 = 0
                        if x2 >= game_area_width: x2 = game_area_width - 1
                        
                        line_color = (180, 180, 180) if z_dist % 10 == 0 else (200, 200, 200)
                        pygame.draw.line(self.screen, line_color, (x1, y1), (x2, y2), 1)
        
        # Lines going left-right (perpendicular to camera)
        for x_pos in range(-50, 51, 5):
            # Grid line extending forward at x position
            near_3d = np.array([float(x_pos), 0.0, 0.5], dtype=np.float32)
            far_3d = np.array([float(x_pos), 0.0, 100.0], dtype=np.float32)
            
            # No pitch - horizontal view
            near_2d = self._project_3d_to_2d(near_3d, camera_pos, camera_yaw)
            far_2d = self._project_3d_to_2d(far_3d, camera_pos, camera_yaw)
            
            if near_2d and far_2d:
                x1, y1 = near_2d[0], near_2d[1]
                x2, y2 = far_2d[0], far_2d[1]
                
                # Draw grid lines on ground (only if visible in game area)
                if (near_2d[1] >= horizon_y or far_2d[1] >= horizon_y):
                    # Only draw if line is at least partially visible in game area
                    if not (x1 < 0 and x2 < 0) and not (x1 >= game_area_width and x2 >= game_area_width):
                        # Clip x coordinates to game area
                        if x1 < 0: x1 = 0
                        if x1 >= game_area_width: x1 = game_area_width - 1
                        if x2 < 0: x2 = 0
                        if x2 >= game_area_width: x2 = game_area_width - 1
                        
                        line_color = (180, 180, 180) if x_pos % 10 == 0 else (200, 200, 200)
                        pygame.draw.line(self.screen, line_color, (x1, y1), (x2, y2), 1)
        
        # Draw pillars (speakers) as 3D rectangles
        pillar_sorted = []
        for i, speaker in enumerate(speakers):
            pos = np.array(speaker.get('pos', [0, 0, 0]), dtype=np.float32)
            
            # Pillar dimensions
            pillar_width = 0.5
            pillar_height = 3.0
            pillar_bottom = pos[1]
            pillar_top = pos[1] + pillar_height
            
            # Pillar corners
            corners_3d = [
                np.array([pos[0] - pillar_width/2, pillar_bottom, pos[2] - pillar_width/2]),
                np.array([pos[0] + pillar_width/2, pillar_bottom, pos[2] - pillar_width/2]),
                np.array([pos[0] + pillar_width/2, pillar_bottom, pos[2] + pillar_width/2]),
                np.array([pos[0] - pillar_width/2, pillar_bottom, pos[2] + pillar_width/2]),
                np.array([pos[0] - pillar_width/2, pillar_top, pos[2] - pillar_width/2]),
                np.array([pos[0] + pillar_width/2, pillar_top, pos[2] - pillar_width/2]),
                np.array([pos[0] + pillar_width/2, pillar_top, pos[2] + pillar_width/2]),
                np.array([pos[0] - pillar_width/2, pillar_top, pos[2] + pillar_width/2]),
            ]
            
            # Project corners (no pitch - horizontal view)
            corners_2d = []
            center_depth = 0.0
            for corner in corners_3d:
                proj = self._project_3d_to_2d(corner, camera_pos, camera_yaw)
                if proj:
                    corners_2d.append(proj)
                    center_depth += proj[2]
            
            if len(corners_2d) == 8:
                center_depth /= 8
                pillar_sorted.append((i, corners_2d, center_depth, speaker))
        
        # Sort pillars by depth (back to front)
        pillar_sorted.sort(key=lambda x: x[2], reverse=True)
        
        # Draw pillars (back to front)
        for i, corners_2d, depth, speaker in pillar_sorted:
            color = (100, 180, 255) if i == self.selected_speaker_idx else (70, 140, 255)
            
            # Check if pillar is visible (at least partially in game area)
            # Check if any corner is in bounds, or if pillar spans across the boundary
            x_coords = [c[0] for c in corners_2d]
            y_coords = [c[1] for c in corners_2d]
            min_x, max_x = min(x_coords), max(x_coords)
            min_y, max_y = min(y_coords), max(y_coords)
            
            # Skip if pillar is entirely outside game area
            if max_x < 0 or min_x >= game_area_width or max_y < 0 or min_y >= screen_height:
                continue
            
            # Clip corners to game area for drawing
            def clip_corner(c):
                x, y = int(c[0]), int(c[1])
                x = max(0, min(x, game_area_width - 1))
                y = max(0, min(y, screen_height - 1))
                return (x, y)
            
            # Draw pillar faces (clipped)
            # Bottom face
            bottom_face = [clip_corner(c) for c in [corners_2d[0], corners_2d[1], corners_2d[2], corners_2d[3]]]
            pygame.draw.polygon(self.screen, (color[0]//2, color[1]//2, color[2]//2), bottom_face)
            
            # Top face
            top_face = [clip_corner(c) for c in [corners_2d[4], corners_2d[5], corners_2d[6], corners_2d[7]]]
            pygame.draw.polygon(self.screen, color, top_face)
            
            # Side faces
            faces = [
                [corners_2d[0], corners_2d[1], corners_2d[5], corners_2d[4]],  # Front
                [corners_2d[2], corners_2d[3], corners_2d[7], corners_2d[6]],  # Back
                [corners_2d[1], corners_2d[2], corners_2d[6], corners_2d[5]],  # Right
                [corners_2d[3], corners_2d[0], corners_2d[4], corners_2d[7]],  # Left
            ]
            
            for face in faces:
                clipped_face = [clip_corner(c) for c in face]
                pygame.draw.polygon(self.screen, color, clipped_face)
                pygame.draw.lines(self.screen, (50, 50, 50), True, clipped_face, 1)
            
            # Draw speaker name label (only if in game area)
            top_center = corners_2d[4]
            if 'name' in speaker and 0 <= top_center[0] < game_area_width:
                name_surf = self.font_small.render(speaker['name'], True, (255, 255, 255))
                label_x = min(max(int(top_center[0]), 10), game_area_width - name_surf.get_width() - 10)
                label_y = max(int(top_center[1]) - 20, 0)
                self.screen.blit(name_surf, (label_x, label_y))
        
        # Draw player capsule (third-person view) - opaque
        player_pos_3d = listener_pos.copy()
        player_height = 1.8
        player_radius = 0.3
        
        # Capsule as a cylinder
        capsule_bottom = player_pos_3d[1]
        capsule_top = player_pos_3d[1] + player_height
        
        # Project capsule points with more segments for smooth appearance
        bottom_points_2d = []
        top_points_2d = []
        num_segments = 24  # More segments for smoother appearance
        for i in range(num_segments):
            angle = 2 * math.pi * i / num_segments
            x = player_pos_3d[0] + player_radius * math.cos(angle)
            z = player_pos_3d[2] + player_radius * math.sin(angle)
            
            # No pitch - horizontal view
            # Bottom circle
            bottom_3d = np.array([x, capsule_bottom, z])
            bottom_proj = self._project_3d_to_2d(bottom_3d, camera_pos, camera_yaw)
            if bottom_proj:
                bottom_points_2d.append((bottom_proj[0], bottom_proj[1]))
            
            # Top circle
            top_3d = np.array([x, capsule_top, z])
            top_proj = self._project_3d_to_2d(top_3d, camera_pos, camera_yaw)
            if top_proj:
                top_points_2d.append((top_proj[0], top_proj[1]))
        
        # Draw opaque capsule (filled) - clipped to game area
        if len(bottom_points_2d) >= 3 and len(top_points_2d) >= 3:
            # Check if player is visible (at least partially in game area)
            all_points = bottom_points_2d + top_points_2d
            x_coords = [p[0] for p in all_points]
            y_coords = [p[1] for p in all_points]
            min_x, max_x = min(x_coords), max(x_coords)
            min_y, max_y = min(y_coords), max(y_coords)
            
            # Skip if player is entirely outside game area
            if max_x < 0 or min_x >= game_area_width or max_y < 0 or min_y >= screen_height:
                pass  # Player not visible, skip
            else:
                # Clip points to game area
                def clip_point(p):
                    x, y = int(p[0]), int(p[1])
                    x = max(0, min(x, game_area_width - 1))
                    y = max(0, min(y, screen_height - 1))
                    return (x, y)
                
                bottom_clipped = [clip_point(p) for p in bottom_points_2d]
                top_clipped = [clip_point(p) for p in top_points_2d]
                
                # Draw bottom circle (filled)
                pygame.draw.polygon(self.screen, (220, 110, 110), bottom_clipped)
                pygame.draw.polygon(self.screen, (180, 90, 90), bottom_clipped, 1)  # Border
                
                # Draw top circle (filled, slightly brighter)
                pygame.draw.polygon(self.screen, (255, 120, 120), top_clipped)
                pygame.draw.polygon(self.screen, (200, 100, 100), top_clipped, 1)  # Border
                
                # Draw sides (filled quad strips)
                for i in range(len(bottom_clipped)):
                    next_i = (i + 1) % len(bottom_clipped)
                    if i < len(top_clipped) and next_i < len(top_clipped):
                        # Draw filled quad for side face
                        side_points = [
                            bottom_clipped[i],
                            top_clipped[i],
                            top_clipped[next_i],
                            bottom_clipped[next_i]
                        ]
                        # Slightly darker on one side for depth
                        side_color = (240, 115, 115) if i < len(bottom_clipped) // 2 else (255, 120, 120)
                        pygame.draw.polygon(self.screen, side_color, side_points)
                        pygame.draw.polygon(self.screen, (200, 100, 100), side_points, 1)  # Border
    
    def flip(self) -> None:
        """Flip the display buffer."""
        if not self.headless and self.screen is not None:
            pygame.display.flip()
            
    def cleanup(self) -> None:
        """Clean up UI resources."""
        if not self.headless:
            pygame.quit()
