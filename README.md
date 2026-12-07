# Comms Docs

個人的工作溝通文件站。原稿是各頁的 `.md`，用 `python3 tools/build.py` 產生對應的 `.html`。發布新頁請用 `tools/publish.py`（見下面「版型與發布」）。

樣式是 [design-guidelines-yoyoyo](https://github.com/terrelyeh/design-guidelines-yoyoyo) 的 doc.css 2.0，搭配 CanCan 手冊的 serif 標題，主色為石板藍綠 `#2f5c59`（在 `assets/doc/site.css` 的 `--brand`；紙色、線條與雙色圖示會跟著 `color-mix` 微調）。版面寬度只改 `assets/doc/doc.css` 裡的 `--content-width`。

## 網站結構

根目錄的 `index.html` 是專案選擇頁，目前有 6 個專案：

| 路徑 | 名稱 | 說明 |
|---|---|---|
| `/engenius/` | EnGenius | 公司產品與平台的溝通文件 |
| `/wanderland/` | 萬華世界 | 萬華世界下午酒場 |
| `/aikyo/` | 愛嬌 | 愛嬌青春製冰室 |
| `/mingchu/` | 名廚 | 名廚相關文件 |
| `/misc/` | 其他 | 不屬於以上專案的文件 |
| `/notes/` | 學習筆記 | 個人的學習、方法與工具筆記 |

每個專案有自己的 `index.html`（列出該專案的分類與文件；沒有文件時顯示空狀態），以及圖庫頁 `/<project>/gallery.html`（從專案頁右上角「圖庫」進去）。頁面檔案放在對應資料夾，例如 `/notes/vcci-automation.html`。專案目錄預設是卡片網格；若 `tools/projects.json` 加上 `"index_layout": "list"`，該專案改成一行一篇的列表（標題、摘要、日期），適合篇數較多的專案。目前只有學習筆記用列表。列表頁頂有搜尋框（依標題與摘要即時篩選）和分類篩選按鈕。

舊網址（例如 `/vcci-automation.html`）會轉向到新路徑：`vercel.json` 在 Vercel 上做 308 轉向；根目錄也留了 HTML 轉向頁，給 GitHub Pages 和本機預覽用。全站 slug 不可重複，以免轉向衝突。

版型範例仍在根目錄：`/layout-doc.html` 等，標了 `unlisted: true`，不出現在專案選擇頁或專案列表。


## 圖庫

每個專案都有自己的圖庫頁（例如 `/engenius/gallery.html`），沒有左側目錄，也不按分類再拆頁；用頁頂標籤篩選（圖表、示意圖、截圖、素材、產品圖、PDF 等）。下面是 3–4 欄縮圖牆；卡片看得到編號、標題、日期和一行說明。點圖片開大圖；點 PDF 會在視窗內預覽（也可以新分頁開啟），都有下載連結。PDF 卡片左上角有小的 PDF 標記。新的在前面，數量多時按月份分組。

每一張圖有一個穩定編號，方便跟 bot 溝通：`EG`（engenius）、`WL`（wanderland）、`AK`（aikyo）、`MC`（mingchu）、`MS`（misc）、`NT`（notes），例如 `EG-001`。刪掉的編號會列入 `retired`，之後不會重用。沒有管理頁；要刪圖就告訴 bot 編號，它跑下面的 `remove` 再重新建置。

清單在 `tools/gallery.json`（`id`、`project`、`title`、`date`、`tags`、`note`、`source`、`file`、`thumb`）。原圖與縮圖在 `assets/gallery/<project>/`。

```
python3 tools/gallery.py add --project engenius --file photo.jpg \
  --title "標題" --tag 素材 --note "一句說明" --date 2026-12-02
python3 tools/gallery.py add --project engenius --file brief.pdf \
  --title "說明書" --tag 素材
python3 tools/gallery.py remove EG-001
python3 tools/gallery.py list [--project engenius]
```

`add` 會自動給下一個編號、複製原檔並做縮圖，預設再跑一次 `build.py`。圖片用 Pillow；PDF 用 poppler 的 `pdftoppm` 轉第 1 頁當縮圖，並自動加上「PDF」標籤。請把分到的編號回報給 Terrel。需要：`pip install Pillow`，以及系統上的 `pdftoppm`（`poppler-utils`）。box 上用 `/workspace/comms-docs-style/venv/bin/python`。

## 圖示與 emoji

內容與介面都不要使用 emoji（正文、標題、表格、首頁卡片、提示框、CSS `content`、原稿與建置輸出都一樣）。

需要圖示時，用 [Font Awesome Free](https://fontawesome.com) 的 Solid／Regular 圖示，把 SVG path 內嵌進 HTML。不要引入 Font Awesome 的 kit、字型或外部 script。圖示資料在 `tools/icons.py`，授權說明在 `assets/doc/FONT-AWESOME-LICENSE.txt`（Icons: CC BY 4.0，Fonts: SIL OFL 1.1，Code: MIT）。

- 專案與文件卡片：在 `tools/projects.json` 或 `tools/pages.json` 的 `icon` 欄位寫圖示名稱（例如 `"book"`），建置時會展開成內嵌 SVG。
- 提示框（注意／說明／提示／不要）：在 Markdown 用 `> **注意：** …` 這類文字前綴，建置時加上對應圖示。
- 正文裡的狀態圖示：寫短碼 `:ok:`、`:no:`、`:green:`、`:yellow:`、`:red:`、`:auto:`、`:user:`、`:wait:`，會變成有標示意義的內嵌 SVG。

圖示預設帶雙色效果（`html.icons-duotone`：滿色 Solid 圖示 + 同色約 16% 透明的圓角方底，模擬 Duotone 的兩層，只用 Free 圖示）。要還原單色，從 `tools/build.py` 兩個 `<html>` 標籤去掉 `icons-duotone` 這個 class，再跑一次建置。

改完 `.md` 後重新跑 `python3 tools/build.py`。不要把 emoji 加回原稿或模板。

## 版型與發布

所有版型共用同一套字體（Source Serif 4／思源宋體標題、Noto Sans 內文）、顏色、字級和行高，只有「欄寬」和「結構元件」不同。不是每一頁都該有左側目錄，依內容挑版型：

| layout | 欄寬 | 什麼時候用 | 特色 |
|---|---|---|---|
| `doc`（預設） | 1100 | 長篇參考文件、手冊、架構與評估報告 | 章節 5 個以上自動出現左側目錄；`toc: true／false` 可強制 |
| `article` | 720 | 短文、想法筆記、決策紀錄 | 單欄置中、沒有目錄；一般引用變大引言 |
| `guide` | 880 | SOP、操作步驟、設定教學 | `## 1. 標題` 或 `## 步驟 1 標題` 變成編號步驟，頁首自動有「步驟一覽」；最上層編號清單是圓形數字；`- [ ]` 是可勾選清單卡 |
| `compare` | 1280 | 方案比較、選項矩陣、功能對照 | 寬表格（斑馬紋、首欄粗體）；front matter `recommend: 3` 把第 3 欄標成推薦欄；卡片並排 |
| `brief` | 1100 | 一個螢幕看完的摘要、週報、決策結論 | 大標題、`::: stats` 數字卡、每個 `##` 變成兩欄面板；建議最多 6 段、約 2400 字 |
| `html` | 原樣 | 別的 bot／工具做好的完整 HTML（例如 claude.ai artifact） | 頁面原封不動，左下角加「回到 Comms Docs」小標籤；`--normalize-fonts` 可統一成站台字體 |

每個版型都有範例頁，網址是 `/layout-doc.html`、`/layout-article.html`、`/layout-guide.html`、`/layout-compare.html`、`/layout-brief.html`、`/layout-html.html`。它們標了 `unlisted: true`，**不會出現在首頁**，但網址可以直接開。`.md` 原稿可以直接複製來改。

### Markdown 寫法

- front matter（發布工具會幫你寫，手寫也可以）：`title`、`description`、`project`、`group`、`icon`、`date`、`layout`，可選 `start: true`、`toc`、`recommend`、`unlisted: true`。沒寫 `layout` 就是 `doc`。`project` 以檔案所在資料夾為準。
- `unlisted: true`：這一頁**不列入專案列表**，網址仍可直接開啟。整個分類的頁面如果都是 unlisted，該分類也不會出現。要再列出來，刪掉這個欄位後重新建置。
- 提示框、狀態短碼 `:ok:` `:no:` `:wait:`、勾選清單、mermaid 圖：所有版型通用，寫法見上面「圖示與 emoji」。
- 卡片（所有版型）：
  ```
  ::: cards
  ### 標題
  說明文字
  ### 另一張
  說明文字
  :::
  ```
- 數字卡（所有版型，`brief` 最常用）：
  ```
  ::: stats
  - **42%** 轉換率提升
  - **3 天** 上線時間
  :::
  ```

### 發布一頁

需要 Python 3.9 以上和：`pip install markdown-it-py mdit-py-plugins beautifulsoup4 lxml Pillow`（發布圖示時要連網路，從 Font Awesome Free 補圖示路徑；Pillow 給圖庫縮圖用）。圖庫若要上 PDF，系統還要有 `pdftoppm`（poppler-utils）。

```
python3 tools/publish.py --list-projects                  # 現有專案
python3 tools/publish.py --list-groups --project notes    # 該專案的分類與版型
python3 tools/publish.py --list-icons                     # 已內建的圖示

python3 tools/publish.py --src <檔案.md|檔案.html> --project <id> --group "<分類>" --name <slug> --layout <doc|article|guide|compare|brief|html> \
    [--new-group "新分類名"] [--title "..."] [--description "..."] [--icon <fa名稱>] [--date YYYY-MM-DD] \
    [--protect] [--unlisted] [--strip-emoji] [--normalize-fonts] [--no-bar] [--asset 圖片檔 ...] [--overwrite] [--check]
```

- `--project` **必填**，必須是現有專案 id（`engenius`、`wanderland`、`aikyo`、`mingchu`、`misc`、`notes`）。**先問使用者要放哪個專案**，再問分類。
- `--group` 一定要用該專案的現有分類，要新分類用 `--new-group`。不要自己猜。
- `--name` 是網址：`--project notes --name my-note` → `/notes/my-note.html`。小寫英數與連字號；全站 slug 不可重複。
- `--layout` 省略時：`.md` 是 `doc`、`.html` 是 `html`。
- `--check` 只檢查（emoji、圖示、分類、檔名），不寫任何檔案。
- 來源有 emoji 會直接失敗；加 `--strip-emoji` 才會自動移除。圖示用 `--icon`（Font Awesome Free solid 的名稱，例如 `book`、`list-check`）；不在 `tools/icons.py` 的 Free 圖示會自動補進去，不是 Free 的會失敗。
- `--protect` 把這一頁加進 `middleware.js` 的 `PROTECTED`（要有密碼才能看）。
- `--unlisted` 把這一頁標成 `unlisted: true`：不列入專案列表，網址仍可直接開。覆蓋已是 unlisted 的頁面時，即使沒加這個旗標也會維持不列出。
- 工具會：寫入 `<project>/<name>.md`（加 front matter）或 `.html`、更新 `tools/pages.json`／`tools/groups.json`、重建該頁、專案 index 與根目錄 index、印出上線後的網址。出錯會還原設定檔。
- **不會 commit 也不會 push。** 發布後自己 `git add -A && git commit`，推到分支會有預覽網址，合併到 `main` 才是正式站。
- 圖片：外部網址直接用；本機圖片用 `--asset`，會放進 `assets/pages/<project>/<name>/`，原稿裡的連結寫成 `assets/pages/<project>/<name>/檔名.png`（建置時會改成正確的相對路徑）。Markdown 裡的 `assets/...` 一律寫成從 repo 根目錄算起的路徑。

整站檢查：`python3 tools/build.py --check`（掃所有原稿與獨立頁面的 emoji）。

### 新增版型

1. 在 `assets/doc/layouts.css` 加 `.layout-<名稱>` 的樣式（欄寬寫在 `body.layout-<名稱> { --w-text: …; }`）。
2. 在 `tools/meta.py` 的 `LAYOUTS` 加一行；需要自動生成的結構（像 guide 的步驟一覽）寫在 `tools/build.py` 的 `convert()`。
3. 在 `tools/publish.py` 的 `DEFAULT_ICON` 加預設圖示，再做一個 `layout-<名稱>` 範例頁。

