/**
 * VASCII Studio - Frontend Application logic
 */

document.addEventListener('DOMContentLoaded', () => {
    // UI Elements - Navigation & Tabs
    const tabButtons = document.querySelectorAll('.tab-btn');
    const tabContents = document.querySelectorAll('.tab-content');
    
    // UI Elements - Local Upload
    const dropZone = document.getElementById('drop-zone');
    const fileInput = document.getElementById('file-input');
    const selectedFileInfo = document.getElementById('selected-file-info');
    
    // UI Elements - YouTube
    const ytUrlInput = document.getElementById('yt-url');
    const ytAnalyzeBtn = document.getElementById('yt-analyze-btn');
    const ytInfoCard = document.getElementById('yt-info-card');
    const ytThumb = document.getElementById('yt-thumb');
    const ytTitle = document.getElementById('yt-title');
    const ytLen = document.getElementById('yt-len');
    const ytFormatSelect = document.getElementById('yt-format');
    
    // UI Elements - Local .vascii Loading
    const vasciiFileInput = document.getElementById('vascii-file-input');
    const vasciiLoadBtn = document.getElementById('vascii-load-btn');
    const loadedVasciiInfo = document.getElementById('loaded-vascii-info');
    
    // UI Elements - Parameters
    const paramWidth = document.getElementById('param-width');
    const valWidth = document.getElementById('val-width');
    const paramFps = document.getElementById('param-fps');
    const valFps = document.getElementById('val-fps');
    const paramColorMode = document.getElementById('param-color-mode');
    const paramChars = document.getElementById('param-chars');
    const charPresets = document.getElementById('char-presets');
    const paramSobel = document.getElementById('param-sobel');
    
    // UI Elements - Actions & Progress
    const convertBtn = document.getElementById('convert-btn');
    const progressContainer = document.getElementById('progress-container');
    const progressText = document.getElementById('progress-text');
    const progressPercent = document.getElementById('progress-percent');
    const progressBarFill = document.getElementById('progress-bar-fill');
    const loadingSpinner = document.getElementById('loading-spinner');
    
    // UI Elements - Success Actions
    const successActions = document.getElementById('success-actions');
    const downloadBtn = document.getElementById('download-btn');
    const playCmdBtn = document.getElementById('play-cmd-btn');
    
    // UI Elements - Player
    const crtScreen = document.getElementById('crt-screen');
    const asciiOutput = document.getElementById('ascii-output');
    const playBtn = document.getElementById('play-btn');
    const timelineSlider = document.getElementById('timeline-slider');
    const currentTimeEl = document.getElementById('current-time');
    const totalTimeEl = document.getElementById('total-time');
    const playStatusLight = document.getElementById('play-status-light');
    
    // UI Elements - Metadata Footer
    const playerMetadata = document.getElementById('player-metadata');
    const metaTitle = document.getElementById('meta-title');
    const metaResolution = document.getElementById('meta-resolution');
    const metaFps = document.getElementById('meta-fps');

    // State variables
    let currentSourceType = 'upload'; // 'upload', 'youtube', 'local-file'
    let selectedFile = null;
    let ytVideoData = null;
    let currentTaskId = null;
    let currentVasciiPathOnServer = null;
    
    // Initialize Player instance
    const player = new VasciiPlayer(asciiOutput, crtScreen, timelineSlider, currentTimeEl, totalTimeEl, playBtn, playStatusLight);

    // ==========================================================================
    // Tabs Navigation
    // ==========================================================================
    tabButtons.forEach(btn => {
        btn.addEventListener('click', () => {
            tabButtons.forEach(b => b.classList.remove('active'));
            tabContents.forEach(c => c.classList.remove('active'));
            
            btn.classList.add('active');
            const tabId = btn.getAttribute('data-tab');
            document.getElementById(tabId).classList.add('active');
            
            // Update source type
            if (tabId === 'upload-tab') {
                currentSourceType = 'upload';
            } else if (tabId === 'youtube-tab') {
                currentSourceType = 'youtube';
            } else {
                currentSourceType = 'local-file';
            }
            
            updateConvertButtonState();
        });
    });

    // ==========================================================================
    // Parameter Sliders & Presets
    // ==========================================================================
    paramWidth.addEventListener('input', () => {
        valWidth.textContent = paramWidth.value;
    });
    
    paramFps.addEventListener('input', () => {
        valFps.textContent = paramFps.value;
    });
    
    charPresets.addEventListener('change', () => {
        paramChars.value = charPresets.value;
    });

    // ==========================================================================
    // Drag & Drop Local Upload
    // ==========================================================================
    dropZone.addEventListener('click', () => fileInput.click());
    
    dropZone.addEventListener('dragover', (e) => {
        e.preventDefault();
        dropZone.classList.add('dragover');
    });
    
    dropZone.addEventListener('dragleave', () => {
        dropZone.classList.remove('dragover');
    });
    
    dropZone.addEventListener('drop', (e) => {
        e.preventDefault();
        dropZone.classList.remove('dragover');
        
        if (e.dataTransfer.files.length > 0) {
            handleFileSelect(e.dataTransfer.files[0]);
        }
    });
    
    fileInput.addEventListener('change', () => {
        if (fileInput.files.length > 0) {
            handleFileSelect(fileInput.files[0]);
        }
    });
    
    function handleFileSelect(file) {
        if (!file.type.startsWith('video/')) {
            alert('請選擇有效的影片檔案！');
            return;
        }
        selectedFile = file;
        selectedFileInfo.textContent = `${file.name} (${formatBytes(file.size)})`;
        selectedFileInfo.style.color = 'var(--neon-cyan)';
        updateConvertButtonState();
    }

    // ==========================================================================
    // YouTube Analyzing
    // ==========================================================================
    ytAnalyzeBtn.addEventListener('click', async () => {
        const url = ytUrlInput.value.trim();
        if (!url) {
            alert('請輸入 YouTube 影片網址！');
            return;
        }
        
        ytAnalyzeBtn.disabled = true;
        ytAnalyzeBtn.textContent = '分析中...';
        ytInfoCard.style.display = 'none';
        ytVideoData = null;
        updateConvertButtonState();
        
        try {
            const response = await fetch('/api/analyze-youtube', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ url: url })
            });
            
            if (!response.ok) {
                const err = await response.json();
                throw new Error(err.detail || '分析失敗');
            }
            
            const data = await response.json();
            ytVideoData = data;
            
            // Populate Youtube Card
            ytThumb.src = data.thumbnail || 'https://via.placeholder.com/120x90?text=No+Thumbnail';
            ytTitle.textContent = data.title;
            ytLen.textContent = data.duration;
            
            // Populate formats
            ytFormatSelect.innerHTML = '';
            // Sort formats by resolution / format_id
            const uniqueFormats = [];
            const seenRes = new Set();
            
            // Filter some clean formats
            data.formats.forEach(fmt => {
                const label = `${fmt.resolution} - ${fmt.note}`;
                if (!seenRes.has(label)) {
                    seenRes.add(label);
                    uniqueFormats.push(fmt);
                }
            });
            
            if (uniqueFormats.length === 0) {
                ytFormatSelect.innerHTML = '<option value="best">預設最佳畫質 (best)</option>';
            } else {
                uniqueFormats.forEach(fmt => {
                    const opt = document.createElement('option');
                    opt.value = fmt.format_id;
                    opt.textContent = `${fmt.resolution} (${fmt.note})`;
                    ytFormatSelect.appendChild(opt);
                });
            }
            
            ytInfoCard.style.display = 'flex';
        } catch (e) {
            alert(`解析 YouTube 影片失敗: ${e.message}`);
        } finally {
            ytAnalyzeBtn.disabled = false;
            ytAnalyzeBtn.textContent = '解析連結';
            updateConvertButtonState();
        }
    });

    // ==========================================================================
    // Local .vascii File Loading
    // ==========================================================================
    vasciiLoadBtn.addEventListener('click', () => vasciiFileInput.click());
    
    vasciiFileInput.addEventListener('change', async () => {
        if (vasciiFileInput.files.length === 0) return;
        
        const file = vasciiFileInput.files[0];
        loadedVasciiInfo.textContent = `載入中: ${file.name}...`;
        loadedVasciiInfo.style.color = 'var(--text-muted)';
        
        try {
            // Read and decompress local .vascii
            const decompressedText = await decompressGzipFile(file);
            const vasciiData = JSON.parse(decompressedText);
            
            // Load into player
            await player.load(vasciiData, file.name);
            
            loadedVasciiInfo.textContent = `已成功載入: ${file.name}`;
            loadedVasciiInfo.style.color = 'var(--neon-green)';
            
            // Show metadata
            showPlayerMetadata(vasciiData);
            
            // Allow cmd playing if path on server is not local file
            currentVasciiPathOnServer = null;
            playCmdBtn.style.display = 'none';
        } catch (e) {
            console.error(e);
            loadedVasciiInfo.textContent = `載入失敗: ${e.message}`;
            loadedVasciiInfo.style.color = 'var(--neon-pink)';
            alert(`載入 .vascii 檔案失敗，請確保是正確的 VASCII 格式：${e.message}`);
        }
    });

    // ==========================================================================
    // Action Logic: Convert & Status Polling
    // ==========================================================================
    function updateConvertButtonState() {
        let enable = false;
        if (currentSourceType === 'upload' && selectedFile) {
            enable = true;
        } else if (currentSourceType === 'youtube' && ytVideoData) {
            enable = true;
        }
        
        if (enable) {
            convertBtn.removeAttribute('disabled');
            convertBtn.classList.remove('disabled');
        } else {
            convertBtn.setAttribute('disabled', 'true');
            convertBtn.classList.add('disabled');
        }
    }
    
    convertBtn.addEventListener('click', async () => {
        // Reset player UI
        player.reset();
        
        // Hide success actions
        successActions.style.display = 'none';
        
        // Form parameters
        const formData = new FormData();
        formData.append('width', paramWidth.value);
        formData.append('fps_limit', paramFps.value);
        formData.append('color_mode', paramColorMode.value);
        formData.append('chars', paramChars.value);
        formData.append('sobel_enabled', paramSobel.checked);
        
        if (currentSourceType === 'upload') {
            formData.append('file', selectedFile);
            progressText.textContent = '正在上傳影片至伺服器...';
        } else {
            formData.append('youtube_url', ytUrlInput.value.trim());
            formData.append('format_id', ytFormatSelect.value);
            progressText.textContent = '正在請求伺服器下載 YouTube 影片...';
        }
        
        // Show progress UI
        progressContainer.style.display = 'block';
        convertBtn.disabled = true;
        convertBtn.classList.add('disabled');
        progressBarFill.style.width = '0%';
        progressPercent.textContent = '0%';
        loadingSpinner.style.display = 'flex';
        
        try {
            const response = await fetch('/api/convert', {
                method: 'POST',
                body: formData
            });
            
            if (!response.ok) {
                const err = await response.json();
                throw new Error(err.detail || '轉換請求提交失敗');
            }
            
            const data = await response.json();
            currentTaskId = data.task_id;
            
            // Start Polling
            pollStatus(currentTaskId);
        } catch (e) {
            alert(`提交轉換失敗: ${e.message}`);
            progressContainer.style.display = 'none';
            convertBtn.disabled = false;
            convertBtn.classList.remove('disabled');
        }
    });
    
    function pollStatus(taskId) {
        const interval = setInterval(async () => {
            try {
                const response = await fetch(`/api/status/${taskId}`);
                if (!response.ok) throw new Error('無法取得狀態');
                
                const data = await response.json();
                
                // Update progress bar
                progressBarFill.style.width = `${data.progress}%`;
                progressPercent.textContent = `${data.progress}%`;
                
                if (data.status === 'processing') {
                    if (data.progress < 20) {
                        progressText.textContent = currentSourceType === 'youtube' ? '正在下載 YouTube 影片...' : '影片已上傳，準備進行轉換...';
                    } else if (data.progress < 30) {
                        progressText.textContent = '正在提取與轉換音訊軌...';
                    } else {
                        progressText.textContent = `正在預渲染 ASCII 影格... (${data.progress}%)`;
                    }
                } else if (data.status === 'completed') {
                    clearInterval(interval);
                    progressText.textContent = '轉換成功！正在準備載入播放...';
                    progressBarFill.style.width = '100%';
                    progressPercent.textContent = '100%';
                    loadingSpinner.style.display = 'none';
                    
                    currentVasciiPathOnServer = data.file_path;
                    
                    // Trigger automatic load into player
                    await loadConvertedFile(taskId);
                    
                    // Show success options
                    successActions.style.display = 'flex';
                    convertBtn.disabled = false;
                    convertBtn.classList.remove('disabled');
                } else if (data.status === 'failed') {
                    clearInterval(interval);
                    progressText.textContent = `轉換失敗: ${data.error || '未知錯誤'}`;
                    loadingSpinner.style.display = 'none';
                    convertBtn.disabled = false;
                    convertBtn.classList.remove('disabled');
                    alert(`轉換影片失敗: ${data.error}`);
                }
            } catch (e) {
                console.error(e);
            }
        }, 1000);
    }
    
    async function loadConvertedFile(taskId) {
        try {
            progressText.textContent = '正在下載並解壓 .vascii 動畫檔...';
            
            const response = await fetch(`/api/download/${taskId}`);
            if (!response.ok) throw new Error('下載 .vascii 失敗');
            
            // Decompress response body stream (gzip) using native DecompressionStream
            const ds = new DecompressionStream('gzip');
            const decompressedStream = response.body.pipeThrough(ds);
            const text = await new Response(decompressedStream).text();
            
            const vasciiData = JSON.parse(text);
            
            // Load into player
            await player.load(vasciiData, vasciiData.metadata.title || `VASCII_Video_${taskId}`);
            
            progressText.textContent = '載入完成，可以開始播放！';
            showPlayerMetadata(vasciiData);
        } catch (e) {
            console.error(e);
            progressText.textContent = `載入失敗: ${e.message}`;
            alert(`自動下載/載入影片失敗: ${e.message}`);
        }
    }
    
    // Download File Action
    downloadBtn.addEventListener('click', () => {
        if (!currentTaskId) return;
        window.location.href = `/api/download/${currentTaskId}`;
    });
    
    // CMD Player Launch Action
    playCmdBtn.addEventListener('click', async () => {
        if (!currentVasciiPathOnServer) {
            alert('沒有可用的本機 .vascii 檔案路徑！');
            return;
        }
        
        try {
            const response = await fetch('/api/play-local', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({
                    file_path: currentVasciiPathOnServer,
                    mode: paramColorMode.value
                })
            });
            
            if (!response.ok) {
                const err = await response.json();
                throw new Error(err.detail || '呼叫失敗');
            }
            
            const res = await response.json();
            if (res.status === 'playing') {
                console.log('Spawning CMD Player succeeded');
            }
        } catch (e) {
            alert(`無法在本機 CMD 中啟動播放: ${e.message}`);
        }
    });

    // Helper: Decompress local gzip file (dragged or loaded locally)
    async function decompressGzipFile(file) {
        const ds = new DecompressionStream('gzip');
        const decompressedStream = file.stream().pipeThrough(ds);
        return await new Response(decompressedStream).text();
    }
    
    function showPlayerMetadata(data) {
        playerMetadata.style.visibility = 'visible';
        metaTitle.textContent = data.metadata.title || '未知影片';
        metaResolution.textContent = `${data.metadata.width}x${data.metadata.height}`;
        metaFps.textContent = `${data.metadata.fps} FPS`;
    }

    // Helper: format bytes
    function formatBytes(bytes, decimals = 2) {
        if (bytes === 0) return '0 Bytes';
        const k = 1024;
        const dm = decimals < 0 ? 0 : decimals;
        const sizes = ['Bytes', 'KB', 'MB', 'GB'];
        const i = Math.floor(Math.log(bytes) / Math.log(k));
        return parseFloat((bytes / Math.pow(k, i)).toFixed(dm)) + ' ' + sizes[i];
    }
});

