---
title: Webhook：誰是傳送端、誰是接收端
description: 網址是接收端的，填在傳送端。用 LINE 通知當例子，分清 Webhook 和一般 API 呼叫的方向。
project: notes
group: 工具開發與部署
icon: arrow-right-arrow-left
date: 2026-12-15
layout: doc
---

# Webhook：誰是傳送端、誰是接收端

建立日期：2026-12-15。目的：釐清 Webhook 的方向，避免把「網址是誰的」和「網址填在哪」搞反。用 cancan 團購系統的 LINE 通知當例子。

> **說明：** 一句話記住：**地址留給寄件人。** 你在購物網站填收件地址，地址是你家的，但填在購物網站上。Webhook 一樣：網址是接收端的，填在傳送端的後台。

## 一般 API 呼叫和 Webhook 差在哪

兩者都是「一方去打另一方的網址」，差別在誰主動、網址是誰的。

| | 一般 API 呼叫（push） | Webhook |
|---|---|---|
| 誰主動送 | 我們 | 對方平台 |
| 網址是誰的 | 對方平台的 | 我們的 |
| 網址寫在哪 | 我們的程式碼 | 對方平台的後台 |
| 什麼時候發生 | 我們想送就送 | 對方有事件才送 |
| 憑證 | 我們要帶對方給的 token | 不用帶 token，但要驗證是不是真的對方送來 |
| cancan 的例子 | Apps Script 推訊息到 LINE 群組 | LINE 把群組事件送到 Apps Script 的 `doPost` |

```mermaid
flowchart LR
  subgraph API["一般 API 呼叫"]
    A1["我們的程式"] -->|我們主動送| B1["對方的 API 網址"]
  end
  subgraph WH["Webhook"]
    B2["對方平台"] -->|有事件才送| A2["我們的網址"]
  end
```

## 設定 Webhook 的順序

順序一定是「接收端先、傳送端後」。接收端還沒有網址，傳送端就沒有東西可填。

1. 在接收端寫好處理程式，例如 Apps Script 的 `doPost(e)`。
2. 把接收端部署出去，拿到一個外部連得到的網址。
3. 到傳送端的後台，把這個網址填進「Webhook URL」。
4. 在傳送端打開 Webhook 開關，按「Verify」測試一次。
5. 事件發生時，傳送端用 POST 把資料送到這個網址。
6. 接收端收到後盡快回 200，告訴傳送端「收到了」。

## 容易搞混的地方

| 容易這樣想 | 實際上 |
|---|---|
| 傳送端產生網址給接收端 | 接收端產生網址，交給傳送端 |
| 「Webhook URL」是傳送端自己的網址 | 是接收端的網址，只是填在傳送端 |
| 接收端要設定「誰會送來」 | 接收端不用知道誰送來，只要在網址等著 |
| 要推訊息出去，就要開 Webhook | 推訊息是一般 API 呼叫，跟 Webhook 無關 |
| 兩邊各有一個 Webhook 開關 | 開關只在傳送端；接收端只有網址 |
| 網址只要我自己打得開就好 | 傳送端的伺服器要連得到，通常要公開存取 |

## 實例：cancan 的 LINE 通知

抓群組 ID 那一次用的是 Webhook；每天的通知用的是一般 API 呼叫。

```mermaid
sequenceDiagram
  participant L as LINE 平台
  participant G as Apps Script 臨時部署
  participant P as Script Properties
  Note over G,L: 設定：接收端先準備網址
  G-->>L: 部署後拿到網址，貼進 LINE Developers 的 Webhook URL
  Note over L,G: Webhook：LINE 是傳送端
  L->>G: 群組有人講話，POST 事件（含群組 ID）
  G->>P: doPost 存下群組 ID
  G-->>L: 回 200
  Note over G,L: 日常推播：我們是傳送端（不是 Webhook）
  G->>L: notify_() 帶 token 呼叫 push API
```

| 角色 | Webhook（抓群組 ID） | 日常推播 |
|---|---|---|
| 傳送端 | LINE 平台 | Apps Script |
| 接收端 | Apps Script 的 `doPost` | LINE 平台 |
| 網址是誰的 | 我們的（臨時部署網址） | LINE 的（`/v2/bot/message/push`） |
| 網址填在哪 | LINE Developers 後台 | Code.gs |

LINE 官方帳號後台和 LINE Developers 都看得到 Webhook 開關，兩邊是**同一個開關**，都在傳送端（LINE）這一側。

## 用 Webhook 要注意的事

- **網址要公開：** 傳送端伺服器沒辦法登入你的帳號。cancan 的臨時部署因此要開「所有人」存取。
- **網址公開就有風險：** 任何人拿到網址都能打。cancan 那個部署同時開得到出貨單，裡面有客人個資，所以抓完 ID 就封存。
- **確認真的是對方送來：** 正式用途的 Webhook 要檢查簽章。LINE 在標頭帶 `x-line-signature`，用 Channel secret 驗證。cancan 只用一次就關，所以沒做。
- **用完就關：** 開著的話，每個事件都會打你的網址，白白執行程式。
- **回應要快：** 傳送端等不到回應會當作失敗。有些平台會重送，同一件事可能收到兩次。
