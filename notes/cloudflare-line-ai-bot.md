---
title: 用 Cloudflare 架設 LINE Bot × AI 溝通平台
description: 從 LINE Messaging API 計費規則出發，拆解 Cloudflare Workers、D1 記憶分層、問答紀錄飛輪與知識庫三級選型的架構設計指南。
project: notes
group: 工具開發與部署
icon: robot
date: 2026-12-21
layout: doc
---

# 用 Cloudflare 架設 LINE Bot × AI 溝通平台

建立日期：2026-12-21。目的：把「在 LINE 上讓 AI 回答問題」這件事，從 LINE 的計費規則一路拆到 Cloudflare Workers、D1 記憶分層、問答紀錄與知識庫選型，理解每一步為什麼這樣設計，之後遇到類似的 AI 應用也能用同樣的方法推導。

> **說明：** 這份是學習指南，不是上線操作手冊。程式碼是用來說明資料怎麼流的核心骨架，實際部署前仍要依官方文件補齊設定。

## 整體架構總覽

整套系統以 **Cloudflare Worker** 作為中樞：收到 LINE 送來的 Webhook 後，負責驗證簽章、判斷來源是私訊還是群組、從 D1 取出使用者記憶、查詢知識來源並呼叫 AI 模型，最後趁 `replyToken` 還沒過期，把答案送回 LINE。

```mermaid
flowchart LR
  U[客人或同仁在 LINE 發問] --> L[LINE 官方帳號<br/>Messaging API]
  L -- Webhook --> W[Cloudflare Worker<br/>驗簽、分流、組 Prompt]
  W -- 讀記憶 --> D[(Cloudflare D1<br/>短期對話與長期檔案)]
  W -- 查 SOP --> K[知識來源<br/>Prompt / File Search / AI Search]
  D --> AI[AI 模型 API<br/>OpenAI / Claude / Gemini]
  K --> AI
  AI --> W
  W -- Reply API 免費回覆 --> L
  L --> U
  W -. ctx.waitUntil 背景寫入 .-> Q[(D1 qa_logs<br/>問答紀錄)]
```

- **前提：一定要有 LINE 官方帳號。** 個人 LINE 帳號沒有官方 API，所有 Webhook 收訊和自動回覆都必須透過 LINE 官方帳號的 Messaging API。無論對外客服或對內團隊助理都一樣。
- **Worker 是唯一的入口與出口。** 每一則提問和每一則回答都會經過它，所以驗簽、權限、記憶、紀錄都能集中在這一層處理。
- **AI 模型只負責「根據給它的內容回答」。** 要記得什麼、要查哪份文件、要不要記錄，都是 Worker 決定並組進 Prompt 的。

::: cards
### 入口：LINE 官方帳號
接收訊息，透過 Webhook 把事件送到 Worker 的網址，事件裡附上 `replyToken`。
### 中樞：Cloudflare Worker
驗簽、分流、讀記憶、查知識、呼叫模型、回覆、背景記錄。
### 資料：Cloudflare D1
存短期對話、長期使用者檔案與問答紀錄，是 SQLite 形式的關聯式資料庫。
### 知識：依文件量選擇
少量直接放 Prompt，中量用廠商 File Search，大量用 R2 + Cloudflare AI Search。
:::

## Reply API 與 Push API 的計費原理

LINE 把訊息送出分成兩種 API，成本差很多。理解這兩者的差別，是決定整個架構成本的關鍵。

| 比較項目 | Reply API（回覆） | Push API（主動推播） |
|---|---|---|
| 費用 | 免費、無上限 | 輕用量免費方案每月 200 則，超過要升級付費方案 |
| 觸發條件 | 必須回應使用者剛發來的訊息 | 隨時可主動發訊，不需要先被問 |
| 核心限制 | 必須帶 `replyToken`，約一分鐘內過期，而且限用一次 | 依方案計算則數 |
| 適用情境 | 即時客服、團隊群組問答 | 排程通知、長任務完成後補送結果 |

