---
title: WebRTC、STUN、TURN 與 RTSP
description: 把即時影音從 A 送到 B：RTSP 常見於攝影機，WebRTC 給瀏覽器，STUN／TURN 幫穿過網路阻隔。
project: notes
group: 網路與串流技術
icon: network-wired
date: 2026-12-06
layout: doc
---

# WebRTC、STUN、TURN 與 RTSP

這三個詞是同一條線上的：怎麼把即時影音從 A 送到 B。RTSP 常見於監視攝影機，WebRTC 是瀏覽器用的，STUN／TURN 則幫 WebRTC 穿過網路的阻隔。相關概念：WebGPU（同為瀏覽器底層 API，負責畫圖與計算）。

## 關係圖

![WebRTC、STUN、TURN 與 RTSP 的關係](assets/pages/notes/webrtc-stun-turn-rtsp/webrtc-stun-turn-rtsp.png)

- **RTSP** 只負責攝影機到轉換伺服器這一段，瀏覽器看不懂，所以中間要轉成 WebRTC。
- **WebRTC** 負責到瀏覽器的那一段，連線前先透過信令伺服器交換資訊。
- **STUN** 幫雙方問到對外地址，問到後就直接 P2P（圖上綠線，優先）。
- **TURN** 是直連失敗時的備援，影音全由它轉送（圖上橘線）。
- **ICE** 會自動先試直連，失敗才改走 TURN。

這張圖畫的是「攝影機只有 RTSP」的常見情況。攝影機若內建 WebRTC，左邊那一段轉換就不需要，見下方「什麼時候用得到 RTSP」。

## WebRTC：瀏覽器之間直接傳影音

- **一句話：** 瀏覽器內建的即時通訊技術，不用裝外掛，就能直接傳影像、聲音和資料，延遲通常在 0.5 秒以內。Google Meet 和網頁版視訊會議都靠它。
- **流程：**
  1. 取得鏡頭和麥克風。
  2. 雙方透過「信令伺服器」交換連線資訊。這一段 WebRTC 沒規定怎麼做，要自己寫。
  3. 用 STUN／TURN 找出一條連得通的路。
  4. 建立加密的點對點連線，開始傳。
- **誤解：** 「點對點」不代表完全不需要伺服器。信令一定要，TURN 也常常要。

## STUN 和 TURN：幫 WebRTC 穿過路由器

- **問題在哪：** 大部分電腦躲在路由器（NAT）後面，只有內網位址，別人找不到你。
- **STUN：** 像你問門口警衛「外面的人看到我的地址是什麼？」，問到後再告訴對方。它很便宜，只問不轉送，影音不經過它，大約八成的連線靠它就能通。
- **TURN：** 公司防火牆或手機網路太嚴、直連失敗時，雙方都連到 TURN 伺服器，所有影音改由它轉送。一定連得上，但已經不是真正的 P2P，而且流量全部經過它，**頻寬成本高**，是 WebRTC 服務真正花錢的地方。

## ICE：自動先試直連、失敗才走 TURN

實際上兩個都會設定。WebRTC 會先試直連，失敗才自動退回 TURN，這個挑路的過程就叫 ICE。

順帶一提，**TUN** 是另一個東西，指 VPN 用的虛擬網卡，跟這裡無關。這裡要講的是 **TURN**。

## 第三方服務還是自建

兩種都有現成的第三方服務，也都可以自建，只是成本差很多。

- **STUN：** 幾乎不用自己架。Google 這類公用 STUN（例如 `stun:stun.l.google.com:19302`）免費就能用，因為它只回答「你在外面的地址」，流量極小。
- **TURN：** 要真的轉送影音，所以沒有像樣的免費公用版。
  - **第三方：** Twilio、Cloudflare Calls、Metered、Xirsys，依流量計費，省事但量大會貴。
  - **自建：** 最常用的是開源的 **coturn**，裝在一台有公網 IP 的雲端主機上。機器和頻寬自己付，要自己維運，量大時比較划算。coturn 同時也有 STUN 功能，自建時一台就能兩個都包。
- **常見做法：** STUN 用公用的。TURN 前期先用第三方，用量大了再自建 coturn。

## RTSP：網路攝影機的串流協定

- **一句話：** 像攝影機的遙控器協定，用 `rtsp://帳號:密碼@IP:554/stream` 這種網址，叫攝影機開始或暫停送影像。影像本身通常用 RTP 傳。
- **用在哪：** IP 攝影機、NVR 錄影主機、VLC 播放器。
- **關鍵限制：** **瀏覽器不能直接播 RTSP。** 想在網頁上看攝影機畫面，得在中間放一台轉換伺服器，例如 MediaMTX 或 go2rtc：
  - 轉成 **WebRTC**：低延遲，適合即時監看。
  - 轉成 **HLS**：延遲幾秒，但好擴展，適合很多人同時看。

## 什麼時候用得到 RTSP、什麼時候用不到

要看攝影機本身支不支援 WebRTC。

- **攝影機內建 WebRTC：** 很多雲端攝影機都是這樣（例如手機 App 遠端看家裡的攝影機）。電腦或手機直接跟攝影機 P2P，打不通就走 TURN，全程**用不到 RTSP**。
- **攝影機只有 RTSP：** 傳統 IP 攝影機和 NVR 多半是這樣。瀏覽器沒辦法跟它 P2P，要先經過 go2rtc 這類轉換伺服器把 RTSP 轉成 WebRTC，嚴格說是「轉換伺服器到瀏覽器」這段 P2P。
- **同一個內網用 VLC 直接開 `rtsp://`：** 也行，但那是「播放器向攝影機拿串流」，屬於一般的主從連線，不算 WebRTC 的 P2P，也用不到 STUN／TURN。

簡單說，RTSP 跟 WebRTC 是兩種不同的送法，攝影機支援哪一種，決定中間要不要轉換。

## 跟 AI 怎麼說

- 做網頁視訊：「用 WebRTC 做視訊，信令用 WebSocket，ICE 設定 Google 的公用 STUN，另外加一台 TURN（例如 coturn 或 Twilio、Cloudflare 的 TURN 服務）當備援。」
- 設定 STUN／TURN：「STUN 用 Google 公用的，TURN 先接 Cloudflare 或 Twilio，憑證用短效 token 從後端發，不要寫死在前端。」
- 在網頁上看攝影機：「把攝影機的 RTSP 用 go2rtc 轉成 WebRTC，在網頁上即時播放，失敗時退回 HLS。」

## 相關

同為瀏覽器底層能力的還有 WebGPU：一個管怎麼把即時影音送到瀏覽器，一個管怎麼在網頁上用顯示卡畫圖與計算。

## 來源

- [MDN：WebRTC API](https://developer.mozilla.org/en-US/docs/Web/API/WebRTC_API)，官方參考文件
- [WebRTC for the Curious](https://webrtcforthecurious.com/)，NAT／STUN／TURN 講得最清楚
- [go2rtc](https://github.com/AlexxIT/go2rtc)，把 RTSP 轉成 WebRTC 的熱門工具
