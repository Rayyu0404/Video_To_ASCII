# 🎬 Video to ASCII Animation Converter

[![Python Version](https://img.shields.io/badge/python-3.7+-blue.svg)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.94+-green.svg)](https://fastapi.tiangolo.com/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)

這是一個本機運行的**影片轉 ASCII 字元動畫工具**。提供極具科技感的網頁 GUI，支援拖放本地影片（如 MP4）或直接下載/分析 YouTube 影片，將其高壓打包為單一的 `.vascii` 影音檔。您可以在網頁上直接以模擬 CRT 終端機的效果播放，或者在 Windows CMD 中以無閃爍、高畫質彩色/黑白字元形式，與背景音訊高精度同步播放！

---

## 📸 介面與效果預覽

### 1. 現代科技感網頁 GUI (Web UI)
在網頁上拖放上傳、微調解析度、字元集、 Sobel 濾鏡，並即時轉換與預覽：
![Web GUI Preview](docs/images/web_gui_preview.png)

### 2. Windows 終端機 (CMD) 播放效果
在命令提示字元中以無閃爍的 ANSI 逃逸字元高畫質播放（支援聲音同步）：
![CMD Player Preview](docs/images/cmd_player_preview.png)

---

## ✨ 核心特色

- **一鍵下載與解析 YouTube**：直接輸入 URL，可解析並選擇不同畫質（360p, 480p, 720p 等）下載轉換。
- **豐富的參數調校**：
  - **寬度解析度**（例如 80, 100, 120, 150 列）
  - **FPS 幀率限制**
  - **Sobel 邊緣強化濾鏡**（優化細小線條的呈現）
  - **色彩模式**（黑白、真彩色、反向黑白、反向彩色、黑客綠矩陣）
  - **自訂字元集**：可手動輸入任何字串對應灰階亮度。
- **高壓縮率封裝 (.vascii)**：
  - 將影片幀（字元與顏色資料）和音訊檔案（Base64 編碼的 WAV）一併打包，並以 **GZIP** 進行高比例壓縮。
  - 大幅減小檔案體積，利於分享、隨處重播。
- **無閃爍 CMD 彩色渲染**：
  - 使用 Windows Virtual Terminal Processing 機制，以 `\033[H` 游標定位覆寫畫面，不使用 `cls` 清屏，告別傳統 Console 動畫閃爍問題。
  - 串接 Python 內建 `winsound`，畫面追隨聲音時間軸（Time-aligned），拒絕畫音不同步。

---

## 🚀 快速開始

### 1. 安裝相依套件
請確保已安裝 Python 3.7+ 以上版本。克隆專案後，安裝相依程式庫：
```bash
pip install -r requirements.txt
```

### 2. 啟動 Web 服務
執行 `app.py` 來啟動 FastAPI 後端伺服器：
```bash
python app.py
```
啟動後，請以瀏覽器開啟：[http://127.0.0.1:8000](http://127.0.0.1:8000)

---

## 🍏 播放 Bad Apple!! 經典示範

專案中已經隨附一部轉換好的經典 **Bad Apple!!** 字元影片檔（寬度 150，幀率 30fps，帶完整音訊），您可以直接透過命令列播放：

#### 執行以下指令（Windows CMD）：
```powershell
python play_in_cmd.py --file output/bad_apple_150x61.vascii --mode grayscale
```

> 💡 **提示**：色彩模式 `--mode` 可選參數：`grayscale`（黑白）、`color`（彩色）、`reverse_grayscale`（白底黑字）、`reverse_color`（白底彩色）、`matrix`（矩陣綠）。

---

## 📂 專案目錄結構

```text
yt_to_ASCII/
├── app.py              # FastAPI 後端伺服器 (下載/影音分離/影格轉換核心)
├── play_in_cmd.py      # Windows CMD 獨立無閃爍字元播放器
├── requirements.txt    # 專案套件相依表
├── .gitignore          # Git 忽略清單 (忽略快取與多餘 output)
├── output/             # vascii 輸出目錄
│   ├── bad_apple_150x61.vascii  # 隨附的 Bad Apple 演示檔
│   └── .gitkeep
├── temp/               # 影音處理暫存區
│   └── .gitkeep
├── static/             # 前端靜態資源 (含現代感 CRT UI 設計及 app.js)
│   ├── app.js
│   └── style.css
├── templates/          # 前端 HTML 範本
│   └── index.html
├── docs/               # 專案技術規格與開發文件
│   ├── images/         # README 示意圖
│   ├── project_overview.md
│   └── project_detail.md
└── tests/              # 單元測試目錄
    ├── test_backend.py
    └── test_play_in_cmd.py
```

---

## 🔩 `.vascii` 檔案規格

`.vascii` 檔案本質上是經過 GZIP 壓縮的 JSON 物件，結構如下：

```json
{
  "version": "1.0",
  "metadata": {
    "title": "Bad Apple!!",
    "width": 150,
    "height": 61,
    "fps": 30.0,
    "total_frames": 6572
  },
  "audio": "BASE64_ENCODED_WAV_DATA", 
  "frames": [
    {
      "chars": "@@@%%##+=-:.  ",  // 長度為 width * height 的字元字串
      "colors": "BASE64_ENCODED_RGB_BYTES" // 長度為 width * height * 3 的顏色資料
    },
    ...
  ]
}
```

---

## 📝 授權條款

本專案採用 [MIT License](LICENSE) 進行授權。歡迎自由修改與分享！
