import os
import cv2
import json
import gzip
import uuid
import glob
import base64
import logging
import threading
import subprocess
import numpy as np
from typing import Optional
from fastapi import FastAPI, File, UploadFile, Form, HTTPException, BackgroundTasks
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
import yt_dlp
import imageio_ffmpeg

# Configure logging
logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger(__name__)

app = FastAPI(title="Video to ASCII Backend", version="1.0")

# Setup workspace directories
BASE_DIR = os.getcwd()
TEMP_DIR = os.path.join(BASE_DIR, "temp")
OUTPUT_DIR = os.path.join(BASE_DIR, "output")
TEMPLATES_DIR = os.path.join(BASE_DIR, "templates")
STATIC_DIR = os.path.join(BASE_DIR, "static")

for directory in [TEMP_DIR, OUTPUT_DIR, TEMPLATES_DIR, STATIC_DIR]:
    os.makedirs(directory, exist_ok=True)

# Mount static files if directory exists
if os.path.exists(STATIC_DIR):
    app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

# Tasks database (in-memory)
tasks = {}

class YouTubeAnalyzeRequest(BaseModel):
    url: str

class PlayLocalRequest(BaseModel):
    file_path: str
    mode: Optional[str] = None

def get_ffmpeg_path() -> str:
    """Get path to the ffmpeg executable from imageio-ffmpeg."""
    try:
        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception as e:
        logger.warning(f"Could not get ffmpeg path from imageio-ffmpeg: {e}. Falling back to system 'ffmpeg'.")
        return "ffmpeg"

def extract_audio(video_path: str, audio_path: str):
    """
    Extracts the audio track from the video and transcodes it to PCM 16kHz, 16-bit, mono WAV.
    """
    ffmpeg_exe = get_ffmpeg_path()
    cmd = [
        ffmpeg_exe,
        "-y",
        "-i", video_path,
        "-vn",
        "-acodec", "pcm_s16le",
        "-ar", "16000",
        "-ac", "1",
        audio_path
    ]
    
    # Hide window in Windows
    startupinfo = None
    if os.name == 'nt':
        startupinfo = subprocess.STARTUPINFO()
        startupinfo.dwFlags |= subprocess.STARTF_USESHOWWINDOW
        
    logger.info(f"Running ffmpeg command: {' '.join(cmd)}")
    process = subprocess.Popen(
        cmd,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        startupinfo=startupinfo
    )
    stdout, stderr = process.communicate()
    
    if process.returncode != 0:
        err_msg = stderr.decode('utf-8', errors='ignore')
        logger.error(f"ffmpeg error: {err_msg}")
        raise Exception(f"Failed to extract audio track: {err_msg}")
    
    logger.info(f"Audio successfully extracted and transcoded to {audio_path}")

