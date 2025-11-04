#!/usr/bin/env python3
"""
Walk the Mix - Spatial Audio Game
Entry point for the application.
"""

import argparse
import os
import sys

# Set OpenAL library path for macOS (before importing OpenAL)
if sys.platform == 'darwin':
    openal_path = '/opt/homebrew/opt/openal-soft/lib'
    if os.path.exists(openal_path):
        os.environ.setdefault('DYLD_FALLBACK_LIBRARY_PATH', '')
        current_path = os.environ.get('DYLD_FALLBACK_LIBRARY_PATH', '')
        if openal_path not in current_path:
            os.environ['DYLD_FALLBACK_LIBRARY_PATH'] = f"{openal_path}:{current_path}"

import pygame
import numpy as np
from mix.audio import init_openal, cleanup_openal, AudioManager
from mix.scene import Scene
from mix.spatial import yaw_to_forward_right, DefaultDistanceModel
from mix.control import ControlHandler
from mix.ui import UI
from mix.render import render_offline_mix


def main():
    """Main entry point."""
    parser = argparse.ArgumentParser(
        description="Walk the Mix - Real-time 3D spatial audio mixing",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python walk_the_mix.py --scene scenes/scene.json
  python walk_the_mix.py --scene scenes/scene.json --no-ui
  python walk_the_mix.py --scene scenes/scene.json --render out_mix.wav
  python walk_the_mix.py --scene scenes/scene.json --render out_mix.wav --seconds 30
        """
    )
    parser.add_argument(
        "--scene",
        type=str,
        default="scenes/scene.json",
        help="Path to scene.json file (default: scenes/scene.json)"
    )
    parser.add_argument(
        "--no-ui",
        action="store_true",
        help="Run in headless mode (no visual display)"
    )
    parser.add_argument(
        "--render",
        type=str,
        metavar="OUTPUT",
        help="Render offline mix to WAV file instead of playing live"
    )
    parser.add_argument(
        "--seconds",
        type=float,
        metavar="DURATION",
        help="Duration for offline rendering (default: length of longest loop)"
    )
    
    args = parser.parse_args()
    
    # If rendering, do offline rendering and exit
    if args.render:
        try:
            render_offline_mix(
                args.scene,
                args.render,
                duration_seconds=args.seconds,
                distance_model=DefaultDistanceModel()
            )
            print("Rendering complete!")
            return 0
        except Exception as e:
            print(f"Error during rendering: {e}", file=sys.stderr)
            return 1
    
    # Load scene
    try:
        scene = Scene.load(args.scene)
    except FileNotFoundError as e:
        print(f"Error: {e}", file=sys.stderr)
        return 1
    except ValueError as e:
        print(f"Error loading scene: {e}", file=sys.stderr)
        return 1
    
    # Initialize OpenAL
    try:
        init_openal(scene.audio.hrtf)
    except Exception as e:
        print(f"Error initializing OpenAL: {e}", file=sys.stderr)
        return 1
    
    # Initialize pygame (for input even in headless mode)
    # IMPORTANT: Don't initialize pygame mixer - it conflicts with OpenAL
    pygame.init()
    # Disable pygame mixer to prevent conflicts with OpenAL
    if pygame.mixer.get_init() is not None:
        pygame.mixer.quit()
    
    # Initialize UI (wider to accommodate spatial panel)
    ui = UI(width=1200, height=600, headless=args.no_ui)
    
    # Initialize audio manager
    audio_manager = AudioManager(
        use_custom_distance=scene.audio.use_custom_distance,
        reference_distance=scene.audio.reference_distance,
        rolloff_factor=scene.audio.rolloff_factor,
        max_distance=scene.audio.max_distance
    )
    
    # Initialize player state (needed for initial listener position)
    player_pos = np.array(scene.listener.start_pos, dtype=np.float32)
    player_yaw = scene.listener.start_yaw_deg
    
    # Set initial listener position BEFORE loading sources
    # This ensures sources calculate correct initial gain
    from mix.spatial import yaw_to_forward_right
    forward, right = yaw_to_forward_right(player_yaw)
    audio_manager.update_listener(player_pos, player_yaw, forward)
    
    # Load audio sources
    scene_dir = os.path.dirname(os.path.abspath(args.scene))
    for speaker in scene.speakers:
        file_path = os.path.join(scene_dir, speaker.file)
        if not os.path.exists(file_path):
            # Try relative to current working directory
            file_path = speaker.file
            
        if not os.path.exists(file_path):
            print(f"Warning: Audio file not found: {speaker.file}", file=sys.stderr)
            continue
            
        try:
            audio_source = audio_manager.add_source(
                name=speaker.name,
                file_path=file_path,
                position=np.array(speaker.pos, dtype=np.float32),
                gain=speaker.gain,
                group=speaker.group
            )
            # Verify source is playing
            from openal.al import AL_PLAYING
            state = audio_source.source.get_state()
            if state == AL_PLAYING:
                print(f"✓ {speaker.name}: Playing successfully", file=sys.stderr)
            else:
                print(f"⚠ {speaker.name}: State is {state} (expected {AL_PLAYING})", file=sys.stderr)
        except Exception as e:
            print(f"Error loading audio for {speaker.name}: {e}", file=sys.stderr)
            import traceback
            traceback.print_exc()
            continue
    
    if len(audio_manager.sources) == 0:
        print("Error: No audio sources loaded", file=sys.stderr)
        cleanup_openal()
        ui.cleanup()
        return 1
    
    # Initialize distance model
    distance_model = DefaultDistanceModel()
    
    # IMPORTANT: Update source gains immediately after loading all sources
    # This ensures sources have correct gain values from the start
    audio_manager.update_source_gains(distance_model)
    
    # Initialize control handler
    controls = ControlHandler()
    
    # Player state already initialized above (before loading sources)
    
    # Clock for FPS
    clock = pygame.time.Clock()
    
    # Import spatial calculation function
    from mix.spatial import calculate_spatial_params
    
    # Main loop
    try:
        while not controls.should_quit():
            # Process events
            events = pygame.event.get()
            controls.process_events(events)
            for event in events:
                ui.handle_event(event)
            controls.update_keys()
            
            # Calculate movement and rotation
            forward, right = yaw_to_forward_right(player_yaw)
            move = controls.get_movement(forward, right, scene.controls.move_speed)
            player_yaw += controls.get_rotation(scene.controls.turn_deg)
            
            # Update player position
            player_pos += move
            
            # Update listener
            audio_manager.update_listener(player_pos, player_yaw, forward)
            
            # Update source gains based on distance
            audio_manager.update_source_gains(distance_model)
            
            # Calculate spatial parameters for selected speaker
            selected_speaker = None
            spatial_params = None
            selected_gain = 0.0
            
            if len(audio_manager.sources) > 0 and ui.selected_speaker_idx < len(audio_manager.sources):
                selected_speaker = audio_manager.sources[ui.selected_speaker_idx]
                spatial_params = calculate_spatial_params(
                    selected_speaker.position,
                    player_pos,
                    player_yaw
                )
                selected_gain = selected_speaker.gain
            
            # Render UI
            speaker_data = [{"name": s.name, "pos": s.position, "gain": s.gain} 
                          for s in audio_manager.sources]
            ui.render_frame(player_pos, player_yaw, speaker_data, forward,
                          spatial_params, selected_gain, audio_sources=audio_manager.sources)
            ui.flip()
            
            # Cap frame rate
            clock.tick(60)
            
    except KeyboardInterrupt:
        print("\nInterrupted by user")
    except Exception as e:
        print(f"Error during execution: {e}", file=sys.stderr)
        import traceback
        traceback.print_exc()
    finally:
        # Cleanup
        audio_manager.cleanup()
        cleanup_openal()
        ui.cleanup()
    
    return 0


if __name__ == "__main__":
    sys.exit(main())
