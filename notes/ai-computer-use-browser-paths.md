---
title: AI computer use 與瀏覽器自動化的技術路徑
description: computer use 為什麼會鎖住滑鼠、四種技術路徑，以及瀏覽器自動化的五種路徑與雲端瀏覽器：用「怎麼看、在哪動手、用誰的身分」三個問題分類。
project: notes
group: AI 顧問與 Agent
icon: display
date: 2026-12-08
layout: doc
---

# AI computer use 與瀏覽器自動化的技術路徑

這篇整理 AI 的 **computer use**（讓 AI 操作電腦桌面）和**瀏覽器自動化**各有哪些技術路徑。起因是一個觀察：有些 computer use 在執行時，你的滑鼠會動不了。答案藏在「它在哪裡動手」這一層，而同一個問題也貫穿瀏覽器工具。

## 為什麼有些 computer use 會鎖住滑鼠

- **原因**：電腦上只有一個游標和一個鍵盤焦點。
- **這類工具怎麼做**：直接在你的桌面上「代替你」移動滑鼠、按鍵盤。流程是：截圖，算出要點的座標，再點下去。
- **為什麼要鎖**：如果中途你動了滑鼠或切換視窗，它剛算好的座標就作廢了。所以很多工具會乾脆鎖住你的輸入，或者叫你別碰。
- **推論**：如果工具跑在另一台隔離的機器上，就不會跟你搶滑鼠。這也是下面第 3 種路徑存在的理由。

## Computer use 的四種技術路徑

### 1. 看畫面 + 操作你真實的滑鼠鍵盤

- **原理**：截圖給模型，模型回傳「點 (x,y)」或「輸入文字」，再由系統模擬滑鼠和鍵盤事件。
- **特點**：什麼 app 都能操作，但速度慢，畫面一變就容易點錯，而且會跟你搶滑鼠。
- **代表**：Anthropic Computer Use 在你本機執行時、Open Interpreter 的 OS 模式、UI-TARS Desktop、Simular Agent S。

### 2. 讀無障礙介面（Accessibility API）

- **原理**：作業系統會替每個視窗產生一棵結構化的「元件樹」（按鈕、文字框、名稱），原本是給螢幕報讀器用的。macOS 叫 AX API，Windows 叫 UI Automation（UIA）。AI 讀這棵樹，直接對元件下「按下」的指令。
- **特點**：比看圖準、比較快，很多動作不用真的移動游標。缺點是有些 app 的元件樹寫得很爛，或者根本沒有。
- **代表**：Microsoft UFO（UIA 搭配視覺）、Peekaboo（macOS，截圖搭配 AX）、各種 macOS-use 類專案。

### 3. 在隔離的虛擬桌面操作

- **原理**：開一台虛擬機、Docker 或雲端桌面，AI 在那台機器上用第 1 或第 2 種方式操作。
- **特點**：完全不影響你的滑鼠，也比較安全；但那台機器沒有你本機的登入狀態和檔案。
- **代表**：ChatGPT agent（前身是 Operator）、Manus、Anthropic 官方的 Docker 範例、E2B Desktop、Cua。Grok Bot 自己用來做事的電腦也屬於這種。

### 4. 腳本層：其實不算「看畫面」

- **原理**：透過 AppleScript、Shortcuts、終端機指令，直接叫 app 做事。
- **特點**：最快、最穩，但只限有開放腳本介面的 app。你的 mac-control 就屬於「從終端機下指令」這一層。

> **重點：** 能走 API、CLI 或 MCP 就不要用 computer use；computer use 是最後的萬用手段，代價是速度慢又不穩定。

## 瀏覽器自動化的五種路徑

### 1. 傳統程式控制（不一定有 AI）

- **原理**：瀏覽器本身開了控制通道，主要是 Chrome 的 **CDP**（Chrome DevTools Protocol）和業界標準 **WebDriver／WebDriver BiDi**。程式透過這些通道開網頁、找元素、點擊。
- **代表**：**Playwright**、Puppeteer、Selenium。你用的 Playwright CLI 就在這一層。

### 2. AI + 結構化網頁快照（目前的主流）

- **原理**：底層一樣走 CDP，只是把網頁轉成精簡的「無障礙樹」或 DOM 快照，每個元素給一個編號（ref）。模型讀的是文字，回傳的指令是「點 ref=e12」。
- **特點**：比看截圖便宜又準，而且可以在背景跑，不需要佔用你的螢幕。
- **代表**：**Playwright MCP**、**agent-browser**（你在用的，就是這種做法）、browser-use、Stagehand、Chrome DevTools MCP。

### 3. AI 看截圖點座標

- **原理**：跟 computer use 第 1 種一樣，只是範圍限定在瀏覽器裡。
- **代表**：OpenAI 的 CUA 模型、Gemini 的 Computer Use 模型、Anthropic computer use 拿來操作瀏覽器時。
- **實務上**：很多工具會混用第 2 和第 3 種，先讀結構，讀不懂的地方再看圖。

### 4. 瀏覽器擴充功能（在你自己的瀏覽器裡跑）

- **原理**：裝一個擴充功能，用 Chrome 的 extension 或 debugger API 操作分頁。
- **最大好處**：**直接沿用你已經登入的帳號**。
- **代表**：Claude in Chrome、Nanobrowser、Playwright MCP 的 extension 模式。

### 5. AI 原生瀏覽器

