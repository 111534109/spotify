# Whisper 語音辨識優化與自動化計畫

## 概述
為了解決使用者回報的辨識語言錯誤（「擱淺」辨識成英文）、手動操作不便以及 UI 樣式問題，我們計畫進行以下優化：
1. **語言辨識提示**：在後端根據歌曲名稱/歌手判斷語言，並提示 Whisper 使用 `zh` (中文)，避免誤判。
2. **自動轉錄/搜尋**：當歌曲開始播放且無歌詞時，自動觸發背景搜尋與轉錄。
3. **隱藏捲軸與樣式優化**：隱藏歌詞區域的捲軸（如使用者截圖所示），使其視覺更清爽。

## 建議的變更

### 後端 (Flask)

#### [MODIFY] [app.py](file:///c:/Users/asad8/Desktop/spotify/app.py)
1. **`api_transcribe_song`**：加入簡單的字元檢查，如果歌名或歌手包含中文，則將 `language='zh'` 傳遞給 `whisper.transcribe`。
2. **`api_play_info`**：確保返回更準確的 metadata。

### 前端 (HTML/JavaScript/CSS)

#### [MODIFY] [style.css](file:///c:/Users/asad8/Desktop/spotify/static/css/style.css)
1. 隱藏 `#lyrics-container` 的捲軸，改用 `-webkit-scrollbar: none`。
2. 確保視圖切換標籤正確套用。

#### [MODIFY] [main.js](file:///c:/Users/asad8/Desktop/spotify/static/js/main.js)
1. **自動觸發**：在 `playSong` 函式中，如果載入歌曲後 `currentLyrics` 為空，則自動執行 `transcribeWithWhisper()`（可改名為更通用的 `autoGetLyrics()`）。
2. **靜默執行**：自動執行時不顯示 Loading Modal，僅在介面上提示「正在 AI 辨識歌詞...」。

---

## 驗證計畫

### 自動化測試
1. 使用 mock data 測試 JS 的自動觸發邏輯。

### 手動驗證
1. **語言測試**：播放周杰倫「擱淺」，確認 Whisper 是否正確識別為中文。
2. **自動化測試**：隨便點擊一首新歌，確認是否會自動開始辨識歌詞，而無需點擊按鈕。
3. **視覺測試**：檢查歌詞區域在那邊捲動時，是否還有顯眼的灰色捲軸。

