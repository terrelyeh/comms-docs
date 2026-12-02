/* doc.js — doc.css 的互動功能
   @version 2.0.4 · 2026-11-26
   依頁面上有沒有對應的元素自動啟用，沒有就什麼都不做：
     1. 目錄        <div class="doc outline">：從 h2／h3 產生兩層大綱，捲動時標出目前段落
     2. 分頁        .tabs [role=tab][aria-controls] ＋ [role=tabpanel]
     3. 語言切換    .lang button[data-lang] ＋ [data-lang-block="zh|en|ja"][lang]（區塊要自己寫 lang）
                    選擇按頁記住（key：html[data-lang-key]，沒寫就用 doc-lang:<網址路徑>）
     4. 存 PDF 檔名 <html data-pdf-name="…">；.print-btn 按下就列印
     5. Mermaid 圖  pre.mermaid 裡的 SVG 最小寬度設成 viewBox 寬，字不會被縮到 12px 以下
     6. SVG 圖      .figscroll > svg 的 --fig-min 沒寫時，設成 viewBox 寬（窄螢幕在框內橫捲）
   頁面自己的 script 改了 hidden（自製分頁、展開收合）時，目錄會自動重建；
   其他會改變標題的動態內容，改完呼叫 docJS.rebuildOutline()。
   Artifact／單檔 HTML：整份貼進 script 標籤（放在 body 最後，或加 defer）。
   注意：這個檔案不可以出現 script 的結束標籤字串。 */
