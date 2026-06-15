#!/usr/bin/env python
# -*- coding: utf-8 -*-

import unittest
from unittest.mock import patch, MagicMock
import os
import sys
import gzip
import json
import base64
import tempfile
import time

# Add parent directory to sys.path to import play_in_cmd
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
import play_in_cmd

class TestCMDPlayer(unittest.TestCase):
    def setUp(self):
        # Create a temporary WAV file to base64 encode
        import wave
        self.temp_wav_fd, self.temp_wav_path = tempfile.mkstemp(suffix=".wav")
        with wave.open(self.temp_wav_path, 'wb') as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(16000)
            # 160 frames of silent samples
            w.writeframes(b'\x00\x00' * 160)
            
        with open(self.temp_wav_path, 'rb') as f:
            wav_bytes = f.read()
        
        self.audio_b64 = base64.b64encode(wav_bytes).decode('utf-8')
        
        # Clean up temporary wav file
        os.close(self.temp_wav_fd)
        if os.path.exists(self.temp_wav_path):
            os.remove(self.temp_wav_path)
            
        # Generate color bytes (10 * 5 * 3 = 150 bytes)
        color_bytes = bytes([255, 0, 0] * 50)  # Pure red
        color_b64 = base64.b64encode(color_bytes).decode('utf-8')
        
        self.test_data = {
            "version": "1.0",
            "metadata": {
                "title": "Test Video",
                "width": 10,
                "height": 5,
                "fps": 10.0,
                "total_frames": 3
            },
            "audio": self.audio_b64,
            "frames": [
                {"chars": "A" * 50, "colors": color_b64},
                {"chars": "B" * 50, "colors": color_b64},
                {"chars": "C" * 50, "colors": color_b64}
            ]
        }
        
        # Write gzip file
        self.vascii_fd, self.vascii_path = tempfile.mkstemp(suffix=".vascii")
        with os.fdopen(self.vascii_fd, 'wb') as f:
            with gzip.open(f, 'wt', encoding='utf-8') as gz:
                json.dump(self.test_data, gz)
                
    def tearDown(self):
        if os.path.exists(self.vascii_path):
            try:
                os.remove(self.vascii_path)
            except Exception:
                pass

    @patch('play_in_cmd.ctypes')
    def test_enable_virtual_terminal_processing(self, mock_ctypes):
        if sys.platform == 'win32':
            # Setup ctypes mocks
            mock_kernel32 = MagicMock()
            mock_ctypes.windll.kernel32 = mock_kernel32
            mock_kernel32.GetStdHandle.return_value = 123
            mock_kernel32.GetConsoleMode.return_value = 1
            mock_kernel32.SetConsoleMode.return_value = 1
            
            res = play_in_cmd.enable_virtual_terminal_processing()
            self.assertTrue(res)
            mock_kernel32.GetStdHandle.assert_called_with(-11)
            mock_kernel32.SetConsoleMode.assert_called()
        else:
            # Non-windows should simply return True
            res = play_in_cmd.enable_virtual_terminal_processing()
            self.assertTrue(res)

    @patch('sys.stdout.write')
    def test_render_frame_grayscale(self, mock_stdout_write):
        frame = self.test_data["frames"][0]
        play_in_cmd.render_frame(frame, 10, 5, "grayscale")
        written_str = "".join(call.args[0] for call in mock_stdout_write.call_args_list)
        self.assertIn("\033[H", written_str)
        self.assertIn("A" * 10, written_str)

    @patch('sys.stdout.write')
    def test_render_frame_color(self, mock_stdout_write):
        frame = self.test_data["frames"][0]
        play_in_cmd.render_frame(frame, 10, 5, "color")
        written_str = "".join(call.args[0] for call in mock_stdout_write.call_args_list)
        self.assertIn("\033[38;2;255;0;0mA", written_str)

    @patch('sys.stdout.write')
    def test_render_frame_matrix(self, mock_stdout_write):
        frame = self.test_data["frames"][0]
        play_in_cmd.render_frame(frame, 10, 5, "matrix")
        written_str = "".join(call.args[0] for call in mock_stdout_write.call_args_list)
        # Intensity for Pure Red (255, 0, 0) = 0.299 * 255 = 76
        self.assertIn("\033[38;2;0;76;0mA", written_str)

    @patch('play_in_cmd.winsound')
    @patch('sys.stdout.write')
    def test_play_success(self, mock_stdout_write, mock_winsound):
        # We need to ensure that play function terminates nicely.
        # It has 3 frames at 10 FPS, so duration is ~0.3s
        start = time.time()
        res = play_in_cmd.play(self.vascii_path, "color")
        end = time.time()
        
        self.assertTrue(res)
        # Check if winsound is called (if present in module)
        if mock_winsound is not None:
            mock_winsound.PlaySound.assert_called()
        
        # Duration should be at least ~0.2 seconds since it plays 3 frames (0, 1, 2)
        self.assertGreaterEqual(end - start, 0.2)

    @patch('play_in_cmd.winsound')
    @patch('sys.stdout.write')
    def test_play_ctrl_c(self, mock_stdout_write, mock_winsound):
        # Simulate KeyboardInterrupt on the first frame rendering
        with patch('play_in_cmd.render_frame') as mock_render:
            mock_render.side_effect = KeyboardInterrupt()
            
            res = play_in_cmd.play(self.vascii_path, "color")
            self.assertTrue(res)
            
            # winsound.PlaySound(None, 0) should be called for cleanup
            if mock_winsound is not None:
                mock_winsound.PlaySound.assert_any_call(None, 0)


if __name__ == '__main__':
    unittest.main()