- **為什麼有的設計會用掉 200 則額度？** 因為它沒能在 `replyToken` 有效期內回覆，只能改用 Push API 主動送出。
- **怎麼全程走免費的 Reply API？** 讓 AI 在約一分鐘內回完答案，而且前面不要先用掉 token 回一句「收到」。
- **如果先回「收到」呢？** `replyToken` 只能用一次，用掉之後真正的答案就只能走 Push API。

### 兩條路線比較

依照「AI 要花多久回答」和「AI 背後是誰」，可以分成兩條路線。

```mermaid
sequenceDiagram
  participant U as 使用者
  participant L as LINE 官方帳號
  participant W as Cloudflare Worker
  participant M as AI API
  U->>L: 在私訊或群組發問
  L->>W: Webhook（附 replyToken）
  W->>M: 帶記憶與文件呼叫模型
  M-->>W: 幾秒內回傳答案
  W->>L: 用 Reply API 免費回覆
  L-->>U: 看到解答
```

```mermaid
sequenceDiagram
  participant U as 使用者
  participant L as LINE 官方帳號
  participant W as Cloudflare Worker
  participant B as Grok Bot 等個人助理
  U->>L: 在群組 @Bot 派工
  L->>W: Webhook（附 replyToken）
  W->>B: 轉發並觸發背景任務
  Note over W,B: 長任務可能數十秒到數分鐘
  B-->>W: 任務完成
  W->>L: replyToken 過期，改走 Push API（扣額度）
  L-->>U: 收到任務結果
```

| 比較項目 | 路線二：Worker 直連 AI API | 路線一：串接個人助理（如 Grok Bot） |
|---|---|---|
| 回覆速度 | 幾秒內 | 長任務可能超過一分鐘 |
| 計費 | 穩定走免費 Reply API | 長任務容易過期，改走 Push API 消耗 200 則額度 |
| 需要的金鑰 | 一把 AI API key（存 Workers Secrets），或直接用 Cloudflare Workers AI | 另外需要和個人助理溝通的管道 |
| 能力範圍 | 純問答，不做跨系統操作 | 能串接外部工具、查資料、跑複雜工作流 |
| 權限邊界 | 只讀指定知識庫，乾淨 | 放進同事群組時，必須另開一支獨立、低權限的專屬 Bot，避免洩漏個人資料 |
| 適合情境 | 企業客服、內部 SOP 問答 | 個人助理、多工具協作的長任務 |

> **提示：** 路線一如果任務在一分鐘內完成、而且沒有先消耗 `replyToken`，仍然可以優先嘗試 Reply API，失敗再降級成 Push API。

**結論：** 企業客服和內部 SOP 問答適合路線二。回應快、費用低、架構單純，也不會和個人助理的權限混在一起。

## 私訊與團隊群組共用同一支 Bot

對外客服通常是客人加官方帳號好友後 1 對 1 私訊；內部使用則可以把官方帳號拉進團隊群組，設定成被 `@Bot` 叫到才回答。兩種都是同一個應用場景的不同入口，可以共用同一支官方帳號和同一個 Worker。

| 使用場景 | LINE 來源類型 | 建議觸發條件 | 典型用途 |
|---|---|---|---|
| 對外 1 對 1 客服（客人要先加好友） | `source.type === 'user'` | 每則訊息都回覆 | 客人查商品、問營業時間與退換貨 |
| 對內個人查詢 | `source.type === 'user'` | 每則訊息都回覆 | 同仁私下詢問敏感流程 |
| 團隊共享群組 | `source.type === 'group'` | 只在被 `@Bot` 標註時回覆 | 一人發問、全隊看到答案，新人順便學習 |

背後的判斷很單純：LINE Webhook 會帶 `source.type` 欄位，標示訊息來自 `user`（私訊）還是 `group`（群組）。Worker 看這個欄位，就能決定「私訊全回、群組只回 `@Bot`」。

### Cloudflare Worker 核心骨架（TypeScript）

