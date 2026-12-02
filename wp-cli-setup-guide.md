# 用 AI 編程工具管理 WordPress 網站

> 副標：WP-CLI + SSH 前置設定指南
> 最後更新：2026-03-26

---

## 1. 概述

WP-CLI 是 WordPress 的官方命令列工具。將 WP-CLI 與 SSH 搭配，再加上 AI 編程工具（如 Claude Code、Gemini CLI、Codex 等），你就可以在一個終端機裡用自然語言同時管理 5 個 WordPress 網站。

### 系統架構

```
Your Mac (AI 編程工具)
    |
    | SSH Tunnel
    |
    +------> Server 1 WP-CLI  →  WordPress Site A
    |
    +------> Server 2 WP-CLI  →  WordPress Site B
    |
    +------> Server 3 WP-CLI  →  WordPress Site C
    |
    +------> Server 4 WP-CLI  →  WordPress Site D
    |
    +------> Server 5 WP-CLI  →  WordPress Site E
```

---

## 2. 工程師需要做的事（伺服器端）

以下步驟需要由有伺服器管理權限的工程師完成。每一台伺服器都需要執行一次。

### 2-1 安裝 WP-CLI（每台伺服器都要）

在每一台 WordPress 伺服器上執行以下指令，下載並安裝 WP-CLI：

```bash
# 下載 WP-CLI
curl -O https://raw.githubusercontent.com/wp-cli/builds/gh-pages/phar/wp-cli.phar

# 確認可以正常執行
php wp-cli.phar --info

# 設定執行權限並移到系統路徑
chmod +x wp-cli.phar
sudo mv wp-cli.phar /usr/local/bin/wp

# 驗證安裝成功
wp --version
```

> **說明：** 前置需求：PHP 7.4 以上版本，且 WordPress 已安裝並可正常運作。

> **注意：** 如果 WordPress 安裝在非標準路徑，執行 WP-CLI 指令時請務必加上 `--path=/your/wp/path` 參數。

### 2-2 建立 SSH 使用者（建議）

建議建立一個專用的 AI 操作帳號（例如 `llm`），而非直接使用 root 帳號。命名為 `llm` 可以一眼辨識這是 AI 專用帳號。這個使用者需要有權限執行 WP-CLI 操作 WordPress 安裝目錄下的檔案。

```bash
# 建立 llm 使用者（AI 專用帳號）
sudo adduser llm

# 將使用者加入 www-data 群組，使其有權限操作 WordPress 檔案
sudo usermod -aG www-data llm
```

### 2-3 接收公鑰

工程師需要將使用者提供的公鑰新增到每台伺服器上 `llm` 帳號的 `~/.ssh/authorized_keys` 檔案中。可以手動新增，也可以使用 `ssh-copy-id` 工具。

手動方式：

```bash
# 建立 .ssh 目錄
mkdir -p /home/llm/.ssh

# 將使用者提供的公鑰寫入 authorized_keys
echo "使用者提供的公鑰內容" >> /home/llm/.ssh/authorized_keys

# 設定正確的權限（非常重要）
chmod 700 /home/llm/.ssh
chmod 600 /home/llm/.ssh/authorized_keys
chown -R llm:llm /home/llm/.ssh
```

### 2-4 確認 WP-CLI 可正常運作

切換到 llm 使用者，進入 WordPress 根目錄，確認 WP-CLI 可以正常存取並操作 WordPress：

```bash
# 切換到 llm 使用者
su - llm

# 進入 WordPress 根目錄
cd /var/www/html

# 確認 WordPress 版本
wp core version

# 列出已安裝的外掛
wp plugin list
```

> :ok: 如果兩個指令都能正常輸出結果，表示伺服器端設定完成。請對所有 5 台伺服器重複以上步驟。

---

## 3. 使用者需要做的事（Mac 端）

以下步驟由要使用 AI 編程工具的人在自己的 Mac 上完成。

### 3-1 產生 SSH Key

SSH Key 是一組加密金鑰對，用來在你的 Mac 和伺服器之間建立安全連線，不需要輸入密碼。

```bash
ssh-keygen -t ed25519 -C "your-email@company.com"
# 按 Enter 三次（使用預設路徑、不設定密碼）
```

執行後會產生兩個檔案：

| 檔案 | 說明 |
|---|---|
| `~/.ssh/id_ed25519` | 私鑰 — 留在你的 Mac 上，絕對不要分享給任何人。 |
| `~/.ssh/id_ed25519.pub` | 公鑰 — 交給工程師，讓他們放到伺服器上。 |

複製公鑰內容，傳給工程師：

```bash
cat ~/.ssh/id_ed25519.pub
# 複製輸出的內容，傳給工程師
```

### 3-2 設定 SSH Config

SSH Config 就像是伺服器的電話簿。設定好之後，你只要輸入短名稱（例如 `site-a`）就能連上對應的伺服器，不需要記住 IP 和連接埠。

`~/.ssh/config`：

