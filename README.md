# Facebook 社團自動監控程式

這是一個用於自動監控 Facebook 社團貼文的程式，可以即時發現符合特定關鍵字和價格條件的貼文，並透過 Telegram 發送通知。本工具僅供學術研究和個人學習用途。

## 免責聲明

1. **使用限制**：
   - 本工具僅供個人研究和學習用途
   - 不得用於商業用途
   - 使用本工具時請遵守 Facebook 的服務條款和社群守則

2. **資料使用聲明**：
   - 本工具僅用於收集公開資訊
   - 請尊重他人隱私，不得濫用或散布收集到的資訊
   - 使用本工具收集的資料僅供個人參考使用

3. **風險承擔**：
   - 使用者需自行承擔使用本工具的所有風險
   - 開發者不對使用本工具造成的任何損失或法律責任負責
   - 使用本工具代表您同意遵守相關法律法規和平台規則

4. **技術研究目的**：
   - 本工具主要用於研究網路爬蟲技術
   - 用於學習自動化腳本開發
   - 研究網頁解析與資料處理方法
   - API 整合應用研究

## 功能特點

- 自動監控多個 Facebook 社團
- 支援多組關鍵字組合搜尋
- 價格上限過濾
- Telegram 即時通知
- 自動定期檢查（每5分鐘）
- 支援多種價格格式識別

## 安裝需求

1. Python 3.7 或更新版本
2. 必要的 Python 套件：
```bash
pip install playwright requests
```

3. 安裝 Playwright 瀏覽器：
```bash
playwright install
```

## 檔案說明

- `get_fb_cookies.py`: 用於獲取 Facebook 登入憑證
- `scrape_fb_groups_new.py`: 主程式
- `test_telegram.py`: Telegram 機器人測試工具
- `fb_cookies.json`: 儲存 Facebook 登入狀態（程式自動產生）

## 初次設定

### 1. 設定 Facebook 登入

1. 執行 cookie 獲取程式：
```bash
python get_fb_cookies.py
```
2. 在彈出的瀏覽器中手動登入 Facebook
3. 登入完成後按 Enter，程式會自動儲存登入狀態

### 2. 設定 Telegram 通知

1. 在 Telegram 中搜尋 @BotFather 並開始對話
2. 發送 `/newbot` 指令創建新機器人
3. 保存取得的 Bot Token
4. 執行測試程式：
```bash
python test_telegram.py
```
5. 將獲得的 Chat ID 填入設定

### 3. 修改設定

1. 配置 Telegram 參數：
   - 打開 `config.json` 文件
   - 填入你的 Bot Token 和 Chat ID：
```json
{
    "telegram_bot_token": "你的Bot Token",
    "telegram_chat_id": "你的Chat ID"
}
```
   - 注意：不要將此文件分享或上傳到公開場所

2. 設定要監控的社團：
```python
GROUP_DEFINITIONS = [
    {"name": "社團名稱", "id": "社團ID"},
    # 可以添加多個社團
]
```

3. 設定關鍵字和價格：
```python
KEYWORDS_LIST = [
    ["關鍵字1", "關鍵字2", "價格上限"],
    # 例如: ["GTX1660TI", "2500"],
]
```

## 執行程式

```bash
python scrape_fb_groups_new.py
```

程式會：
- 每5分鐘自動檢查一次新貼文
- 符合條件時透過 Telegram 發送通知
- 顯示執行狀態和下次檢查倒數
- 使用 Ctrl+C 可以優雅地停止程式

## 通知格式

當發現符合條件的貼文時，會發送包含以下信息的通知：
- 商品關鍵字
- 實際價格與預算比較
- 賣家資訊
- 社團名稱
- 貼文連結
- 發現時間

## 注意事項

1. 請確保 `fb_cookies.json` 的登入狀態有效
2. Facebook 登入狀態可能會過期，需要重新執行 `get_fb_cookies.py`
3. 建議定期檢查程式運行狀態
4. 如遇到問題可以查看程式輸出的錯誤信息

## 常見問題

1. Facebook 登入失效：
   - 重新執行 `get_fb_cookies.py` 更新登入狀態

2. Telegram 通知失敗：
   - 確認 Bot Token 和 Chat ID 正確
   - 確保已經和機器人開始對話（發送 /start）

3. 找不到貼文：
   - 檢查社團 ID 是否正確
   - 確認是否已加入該社團
   - 檢查關鍵字設定是否正確

## 更新日誌

- 2024-11-02: 
  - 加入自動重複執行功能
  - 改用 Telegram 通知
  - 優化價格識別邏輯
  - 增加錯誤處理機制