```typescript
interface Env {
  LINE_CHANNEL_SECRET: string;
  LINE_CHANNEL_ACCESS_TOKEN: string;
  AI_API_KEY: string;
  ALLOWED_GROUP_IDS: string; // 以逗號分隔的 groupId 白名單
  DB: D1Database;
}

export default {
  async fetch(req: Request, env: Env, ctx: ExecutionContext): Promise<Response> {
    const rawBody = await req.text();
    const signature = req.headers.get("x-line-signature") ?? "";

    // 1. 用 Channel Secret 驗證 x-line-signature，拒絕偽造請求
    if (!(await verifyLineSignature(rawBody, signature, env.LINE_CHANNEL_SECRET))) {
      return new Response("Invalid signature", { status: 401 });
    }

    const { events } = JSON.parse(rawBody);
    for (const event of events) {
      if (event.type !== "message" || event.message.type !== "text") continue;

      const isGroup = event.source.type === "group";
      if (isGroup) {
        // 2. 群組白名單：不在名單內的群組一律不處理
        const allowed = env.ALLOWED_GROUP_IDS.split(",").map((s) => s.trim());
        if (!allowed.includes(event.source.groupId)) continue;

        // 3. 群組只在被 @Bot 時回答
        const isMentioned = Boolean(
          event.message.mention?.mentionees?.some((m: { isSelf?: boolean }) => m.isSelf)
        );
        if (!isMentioned) continue;
      }

      // 4. 私訊（user）全回；群組通過上面的過濾才會走到這裡
      const answer = await askAI(env, event, event.message.text);
      await replyLine(env.LINE_CHANNEL_ACCESS_TOKEN, event.replyToken, answer);

      // 5. 背景寫入問答紀錄與長期摘要，不拖慢回覆
      ctx.waitUntil(logAndSummarize(env.DB, event, answer));
    }
    return new Response("OK");
  },
};

// LINE 簽章 = 以 Channel Secret 對原始 body 做 HMAC-SHA256，再 base64 編碼
async function verifyLineSignature(body: string, signature: string, secret: string) {
  const key = await crypto.subtle.importKey(
    "raw", new TextEncoder().encode(secret),
    { name: "HMAC", hash: "SHA-256" }, false, ["sign"]
  );
  const mac = await crypto.subtle.sign("HMAC", key, new TextEncoder().encode(body));
  const expected = btoa(String.fromCharCode(...new Uint8Array(mac)));
  return expected === signature;
}

async function replyLine(token: string, replyToken: string, text: string) {
  await fetch("https://api.line.me/v2/bot/message/reply", {
    method: "POST",
    headers: { "Content-Type": "application/json", Authorization: "Bearer " + token },
    body: JSON.stringify({ replyToken, messages: [{ type: "text", text }] }),
  });
}

// askAI 與 logAndSummarize 依後面章節的記憶、知識庫與紀錄設計實作
declare function askAI(env: Env, event: any, text: string): Promise<string>;
declare function logAndSummarize(db: D1Database, event: any, answer: string): Promise<void>;
```

- **驗簽一定要用原始 body 字串。** 先 `req.text()` 拿原文驗簽，再 `JSON.parse`，順序反了簽章會對不上。
- **`ctx.waitUntil()` 讓背景工作在回應送出後繼續跑。** 寫紀錄不必讓使用者多等。

## 記憶分層：短期滑動視窗與長期滾動摘要

LINE 每次只會傳來「對方最新這一句」。如果要讓 AI 聽得懂「那運費呢？」這類追問，或記得這個人過去的狀況，就要自己保存對話。但不能把所有歷史對話都塞給模型：context 會變大、費用變高，舊雜訊也會干擾判斷。

實務上拆成兩層記憶，這和 Grok Bot 自己的記憶運作方式是同一個概念。

```mermaid
flowchart LR
  MSG[最新提問] --> LLM[AI 模型推理]
  S[(短期記憶<br/>conversation_turns<br/>最近 6 到 10 輪原文)] -- 連貫追問 --> LLM
  P[(長期檔案<br/>user_profiles<br/>依 userId 濃縮摘要)] -- 穩定事實 --> LLM
  LLM -. 滿 N 輪觸發 .-> BG[背景摘要任務<br/>便宜小模型]
  BG -. 更新摘要 .-> P
```