```
# ~/.ssh/config

Host site-a
    HostName 123.456.789.001
    User llm
    IdentityFile ~/.ssh/id_ed25519
    Port 22

Host site-b
    HostName 123.456.789.002
    User llm
    IdentityFile ~/.ssh/id_ed25519
    Port 22

Host site-c
    HostName 123.456.789.003
    User llm
    IdentityFile ~/.ssh/id_ed25519
    Port 22

Host site-d
    HostName 123.456.789.004
    User llm
    IdentityFile ~/.ssh/id_ed25519
    Port 22

Host site-e
    HostName 123.456.789.005
    User llm
    IdentityFile ~/.ssh/id_ed25519
    Port 22
```

> **注意：** 重要提醒：
> - 將 `HostName` 替換為實際的 IP 位址或網域名稱
> - 將 `User` 替換為實際的 SSH 使用者名稱
> - `Port` 通常是 22，如果不同請向工程師確認

### 3-3 測試連線

設定完成後，逐一測試每台伺服器的連線狀況：

```bash
# 測試 SSH 連線
ssh site-a "echo 'Connected!'"

# 測試 WP-CLI 是否可用
ssh site-a "cd /var/www/html && wp --version"

# 測試 WP-CLI 能否操作 WordPress
ssh site-a "cd /var/www/html && wp plugin list"
```

如果連線失敗，請檢查：

- SSH 金鑰是否已正確新增到伺服器上？
- 伺服器防火牆是否允許 SSH 連線？
- WordPress 路徑是否正確？

---

## 4. 在 AI 編程工具裡使用

完成以上設定後，你就可以在任何 AI 編程工具（Claude Code、Gemini CLI、Codex 等）中用自然語言管理 WordPress 網站了。

### 4-1 你可以直接這樣說

以下依照不同角色整理常見的使用情境，你只要用自然語言告訴 AI 就好。

**行銷人員**

- 「幫我在 site-a 建立一篇新的部落格文章，標題是『2026 Wi-Fi 7 趨勢白皮書』，先存草稿」
- 「把這張產品圖片上傳到 site-b 的媒體庫，標題設為『EAP680 正面圖』」
- 「更新 site-a 產品頁 EAP670 的規格，把天線數量從 4x4 改成 8x8」
- 「列出 site-c 所有分類是『案例研究』的文章」
- 「把 site-a 上這篇草稿文章發布，並設定分類為『產品新聞』」
- 「幫我查 site-b 上所有還在草稿狀態的頁面有哪些」
- 「把五個站上所有提到舊 slogan 『Connect Beyond Limits』的地方全部換成新的『Connecting Intelligently』」
- 「匯出 site-a 所有文章的標題、發布日期和網址，我要做內容盤點」
- 「幫我建立一個新的產品頁面，型號 ECW336，把這份規格表的內容放進去」
- 「site-d 導覽列的選單順序幫我調整一下，把『Solutions』移到『Products』後面」

**IT / 工程師**

- 「幫我檢查 site-a 有哪些外掛需要更新」
- 「檢查 site-c 的 WordPress 核心檔案有沒有被竄改」
- 「幫我看五個站的 PHP 版本和 WordPress 版本」
- 「把 site-d 的 Akismet 外掛更新到最新版」
- 「匯出 site-e 的資料庫備份」
- 「全站搜尋取代 old-domain.com 為 new-domain.com」

---

## 5. 安全注意事項

使用 SSH 連線管理 WordPress 時，請務必注意以下安全要點：

| 項目 | 說明 |
|---|---|
| SSH 金鑰 | 私鑰絕對不離開你的 Mac，任何情況下都不要分享。只提供公鑰給工程師。 |
| 使用者權限 | 使用 `llm` 帳號（AI 專用），避免直接使用 root 帳號操作。 |
| 防火牆 | 如果條件允許，限制只有特定信任的 IP 位址可以透過 SSH 連線到伺服器。 |
| WP-CLI 權限 | SSH 使用者必須擁有正確的檔案讀寫權限，才能正常操作 WordPress 檔案。 |
| 稽核 | 定期檢查伺服器上的 `authorized_keys` 檔案，移除不再需要的公鑰。 |
| 密碼短語 | 如需更高安全性，可為 SSH 金鑰加上密碼短語（passphrase），但自動化操作時需搭配 ssh-agent 使用。 |

---

## 6. 確認清單

逐項確認以下事項皆已完成。勾選狀態會自動儲存在瀏覽器中。

### 伺服器端（工程師）

- [ ] 5 台伺服器皆已安裝 WP-CLI
- [ ] 已建立 `llm` 使用者並設定正確權限
- [ ] 使用者的公鑰已加入 `authorized_keys`
- [ ] `llm` 使用者可正確執行 WP-CLI
- [ ] 防火牆允許 SSH 連線

### 使用者端（Mac）

- [ ] Mac 上已產生 SSH 金鑰
- [ ] 公鑰已傳給工程師
- [ ] SSH Config 已設定完成，包含所有 5 個站台
- [ ] 可免密碼 SSH 連線至所有 5 台伺服器
- [ ] 透過 SSH 執行 WP-CLI 指令可正常運作

---

AI x WordPress Management Guide — Internal Use Only　最後更新：2026-03-26