// ==========================================================================
// CRT Terminal Player Module
// ==========================================================================
class VasciiPlayer {
    constructor(asciiOutputEl, crtScreenEl, timelineSliderEl, currentTimeEl, totalTimeEl, playBtnEl, playStatusLightEl) {
        this.asciiOutput = asciiOutputEl;
        this.crtScreen = crtScreenEl;
        this.timelineSlider = timelineSliderEl;
        this.currentTimeEl = currentTimeEl;
        this.totalTimeEl = totalTimeEl;
        this.playBtn = playBtnEl;
        this.playStatusLight = playStatusLightEl;
        
        // Video ASCII Data
        this.data = null;
        this.title = "";
        this.width = 0;
        this.height = 0;
        this.fps = 30;
        this.totalFrames = 0;
        
        // Color mode from metadata / global
        this.colorMode = "grayscale_on_black";
        
        // Web Audio components
        this.audioCtx = null;
        this.audioBuffer = null;
        this.sourceNode = null;
        
        // Playback state variables
        this.isPlaying = false;
        this.duration = 0; // in seconds
        
        // Time tracking
        this.audioStartTime = 0; // offset inside AudioContext
        this.pausedAt = 0; // in seconds
        this.fallbackStartTime = 0; // using performance.now()
        
        // requestAnimationFrame frame loop ID
        this.rafId = null;
        
        // Decoded colors bytes cache
        this.decodedColors = [];
        
        // Setup slider events
        this.timelineSlider.addEventListener('input', () => {
            const targetTime = parseFloat(this.timelineSlider.value);
            this.seekTo(targetTime);
        });
        
        this.playBtn.addEventListener('click', () => {
            if (this.isPlaying) {
                this.pause();
            } else {
                this.play();
            }
        });
    }
    
