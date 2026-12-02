# Comms Docs

個人的工作溝通文件站。原稿是各頁的 `.md`，用 `python3 tools/build.py` 產生對應的 `.html`（檔名與網址不變）。

樣式是 [design-guidelines-yoyoyo](https://github.com/terrelyeh/design-guidelines-yoyoyo) 的 doc.css 2.0，搭配 CanCan 手冊的 serif 標題與朱紅主色。版面寬度只改 `assets/doc/doc.css` 裡的 `--content-width`。

## 圖示與 emoji

內容與介面都不要使用 emoji（正文、標題、表格、首頁卡片、提示框、CSS `content`、原稿與建置輸出都一樣）。

需要圖示時，用 [Font Awesome Free](https://fontawesome.com) 的 Solid／Regular 圖示，把 SVG path 內嵌進 HTML。不要引入 Font Awesome 的 kit、字型或外部 script。圖示資料在 `tools/icons.py`，授權說明在 `assets/doc/FONT-AWESOME-LICENSE.txt`（Icons: CC BY 4.0，Fonts: SIL OFL 1.1，Code: MIT）。

- 首頁卡片：在 `tools/pages.json` 的 `icon` 欄位寫圖示名稱（例如 `"book"`），建置時會展開成內嵌 SVG。
- 提示框（注意／說明／提示／不要）：在 Markdown 用 `> **注意：** …` 這類文字前綴，建置時加上對應圖示。
- 正文裡的狀態圖示：寫短碼 `:ok:`、`:no:`、`:green:`、`:yellow:`、`:red:`、`:auto:`、`:user:`、`:wait:`，會變成有標示意義的內嵌 SVG。

圖示預設帶雙色效果（`html.icons-duotone`：滿色 Solid 圖示 + 同色約 16% 透明的圓角方底，模擬 Duotone 的兩層，只用 Free 圖示）。要還原單色，從 `tools/build.py` 兩個 `<html>` 標籤去掉 `icons-duotone` 這個 class，再跑一次建置。

改完 `.md` 後重新跑 `python3 tools/build.py`。不要把 emoji 加回原稿或模板。