def run_conversion_task(
    task_id: str,
    file_bytes: Optional[bytes] = None,
    filename: Optional[str] = None,
    youtube_url: Optional[str] = None,
    format_id: Optional[str] = None,
    width: int = 100,
    chars: str = "@%#*+=-:. ",
    color_mode: str = "grayscale_on_black",
    sobel_enabled: bool = False,
    fps_limit: int = 0
):
    """
    Background worker that downloads (if YouTube), extracts audio, converts
    video frames to ASCII characters and RGB colors, and packages it into .vascii format.
    """
    try:
        unique_id = str(uuid.uuid4())
        video_path = None
        
        # 1. Obtain input video
        if file_bytes:
            # Local uploaded file
            ext = os.path.splitext(filename)[1] if filename else ".mp4"
            video_path = os.path.join(TEMP_DIR, f"{unique_id}{ext}")
            with open(video_path, "wb") as f:
                f.write(file_bytes)
            title = filename or "Local Video"
            logger.info(f"Saved local uploaded video to {video_path}")
        elif youtube_url:
            # YouTube download
            tasks[task_id]["progress"] = 5
            outtmpl = os.path.join(TEMP_DIR, f"{unique_id}.%(ext)s")
            
            # Formulate yt-dlp options
            ydl_opts = {
                'format': f"{format_id}+bestaudio/best" if format_id else "best",
                'outtmpl': outtmpl,
                'ffmpeg_location': get_ffmpeg_path(),
                'quiet': True,
                'no_warnings': True,
            }
            
            logger.info(f"Downloading YouTube video {youtube_url} with format {format_id or 'best'}")
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                info = ydl.extract_info(youtube_url, download=True)
                title = info.get('title', 'YouTube Video')
            
            # Find the actual downloaded file since extension might vary
            downloaded_files = glob.glob(os.path.join(TEMP_DIR, f"{unique_id}.*"))
            if not downloaded_files:
                raise Exception("Failed to download YouTube video: file not found on disk.")
            video_path = downloaded_files[0]
            logger.info(f"YouTube video downloaded to {video_path}")
        else:
            raise Exception("No input video source provided.")
            
        tasks[task_id]["progress"] = 20
        
        # 2. Extract audio track
        audio_path = os.path.join(TEMP_DIR, f"{unique_id}.wav")
        audio_extracted = False
        try:
            extract_audio(video_path, audio_path)
            audio_extracted = os.path.exists(audio_path)
        except Exception as e:
            logger.warning(f"Audio extraction bypassed/failed: {e}")
            audio_extracted = False
            tasks[task_id]["warning"] = f"Audio extraction failed: {e}"
            
        tasks[task_id]["progress"] = 30
        
        # 3. Read and convert video frames
        cap = cv2.VideoCapture(video_path)
        if not cap.isOpened():
            raise Exception("Failed to open video file with OpenCV.")
            
        orig_fps = cap.get(cv2.CAP_PROP_FPS)
        if orig_fps <= 0 or np.isnan(orig_fps):
            orig_fps = 30.0
            
        orig_w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        orig_h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        
        target_fps = fps_limit if (0 < fps_limit < orig_fps) else orig_fps
        target_width = max(1, width)
        # Apply aspect ratio correction (factor 0.55 for characters height-to-width ratio)
        target_height = max(1, int(target_width * (orig_h / orig_w) * 0.55))
        
        logger.info(f"Converting video: dimensions {orig_w}x{orig_h} -> {target_width}x{target_height}, FPS {orig_fps} -> {target_fps}")
        
        # Determine character set mapping direction
        # grayscale_on_black, color_on_black, matrix_green: high brightness -> dense char (reverse=True)
        # inverted_grayscale_on_black, inverted_color_on_black, black_on_white, true_color_on_white: low brightness -> dense char (reverse=False)
        reverse = True
        if color_mode in ["inverted_grayscale_on_black", "inverted_color_on_black", "black_on_white", "true_color_on_white", "color_on_white"]:
            reverse = False
            
        chars_arr = np.array(list(chars))
        num_chars = len(chars_arr)
        
        processed_frames = []
        frame_idx = 0
        last_target_idx = -1
        
        while True:
            ret, frame = cap.read()
            if not ret:
                break
                
            time_s = frame_idx / orig_fps
            target_idx = int(time_s * target_fps)
            
            if target_idx > last_target_idx:
                last_target_idx = target_idx
                
                # Resize frame
                resized_frame = cv2.resize(frame, (target_width, target_height), interpolation=cv2.INTER_AREA)
                
                # RGB frame conversion
                frame_rgb = cv2.cvtColor(resized_frame, cv2.COLOR_BGR2RGB)
                
                # Grayscale for mapping
                if sobel_enabled:
                    gray = cv2.cvtColor(resized_frame, cv2.COLOR_BGR2GRAY)
                    grad_x = cv2.Sobel(gray, cv2.CV_16S, 1, 0, ksize=3)
                    grad_y = cv2.Sobel(gray, cv2.CV_16S, 0, 1, ksize=3)
                    abs_grad_x = cv2.convertScaleAbs(grad_x)
                    abs_grad_y = cv2.convertScaleAbs(grad_y)
                    sobel = cv2.addWeighted(abs_grad_x, 0.5, abs_grad_y, 0.5, 0)
                    gray_final = cv2.addWeighted(gray, 0.6, sobel, 0.4, 0)
                else:
                    gray_final = cv2.cvtColor(resized_frame, cv2.COLOR_BGR2GRAY)
                
                # Auto-contrast (Min-Max normalization) to optimize visibility of thin lines
                gray_min = gray_final.min()
                gray_max = gray_final.max()
                if gray_max - gray_min > 10:
                    gray_final = ((gray_final - gray_min) * (255.0 / (gray_max - gray_min))).astype(np.uint8)
                
                # Convert to float32 to prevent numpy uint8 overflow during multiplication
                gray_float = gray_final.astype(np.float32)
                
                # Map brightness to ASCII index
                if reverse:
                    indices = ((255.0 - gray_float) * (num_chars - 1) / 255.0).astype(np.int32)
                else:
                    indices = (gray_float * (num_chars - 1) / 255.0).astype(np.int32)
                    
                indices = np.clip(indices, 0, num_chars - 1)
                
                # Flatten and construct characters
                mapped_chars = chars_arr[indices]
                chars_str = "".join(mapped_chars.flat)
                
                # Flatten and encode colors
                rgb_bytes = frame_rgb.tobytes()
                colors_b64 = base64.b64encode(rgb_bytes).decode('utf-8')
                
                processed_frames.append({
                    "chars": chars_str,
                    "colors": colors_b64
                })
                
                # Update progress (from 30% to 90%)
                if total_frames > 0:
                    prog_pct = 30 + int(60 * (frame_idx / total_frames))
                    tasks[task_id]["progress"] = min(90, prog_pct)
                    
            frame_idx += 1
            
        cap.release()
        
        tasks[task_id]["progress"] = 95
        
        # 4. Transcode WAV file to Base64
        audio_base64 = ""
        if audio_extracted and os.path.exists(audio_path):
            with open(audio_path, 'rb') as af:
                audio_base64 = base64.b64encode(af.read()).decode('utf-8')
                
        # 5. Build .vascii format and compress
        vascii_data = {
            "version": "1.0",
            "metadata": {
                "title": title,
                "width": target_width,
                "height": target_height,
                "fps": target_fps,
                "total_frames": len(processed_frames)
            },
            "audio": audio_base64,
            "frames": processed_frames
        }
        
        output_file_path = os.path.join(OUTPUT_DIR, f"{task_id}.vascii")
        with gzip.open(output_file_path, "wt", encoding="utf-8") as f:
            json.dump(vascii_data, f)
            
        # 6. Cleanup temporary video and audio files
        if video_path and os.path.exists(video_path):
            try:
                os.remove(video_path)
            except Exception as e:
                logger.warning(f"Could not remove temp video file {video_path}: {e}")
        if audio_extracted and os.path.exists(audio_path):
            try:
                os.remove(audio_path)
            except Exception as e:
                logger.warning(f"Could not remove temp audio file {audio_path}: {e}")
                
        tasks[task_id]["status"] = "completed"
        tasks[task_id]["progress"] = 100
        tasks[task_id]["file_path"] = output_file_path
        logger.info(f"Task {task_id} completed successfully. Saved to {output_file_path}")
        
    except Exception as e:
        logger.error(f"Error in conversion task {task_id}: {e}", exc_info=True)
        tasks[task_id]["status"] = "failed"
        tasks[task_id]["error"] = str(e)