    reset() {
        this.stop();
        this.data = null;
        this.audioBuffer = null;
        this.decodedColors = [];
        this.playBtn.disabled = true;
        this.timelineSlider.disabled = true;
        this.timelineSlider.value = 0;
        this.currentTimeEl.textContent = '00:00';
        this.totalTimeEl.textContent = '00:00';
        this.playStatusLight.textContent = 'IDLE';
        this.playStatusLight.className = 'terminal-status-light';
        
        // Restore default retro title text
        this.asciiOutput.className = 'grayscale_on_black';
        this.asciiOutput.textContent = `
  __      __    _    ___  ___ ___ ___ 
  \ \    / /   /_\  / __|/ __|_ _|_ _|
   \ \/\/ /   / _ \ \__ \ (__ | | | | 
    \_/\_/   /_/ \_\|___/\___|___|___|
                                      
  << 請在左側設定並轉換影片，或載入本地 .vascii 檔案 >>
  << 轉換完成後，將在此 CRT 螢幕中預覽影音同步播放 >>`;
    }
    
    async load(vasciiData, title) {
        this.reset();
        
        this.data = vasciiData;
        this.title = title;
        
        const meta = vasciiData.metadata;
        this.width = meta.width;
        this.height = meta.height;
        this.fps = meta.fps;
        this.totalFrames = meta.total_frames;
        this.duration = this.totalFrames / this.fps;
        
        // Adjust CSS class on screen to match color_mode
        const colorModeSelect = document.getElementById('param-color-mode');
        this.colorMode = colorModeSelect ? colorModeSelect.value : "grayscale_on_black";
        this.crtScreen.className = `crt-screen ${this.colorMode}`;
        this.asciiOutput.className = this.colorMode;
        
        // 1. Pre-decode RGB colors for speed
        this.decodedColors = [];
        for (let i = 0; i < this.data.frames.length; i++) {
            const colB64 = this.data.frames[i].colors;
            if (colB64) {
                try {
                    const binaryString = atob(colB64);
                    const len = binaryString.length;
                    const bytes = new Uint8Array(len);
                    for (let j = 0; j < len; j++) {
                        bytes[j] = binaryString.charCodeAt(j);
                    }
                    this.decodedColors.push(bytes);
                } catch (e) {
                    console.warn(`Frame ${i} color decoding failed:`, e);
                    this.decodedColors.push(null);
                }
            } else {
                this.decodedColors.push(null);
            }
        }
        
        // 2. Decode WAV audio Base64 using Web Audio API
        const audioBase64 = vasciiData.audio;
        if (audioBase64) {
            try {
                const binaryString = atob(audioBase64);
                const len = binaryString.length;
                const bytes = new Uint8Array(len);
                for (let i = 0; i < len; i++) {
                    bytes[i] = binaryString.charCodeAt(i);
                }
                
                // Initialize AudioContext lazily
                this.audioCtx = new (window.AudioContext || window.webkitAudioContext)();
                
                // Decode array buffer
                this.audioBuffer = await this.audioCtx.decodeAudioData(bytes.buffer);
                console.log(`Audio successfully decoded: duration ${this.audioBuffer.duration}s`);
            } catch (e) {
                console.error("Audio decoding failed:", e);
                this.audioBuffer = null;
            }
        }
        
        // 3. Unlock controls
        this.playBtn.disabled = false;
        this.timelineSlider.disabled = false;
        this.timelineSlider.max = this.duration;
        this.timelineSlider.value = 0;
        this.currentTimeEl.textContent = '00:00';
        this.totalTimeEl.textContent = this.formatTime(this.duration);
        this.playBtn.textContent = '▶';
        this.playStatusLight.textContent = 'READY';
        
        // Dynamically size font in CRT terminal
        this.resizeTerminalFont();
        
        // Render first frame
        this.renderFrameIndex(0);
        
        // Listen to resize to keep terminal font proportional
        window.addEventListener('resize', () => this.resizeTerminalFont());
    }
    
