# 影片轉 ASCII 字元動畫工具 - 詳細規格

## .vascii 檔案格式定義
`.vascii` 檔案是本專案的核心儲存格式。它是一個經由 GZIP 壓縮的 JSON 檔案，整合了音訊軌與字元影格資料，結構如下：

```json
{
  "version": "1.0",
  "metadata": {
    "title": "影片標題或檔名",
    "width": 100,
    "height": 40,
    "fps": 30.0,
    "total_frames": 300
  },
  "audio": "BASE64_ENCODED_WAV_BYTES", // 提取的單聲道 16kHz 16-bit PCM WAV 音檔經 Base64 編碼
  "frames": [
    {
      "chars": "@@@%%##...", // 長度為 width * height 的字串，代表該格字元
      "colors": "BASE64_ENCODED_RGB_BYTES" // 長度為 width * height * 3 的 RGB 位元組陣列，經 Base64 編碼
    },
    ...
  ]
}
```

### 色彩與字元渲染邏輯
在讀取 `.vascii` 檔案播放時，播放器根據設定的「色彩模式」來渲染：
- **黑白模式**：忽略 `colors`，使用預設控制台前景顏色（白色）列印 `chars`。
- **彩色模式**：讀取 `colors` 的 RGB 值，對每個字元輸出 `\033[38;2;R;G;Bm` 加上對應字元。
- **反向黑白**：在白色背景上列印黑色字元。
- **反向彩色**：在白色背景上列印彩色字元。
- **綠色矩陣**：根據字元亮度值，在黑色背景上列印不同亮度的綠色字元。

---

## 模組清單與執行順序

| 模組名稱 | 負責檔案 | 相依模組 | 執行順序 |
|---------|---------|---------|---------|
| **module_cmd_player** | `play_in_cmd.py` | 無 | 第一批 (並行) |
| **module_backend** | `app.py` | 無 | 第一批 (並行) |
| **module_frontend** | `templates/index.html`<br>`static/style.css`<br>`static/app.js` | `module_backend` | 第二批 |
| **module_supervisor** | (主控與監管 Agent) | 全部 | 全程監控與整合測試 |

---

## 模組介面定義

### 1. 後端 API 介面 (`app.py`)
- `GET /`：返回首頁前端。
- `POST /api/analyze-youtube`：
  - 輸入：`{"url": "youtube_url"}`
  - 輸出：`{"title": "...", "duration": 120, "thumbnail": "...", "formats": [{"format_id": "...", "resolution": "360p", "note": "..."}]}`
- `POST /api/convert`：
  - 輸入：表單欄位（本地影片檔案或 YouTube URL、下載畫質 ID、寬度、字元集、色彩模式、Sobel 濾鏡開關等）
  - 輸出：開始轉換並返回任務 ID `{"task_id": "..."}`。
- `GET /api/status/{task_id}`：
  - 輸出：`{"status": "processing/completed/failed", "progress": 45, "file_path": "..."}`
- `GET /api/download/{task_id}`：
  - 下載產生的 `.vascii` 檔案。
- `POST /api/play-local`：
  - 輸入：`{"file_path": "vascii_file_path"}`
  - 輸出：`{"status": "playing"}`，並在本機彈出 CMD 視窗播放該檔案。

### 2. CMD 播放器調用介面 (`play_in_cmd.py`)
- 命令列調用格式：`python play_in_cmd.py --file <path_to_vascii> --mode <color_mode>`
- 主要功能：
  1. 解壓並解析指定的 `.vascii` 檔案。
  2. 將音訊 Base64 數據寫入臨時 `.wav` 檔案。
  3. 調用 `winsound.PlaySound(tmp_wav, winsound.SND_ASYNC)`。
  4. 啟動計時器，追蹤播放時間，精準定位影格並用 `\033[H` 列印無閃爍畫面。
  5. 播放完畢後清理臨時檔案。
