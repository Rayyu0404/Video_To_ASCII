#!/usr/bin/env python
# -*- coding: utf-8 -*-

import os
import sys
import time
import gzip
import json
import base64
import tempfile
import argparse
import ctypes

# winsound is Windows only
try:
    import winsound
except ImportError:
    winsound = None


def enable_virtual_terminal_processing():
    """
    Enable ANSI escape codes (Virtual Terminal Processing) in Windows Console.
    """
    if sys.platform != 'win32':
        # On non-Windows platforms, ANSI escape sequences are usually supported by default
        return True
    
    # GetStdHandle(-11) is STD_OUTPUT_HANDLE
    STD_OUTPUT_HANDLE = -11
    kernel32 = ctypes.windll.kernel32
    hOut = kernel32.GetStdHandle(STD_OUTPUT_HANDLE)
    if hOut == -1 or hOut is None:
        return False
    
    dwMode = ctypes.c_ulong()
    if not kernel32.GetConsoleMode(hOut, ctypes.byref(dwMode)):
        return False
    
    # ENABLE_VIRTUAL_TERMINAL_PROCESSING = 0x0004
    ENABLE_VIRTUAL_TERMINAL_PROCESSING = 0x0004
    dwMode.value |= ENABLE_VIRTUAL_TERMINAL_PROCESSING
    
    if not kernel32.SetConsoleMode(hOut, dwMode):
        return False
    return True


def render_frame(frame, width, height, mode):
    """
    Render a single frame of ASCII characters with ANSI colors based on the mode.
    """
    chars = frame.get("chars", "")
    colors_b64 = frame.get("colors", "")
    
    # Verify chars length
    expected_len = width * height
    if len(chars) < expected_len:
        # Pad with spaces if shorter
        chars = chars.ljust(expected_len)
    
    # Pre-decode colors if needed
    colors_bytes = None
    if colors_b64 and mode in ("color", "reverse_color", "matrix"):
        try:
            colors_bytes = base64.b64decode(colors_b64)
            expected_color_len = width * height * 3
            if len(colors_bytes) < expected_color_len:
                colors_bytes = colors_bytes + b'\x00' * (expected_color_len - len(colors_bytes))
        except Exception:
            pass

    # If color is expected but bytes decoding failed or is missing, fallback to grayscale modes
    if not colors_bytes and mode in ("color", "reverse_color", "matrix"):
        if mode == "reverse_color":
            mode = "reverse_grayscale"
        else:
            mode = "grayscale"

    parts = []
    
    # Move cursor to home (top-left)
    parts.append("\033[H")
    
    if mode == "grayscale":
        # Grayscale on Black: We just reset colors and print characters
        parts.append("\033[0m")
        for y in range(height):
            parts.append(chars[y * width : (y + 1) * width])
            parts.append("\n")
            
    elif mode == "reverse_grayscale":
        # Black on White background
        # \033[48;2;255;255;255m sets background to RGB(255, 255, 255)
        # \033[38;2;0;0;0m sets foreground to RGB(0, 0, 0)
        parts.append("\033[48;2;255;255;255m\033[38;2;0;0;0m")
        for y in range(height):
            parts.append(chars[y * width : (y + 1) * width])
            parts.append("\n")
        parts.append("\033[0m")
        
    elif mode == "color":
        # True Color on Black background
        # Set background to black and clear default colors
        parts.append("\033[48;2;0;0;0m")
        for y in range(height):
            for x in range(width):
                idx = y * width + x
                char = chars[idx]
                r = colors_bytes[idx * 3]
                g = colors_bytes[idx * 3 + 1]
                b = colors_bytes[idx * 3 + 2]
                parts.append(f"\033[38;2;{r};{g};{b}m{char}")
            parts.append("\n")
        parts.append("\033[0m")
        
    elif mode == "reverse_color":
        # True Color on White background
        parts.append("\033[48;2;255;255;255m")
        for y in range(height):
            for x in range(width):
                idx = y * width + x
                char = chars[idx]
                r = colors_bytes[idx * 3]
                g = colors_bytes[idx * 3 + 1]
                b = colors_bytes[idx * 3 + 2]
                parts.append(f"\033[38;2;{r};{g};{b}m{char}")
            parts.append("\n")
        parts.append("\033[0m")
        
    elif mode == "matrix":
        # Matrix Green on Black background
        # Calculate brightness from RGB to set green intensity
        parts.append("\033[48;2;0;0;0m")
        for y in range(height):
            for x in range(width):
                idx = y * width + x
                char = chars[idx]
                r = colors_bytes[idx * 3]
                g = colors_bytes[idx * 3 + 1]
                b = colors_bytes[idx * 3 + 2]
                # Standard YUV/grayscale formula
                intensity = int(0.299 * r + 0.587 * g + 0.114 * b)
                parts.append(f"\033[38;2;0;{intensity};0m{char}")
            parts.append("\n")
        parts.append("\033[0m")
        
    else:
        # Fallback
        parts.append("\033[0m")
        for y in range(height):
            parts.append(chars[y * width : (y + 1) * width])
            parts.append("\n")

    sys.stdout.write("".join(parts))
    sys.stdout.flush()