    resizeTerminalFont() {
        if (!this.width) return;
        const containerWidth = this.crtScreen.clientWidth - 20; // 20px padding
        const charWidth = containerWidth / this.width;
        // Characters usually have aspect ratio of 0.55 to 0.6. Font size must adjust to fit container
        const fontSize = charWidth * 1.65;
        this.asciiOutput.style.fontSize = `${fontSize}px`;
        this.asciiOutput.style.lineHeight = `${fontSize * 0.95}px`;
    }
    
    play() {
        if (!this.data) return;
        if (this.isPlaying) return;
        
        this.isPlaying = true;
        this.playBtn.textContent = '⏸';
        this.playStatusLight.textContent = 'PLAYING';
        this.playStatusLight.className = 'terminal-status-light playing';
        
        // If finished, restart from beginning
        if (this.pausedAt >= this.duration) {
            this.pausedAt = 0;
        }
        
        // Web Audio API playback
        if (this.audioBuffer && this.audioCtx) {
            // Resume context if suspended (browser security)
            if (this.audioCtx.state === 'suspended') {
                this.audioCtx.resume();
            }
            
            this.sourceNode = this.audioCtx.createBufferSource();
            this.sourceNode.buffer = this.audioBuffer;
            this.sourceNode.connect(this.audioCtx.destination);
            
            // Play audio with offset
            this.sourceNode.start(0, this.pausedAt);
            
            // Record start timestamps
            this.audioStartTime = this.audioCtx.currentTime - this.pausedAt;
        } else {
            // Fallback playback timing if audio isn't present
            this.fallbackStartTime = performance.now() - (this.pausedAt * 1000);
        }
        
        // Start animation frame loop
        this.rafId = requestAnimationFrame((timestamp) => this.animationLoop(timestamp));
    }
    