(function () {
  'use strict';
  var root = document.documentElement;

  function store(key, value) {
    try {
      if (value === undefined) return window.localStorage.getItem(key);
      window.localStorage.setItem(key, value);
    } catch (e) { /* 私密視窗或被封鎖：照預設顯示 */ }
    return null;
  }
  function visible(el) { return el.getClientRects().length > 0; }
  function pageLang() {
    var l = (root.getAttribute('data-lang') || root.lang || 'zh').toLowerCase();
    return l.indexOf('ja') === 0 ? 'ja' : l.indexOf('en') === 0 ? 'en' : 'zh';
  }
  var TOC_TITLE = { zh: '本頁大綱', ja: '目次', en: 'On this page' };

  /* ── 1. 目錄 ─────────────────────────────────────────── */
  function slug(text, used) {
    var base = text.trim().replace(/\s+/g, '-').replace(/[^\w぀-ヿ㐀-鿿-]/g, '') || 'sec';
    var id = base, n = 2;
    while (used[id] || document.getElementById(id)) id = base + '-' + n++;
    used[id] = true;
    return id;
  }
  function gridItemCount(el) {
    var n = 0;
    Array.prototype.forEach.call(el.children, function (c) {
      var d = getComputedStyle(c).display;
      if (d === 'contents') n += gridItemCount(c);
      else if (d !== 'none') n += 1;
    });
    return n;
  }
  // 標題的文字：開頭是編號之類的元素（<span class="h-num">1</span>規劃）時補一個空白，
  // 不然 textContent 會把「1」和「規劃」黏成「1規劃」
  function headingText(h) {
    var out = '', prevEl = false;
    Array.prototype.forEach.call(h.childNodes, function (n) {
      var t = n.textContent;
      if (prevEl && t && !/^\s/.test(t) && out && !/\s$/.test(out)) out += ' ';
      out += t;
      prevEl = n.nodeType === 1;
    });
    return out.replace(/\s+/g, ' ').trim();
  }
  function makeLink(h) {
    var a = document.createElement('a');
    a.href = '#' + h.id;
    var span = document.createElement('span');
    span.textContent = headingText(h);
    a.appendChild(span);
    var st = h.getAttribute('data-status');
    if (st) {
      var dot = document.createElement('i');
      dot.className = 'st-dot ' + st;
      dot.setAttribute('aria-hidden', 'true');
      a.appendChild(dot);
    }
    return a;
  }
  var outlines = [];
  function buildOutline(doc) {
    var old = doc.querySelector(':scope > nav.toc');
    var head = old && old.querySelector('.toc-head');
    if (old) old.remove();
    var heads = Array.prototype.filter.call(doc.querySelectorAll('h2, h3'), function (h) {
      return visible(h) && !h.closest('.toc, .summary, .card, header');
    });
    var h2s = heads.filter(function (h) { return h.tagName === 'H2'; });
    if (!h2s.length) return null;
    var used = {};
    heads.forEach(function (h) { if (!h.id) h.id = slug(h.textContent, used); });

    var nav = document.createElement('nav');
    nav.className = 'toc';
    var lang = pageLang();
    nav.setAttribute('aria-label', TOC_TITLE[lang]);
    if (head) nav.appendChild(head);
    var title = document.createElement('div');
    title.className = 'toc-title';
    title.textContent = TOC_TITLE[lang];
    nav.appendChild(title);
    var ol = document.createElement('ol');
    nav.appendChild(ol);

    var entries = [];          // { h, a, li (h2 的 li) }
    var currentLi = null, currentSub = null, subs = [];
    heads.forEach(function (h) {
      if (h.tagName === 'H2') {
        currentLi = document.createElement('li');
        currentLi.appendChild(makeLink(h));
        ol.appendChild(currentLi);
        currentSub = null;
        subs = [];
        entries.push({ h: h, a: currentLi.firstChild, li: currentLi });
      } else if (currentLi) {
        subs.push(h);
        if (!currentSub) {
          currentSub = document.createElement('ol');
          currentSub.className = 'toc-sub';
          currentLi.appendChild(currentSub);
        }
        var li = document.createElement('li');
        li.appendChild(makeLink(h));
        currentSub.appendChild(li);
        entries.push({ h: h, a: li.firstChild, li: currentLi });
      }
    });
    // h3 少於 2 個的 h2 不顯示第二層
    Array.prototype.forEach.call(ol.querySelectorAll('.toc-sub'), function (sub) {
      if (sub.children.length < 2) {
        sub.querySelectorAll('a').forEach(function (a) {
          entries = entries.filter(function (e) { return e.a !== a; });
        });
        sub.remove();
      }
    });

    var reduce = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    entries.forEach(function (e) {
      e.a.addEventListener('click', function (ev) {
        ev.preventDefault();                                   // 不改網址，iframe 內也能用
        e.h.scrollIntoView({ behavior: reduce ? 'auto' : 'smooth', block: 'start' });
      });
    });

    doc.insertBefore(nav, doc.firstChild);
    nav.style.gridRow = '1 / span ' + Math.max(1, gridItemCount(doc) - 1);  // 跨越全部列，sticky 才能跟著整份文件
    return { doc: doc, nav: nav, entries: entries };
  }
  function updateOutline(o) {
    if (!o || !o.entries.length) return;
    var active = 0;
    o.entries.forEach(function (e, i) { if (e.h.getBoundingClientRect().top <= 120) active = i; });
    if (window.innerHeight + window.scrollY >= root.scrollHeight - 2) active = o.entries.length - 1;
    var cur = o.entries[active];
    o.entries.forEach(function (e) { e.a.setAttribute('aria-current', e === cur ? 'true' : 'false'); });
    Array.prototype.forEach.call(o.nav.querySelectorAll(':scope > ol > li'), function (li) {
      li.classList.toggle('is-open', li === cur.li);
    });
    // 目前項目保持在目錄的可見範圍：只捲目錄本身，不用 scrollIntoView（會連整頁一起捲）
    var nav = o.nav, a = cur.a;
    if (nav.scrollHeight > nav.clientHeight) {
      var top = a.offsetTop - nav.offsetTop, bottom = top + a.offsetHeight;
      if (top < nav.scrollTop + 24) nav.scrollTop = Math.max(0, top - 24);
      else if (bottom > nav.scrollTop + nav.clientHeight - 24) nav.scrollTop = bottom - nav.clientHeight + 24;
    }
  }
  function buildAllOutlines() {
    outlines = Array.prototype.map.call(document.querySelectorAll('.doc.outline'), buildOutline).filter(Boolean);
    outlines.forEach(updateOutline);
  }
  var ticking = false;
  function onScroll() {
    if (ticking) return;
    ticking = true;
    requestAnimationFrame(function () { ticking = false; outlines.forEach(updateOutline); });
  }

  /* ── 2. 分頁 ─────────────────────────────────────────── */
  function initTabs(list) {
    var tabs = Array.prototype.slice.call(list.querySelectorAll('[role="tab"]'));
    if (!tabs.length) return;
    var key = 'doc-tab:' + location.pathname;
    function panelOf(t) { return document.getElementById(t.getAttribute('aria-controls')); }
    function select(t, save) {
      tabs.forEach(function (x) {
        var on = x === t;
        x.setAttribute('aria-selected', on ? 'true' : 'false');
        x.tabIndex = on ? 0 : -1;
        var p = panelOf(x);
        if (p) {
          p.hidden = !on;
          if (!p.hasAttribute('data-tab-label')) p.setAttribute('data-tab-label', x.textContent.trim());
        }
      });
      if (save) store(key, t.getAttribute('aria-controls'));
      buildAllOutlines();
    }
    tabs.forEach(function (t, i) {
      t.addEventListener('click', function () { select(t, true); });
      t.addEventListener('keydown', function (e) {
        var j = { ArrowRight: i + 1, ArrowLeft: i - 1, Home: 0, End: tabs.length - 1 }[e.key];
        if (j === undefined) return;
        e.preventDefault();
        var next = tabs[(j + tabs.length) % tabs.length];
        next.focus();
        select(next, true);
      });
    });
    var hash = location.hash.slice(1), saved = store(key);
    var start = tabs.filter(function (t) { return t.getAttribute('aria-controls') === hash; })[0]
      || tabs.filter(function (t) { return t.getAttribute('aria-controls') === saved; })[0]
      || tabs.filter(function (t) { return t.getAttribute('aria-selected') === 'true'; })[0]
      || tabs[0];
    select(start, false);
  }

  /* ── 3. 語言切換 ─────────────────────────────────────── */
  // 每個 [data-lang-block] 自己要寫 lang（zh-Hant／en／ja），字體與段落寬度才會跟著換；
  // 這裡只切 html[data-lang]，不改 html[lang]，區塊外的內容維持原語言的排版。
  // 每頁各自記住（同網域的其他頁不會跟著切換）；頁面要共用時自己寫 html[data-lang-key]
  var LANG_KEY = root.getAttribute('data-lang-key') || 'doc-lang:' + location.pathname;
  function initLang(group) {
    var buttons = Array.prototype.slice.call(group.querySelectorAll('button[data-lang]'));
    if (!buttons.length) return;
    function apply(l, save) {
      root.setAttribute('data-lang', l);
      document.querySelectorAll('.lang button[data-lang]').forEach(function (b) {
        b.setAttribute('aria-pressed', b.getAttribute('data-lang') === l ? 'true' : 'false');
      });
      if (save) store(LANG_KEY, l);
      buildAllOutlines();
    }
    buttons.forEach(function (b) {
      b.addEventListener('click', function () { apply(b.getAttribute('data-lang'), true); });
    });
    var saved = store(LANG_KEY);
    var ok = buttons.some(function (b) { return b.getAttribute('data-lang') === saved; });
    apply(ok ? saved : pageLang(), false);
  }

  /* ── 4. 列印 ─────────────────────────────────────────── */
  function initPrint() {
    var name = root.getAttribute('data-pdf-name'), orig = document.title;
    if (name) {
      window.addEventListener('beforeprint', function () { orig = document.title; document.title = name; });
      window.addEventListener('afterprint', function () { document.title = orig; });
    }
    document.querySelectorAll('.print-btn').forEach(function (b) {
      b.addEventListener('click', function () { window.print(); });
    });
  }

  /* ── 5. Mermaid ───────────────────────────────────────── */
  function fixMermaid(svg) {
    var vb = svg.viewBox && svg.viewBox.baseVal;
    if (vb && vb.width) svg.style.minWidth = Math.round(vb.width) + 'px';
  }
  function watchMermaid() {
    var pres = document.querySelectorAll('pre.mermaid');
    if (!pres.length || !window.MutationObserver) return;
    pres.forEach(function (pre) {
      var svg = pre.querySelector('svg');
      if (svg) fixMermaid(svg);
      new MutationObserver(function () {
        var s = pre.querySelector('svg');
        if (s) fixMermaid(s);
      }).observe(pre, { childList: true });
    });
  }

  /* ── 6. SVG 橫捲框 ─────────────────────────────────────── */
  function fixFigscroll() {
    document.querySelectorAll('.figscroll > svg').forEach(function (svg) {
      if (getComputedStyle(svg).getPropertyValue('--fig-min').trim()) return;   // 頁面自己指定了
      var vb = svg.viewBox && svg.viewBox.baseVal;
      if (vb && vb.width) svg.style.setProperty('--fig-min', Math.round(vb.width) + 'px');
    });
  }

  /* 頁面自己切換 hidden（自製分頁等）時重建目錄 */
  function watchHidden() {
    if (!window.MutationObserver) return;
    var timer = null;
    var mo = new MutationObserver(function () {
      clearTimeout(timer);
      timer = setTimeout(buildAllOutlines, 50);
    });
    document.querySelectorAll('.doc.outline').forEach(function (doc) {
      mo.observe(doc, { subtree: true, attributes: true, attributeFilter: ['hidden'] });
    });
  }

  function run() {
    var langGroups = document.querySelectorAll('.lang');
    if (langGroups.length) initLang(langGroups[0]);
    document.querySelectorAll('.tabs[role="tablist"], .tabs').forEach(initTabs);
    buildAllOutlines();
    watchHidden();
    watchMermaid();
    fixFigscroll();
    initPrint();
    window.addEventListener('scroll', onScroll, { passive: true });
    window.addEventListener('resize', onScroll);
  }
  window.docJS = { rebuildOutline: buildAllOutlines };          // 動態改內容後可以手動呼叫
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', run);
  else run();
})();