# API Endpoints
@app.get("/")
async def get_index():
    """Returns the main index webpage."""
    index_path = os.path.join(TEMPLATES_DIR, "index.html")
    if os.path.exists(index_path):
        return FileResponse(index_path)
    return {"message": "Welcome to yt_to_ASCII backend. Please make sure templates/index.html is created."}

@app.post("/api/analyze-youtube")
async def analyze_youtube(req: YouTubeAnalyzeRequest):
    """
    Extracts metadata and format qualities for a YouTube link.
    """
    try:
        ydl_opts = {
            'skip_download': True,
            'quiet': True,
            'no_warnings': True,
        }
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            logger.info(f"Extracting metadata for YouTube URL: {req.url}")
            info = ydl.extract_info(req.url, download=False)
            
            formats = []
            for f in info.get('formats', []):
                # Filter format IDs that contain video stream
                if f.get('vcodec') != 'none':
                    width = f.get('width')
                    height = f.get('height')
                    resolution = f"{width}x{height}" if width and height else f.get('resolution', 'unknown')
                    note = f.get('format_note', '') or f.get('ext', '')
                    formats.append({
                        "format_id": f.get('format_id'),
                        "resolution": resolution,
                        "note": f"{note} ({f.get('ext')})"
                    })
            
            return {
                "title": info.get('title'),
                "duration": info.get('duration'),
                "thumbnail": info.get('thumbnail'),
                "formats": formats
            }
    except Exception as e:
        logger.error(f"Failed to analyze YouTube video: {e}")
        raise HTTPException(status_code=400, detail=f"Failed to analyze YouTube video: {str(e)}")