    pause() {
        if (!this.isPlaying) return;
        
        this.isPlaying = false;
        this.playBtn.textContent = '▶';
        this.playStatusLight.textContent = 'PAUSED';
        this.playStatusLight.className = 'terminal-status-light';
        
        // Cancel animation loop
        if (this.rafId) {
            cancelAnimationFrame(this.rafId);
            this.rafId = null;
        }
        
        // Record precise paused offset
        if (this.audioBuffer && this.audioCtx) {
            this.pausedAt = this.audioCtx.currentTime - this.audioStartTime;
            if (this.sourceNode) {
                try {
                    this.sourceNode.stop();
                } catch (e) {}
                this.sourceNode = null;
            }
        } else {
            this.pausedAt = (performance.now() - this.fallbackStartTime) / 1000;
        }
        
        // Clip to duration
        this.pausedAt = Math.min(this.duration, Math.max(0, this.pausedAt));
    }
    
    stop() {
        this.isPlaying = false;
        this.pausedAt = 0;
        this.playBtn.textContent = '▶';
        
        if (this.rafId) {
            cancelAnimationFrame(this.rafId);
            this.rafId = null;
        }
        
        if (this.sourceNode) {
            try {
                this.sourceNode.stop();
            } catch (e) {}
            this.sourceNode = null;
        }
    }
    