def play(file_path, mode_override=None):
    """
    Play the .vascii file in the terminal.
    """
    # 1. Enable console virtual terminal processing
    if not enable_virtual_terminal_processing():
        print("Warning: Could not enable Virtual Terminal Processing. Colors may not render correctly.", file=sys.stderr)

    # 2. Parse .vascii file
    if not os.path.exists(file_path):
        print(f"Error: File '{file_path}' does not exist.", file=sys.stderr)
        return False
        
    try:
        with gzip.open(file_path, 'rt', encoding='utf-8') as f:
            data = json.load(f)
    except Exception as e:
        print(f"Error: Failed to parse .vascii file. {e}", file=sys.stderr)
        return False

    metadata = data.get("metadata", {})
    width = metadata.get("width", 80)
    height = metadata.get("height", 25)
    fps = metadata.get("fps", 30.0)
    total_frames = metadata.get("total_frames", len(data.get("frames", [])))
    frames = data.get("frames", [])

    if not frames:
        print("Error: No frames found in the file.", file=sys.stderr)
        return False

    # Resize console window to fit the ASCII video layout (add 2 rows for scroll margin)
    if sys.platform == 'win32':
        os.system(f"mode con: cols={width} lines={height + 2}")
    else:
        sys.stdout.write(f"\033[8;{height + 2};{width}t")
        sys.stdout.flush()

    # Initial screen setup (clear screen and move cursor to top-left)
    sys.stdout.write("\033[2J\033[H")
    sys.stdout.flush()

    # Determine mode: command line override or fallback to default color
    mode = mode_override if mode_override else "color"
    # Map friendly mode names to internal names
    mode_map = {
        "grayscale": "grayscale",
        "grayscale_on_black": "grayscale",
        "color": "color",
        "true_color": "color",
        "true_color_on_black": "color",
        "inverted_grayscale_on_black": "grayscale",
        "inverted_color_on_black": "color",
        "reverse_grayscale": "reverse_grayscale",
        "black_on_white": "reverse_grayscale",
        "reverse_color": "reverse_color",
        "true_color_on_white": "reverse_color",
        "color_on_white": "reverse_color",
        "matrix": "matrix",
        "matrix_green": "matrix",
    }
    mode = mode_map.get(mode.lower(), "color")

    # 3. Audio extraction & playing
    audio_b64 = data.get("audio")
    temp_wav_path = None
    
    if audio_b64 and winsound is not None:
        try:
            audio_bytes = base64.b64decode(audio_b64)
            fd, temp_wav_path = tempfile.mkstemp(suffix=".wav")
            with os.fdopen(fd, 'wb') as tmp_f:
                tmp_f.write(audio_bytes)
        except Exception as e:
            print(f"Warning: Failed to extract audio. {e}", file=sys.stderr)
            if temp_wav_path and os.path.exists(temp_wav_path):
                try:
                    os.remove(temp_wav_path)
                except Exception:
                    pass
                temp_wav_path = None

    try:
        # Start playing audio asynchronously
        if temp_wav_path and winsound is not None:
            winsound.PlaySound(temp_wav_path, winsound.SND_ASYNC | winsound.SND_FILENAME)
        
        # Keep track of start time
        start_time = time.time()
        last_rendered_index = -1
        
        # Hide cursor and disable line wrap (\033[7l)
        sys.stdout.write("\033[?25l\033[7l")
        sys.stdout.flush()
        
        while True:
            elapsed = time.time() - start_time
            index = int(elapsed * fps)
            
            if index >= total_frames:
                break
                
            if index > last_rendered_index:
                # Render the current frame
                render_frame(frames[index], width, height, mode)
                last_rendered_index = index
            else:
                # Sleep a tiny bit to avoid hogging CPU
                time.sleep(0.001)
                
    except KeyboardInterrupt:
        # Catches Ctrl+C cleanly
        pass
    finally:
        # Show cursor again, enable line wrap (\033[7h) and reset color
        sys.stdout.write("\033[?25h\033[7h\033[0m")
        sys.stdout.flush()
        
        # Stop sound
        if winsound is not None:
            try:
                winsound.PlaySound(None, 0)
            except Exception:
                pass
                
        # Clean up temporary file
        if temp_wav_path and os.path.exists(temp_wav_path):
            for i in range(5):
                try:
                    os.remove(temp_wav_path)
                    break
                except Exception as e:
                    if i == 4:
                        print(f"Warning: Failed to clean up temp file {temp_wav_path}. {e}", file=sys.stderr)
                    else:
                        time.sleep(0.1)

    return True


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Play .vascii files in Windows CMD")
    parser.add_argument("--file", required=True, help="Path to the .vascii file")
    parser.add_argument("--mode", default="color", help="Color mode: grayscale, color, reverse_grayscale, reverse_color, matrix")
    
    args = parser.parse_args()
    play(args.file, args.mode)
