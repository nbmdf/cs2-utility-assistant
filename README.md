# CS2 Utility Assistant（Cache）

CS2 戰術道具查詢平台，第一版只收錄 Cache 一張地圖。

## 啟動

```powershell
cd cs2_utility
.\.venv\Scripts\streamlit.exe run app.py
```

第一次在新電腦上執行時，要先建立環境：

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

## 在 Colab 執行

用 Google Colab 開啟 `CS2_Utility_Assistant_Colab.ipynb`，由上往下依序執行。
資料會自動存到雲端硬碟的 `CS2_Utility_Assistant` 資料夾，下次執行時自動讀回來。

Colab 上的修改不會回到 GitHub 或自己的電腦；雲端硬碟已有資料時，也不會自動換成 GitHub 上的新道具，要在步驟 1-1 勾選「改用GitHub的資料」。

## 頁面

- **雷達查詢**：雷達圖上會標出每個道具的落點。點一個落點，會用虛線連到各個投擲起點；再點一個起點，就能看到完整教學。左側可以依陣營、道具種類、關鍵字篩選。
- **我的收藏**：列出收藏的道具。
- **戰術組合**：把多個道具依順序組成一套戰術。
- **AI 戰術教練**：輸入想打的戰術，AI 從道具庫挑選道具、分配給隊友並排出順序，可以存成戰術組合。需要 Gemini API 金鑰，見下方說明。
- **從遊戲紀錄匯入**：在遊戲裡連續按鍵記錄投擲點和落點，回到網頁再一次整理。
  1. CS2 的啟動選項加上 `-condebug`。
  2. 在遊戲裡設定 `bind "p" "getpos"`。
  3. 每個道具在投擲點按一次 P、在落點按一次 P。
  4. 回到網頁，程式會讀取 `game/csgo/console.log`，依序把每兩筆紀錄配成一個道具，並標在雷達上讓你確認位置。
- **手動新增道具**：一次輸入一筆。投擲點和落點各要貼一次 `getpos` 的輸出，也可以上傳截圖。
- **雷達設定**：上傳雷達底圖，並設定換算參數（`pos_x`、`pos_y`、`scale`）。找不到 overview 檔時，可以用兩點校正反推參數。

## AI 戰術教練

使用 Google Gemini（`google-genai` 套件），程式在 `core/coach.py`，網站和 Colab 共用。

1. 把同陣營的道具整理成清單，每筆給一個代號（U1、U2…），和問題一起交給 AI。
2. 用固定的 JSON 格式限制回答，道具欄位只能填清單裡的代號。
3. 程式再檢查一次，移除不存在或重複的道具。道具不夠時，AI 會列出還缺什麼。

道具數量不多，每次把整份清單交給 AI 即可，所以沒有使用 RAG。

### 設定金鑰

到 [Google AI Studio](https://aistudio.google.com/apikey) 建立 API 金鑰（有免費額度），再選一種方式：

- **直接貼在網頁上**：最簡單，重新整理網頁後要再貼一次。
- **自己的電腦**：建立 `.streamlit/secrets.toml`，內容是 `GEMINI_API_KEY = "你的金鑰"`。這個檔案已被 `.gitignore` 排除。
- **Streamlit Cloud**：到網站的 Settings → Secrets 貼上同一行。所有訪客會共用這組金鑰，程式限制每天最多 50 次。
- **Colab**：左側 🔑 新增名稱為 `GEMINI_API_KEY` 的密鑰。

**不要把金鑰寫進程式或推上 GitHub。** 免費額度的內容可能會被 Google 用來改善產品，請不要輸入個人資料。

預設使用 `gemini-3.8-flash`，額度用完或忙線時改用 `gemini-3.5-flash-lite`。可以用環境變數 `GEMINI_MODEL` 指定其他模型。

## 雷達座標換算

```
雷達像素 x = (世界 x - pos_x) / scale
雷達像素 y = (pos_y - 世界 y) / scale
```

公式裡的「像素」是指目前使用的雷達圖本身的像素，所以換了雷達圖就要重新校正。
參數存在 `data/radar.json`。目前使用的雷達圖是 `assets/radar/cache_callouts.jpg`，這是一張標了地名的 Cache 地圖，尺寸 891×888。

校正方式：到「雷達設定」頁，在遊戲裡選兩個位置各打一次 `getpos`，再到地圖上點出同樣的兩個位置，程式就會算出參數。
校正完，可以在「驗證」區貼一個新的 getpos，檢查地圖上的 ✕ 有沒有出現在你實際站的位置。

## 資料

| 位置 | 內容 |
|---|---|
| `data/utilities.json` | 道具資料的主要來源，可以手動編輯 |
| `data/cs2_utility.db` | SQLite 資料庫，存放道具、收藏與戰術組合 |
| `assets/images/cache/` | 道具截圖 |

手動改過 JSON 之後，執行 `python import_data.py` 同步到資料庫。
如果在 JSON 裡刪了某筆道具，要加上 `--prune`，資料庫裡的那筆才會一起刪掉。

## 在遊戲中取得座標

```
sv_cheats 1
sv_infinite_ammo 1
sv_grenade_trajectory_prac_pipreview 1
getpos
```

`getpos` 會輸出一行 `setpos x y z;setang pitch yaw roll`。把整行貼到「新增道具」頁即可。
查詢頁會把這行顯示成傳送指令，貼進控制台（需先開 `sv_cheats 1`）就能直接傳送到投擲位置。