- **原理**：把 agent 直接做進瀏覽器裡。它看得到你所有的分頁，也帶著你的登入狀態。
- **代表**：Perplexity **Comet**、OpenAI **ChatGPT Atlas**、**Dia**、Opera Neon、Edge 的 Copilot Mode、Chrome 內建的 Gemini。
- **最大的風險**：**提示注入（prompt injection）**，網頁裡藏的文字可能騙 AI 用你的帳號做事。

### 另外一類：雲端瀏覽器基礎設施

- **代表**：Browserbase、Browserless、Steel、Hyperbrowser。
- **做法**：它們幫你在雲端開好瀏覽器，給一個 CDP 連線網址，讓上面第 2、第 3 種的工具接上去用。
- **對照**：等於瀏覽器版的 computer use 第 3 種（隔離的虛擬桌面）。

## 路徑比較表

| 範圍 | 路徑 | 看的方式 | 在哪動手 | 用誰的身分 | 代表工具 |
|---|---|---|---|---|---|
| Computer use | 1. 看畫面 + 真實滑鼠鍵盤 | 截圖（像素） | 你真實的桌面，會搶滑鼠 | 你本機已登入的帳號 | Anthropic Computer Use（本機執行時）、Open Interpreter OS 模式、UI-TARS Desktop、Simular Agent S |
| Computer use | 2. 無障礙介面（AX／UIA） | 元件樹（結構） | 你的電腦，但很多動作不用真的移動游標 | 你本機已登入的帳號 | Microsoft UFO、Peekaboo、各種 macOS-use 類專案 |
| Computer use | 3. 隔離的虛擬桌面 | 用 1 或 2 的方式 | 虛擬機、Docker 或雲端桌面 | 那台機器自己的環境，沒有你本機的登入 | ChatGPT agent、Manus、Anthropic Docker 範例、E2B Desktop、Cua |
| Computer use | 4. 腳本層 | 不看畫面 | 透過腳本介面或終端機下指令 | 你本機 | AppleScript、Shortcuts、mac-control |
| 瀏覽器 | 1. 程式控制（CDP／WebDriver） | 程式依選擇器找元素 | 瀏覽器控制通道 | 看程式怎麼啟動瀏覽器 | Playwright、Puppeteer、Selenium、Playwright CLI |
| 瀏覽器 | 2. AI + 結構化快照 | 無障礙樹或 DOM 快照（ref 編號） | 背景跑，不佔用你的螢幕 | 看連到哪個瀏覽器 | Playwright MCP、agent-browser、browser-use、Stagehand、Chrome DevTools MCP |
| 瀏覽器 | 3. AI 看截圖點座標 | 截圖（像素） | 瀏覽器畫面 | 看連到哪個瀏覽器 | OpenAI CUA 模型、Gemini Computer Use 模型、Anthropic computer use |
| 瀏覽器 | 4. 擴充功能 | 在你的瀏覽器裡讀取分頁 | 你自己的瀏覽器 | 你已登入的帳號 | Claude in Chrome、Nanobrowser、Playwright MCP extension 模式 |
| 瀏覽器 | 5. AI 原生瀏覽器 | agent 內建在瀏覽器裡，看得到所有分頁 | 瀏覽器本身 | 你已登入的帳號（有提示注入風險） | Perplexity Comet、ChatGPT Atlas、Dia、Opera Neon、Edge Copilot Mode、Chrome 內建 Gemini |
| 瀏覽器 | 雲端瀏覽器基礎設施 | 由接上去的工具決定 | 雲端瀏覽器 | 雲端環境 | Browserbase、Browserless、Steel、Hyperbrowser |

> **說明：** 表格是把原對話裡提到的原理整理成欄位；原對話沒有明講的格子（例如程式控制用誰的身分），標成「看程式怎麼啟動瀏覽器」這類中性說法，不代表查證過的結論。

## 決策流程圖

```mermaid
flowchart TD
    Q[AI 要操作一個東西] --> A{有 API、CLI 或 MCP？}
    A -->|有| API[直接呼叫：最快最穩]
    A -->|沒有，是網頁| B{要用你的登入嗎？}
    B -->|要| EXT[擴充功能或 AI 瀏覽器]
    B -->|不用| DOM[CDP + 結構化快照，例如 agent-browser]
    A -->|沒有，是桌面 app| C{能不能隔離？}
    C -->|能| VM[虛擬桌面]
    C -->|不能| AX[無障礙 API，最後才用看圖加搶滑鼠]
```

## 分類時看這三個問題就好

- **它怎麼「看」？** 看截圖像素，還是讀結構（無障礙樹或 DOM）？
- **它在哪裡「動手」？** 你真實的桌面（會搶滑鼠），還是隔離的機器？
- **它用誰的身分？** 你已經登入的帳號（方便但風險高），還是一個乾淨的新環境？

## 這次學到的概念

- **感知層和行動層要分開看**：每個工具都是「看的方式」加「動手的方式」的組合。
- **結構化資料比像素可靠**：看截圖是看不懂結構時的萬用退路，不是首選。
- **便利和風險是綁在一起的**：越是用你本人的登入和桌面，越方便，出事時的影響也越大。

## 小練習

你常用的 **agent-desktop**，你猜它屬於哪一種路徑？可以從「它跑的時候你的滑鼠能不能動」來判斷。

## 來源

- 2026-12-08 與阿工 · 工具實驗員的對話：AI computer use 與瀏覽器自動化的技術路徑