    seekTo(timeInSeconds) {
        const wasPlaying = this.isPlaying;
        if (wasPlaying) {
            this.pause();
        }
        
        this.pausedAt = Math.min(this.duration, Math.max(0, timeInSeconds));
        this.timelineSlider.value = this.pausedAt;
        this.currentTimeEl.textContent = this.formatTime(this.pausedAt);
        
        // Render target frame
        const frameIdx = Math.floor(this.pausedAt * this.fps);
        this.renderFrameIndex(frameIdx);
        
        if (wasPlaying) {
            this.play();
        }
    }
    
    animationLoop() {
        if (!this.isPlaying) return;
        
        let elapsed = 0;
        if (this.audioBuffer && this.audioCtx) {
            elapsed = this.audioCtx.currentTime - this.audioStartTime;
        } else {
            elapsed = (performance.now() - this.fallbackStartTime) / 1000;
        }
        
        // Check if finished
        if (elapsed >= this.duration) {
            this.pause();
            this.seekTo(this.duration);
            this.playStatusLight.textContent = 'FINISHED';
            return;
        }
        
        // Calculate frame index
        const frameIdx = Math.floor(elapsed * this.fps);
        
        // Update slider and time display (avoiding heavy DOM updates every frame)
        this.timelineSlider.value = elapsed;
        this.currentTimeEl.textContent = this.formatTime(elapsed);
        
        // Render frame
        this.renderFrameIndex(frameIdx);
        
        // Continue loop
        this.rafId = requestAnimationFrame(() => this.animationLoop());
    }
    
