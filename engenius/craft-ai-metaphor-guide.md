---
title: Craft AI 比喻訊息指南
description: 用廚房比喻說清楚 EnGenius Craft AI 與客製樣板：角色對照、對外說法、三條出餐動線，以及僅對內的四層分工與用詞規範。
project: engenius
group: Craft AI
icon: utensils
date: 2026-12-09
layout: doc
---

# Craft AI 比喻訊息指南

用「廚房」比喻說清楚 EnGenius Craft AI 與客製樣板：先看角色對照，再看對外怎麼講、三條出餐動線，最後是只給內部對齊用的四層分工與用詞規範。（來源版本 2026-12-08）

## 怎麼使用這份指南

EnGenius Cloud 是你家的食材庫，API Key 是鑰匙。AI Agent 是你請來的主廚，裝上 Craft AI 就懂 EnGenius 的設備和守則。天天要用的事做成專用料理機，插上 API Key 就能用，平常不用開 AI。

| 區塊 | 適用對象 | 用途 |
|---|---|---|
| 共用：角色對照 | 對內、對外 | 先對齊每個比喻角色對應什麼 |
| 對外：一句話口述版、架構圖、上市前怎麼講 | 對外訊息（客戶、使用者） | 對外說明 Craft AI 與客製樣板（原「對外版」） |
| 共用：三條出餐動線 | 內部對齊（含僅對內講的迴路） | 依需求頻率看三種做法（原「出餐動線圖」） |
| 對內：四層分工、三個去處、別再混淆、用詞切齊 | 僅對內 | 團隊釐清物件邊界與用詞（原「對內版」） |

> **注意：** 僅對內講：「不合用送回廚房改」先只對內講（Message Guide §5.1），對外訊息不要提。

## 共用：廚房比喻角色對照

| 比喻 | 實際對應 | 英文標示 | 說明 | 出現在 |
|---|---|---|---|---|
| 食材庫 | EnGenius Cloud API | API Key · Devices & Data（對內版：Read & Write） | 你家的食材庫；API Key 是鑰匙，決定主廚拿得到哪些食材 | 對內、對外 |
| 廚藝心法與守則 | Craft AI | Skills · Guardrails（對內版：Skills · House Rules） | EnGenius 的廚藝心法與守則，讓主廚懂 EnGenius 的設備；要動你家設備之前會先問你 | 對內、對外 |
| 主廚 | AI Agent（Claude Code / Codex） | AGENT | 你請來的主廚，手藝很好，但沒進過你家廚房；現點現做或照食譜做 | 對內、對外 |
| 菜單與標準食譜 | Cookbook／報告範本 | Menu · Recipes | Cookbook 是菜單，告訴使用者可以點什麼；報告範本是標準食譜，仍須開 AI | 僅對內 |
| 端上桌的菜 | 單次報告／Dashboard（對外稱「單次報告與診斷」） | Report · Dashboard／HTML · Artifact | 當下成果，資料停在做好的那一刻 | 對內、對外 |
| 專用料理機 | 客製樣板（Custom Web Tools） | TOOL | 插 Key 即用，離開廚房、直連 API Key 獨立運作，平常不用開 AI | 對內、對外 |

整體分成兩區：AI 廚房（需開啟 AI Agent）與獨立執行（日常免開 AI）。

## 對外｜一句話口述版

- EnGenius Cloud 是你家的食材庫，API Key 是鑰匙，決定主廚拿得到哪些食材。
- Claude Code、Codex 是你請來的主廚，手藝很好，但沒進過你家廚房。Craft AI 把 EnGenius 的廚藝心法和守則交給它，要動你家設備之前會先問你。
- 天天要用的事做成專用料理機，叫客製樣板，插上 API Key 就能用，平常不用開 AI。

## 對外｜架構圖與兩條路徑