| 層級 | D1 資料表 | 存什麼 | 什麼時候更新 | 用途 |
|---|---|---|---|---|
| 短期記憶（滑動視窗） | `conversation_turns` | 依 `userId` 或 `groupId` 保存最近幾輪原始對話，每次只取最近 6 到 10 輪 | 每一輪對話都寫入 | 讓 AI 聽懂當下的追問 |
| 長期記憶（滾動摘要） | `user_profiles` | 以 `userId` 為鍵，存幾句濃縮後的穩定事實 | 每滿一定輪數或一段對話結束時，背景用便宜小模型濃縮 | 記住較久以前的偏好與身分 |
| 進階：Memory RAG | 摘要的向量索引 | 歷次摘要轉成向量 | 摘要累積後 | 單一使用者互動累積到數百次時，只撈和本次主題相關的過往紀錄 |

- **長期檔案的例子：** 客人是「熟客、對堅果過敏、常買某款冰」；同仁是「負責日文區、常問出貨流程」。
- **下次對方再來時：** Worker 只把「長期檔案 + 最近幾輪對話 + 這一句新問題」交給模型，既記得久，又省 token。
- **群組的短期記憶：** 團隊群組可以改用 `groupId` 當鍵，讓同一群組裡不同人的追問也能接得上。

## 知識庫三級選型

文件不多時，不一定要架 RAG。依照內部 SOP 或客服文件的數量與更新頻率，選最輕、準確率最高的那一層。

| 文件規模 | 推薦方案 | 運作方式 | 最大優勢 | 適合情境 |
|---|---|---|---|---|
| 極少：全部加起來幾十頁純文字以內 | System Prompt + Prompt Caching | 把全部 SOP 整理成乾淨的 Markdown 放進系統提示詞，搭配模型商的快取降低重複讀取成本 | 模型一次看見全文，不會因切塊漏掉跨段規則，準確率最高 | 愛嬌門市常見 SOP、小型團隊內部規章、單一產品線 FAQ |
| 中量：幾十到幾百份 PDF、Word、Markdown | AI API key + 廠商內建 File Search | 把文件上傳到 OpenAI Vector Store（`file_search`）或 Gemini File Search Store，呼叫模型時啟用檢索工具 | 只要管理一把 API key，不必另外維護向量資料庫或 Cloudflare AI Search | 數十份產品手冊、部門作業規範、偶爾手動更新的文件 |
| 大量，或需要自動同步官網 | Cloudflare R2 + Cloudflare AI Search | 文件放進 R2 或指定官網網址，AI Search 自動切塊、建立索引並追蹤更新，Worker 檢索後再交給模型生成 | 檢索層與模型層解耦，換模型不必重新上傳文件 | 大型企業官網客服、EnGenius 多產品線技術文件 |

| 層級 | 架構元件 | 換模型成本 | 維護負擔 |
|---|---|---|---|
| Prompt Caching | 只有 Worker + AI API | 極低 | 低（改文字就生效） |
| 廠商 File Search | Worker + 單一廠商的 Store | 中（換廠商要重傳檔案） | 低（不必自建管線） |
| Cloudflare AI Search | Worker + R2 + AI Search | 極低（檢索獨立） | 中（要管理資料來源） |

> **說明：** 所以「文件不多，能不能直接用一把 AI API key 加 File Search」的答案是可以，而且文件少時更省事。如果少到幾十頁以內，連 File Search 都可以不用，直接放進 Prompt。

## 問答紀錄飛輪：找出組織的 SOP 缺口

在團隊內部使用時，每一句提問和回答本來就會經過 Worker。把這些紀錄留下來，AI 就不只是回答工具，還能幫你找出組織裡的知識缺口。

```mermaid
flowchart LR
  A[同仁提問] --> W[Worker 回答並用 Reply API 回 LINE]
  W -. ctx.waitUntil .-> L[(D1 qa_logs)]
  L --> C[每週 Cron Trigger 彙整]
  C --> T[最常被問的 Top 10]
  C --> N[AI 答不出來的問題]
  T --> S[找出寫得不清楚的 SOP]
  N --> M[找出缺少的文件]
  S --> K[更新知識庫]
  M --> K
  K --> A
```