    renderFrameIndex(index) {
        if (!this.data || index < 0 || index >= this.totalFrames) return;
        
        const frame = this.data.frames[index];
        const chars = frame.chars;
        const colors = this.decodedColors[index];
        
        // Update color mode
        const colorModeSelect = document.getElementById('param-color-mode');
        this.colorMode = colorModeSelect ? colorModeSelect.value : "grayscale_on_black";
        
        // Render based on mode
        if (this.colorMode === "grayscale_on_black" || 
            this.colorMode === "inverted_grayscale_on_black" || 
            this.colorMode === "black_on_white") {
            // High speed rendering without HTML spans
            let outputText = "";
            for (let y = 0; y < this.height; y++) {
                outputText += chars.substring(y * this.width, (y + 1) * this.width) + "\n";
            }
            this.asciiOutput.textContent = outputText;
        } 
        else if (this.colorMode === "true_color_on_black" || 
                 this.colorMode === "inverted_color_on_black" || 
                 this.colorMode === "true_color_on_white" || 
                 this.colorMode === "color_on_white" || 
                 this.colorMode === "matrix_green") {
            // RGB True colors or Matrix intensity green spans (with run-length optimization)
            const isMatrix = this.colorMode === "matrix_green";
            const html = this.generateRGBSpans(chars, colors, isMatrix);
            this.asciiOutput.innerHTML = html;
        }
    }
    
    generateRGBSpans(chars, colorsBytes, isMatrix) {
        if (!colorsBytes) {
            // Fallback if colors bytes are missing
            let outputText = "";
            for (let y = 0; y < this.height; y++) {
                outputText += chars.substring(y * this.width, (y + 1) * this.width) + "\n";
            }
            return this.escapeHtml(outputText);
        }
        
        let html = '';
        const width = this.width;
        const height = this.height;
        
        for (let y = 0; y < height; y++) {
            let lineHtml = '';
            let lastR = -1, lastG = -1, lastB = -1;
            let currentSpanText = '';
            
            for (let x = 0; x < width; x++) {
                const idx = y * width + x;
                const char = chars[idx] || ' ';
                
                let r = colorsBytes[idx * 3] ?? 0;
                let g = colorsBytes[idx * 3 + 1] ?? 0;
                let b = colorsBytes[idx * 3 + 2] ?? 0;
                
                if (isMatrix) {
                    // YUV formula for brightness
                    const intensity = Math.round(0.299 * r + 0.587 * g + 0.114 * b);
                    r = 0;
                    g = intensity;
                    b = 0;
                }
                
                // Group contiguous characters with exact same color to drastically reduce spans count
                if (r === lastR && g === lastG && b === lastB) {
                    currentSpanText += char;
                } else {
                    if (currentSpanText) {
                        lineHtml += `<span style="color: rgb(${lastR},${lastG},${lastB})">${this.escapeHtml(currentSpanText)}</span>`;
                    }
                    lastR = r;
                    lastG = g;
                    lastB = b;
                    currentSpanText = char;
                }
            }
            
            if (currentSpanText) {
                lineHtml += `<span style="color: rgb(${lastR},${lastG},${lastB})">${this.escapeHtml(currentSpanText)}</span>`;
            }
            html += lineHtml + '\n';
        }
        return html;
    }
    
    escapeHtml(text) {
        return text
            .replace(/&/g, "&amp;")
            .replace(/</g, "&lt;")
            .replace(/>/g, "&gt;")
            .replace(/"/g, "&quot;")
            .replace(/'/g, "&#039;");
    }
    
    formatTime(seconds) {
        const m = Math.floor(seconds / 60).toString().padStart(2, '0');
        const s = Math.floor(seconds % 60).toString().padStart(2, '0');
        return `${m}:${s}`;
    }
}
