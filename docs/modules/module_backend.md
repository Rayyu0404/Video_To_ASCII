# 後端服務模組 (module_backend) 需求規格

## 負責檔案
- `app.py`

## 功能描述
提供 FastAPI 本機伺服器，負責與前端 Web UI 通訊。處理影片上傳、YouTube 連結解析與畫質選擇、將影片轉換為 ASCII 影格並提取音訊編碼、打包生成 `.vascii` 檔案，以及開啟新的 CMD 視窗調用 `play_in_cmd.py`。

## 輸入 / 輸出
- **輸入**：
  - 本地影片檔案（透過 Web 上傳）。
  - YouTube 影片連結（包含所選的畫質格式 ID）。
  - 各種轉換參數（字元集、解析度、色彩模式、Sobel 開關）。
- **輸出**：
  - 打包完成的 `.vascii` 檔案。
  - API 狀態更新。
  - 啟動的本機 CMD 播放進程。

## 相依模組
- 與 `module_cmd_player` 有運行相依（`app.py` 需要在後台啟動 `play_in_cmd.py`）。

## 實作要求
1. **靜態資源託管**：
   - 託管 `templates/` 和 `static/` 資源。
2. **YouTube 解析與下載**：
   - 使用 `yt-dlp` 的 `extract_info` 解析連結，回傳標題、縮圖與畫質列表。
   - 根據使用者選擇下載對應畫質，並使用 `ffmpeg` (透過 `imageio-ffmpeg`) 提取音軌為 16kHz 16-bit 單聲道 PCM WAV。
3. **影片轉 ASCII 影格演算法**：
   - 使用 OpenCV 讀取影片。
   - 對每一影格進行縮放，將寬度調整為指定的 Columns (如 100)，高度按比例縮放（字元寬高比通常為 0.55，需要高度乘上修正係數 0.55 以防拉長）。
   - 如果啟用 Sobel 濾鏡，對影格先進行 Sobel 邊緣強化運算。
   - 計算每個像素點的亮度，對應到選擇字元集的索引，生成字元陣列。
   - 提取對應像素的 RGB 資訊。
   - 將影格的字元字串與 RGB 位元組（經 Base64）寫入影格列表。
4. **.vascii 封裝與下載**：
   - 將影格列表與 WAV 音軌（Base64）寫入 JSON，並使用 `gzip` 壓縮寫入磁碟。
5. **啟動 CMD 播放器**：
   - 接收到播放請求時，調用 `subprocess.Popen(["start", "cmd", "/c", "python", "play_in_cmd.py", "--file", file_path], shell=True)` 開啟獨立 CMD 視窗。

## 測試要求

### 測試工具
- 使用 `pytest` 或自製測試指令碼發送 API 請求。

### 測試情境

#### 測試情境 1：YouTube 解析 API 測試
- **輸入**：YouTube 網址 `https://www.youtube.com/watch?v=5IxTqipmnOE` (或其他可用影片)。
- **預期輸出**：返回包含標題、格式列表的 JSON 結構。
- **允許偏差**：無。

#### 測試情境 2：影片 ASCII 轉換與 `.vascii` 生成
- **輸入**：上傳一個 5 秒的 MP4 影片，寬度設定 80，無音訊，黑白模式。
- **預期輸出**：伺服器生成一個有效的 `.vascii` 壓縮檔，包含對應寬高和總影格數的 JSON 結構。
- **允許偏差**：轉換時間因影片長度而異，但必須在合理時間內完成。