### 建議紀錄欄位

| 欄位 | 內容 |
|---|---|
| `timestamp` | 提問時間 |
| `user_id` | 提問者，對照同仁姓名 |
| `source_type` | 私訊（`user`）或群組（`group`） |
| `group_id` | 來自哪個群組，私訊時留空 |
| `question` | 問題內容 |
| `answer` | AI 的回答 |
| `cited_doc` | 參考了哪份文件 |
| `is_unanswered` | 是否查不到資料、答不出來 |
| `latency_ms` | 回覆花了多少毫秒，用來確認是否穩定在 `replyToken` 有效期內 |

### 飛輪怎麼轉

1. **非同步寫入原始問答。** 先用 Reply API 回 LINE，再用 `ctx.waitUntil()` 在背景把紀錄寫進 D1 的 `qa_logs`，不拖慢回覆。
2. **每週自動彙整盲點。** 用 Cloudflare Cron Trigger 撈出過去七天「最常被問的 Top 10」和「AI 標記查無資料的問題」。
3. **反哺更新 SOP。** 重複被問代表原文件寫得不清楚；查無資料代表缺文件。補完文件後，之後的回答準確率就會提升。

- **主管查閱方式：** 除了在 D1 查詢統計，也可以用 Cron 定期把摘要寫進 Google Sheet 或寄送週報。
- **先透明告知：** 啟用問答紀錄前，先讓團隊知道提問會被留存、用來改善 SOP。

## 安全與上線前檢核清單

- [ ] **驗證 LINE 簽章：** 每個 Webhook 請求都用 Channel Secret 驗證 `x-line-signature`，拒絕偽造請求。
- [ ] **群組白名單：** 內部群組用環境變數鎖定允許的 `groupId`，避免 Bot 被拉進外部群組而洩漏內部 SOP。
- [ ] **金鑰全放 Workers Secrets：** LINE Channel Secret、Channel Access Token 與 AI API key 一律存進 Workers Secrets，不寫死在程式碼，也不貼在對話裡。
- [ ] **轉接真人出口：** 在 System Prompt 規定「知識庫查不到就誠實說不知道，並提供轉接真人的窗口」，避免模型硬答而亂說。
- [ ] **內部使用透明告知：** 啟用問答紀錄前，讓同仁知道提問會留存並用於改善 SOP。
- [ ] **選用 Cloudflare AI Gateway（加分項）：** 呼叫外部模型 API 時，可多掛一層 AI Gateway，統一監控 token 花費、設定速率上限並啟用快取。
- [ ] **權限分離：** 如果要串接 Grok Bot 等個人助理並放進同事群組，另開一支獨立、低權限的專屬 Bot。

## 核心可遷移觀念總結

- **需求反推架構：** 從「要快、要省、要查自家文件、不能碰到私人資料」這些條件，推導出 LINE 官方帳號 + Workers + 知識來源 + D1 的最小組合，而不是為了用 AI 堆工具。
- **平台限制決定成本：** LINE 的 `replyToken` 約一分鐘過期且只能用一次，決定了一個設計走免費 Reply API 還是消耗 Push 額度。設計任何平台串接時，先找這種「平台限制」。
- **記憶分層：** 短期留原始對話，長期留濃縮摘要，兼顧連貫性與成本。這個概念也適用於其他 AI 助理與 Agent 的記憶設計。
- **漸進式選工具：** Prompt Caching、託管 File Search、獨立 RAG 三級，資料量決定架構複雜度。文件少時硬上完整 RAG 反而多此一舉。
- **檢索層與模型層解耦：** 把「找資料」和「生成回答」分開，之後換模型不必重建知識庫。
- **可觀測性變成飛輪：** 把問答紀錄留下來定期分析，就能找出知識缺口，讓系統越用越準。
- **權限邊界：** 私人助理和共享問答要分開，群組用白名單限制，避免內部資料外流。
