# CMD 播放器模組 (module_cmd_player) 需求規格

## 負責檔案
- `play_in_cmd.py`

## 功能描述
這是一個獨立執行的 Python 腳本。它負責解析 `.vascii` 檔案，提取其音軌並調用 Windows 內建音效，同時以無閃爍、高精度的 ANSI 彩色字元在 CMD 視窗中渲染播放。

## 輸入 / 輸出
- **輸入**：
  - 命令列參數 `--file`：`.vascii` 格式檔案的路徑。
  - 命令列參數 `--mode`（選填）：覆寫播放的色彩模式（黑白、彩色、反向黑白、反向彩色、綠色矩陣）。
- **輸出**：
  - CMD 控制台標準輸出（包含帶有色彩的 ANSI 字元流）。
  - 背景播放的音樂。

## 相依模組
- 無相依。這是一個完全獨立的腳本，可被後端（`app.py`）透過 `subprocess.Popen` 調用，也可以由使用者直接在 CMD 執行。

## 實作要求
1. **啟用 ANSI 支持**：
   - 必須使用 `ctypes` 調用 Windows kernel32 API 啟用 `ENABLE_VIRTUAL_TERMINAL_PROCESSING` (0x0004)。
2. **音訊提取與播放**：
   - 解析 `.vascii` 檔案（以 `gzip` 與 `json` 庫讀取）。
   - 將音訊 Base64 數據解碼並寫入臨時 `.wav` 檔案。
   - 使用 `winsound.PlaySound(temp_wav_path, winsound.SND_ASYNC)` 開始背景播放。
3. **無閃爍影格同步渲染**：
   - 記錄音樂播放開始的基準時間 `start_time = time.time()`。
   - 在主循環中，計算已播放時間 `elapsed = time.time() - start_time`。
   - 根據 `elapsed * fps` 計算當前應該渲染的影格索引。
   - 使用 `\033[H`（移至左上角）替代 `cls`，接著一口氣列印該格的所有字元與 ANSI 顏色碼。
   - 色彩碼使用 True Color `\033[38;2;R;G;Bm` 重置為預設色彩 `\033[0m`。
4. **異常處理與清理**：
   - 捕獲 `KeyboardInterrupt` (Ctrl+C)，退出時自動呼叫 `winsound.PlaySound(None, 0)` 停止播音。
   - 退出時，必須徹底刪除臨時 `.wav` 檔。

## 測試要求

### 測試工具
- 使用 Python 內建的 `unittest` 模組或簡單腳本進行功能測試。

### 測試情境

#### 測試情境 1：無閃爍彩色播放驗證
- **輸入**：一個小型測試用的 `.vascii` 檔案。
- **預期輸出**：控制台無閃爍地印出帶彩色的 ASCII 動畫，背景有音樂響起。
- **偏差範圍**：無。

#### 測試情境 2：Ctrl+C 中斷與資源清理
- **輸入**：在播放過程中按下 Ctrl+C。
- **預期輸出**：音樂停止，CMD 視窗乾淨退出，且臨時目錄中的 `.wav` 檔案已被刪除。
- **偏差範圍**：無。