@app.post("/api/convert")
async def convert_video(
    file: Optional[UploadFile] = File(None),
    youtube_url: Optional[str] = Form(None),
    format_id: Optional[str] = Form(None),
    width: int = Form(100),
    chars: str = Form("@%#*+=-:. "),
    color_mode: str = Form("grayscale_on_black"),
    sobel_enabled: bool = Form(False),
    fps_limit: int = Form(0)
):
    """
    Starts an asynchronous video-to-ASCII conversion task.
    """
    if not file and not youtube_url:
        raise HTTPException(status_code=400, detail="Either file or youtube_url must be provided.")
        
    task_id = str(uuid.uuid4())
    tasks[task_id] = {
        "status": "processing",
        "progress": 0,
        "file_path": None,
        "error": None
    }
    
    file_bytes = None
    filename = None
    if file:
        file_bytes = await file.read()
        filename = file.filename
        
    thread = threading.Thread(
        target=run_conversion_task,
        args=(
            task_id,
            file_bytes,
            filename,
            youtube_url,
            format_id,
            width,
            chars,
            color_mode,
            sobel_enabled,
            fps_limit
        )
    )
    thread.daemon = True
    thread.start()
    
    return {"task_id": task_id}

@app.get("/api/status/{task_id}")
async def get_status(task_id: str):
    """Gets the conversion status and progress of a task."""
    if task_id not in tasks:
        raise HTTPException(status_code=404, detail="Task not found.")
    return tasks[task_id]

@app.get("/api/download/{task_id}")
async def download_vascii(task_id: str):
    """Downloads the generated .vascii file."""
    if task_id not in tasks:
        raise HTTPException(status_code=404, detail="Task not found.")
        
    task_info = tasks[task_id]
    if task_info["status"] != "completed":
        raise HTTPException(status_code=400, detail=f"Task is not completed. Current status: {task_info['status']}")
        
    file_path = task_info["file_path"]
    if not file_path or not os.path.exists(file_path):
        raise HTTPException(status_code=404, detail="The .vascii file was not found on the server.")
        
    return FileResponse(
        file_path,
        media_type="application/octet-stream",
        filename=f"{task_id}.vascii"
    )

@app.post("/api/play-local")
async def play_local(req: PlayLocalRequest):
    """
    Launches play_in_cmd.py in a separate Windows CMD shell to play the .vascii file.
    """
    import sys
    if sys.platform != 'win32':
        raise HTTPException(status_code=400, detail="Local CMD playback is only supported on Windows.")
        
    if not os.path.exists(req.file_path):
        raise HTTPException(status_code=404, detail=f"File not found: {req.file_path}")
        
    cmd = ["start", "cmd", "/c", "python", "play_in_cmd.py", "--file", req.file_path]
    if req.mode:
        cmd.extend(["--mode", req.mode])
        
    try:
        # Popen with shell=True is needed in Windows to use the 'start' command.
        logger.info(f"Spawning local play command: {' '.join(cmd)}")
        subprocess.Popen(cmd, shell=True)
        return {"status": "playing"}
    except Exception as e:
        logger.error(f"Failed to play locally: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to launch CMD player: {str(e)}")

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app:app", host="127.0.0.1", port=8000, reload=True)
