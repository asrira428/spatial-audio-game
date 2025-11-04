"""
Control module for keyboard and gamepad input handling.
"""

import pygame
from typing import Dict, Callable
import numpy as np


class ControlHandler:
    """Handles keyboard and gamepad input."""
    
    def __init__(self):
        self.keys_pressed = {}
        self.quit_requested = False
        
    def process_events(self, events=None) -> None:
        """
        Process pygame events (call once per frame).
        
        Args:
            events: Optional list of pygame events. If None, gets events from pygame.event.get()
        """
        if events is None:
            events = pygame.event.get()
            
        for event in events:
            if event.type == pygame.QUIT:
                self.quit_requested = True
            elif event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    self.quit_requested = True
                
    def update_keys(self) -> None:
        """Update current key states."""
        keys = pygame.key.get_pressed()
        self.keys_pressed = {
            'left': keys[pygame.K_LEFT] or keys[pygame.K_q],
            'right': keys[pygame.K_RIGHT] or keys[pygame.K_e],
            'up': keys[pygame.K_UP] or keys[pygame.K_w],
            'down': keys[pygame.K_DOWN] or keys[pygame.K_s],
            'a': keys[pygame.K_a],
            'd': keys[pygame.K_d],
        }
        
    def get_movement(self, forward: np.ndarray, right: np.ndarray, 
                    speed: float) -> np.ndarray:
        """
        Calculate movement vector based on current input.
        
        Args:
            forward: Forward direction vector
            right: Right direction vector
            speed: Movement speed
            
        Returns:
            Movement vector [x, y, z]
        """
        move = np.zeros(3, dtype=np.float32)
        
        if self.keys_pressed.get('up'):
            move += forward * speed
        if self.keys_pressed.get('down'):
            move -= forward * speed
        if self.keys_pressed.get('a'):
            move -= right * speed
        if self.keys_pressed.get('d'):
            move += right * speed
            
        return move
        
    def get_rotation(self, turn_speed_deg: float) -> float:
        """
        Calculate rotation delta based on current input.
        
        Args:
            turn_speed_deg: Rotation speed in degrees per frame
            
        Returns:
            Rotation delta in degrees (positive = right, negative = left)
        """
        delta = 0.0
        if self.keys_pressed.get('left'):
            delta -= turn_speed_deg
        if self.keys_pressed.get('right'):
            delta += turn_speed_deg
        return delta
        
    def should_quit(self) -> bool:
        """Check if quit was requested."""
        return self.quit_requested

