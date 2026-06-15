import os
import time
import json
import gzip
import shutil
import tempfile
import unittest
from unittest.mock import patch, MagicMock
import cv2
import numpy as np
import pytest
from fastapi.testclient import TestClient

# Import app from workspace root
import sys
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
from app import app, tasks, get_ffmpeg_path

# Helper to create a dummy video file
def create_dummy_video(path, duration_sec=1, fps=10, width=160, height=120):
    fourcc = cv2.VideoWriter_fourcc(*'mp4v')
    out = cv2.VideoWriter(path, fourcc, fps, (width, height))
    for i in range(duration_sec * fps):
        # Create black frame with a moving white rectangle
        img = np.zeros((height, width, 3), dtype=np.uint8)
        x = (i * 10) % (width - 30)
        y = (i * 8) % (height - 30)
        cv2.rectangle(img, (x, y), (x + 30, y + 30), (255, 255, 255), -1)
        out.write(img)
    out.release()

class TestBackendAPI(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app)
        self.test_dir = tempfile.mkdtemp()
        
    def tearDown(self):
        shutil.rmtree(self.test_dir)
        # Clean up output task files
        for task_id, task in list(tasks.items()):
            file_path = task.get("file_path")
            if file_path and os.path.exists(file_path):
                try:
                    os.remove(file_path)
                except Exception:
                    pass
        tasks.clear()

    @patch("yt_dlp.YoutubeDL")
    def test_analyze_youtube(self, mock_ytdl):
        # Setup mock info
        mock_instance = MagicMock()
        mock_instance.extract_info.return_value = {
            "title": "Mocked Video Title",
            "duration": 60,
            "thumbnail": "https://example.com/thumb.jpg",
            "formats": [
                {"format_id": "18", "width": 640, "height": 360, "format_note": "360p", "ext": "mp4", "vcodec": "h264"},
                {"format_id": "22", "width": 1280, "height": 720, "format_note": "720p", "ext": "mp4", "vcodec": "h264"},
                {"format_id": "140", "vcodec": "none", "ext": "m4a"} # Audio only
            ]
        }
        mock_ytdl.return_value.__enter__.return_value = mock_instance

        # Test request
        response = self.client.post("/api/analyze-youtube", json={"url": "https://www.youtube.com/watch?v=5IxTqipmnOE"})
        
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["title"], "Mocked Video Title")
        self.assertEqual(data["duration"], 60)
        self.assertEqual(data["thumbnail"], "https://example.com/thumb.jpg")
        
        # Check that we only kept formats that contain video stream
        formats = data["formats"]
        self.assertEqual(len(formats), 2)
        self.assertEqual(formats[0]["format_id"], "18")
        self.assertEqual(formats[0]["resolution"], "640x360")
        self.assertEqual(formats[1]["format_id"], "22")
        self.assertEqual(formats[1]["resolution"], "1280x720")

    def test_convert_local_video_grayscale(self):
        # 1. Create a dummy video file
        video_name = "test_video.mp4"
        video_path = os.path.join(self.test_dir, video_name)
        create_dummy_video(video_path, duration_sec=1, fps=10, width=160, height=120)
        
        # 2. Trigger conversion via API
        with open(video_path, "rb") as vf:
            response = self.client.post(
                "/api/convert",
                files={"file": (video_name, vf, "video/mp4")},
                data={
                    "width": 40,
                    "chars": "@%#*+=-:. ",
                    "color_mode": "grayscale_on_black",
                    "sobel_enabled": "false",
                    "fps_limit": 5
                }
            )
            
        self.assertEqual(response.status_code, 200)
        task_id = response.json()["task_id"]
        self.assertIsNotNone(task_id)
        
        # 3. Poll status until completed
        completed = False
        for _ in range(30): # Wait up to 3 seconds
            status_resp = self.client.get(f"/api/status/{task_id}")
            self.assertEqual(status_resp.status_code, 200)
            status_data = status_resp.json()
            if status_data["status"] == "completed":
                completed = True
                break
            elif status_data["status"] == "failed":
                self.fail(f"Task failed with error: {status_data.get('error')}")
            time.sleep(0.1)
            
        self.assertTrue(completed, "Conversion task did not complete in time")
        
        # 4. Test download endpoint
        dl_resp = self.client.get(f"/api/download/{task_id}")
        self.assertEqual(dl_resp.status_code, 200)
        
        # Decompress gzip and parse JSON
        content_gzipped = dl_resp.content
        content_json = gzip.decompress(content_gzipped).decode('utf-8')
        vascii_data = json.loads(content_json)
        
        # Verify structure
        self.assertEqual(vascii_data["version"], "1.0")
        self.assertIn("metadata", vascii_data)
        self.assertIn("audio", vascii_data)
        self.assertIn("frames", vascii_data)
        
        meta = vascii_data["metadata"]
        self.assertEqual(meta["width"], 40)
        # Height is aspect ratio corrected: 40 * (120/160) * 0.55 = 40 * 0.75 * 0.55 = 16.5 -> 16
        self.assertEqual(meta["height"], 16)
        self.assertEqual(meta["fps"], 5)
        
        frames = vascii_data["frames"]
        self.assertTrue(len(frames) > 0)
        for frame in frames:
            self.assertIn("chars", frame)
            self.assertIn("colors", frame)
            self.assertEqual(len(frame["chars"]), 40 * 16)

    def test_convert_local_video_sobel_color(self):
        # Similar to above, but testing color mode and Sobel filter enabled
        video_name = "test_video_sobel.mp4"
        video_path = os.path.join(self.test_dir, video_name)
        create_dummy_video(video_path, duration_sec=1, fps=10, width=160, height=120)
        
        with open(video_path, "rb") as vf:
            response = self.client.post(
                "/api/convert",
                files={"file": (video_name, vf, "video/mp4")},
                data={
                    "width": 30,
                    "chars": "@#.",
                    "color_mode": "true_color_on_black",
                    "sobel_enabled": "true",
                    "fps_limit": 0 # No limit, use original fps
                }
            )
            
        self.assertEqual(response.status_code, 200)
        task_id = response.json()["task_id"]
        
        completed = False
        for _ in range(30):
            status_resp = self.client.get(f"/api/status/{task_id}")
            status_data = status_resp.json()
            if status_data["status"] == "completed":
                completed = True
                break
            elif status_data["status"] == "failed":
                self.fail(f"Task failed: {status_data.get('error')}")
            time.sleep(0.1)
            
        self.assertTrue(completed)
        
        dl_resp = self.client.get(f"/api/download/{task_id}")
        vascii_data = json.loads(gzip.decompress(dl_resp.content).decode('utf-8'))
        
        meta = vascii_data["metadata"]
        self.assertEqual(meta["width"], 30)
        # 30 * (120/160) * 0.55 = 30 * 0.75 * 0.55 = 12.375 -> 12
        self.assertEqual(meta["height"], 12)
        self.assertEqual(meta["fps"], 10.0) # Original fps
        
        frames = vascii_data["frames"]
        self.assertEqual(len(frames), 10) # 1 sec at 10 fps
        
        # Check colors decoding
        import base64
        colors_decoded = base64.b64decode(frames[0]["colors"])
        self.assertEqual(len(colors_decoded), 30 * 12 * 3) # width * height * RGB

    @patch("subprocess.Popen")
    def test_play_local(self, mock_popen):
        # Create a dummy .vascii file to ensure validation passes
        dummy_file = os.path.join(self.test_dir, "dummy.vascii")
        with open(dummy_file, "w") as f:
            f.write("dummy content")
            
        # Call API
        response = self.client.post("/api/play-local", json={"file_path": dummy_file, "mode": "true_color_on_black"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["status"], "playing")
        
        # Ensure subprocess.Popen was called with correct command
        expected_cmd = ["start", "cmd", "/c", "python", "play_in_cmd.py", "--file", dummy_file, "--mode", "true_color_on_black"]
        mock_popen.assert_called_once_with(expected_cmd, shell=True)
        
    def test_play_local_file_not_found(self):
        response = self.client.post("/api/play-local", json={"file_path": "nonexistent_file.vascii"})
        self.assertEqual(response.status_code, 404)

if __name__ == "__main__":
    unittest.main()
