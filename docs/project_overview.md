# 影片轉 ASCII 字元動畫工具 - 專案概覽

## 專案描述
這是一個本機運行的影片轉 ASCII 字元動畫工具。使用者可以透過簡潔、美觀的網頁 GUI，拖放本地影片檔案（如 MP4）或輸入 YouTube 連結（可選擇畫質），將影片預先渲染轉換為高壓縮率的 `.vascii` 格式檔案。該檔案可在網頁預覽播放，或直接在 Windows 命令提示字元 (CMD) 中以無閃爍、高畫質彩色/黑白字元播放，並支援與影片音軌高精度同步。

## 技術棧
- **程式語言**：Python 3.10.9 (後端與播放器) + HTML5 / CSS3 / JavaScript (前端)
- **後端框架**：FastAPI + Uvicorn (本機 Web 伺服器)
- **影像處理庫**：OpenCV (`opencv-python`), NumPy, Pillow (`PIL`)
- **影音處理與下載**：`yt-dlp` (下載 YouTube), `imageio-ffmpeg` / `ffmpeg` (提取音軌)
- **音訊播放**：Python 內建 `winsound` 模組 (支援本機異步播放 WAV)
- **壓縮程式庫**：Python 內建 `gzip` 與 `json`
- **前端樣式**：純 CSS (Vanilla CSS)，提供磨砂玻璃風格與 CRT 終端機模擬特效

## 核心功能清單
1. **本地影片上傳/拖放**：支援 drag-and-drop 本地影片（如 MP4 等常見格式）。
2. **YouTube 連結分析與下載選擇**：輸入 YouTube 連結後，解析可用格式與解析度（如 360p, 480p, 720p），讓使用者選擇下載。
3. **詳細轉換參數配置**：
   - 寬度解析度（字元列數，例如 80, 100, 120, 150）
   - 影格率 (FPS) 限制
   - 邊緣強化 (Sobel 濾鏡) 開關
   - 色彩模式：黑白 (Grayscale on Black)、彩色 (True Color on Black)、反向黑白 (Black on White)、反向彩色 (True Color on White)、綠色矩陣 (Matrix Green)
   - 字元集：預設多組字元集，並提供自訂字元集輸入框
4. **.vascii 預先渲染與儲存**：
   - 預先渲染整部影片的影格字元與色彩。
   - 將 ASCII 影格與音訊 (WAV 經 Base64 + GZIP) 打包為單一壓縮檔案 (`.vascii`)，大幅減小體積並方便分享與重複播放。
   - 支援在 GUI 中下載保存 `.vascii` 檔案，或上傳已有的 `.vascii` 檔案直接播放。
5. **網頁 Terminal 預覽播放**：在網頁上模擬 CRT 終端機效果，即時渲染播放 ASCII 影片與聲音。
6. **本機 CMD 無閃爍彩色播放**：
   - 從網頁點擊或透過命令列，開啟新的 Windows CMD 視窗。
   - 啟用 Windows Virtual Terminal Processing。
   - 使用 `\033[H` 游標重定位進行無閃爍播放。
   - 配合 `winsound` 背景播放，精準對齊音訊時間戳進行畫面渲染。

## 非功能需求
- **無閃爍渲染**：CMD 播放不可使用 `cls` 清除螢幕，必須使用游標控制碼。
- **高壓縮率**：`.vascii` 檔案必須經過 GZIP 壓縮，以實現「非常小的文字影片檔」。
- **影音同步**：影格必須依據音訊的播放時間軸進行同步，不得因 console 渲染延遲而累積時差。
- **美觀 GUI**：介面需具備現代科技感與精美動畫，包含發光特效與 CRT 模擬器。

## 開發限制與規範
- 工作目錄為 `c:\Users\Rayyu\Desktop\DEV\yt_to_ASCII`。
- 本機 Python 環境已安裝 `numpy`, `opencv-python`, `yt-dlp`, `pillow`, `fastapi`, `uvicorn`, `imageio`, `imageio-ffmpeg`。
- 程式必須有良好的異常處理，防止影片格式不相容或下載超時導致崩潰。