![對外版：EnGenius Cloud API（食材庫）、Craft AI（廚藝心法與守則）、AI Agent（主廚）產出單次報告與診斷；客製樣板（專用料理機）日常直連 API Key、免開 AI](assets/pages/engenius/craft-ai-metaphor-guide/diagram-external.png)

- AI 廚房路徑：處理複雜排錯、健檢報告、跨站分析，或從零打造新工具。
- 獨立工具路徑：把人流看板、設定複製、空中監測、3D 攝影機播放器做成日常網頁工具，平常不用開 AI。

## 對外｜上市前怎麼講

- 上市前客製樣板只在公司內部用，由同事幫客戶操作，不說「自己下載」。
- 上市後客製樣板會放上 Landing Page，使用者可以自己下載使用。

## 共用｜三條出餐動線

![三條出餐動線圖：EnGenius Cloud API 經 AI Agent + Craft AI 分為現點現做與照標準食譜做，合成端上桌的菜；專用料理機（客製樣板）日常直連 API Key，完全繞過 AI 廚房](assets/pages/engenius/craft-ai-metaphor-guide/diagram-flow.png)

| 動線 | 比喻 | 適合 | 做法 |
|---|---|---|---|
| ① 現點現做（Track 1 · Freehand） | 靠 Craft AI 基本功即時解題 | 臨時故障排查、單次跨站追查、特殊客製分析 | 不靠範本，直接靠 Craft AI 內建的 Skill 基本功與安全守則現煮出餐。 |
| ② 照標準食譜做（Track 2 · Standard） | 報告範本 | 一再被要的報告：轉運站營運指標（已驗證），人流 × WiFi、攝影機畫線檢查（測試版） | 仍在 AI 廚房裡做，但報告範本已定好步驟和版面，每次做出來一致。 |
| ③ 做成專用料理機、日常繞過 AI（Track 3 · Custom Web Tools） | 客製樣板（插 Key 即用） | 跨場站天天要用的垂直工具：人流看板、Wi-Fi 設定複製、Wi-Fi 空中監測、Switch 供電與接線、3D 攝影機播放器 | 主廚固化打包後即離開廚房：日常直接插 API Key 跑，不合用才送回廚房改（先只對內講）。 |

## 對內｜四層分工圖

拆清團隊常混淆的四種物件：Craft AI 本體（能力與守則）、Cookbook（菜單）與報告範本（標準食譜，仍須開 AI）、單次報告與 Dashboard（當下成果），以及客製樣板（離開廚房、直連 API Key 獨立運作）。

![對內版四層分工圖：EnGenius Cloud API、Craft AI、Cookbook／報告範本、AI Agent、單次報告／Dashboard 與客製樣板的關係與邊界](assets/pages/engenius/craft-ai-metaphor-guide/diagram-internal.png)

## 對內｜專案做完的三個去處

| 去處 | 比喻 | 說明 |
|---|---|---|
| 留在對話 | 端上桌的菜 | 一次性的診斷結論、單次報告或 Dashboard，資料停在做好的那一刻。 |
| 做成報告範本 | 標準食譜 | 一再被要的報告，把驗證過的做法固定下來，仍在 AI 廚房裡做。 |
| 上架客製樣板庫 | 專用料理機 | 每個據點天天要用的工具，離開廚房，日常直接接 API Key。 |

## 對內｜別再混淆這三件事

- Craft AI ≠ Cookbook：Cookbook 是菜單，告訴使用者可以點什麼。沒有範本，主廚也能現點現做。
- 報告範本 ≠ 單次報告：一個是不含客戶資料的食譜，一個是端上桌的菜。
- 報告範本 ≠ 客製樣板：前者要開 AI Agent，後者日常免開 AI。

## 對內｜用詞切齊

2026-12-07 定案

- 樣板庫正名：客製樣板（Custom Web Tools）。
- 不用英文 template，避免與 Cloud Network Template、報告範本打架。
- 「不合用送回廚房改」先只對內講（Message Guide §5.1）。
