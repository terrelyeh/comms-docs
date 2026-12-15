#!/usr/bin/env python3
"""Comms Docs — 由 .md 原稿產生每一頁 .html 和 index.html。

用法：  python3 tools/build.py            # 產生全部（含首頁、各專案 index.html 與 gallery.html）
        python3 tools/build.py vcci-automation   # 只產生一頁（依 slug 找）
        python3 tools/build.py --check    # 只檢查（emoji、版型、圖示），不寫檔
需要：  pip install markdown-it-py mdit-py-plugins beautifulsoup4 lxml
版型：  在 .md 開頭的 front matter 寫 layout: doc|article|guide|compare|brief（預設 doc），
        說明見 README「版型」。發布新頁請用 tools/publish.py。
專案：  頁面放在 notes/、engenius/ 等專案資料夾；根目錄的 index.html 是專案選擇頁。
輸出檔名、網址和原本一樣（<name>.html）。改內容請改 <name>.md，再重新跑這支。
樣式在 assets/doc/doc.css（版面寬度：--content-width）和 assets/doc/site.css（主色等）。
內容與介面不使用 emoji；需要圖示時用 tools/icons.py 的 Font Awesome Free 內嵌 SVG。
"""
import html, json, re, subprocess, sys
from pathlib import Path
from bs4 import BeautifulSoup
from markdown_it import MarkdownIt
from mdit_py_plugins.tasklists import tasklists_plugin
from mdit_py_plugins.container import container_plugin

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from tools.icons import svg, SHORTCODES
from tools.meta import (
    LAYOUTS, load_pages, groups_in_order, listed_pages, parse_front_matter,
    load_projects, project_by_id, href, posix, ROOT as META_ROOT,
)
from tools.emoji import find_emoji
from tools.gallery import items_for_project, all_tags, group_by_month, month_label, check_manifest, item_kind

SITE = 'Comms Docs'
PAGES = load_pages()
BY_FILE = {p['file']: p for p in PAGES}
BY_STEM = {}
for _p in PAGES:
    BY_STEM.setdefault(Path(_p['file']).stem, _p)
FA_ATTR = ('<!-- Icons: Font Awesome Free 6.7.2 by @fontawesome — https://fontawesome.com '
           'License: https://fontawesome.com/license/free '
           '(Icons: CC BY 4.0, Fonts: SIL OFL 1.1, Code: MIT) Copyright 2024 Fonticons, Inc. -->')

FONTS = ('https://fonts.googleapis.com/css2?family=Source+Serif+4:opsz,wght@8..60,600;8..60,700'
         '&family=Noto+Serif+TC:wght@600;700&family=Noto+Sans:wght@400;600;700'
         '&family=Noto+Sans+TC:wght@400;500;700&family=JetBrains+Mono:wght@400;500&display=swap')
MERMAID = 'https://cdn.jsdelivr.net/npm/mermaid@11.4.1/dist/mermaid.min.js'

md = MarkdownIt('commonmark', {'html': False, 'linkify': False}).enable(['table', 'strikethrough'])
md.use(tasklists_plugin, enabled=True)
md.use(container_plugin, name='cards')   # ::: cards  （每個 ### 一張卡）
md.use(container_plugin, name='stats')   # ::: stats  （清單：**數字** 說明）


def slug(text, used):          # 和 doc.js 的規則一致
    base = re.sub(r'\s+', '-', text.strip())
    base = re.sub(r'[^\w぀-ヿ㐀-鿿-]', '', base) or 'sec'
    i, n = base, 2
    while i in used:
        i = f'{base}-{n}'; n += 1
    used.add(i)
    return i


def norm(s):
    return re.sub(r'[^\w\u4e00-\u9fff]', '', s.lower())


LEGACY = json.loads((ROOT / 'tools' / 'legacy-anchors.json').read_text())


def old_ids(name):
    """舊版（改版前）HTML 的 id → 標題文字，凍結在 tools/legacy-anchors.json，
    讓舊的 #錨點 連結繼續有效；新頁面沒有紀錄，回傳空的。"""
    return LEGACY.get(name, {})


def parse_meta(lines):
    """標題後面連續的 > 行 → [(key, html)]"""
    meta = []
    for ln in lines:
        t = ln.lstrip('>').strip()
        if not t:
            continue
        m = re.match(r'^\**([^:：*]{1,14}?)\**[:：]\**\s*(.*)$', t)
        if m:
            meta.append([m.group(1).strip(), m.group(2).strip()])
        elif meta:
            meta[-1][1] += ' ' + t
        else:
            meta.append(['', t])
    return meta


# Blockquote prefixes in the Markdown (no emoji). First match wins.
CALL = [
    (r'^(注意|警告)[:：]?\s*', 'caution', '注意', 'triangle-exclamation'),
    (r'^(說明|備註|補充)[:：]?\s*', 'note', '說明', 'circle-info'),
    (r'^(提示|建議|附帶說明)[:：]?\s*', 'tip', '提示', 'circle-check'),
    (r'^(不要|不可|禁止)[:：]?\s*', 'dont', '不要', 'circle-xmark'),
]

SC_RE = re.compile(r':(ok|no|green|yellow|red|auto|user|wait):')


def expand_shortcodes(root, soup):
    """Turn :ok: / :no: / :green: … in text nodes into inline SVG (skip code)."""
    nodes = [n for n in root.find_all(string=True)
             if SC_RE.search(str(n)) and getattr(n.parent, 'name', None) not in ('code', 'pre', 'script')]
    for node in nodes:
        text = str(node)
        last = 0
        for m in SC_RE.finditer(text):
            if m.start() > last:
                node.insert_before(text[last:m.start()])
            name, css, label = SHORTCODES[m.group(1)]
            tag = BeautifulSoup(svg(name, css=css, label=label), 'html.parser').svg
            node.insert_before(tag)
            last = m.end()
        if last < len(text):
            node.insert_before(text[last:])
        node.extract()



STEP_RE = re.compile(r'^(?:(?:步驟|Step|STEP)\s*)?(\d{1,2}|[一二三四五六七八九十]{1,3})\s*[.、:：)）]\s*(.+)$')
STEP_RE2 = re.compile(r'^(?:步驟|Step|STEP)\s*(\d{1,2}|[一二三四五六七八九十]{1,3})\s+(.+)$')


def build_blocks(root, soup):
    """::: cards  /  ::: stats  → 卡片、數字卡（所有版型都能用）。"""
    for box in root.find_all('div', class_='cards'):
        cards, cur = [], None
        for c in list(box.children):
            if getattr(c, 'name', None) == 'h3':
                cur = soup.new_tag('div', **{'class': 'card'})
                h4 = soup.new_tag('h4')
                h4.append(BeautifulSoup(md.renderInline(c.get_text()), 'html.parser'))
                cur.append(h4)
                cards.append(cur)
            elif cur is not None and getattr(c, 'name', None):
                cur.append(c.extract())
        if not cards:                       # 沒有 ###：清單的每一項當一張卡
            for li in box.find_all('li'):
                card = soup.new_tag('div', **{'class': 'card'})
                st = li.find('strong')
                if st:
                    h4 = soup.new_tag('h4')
                    h4.string = st.get_text()
                    st.decompose()
                    card.append(h4)
                p = soup.new_tag('p')
                for ch in list(li.children):
                    p.append(ch.extract())
                card.append(p)
                cards.append(card)
        box.clear()
        for c in cards:
            box.append(c)
    for box in root.find_all('div', class_='stats'):
        items = []
        for li in box.find_all('li'):
            st = li.find('strong')
            st_el = soup.new_tag('div', **{'class': 'stat'})
            num = soup.new_tag('span', **{'class': 'num'})
            num.string = st.get_text() if st else ''
            if st:
                st.decompose()
            lbl = soup.new_tag('span', **{'class': 'lbl'})
            for ch in list(li.children):
                lbl.append(ch.extract())
            st_el.append(num)
            st_el.append(lbl)
            items.append(st_el)
        box.clear()
        for it in items:
            box.append(it)


def convert(body_html, name, layout='doc', fm=None):
    fm = fm or {}
    soup = BeautifulSoup(f'<div id="root">{body_html}</div>', 'lxml')
    root = soup.find(id='root')
    build_blocks(root, soup)
    uid = set()
    olds = old_ids(name)
    # 標題 id
    for h in root.find_all(['h2', 'h3', 'h4']):
        text = h.get_text(' ', strip=True)
        h['id'] = slug(text, uid)
        for oid, otext in olds.items():
            if oid not in uid and norm(otext) and (norm(otext) == norm(text) or norm(text).startswith(norm(otext))):
                uid.add(oid)
                a = soup.new_tag('a', id=oid)
                h.insert(0, a)
    # hr：後面緊接 h2 的拿掉
    for hr in root.find_all('hr'):
        nxt = hr.find_next_sibling()
        if nxt is None or nxt.name in ('h2', 'h1'):
            hr.decompose()
    # 表格
    for t in root.find_all('table'):
        cols = len(t.find('tr').find_all(['th', 'td'])) if t.find('tr') else 0
        w = soup.new_tag('div', **{'class': 'tablewrap' + (' wide' if cols >= 4 else '')})
        t.wrap(w)
    # 程式碼 / mermaid
    for pre in root.find_all('pre'):
        code = pre.find('code')
        cls = (code.get('class') or []) if code else []
        if 'language-mermaid' in cls:
            pre['class'] = ['mermaid']
            pre.string = code.get_text()
            continue
        txt = pre.get_text()
        if max((len(l) for l in txt.split('\n')), default=0) > 110:
            pre['class'] = ['wide']
    # 圖
    for p in root.find_all('p'):
        kids = [c for c in p.children if not (isinstance(c, str) and not c.strip())]
        if len(kids) == 1 and getattr(kids[0], 'name', None) == 'img':
            img = kids[0]
            fig = soup.new_tag('figure')
            cap = img.get('title')
            if cap:
                del img['title']
            img['loading'] = 'lazy'
            p.replace_with(fig)
            fig.append(img)
            if cap:
                fc = soup.new_tag('figcaption')
                fc.string = cap
                fig.append(fc)
    # 引用 → 提示框
    for bq in root.find_all('blockquote'):
        first = bq.find('p')
        txt = first.get_text() if first else ''
        kind = lab = ic = None
        for pat, k, label, icname in CALL:
            m = re.match(pat, txt)
            if not m:
                continue
            kind, lab, ic = k, label, icname
            # Strip the matched prefix (注意：/說明：/…) from the start of the first paragraph.
            for node in first.descendants:
                if isinstance(node, str) and node.strip():
                    s = str(node)
                    node.replace_with(re.sub(r'^[\s]*' + re.escape(m.group(1)) + r'[:：]?[\s]*', '', s, count=1))
                    break
            break
        div = soup.new_tag('div')
        if kind:
            div['class'] = ['callout', kind]
            title = soup.new_tag('p', **{'class': 'callout-t'})
            title.append(BeautifulSoup(svg(ic, label=lab), 'html.parser').svg)
            title.append(' ' + lab)
            div.append(title)
        else:
            div['class'] = ['note']
        for c in list(bq.children):
            div.append(c.extract())
        bq.replace_with(div)
    # 待辦清單
    for ul in root.find_all('ul', class_='contains-task-list'):
        ul['class'] = ['tasks']
        for li in ul.find_all('li'):
            li['class'] = []
        for inp in ul.find_all('input'):
            if inp.has_attr('disabled'):
                del inp['disabled']
    expand_shortcodes(root, soup)

    extra = {'nav': ''}
    if layout == 'guide':
        extra['nav'] = guide_steps(root, soup)
    elif layout == 'compare':
        mark_recommended(root, fm.get('recommend'))
    elif layout == 'brief':
        brief_panels(root, soup)
    return root, soup, extra


def guide_steps(root, soup):
    """h2「1. xxx」「步驟 2 xxx」→ 編號步驟標題；回傳頁首的步驟一覽（精簡目錄）。"""
    items = []
    for h in root.find_all('h2'):
        text = h.get_text(' ', strip=True)
        m = STEP_RE.match(text) or STEP_RE2.match(text)
        anchors = [a.extract() for a in h.find_all('a', recursive=False)]
        if m:
            h['class'] = ['step-h']
            h.clear()
            for a in anchors:
                h.append(a)
            n = soup.new_tag('span', **{'class': 'step-n'})
            n.string = m.group(1)
            t = soup.new_tag('span', **{'class': 'step-t'})
            t.string = m.group(2).strip()
            h.append(n)
            h.append(t)
            items.append((h['id'], m.group(1), m.group(2).strip()))
        else:
            for a in anchors:
                h.insert(0, a)
            items.append((h['id'], '', text))
    if len(items) < 3:
        return ''
    lis = ''.join(
        f'<li><a href="#{html.escape(i)}">'
        + (f'<span class="n">{html.escape(n)}</span>' if n else '<span class="n dot"></span>')
        + f'<span class="t">{html.escape(t)}</span></a></li>' for i, n, t in items)
    return f'<nav class="step-nav" aria-label="步驟一覽"><p class="label">步驟一覽</p><ol>{lis}</ol></nav>'


def mark_recommended(root, spec):
    """front matter  recommend: 2  → 每個表格第 2 欄標成推薦欄（多欄用逗號：recommend: 2,3）。"""
    if spec in (None, '', False):
        return
    cols = {int(x) for x in re.findall(r'\d+', str(spec))}
    for t in root.find_all('table'):
        for tr in t.find_all('tr'):
            cells = tr.find_all(['th', 'td'])
            for k in cols:
                if 0 < k <= len(cells):
                    c = cells[k - 1]
                    c['class'] = (c.get('class') or []) + ['pick']


def brief_panels(root, soup):
    """每個 h2 和它的內容包成一個 section.panel，全部排進 div.panels（兩欄）。"""
    h2s = root.find_all('h2', recursive=False)
    if not h2s:
        return
    grid = soup.new_tag('div', **{'class': 'panels'})
    for h in h2s:
        sec = soup.new_tag('section', **{'class': 'panel'})
        nodes = [h]
        for sib in list(h.next_siblings):
            if getattr(sib, 'name', None) == 'h2':
                break
            nodes.append(sib)
        for n in nodes:
            sec.append(n.extract())
        grid.append(sec)
    root.append(grid)


def check_emoji(label, text, errors):
    for n, ch, line in find_emoji(text):
        errors.append(f'{label}:{n}: emoji {ch!r}  {line}')


def rewrite_root_urls(root, page_file):
    """Turn repo-root paths like assets/... into the right relative URL for this page."""
    for tag in root.find_all(['img', 'a', 'source', 'link', 'script']):
        for attr in ('src', 'href'):
            if not tag.has_attr(attr):
                continue
            url = tag[attr]
            if url.startswith('assets/'):
                tag[attr] = href(page_file, url)


def page_chrome(page_file, *, title, desc, extra_class='', body_class='', crumb_html='', head_extra=''):
    """Shared <head> + opening body for every generated HTML file."""
    css = href(page_file, 'assets/doc/doc.css')
    site = href(page_file, 'assets/doc/site.css')
    lay = href(page_file, 'assets/doc/layouts.css')
    return f'''<!DOCTYPE html>
<html lang="zh-Hant" class="icons-duotone" data-font="serif"{head_extra}>
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{html.escape(title)}</title>
<meta name="description" content="{html.escape(desc)}">
<meta name="color-scheme" content="light dark">
{FA_ATTR}
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="{FONTS}">
<link rel="stylesheet" href="{css}">
<link rel="stylesheet" href="{site}">
<link rel="stylesheet" href="{lay}">
</head>
<body{f' class="{body_class}"' if body_class else ''}>
'''


def render_page(path: Path):
    name = path.stem
    page_file = posix(path.with_suffix('.html').relative_to(ROOT))
    raw = path.read_text()
    fm, src = parse_front_matter(raw)
    info = BY_FILE.get(page_file) or BY_STEM.get(name, {})
    layout = str(fm.get('layout') or info.get('layout') or 'doc').strip()
    if layout not in LAYOUTS or layout == 'html':
        raise SystemExit(f'{path}: layout 必須是 doc/article/guide/compare/brief（目前：{layout}）')
    lines = src.split('\n')
    # 標題：第一個 "# "（沒有就用 front matter 的 title）
    i = next((k for k, l in enumerate(lines) if l.startswith('# ')), None)
    if i is None:
        title = fm.get('title') or info.get('title') or name
        i = -1
    else:
        title = lines[i][2:].strip()
    j = i + 1
    meta_lines = []
    while j < len(lines) and (lines[j].startswith('>') or not lines[j].strip()):
        if lines[j].startswith('>'):
            meta_lines.append(lines[j])
        j += 1
    meta = parse_meta(meta_lines)
    body_md = '\n'.join(lines[j:])
    body = md.render(body_md)
    root, soup, extra = convert(body, name, layout, fm)
    rewrite_root_urls(root, page_file)

    lead = None
    spec = []
    for k, v in meta:
        v_html = md.renderInline(v)
        if k in ('副標',):
            lead = v_html
        else:
            spec.append((k, v_html))
    n_h2 = len(root.find_all('h2'))
    toc = fm.get('toc')
    if layout == 'doc':
        use_outline = (n_h2 >= 5) if toc in (None, '', 'auto') else bool(toc)
    else:
        use_outline = False
    desc = info.get('desc', '')
    has_mermaid = bool(root.find('pre', class_='mermaid'))
    has_tasks = bool(root.find('ul', class_='tasks'))
    if layout == 'brief' and (n_h2 > 6 or len(body_md) > 2400):
        print(f'  ! {name}: brief 版型建議一螢幕：最多 6 個段落、約 2400 字（目前 {n_h2} 段、{len(body_md)} 字）')

    byline = ''
    if layout in ('article', 'brief') and info.get('date'):
        byline = f'<p class="byline">{html.escape(info["date"])}' + (f' · {html.escape(info["group"])}' if info.get('group') else '') + '</p>'
    spec_html = ''.join(f'<dt>{html.escape(k)}</dt><dd>{v}</dd>' if k else f'<dt></dt><dd>{v}</dd>' for k, v in spec)
    doc_cls = f'doc layout-{layout}' + (' outline' if use_outline else '')
    lay_label = LAYOUTS[layout][0] if layout != 'doc' else '文件'
    proj = project_by_id(info.get('project')) if info.get('project') else None
    root_href = href(page_file, 'index.html')
    if proj:
        proj_href = href(page_file, f"{proj['id']}/index.html")
        crumb = f'<a href="{root_href}"><b>{SITE}</b></a> · <a href="{proj_href}">{html.escape(proj["title"])}</a> · {lay_label}'
        foot = f'<a href="{proj_href}">← 回到{html.escape(proj["title"])}</a>'
        eyebrow = html.escape(proj['title'])
    else:
        crumb = f'<a href="{root_href}"><b>{SITE}</b></a> · {lay_label}'
        foot = f'<a href="{root_href}">← 回到首頁</a>'
        eyebrow = SITE
    doc_js = href(page_file, 'assets/doc/doc.js')
    site_js = href(page_file, 'assets/doc/site.js')
    out = page_chrome(page_file, title=f'{title} — {SITE}', desc=desc,
                      body_class=f'layout-{layout}',
                      head_extra=f' data-pdf-name="{html.escape(name)}"')
    out += f'''<div class="docbar{' outline' if use_outline else ''}">
  <div class="docbar-in">
    <div class="crumb">{crumb}</div>
    <div class="controls"><button class="print-btn" type="button">列印 / 存 PDF</button></div>
  </div>
</div>
<div class="{doc_cls}">
<header>
  <span class="eyebrow">{eyebrow}</span>
  <h1>{html.escape(title)}</h1>
  {f'<p class="lead">{lead}</p>' if lead else ''}
  {byline}
  {f'<dl class="spec">{spec_html}</dl>' if spec_html else ''}
  {extra['nav']}
</header>
{''.join(str(c) for c in root.children)}
<footer class="source"><p>{foot}</p></footer>
</div>
<script src="{doc_js}" defer></script>
{'<script src="'+site_js+'" defer></script>' if has_tasks else ''}
{f'<script src="{MERMAID}"></script><script>mermaid.initialize({{startOnLoad:true,theme:"neutral"}});</script>' if has_mermaid else ''}
</body>
</html>
'''
    (ROOT / page_file).write_text(re.sub(r'\n{3,}', '\n\n', out))
    return page_file, layout, n_h2, 'outline' if use_outline else ''


def _head_assets(page_file):
    return (href(page_file, 'assets/doc/doc.css'),
            href(page_file, 'assets/doc/site.css'),
            href(page_file, 'assets/doc/layouts.css'))


def render_root_index():
    """專案選擇頁（網站首頁）。"""
    cards = []
    for proj in load_projects():
        n = len(listed_pages(PAGES, project=proj['id']))
        meta = f'{n} 份文件' if n else '尚無文件'
        cards.append(f'''<a class="card-link" href="{html.escape(proj['id'])}/index.html">
  <span class="ico">{svg(proj['icon'])}</span>
  <h3 class="t">{html.escape(proj['title'])}</h3>
  <p class="d">{html.escape(proj['desc'])}</p>
  <p class="m">{html.escape(meta)}</p>
</a>''')
    total = len(listed_pages(PAGES))
    names = '、'.join(p['title'] for p in load_projects())
    page_file = 'index.html'
    out = page_chrome(page_file, title=f'{SITE} — 工作溝通文件',
                      desc=f'工作溝通文件，依專案整理：{names}。')
    out += f'''<div class="doc index">
<header>
  <span class="eyebrow">專案</span>
  <h1>{SITE}</h1>
  <p class="lead">工作溝通文件，依專案整理，目前共 {total} 份。</p>
</header>
<div class="cards project-cards">
{chr(10).join(cards)}
</div>
</div>
</body>
</html>
'''
    (ROOT / page_file).write_text(out)


def gallery_nav(page_file, proj, *, current=False):
    """Docbar link to this project's gallery (always present, even if empty)."""
    n = len(items_for_project(proj['id']))
    label = '圖庫' if n == 0 else f'圖庫（{n}）'
    icon = svg('images')
    if current:
        return f'<span class="gallery-nav" aria-current="page">{icon} {html.escape(label)}</span>'
    url = href(page_file, f"{proj['id']}/gallery.html")
    return f'<a class="gallery-nav" href="{html.escape(url)}">{icon} {html.escape(label)}</a>'


def _gallery_card(page_file, it):
    src = href(page_file, it['file'])
    thumb = href(page_file, it.get('thumb') or it['file'])
    fn = Path(it['file']).name
    tags_attr = '|'.join(it.get('tags') or [])
    note = it.get('note') or ''
    note_html = f'<p class="n">{html.escape(note)}</p>' if note else ''
    kind = item_kind(it)
    badge = '<span class="gallery-badge">PDF</span>' if kind == 'pdf' else ''
    # PDFs fall back to a new tab if JS is off.
    if kind == 'pdf':
        href_attr = html.escape(src, quote=True)
        extra = ' target="_blank" rel="noopener"'
    else:
        href_attr = '#' + html.escape(it['id'])
        extra = ''
    return (
        f'<a class="gallery-card" href="{href_attr}"{extra} id="{html.escape(it["id"])}" '
        f'data-id="{html.escape(it["id"])}" data-src="{html.escape(src, quote=True)}" '
        f'data-kind="{html.escape(kind)}" '
        f'data-title="{html.escape(it["title"])}" data-date="{html.escape(it.get("date") or "")}" '
        f'data-note="{html.escape(note)}" data-tags="{html.escape(tags_attr, quote=True)}" '
        f'data-filename="{html.escape(fn, quote=True)}">'
        f'<span class="thumb">{badge}<img src="{html.escape(thumb, quote=True)}" alt=""></span>'
        f'<div class="meta">'
        f'<span class="id">{html.escape(it["id"])}</span>'
        f'<h3 class="t">{html.escape(it["title"])}</h3>'
        f'<p class="d">{html.escape(it.get("date") or "")}</p>'
        f'{note_html}'
        f'</div></a>'
    )


def _gallery_lightbox(js):
    close = svg('xmark', label='關閉')
    dl = svg('download')
    return (
        '<dialog class="gallery-lb" id="gallery-lightbox" aria-labelledby="gallery-lb-title">'
        '<div class="gallery-lb-in">'
        f'<button type="button" class="gallery-lb-close" data-lb="close">{close}</button>'
        '<div class="gallery-lb-stage">'
        '<button type="button" class="gallery-lb-nav gallery-lb-prev" data-lb="prev" aria-label="上一張">&#8592;</button>'
        '<img src="" alt="">'
        '<iframe data-lb="frame" title="PDF" hidden></iframe>'
        '<button type="button" class="gallery-lb-nav gallery-lb-next" data-lb="next" aria-label="下一張">&#8594;</button>'
        '</div>'
        '<div class="gallery-lb-info">'
        '<p class="id" data-lb="id"></p>'
        '<h2 class="t" id="gallery-lb-title" data-lb="title"></h2>'
        '<p class="d" data-lb="date"></p>'
        '<p class="tags" data-lb="tags"></p>'
        '<p class="n" data-lb="note"></p>'
        '<div class="gallery-lb-actions">'
        f'<a data-lb="open-tab" class="gallery-open-tab" href="#" target="_blank" rel="noopener">{svg("link")} 新分頁開啟</a>'
        f'<a data-lb="download" href="#">{dl} 下載原檔</a>'
        '</div></div></div></dialog>\n'
        f'<script src="{html.escape(js, quote=True)}" defer></script>\n'
    )


def render_gallery(proj):
    """Per-project image gallery (no left TOC). Always written, even if empty."""
    pid = proj['id']
    items = items_for_project(pid)
    page_file = f'{pid}/gallery.html'
    root_href = href(page_file, 'index.html')
    index_href = href(page_file, f'{pid}/index.html')
    js = href(page_file, 'assets/doc/gallery.js')
    n = len(items)
    desc = proj.get('desc') or ''
    prefix = (html.escape(desc) + ('' if desc.endswith('。') else '。')) if desc else ''
    lead = prefix + (f'圖庫共 {n} 張，每張都有編號。' if n else '圖庫目前沒有圖片。')

    if items:
        chips = ['<button type="button" data-tag="" aria-pressed="true">全部</button>']
        for tag in all_tags(items):
            chips.append(
                f'<button type="button" data-tag="{html.escape(tag, quote=True)}">{html.escape(tag)}</button>'
            )
        filters = (
            '<div class="gallery-filters" role="group" aria-label="依標籤篩選">\n'
            + '\n'.join(chips) + '\n</div>'
        )
        groups = []
        for ym, chunk in group_by_month(items):
            heading = (
                f'<h2 class="gallery-month group-title">{html.escape(month_label(ym))}</h2>\n'
                if ym else ''
            )
            wall = '<div class="gallery-wall">\n' + '\n'.join(
                _gallery_card(page_file, it) for it in chunk
            ) + '\n</div>'
            groups.append('<div class="gallery-group">\n' + heading + wall + '\n</div>')
        main = filters + '\n' + '\n'.join(groups) + '\n<p class="gallery-empty-filter">這個標籤目前沒有圖片。</p>'
        lightbox = _gallery_lightbox(js)
    else:
        main = (
            '<div class="empty">\n'
            '  <p>目前還沒有圖片。</p>\n'
            '  <p class="hint">把圖交給 bot，說明專案、標籤和一句說明，就會編號上架。</p>\n'
            '</div>'
        )
        lightbox = ''

    out = page_chrome(
        page_file,
        title=f'{proj["title"]}圖庫 — {SITE}',
        desc=f'{proj["title"]}的圖庫。每張圖都有穩定編號。',
    )
    nav = gallery_nav(page_file, proj, current=True)
    out += (
        f'<div class="docbar">\n  <div class="docbar-in">\n'
        f'    <div class="crumb"><a href="{root_href}"><b>{SITE}</b></a> · '
        f'<a href="{index_href}">{html.escape(proj["title"])}</a> · 圖庫</div>\n'
        f'    {nav}\n  </div>\n</div>\n'
        f'<div class="doc gallery">\n<header>\n'
        f'  <span class="eyebrow">{html.escape(proj["title"])}</span>\n'
        f'  <h1>圖庫</h1>\n  <p class="lead">{lead}</p>\n</header>\n'
        f'{main}\n'
        f'<footer class="source"><p><a href="{index_href}">← 回到{html.escape(proj["title"])}</a></p></footer>\n'
        f'</div>\n{lightbox}</body>\n</html>\n'
    )
    dest = ROOT / page_file
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(out)


def _page_start_tag(p):
    if not p.get('start'):
        return ''
    return ('<span class="star">' + svg('flag', css='star-icon', label='推薦')
            + ' 從這開始</span>')


def _page_meta_line(p):
    lay = p.get('layout', 'doc')
    return ' · '.join(x for x in (p['date'], LAYOUTS[lay][0] if lay != 'doc' else '') if x)



def _index_list_chrome(page_file, group_counts, total):
    """Toolbar (search + category chips) and empty state for list-layout indexes."""
    chips = [
        f'<button type="button" data-group="" aria-pressed="true">全部 '
        f'<span class="count">{total}</span></button>'
    ]
    for name, n in group_counts:
        chips.append(
            f'<button type="button" data-group="{html.escape(name, quote=True)}" '
            f'aria-pressed="false">{html.escape(name)} '
            f'<span class="count">{n}</span></button>'
        )
    toolbar = (
        '<div class="index-toolbar">\n'
        '  <div class="index-search" role="search">\n'
        '    <label class="visually-hidden" for="index-q">搜尋筆記</label>\n'
        f'    <span class="index-search-ico" aria-hidden="true">{svg("magnifying-glass")}</span>\n'
        '    <input type="search" id="index-q" name="q" placeholder="搜尋標題或摘要" autocomplete="off">\n'
        '  </div>\n'
        '  <div class="index-filters" role="group" aria-label="依分類篩選">\n'
        + '    ' + '\n    '.join(chips) + '\n'
        '  </div>\n'
        '</div>\n'
    )
    empty = '<p class="index-filter-empty" hidden role="status">沒有符合的筆記</p>'
    js = href(page_file, 'assets/doc/index-list.js')
    script = f'<script src="{html.escape(js, quote=True)}" defer></script>\n'
    return toolbar, empty, script


def render_project_index(proj):
    """一個專案的文件列表（或尚無文件的空狀態）。"""
    pid = proj['id']
    # 新的在最上面：頁面依日期由新到舊；分類依該分類最新一篇的日期由新到舊。沒有日期的排最後。
    shown = sorted(listed_pages(PAGES, project=pid), key=lambda x: x.get('date') or '', reverse=True)
    page_file = f'{pid}/index.html'
    root_href = href(page_file, 'index.html')
    use_list = proj.get('index_layout') == 'list'
    sections = []
    group_counts = []
    group_names = groups_in_order(PAGES, project=pid)
    newest = {g: max((x.get('date') or '' for x in shown if x['group'] == g), default='') for g in group_names}
    group_names = sorted(group_names, key=lambda g: newest[g], reverse=True)
    for g in group_names:
        items = []
        pages_in_g = [x for x in shown if x['group'] == g]
        for p in pages_in_g:
            star = _page_start_tag(p)
            meta = _page_meta_line(p)
            link = Path(p['file']).name  # same folder
            if use_list:
                items.append(f'''<li>
  <a class="page-row" href="{html.escape(link)}">
    <span class="page-row-text">
      <h3 class="t">{html.escape(p['title'])}{star}</h3>
      <p class="d">{html.escape(p['desc'])}</p>
    </span>
    <p class="m">{html.escape(meta)}</p>
  </a>
</li>''')
            else:
                items.append(f'''<a class="card-link" href="{html.escape(link)}">
  <span class="ico">{svg(p['icon'])}</span>{star}
  <h3 class="t">{html.escape(p['title'])}</h3>
  <p class="d">{html.escape(p['desc'])}</p>
  <p class="m">{html.escape(meta)}</p>
</a>''')
        if use_list:
            group_counts.append((g, len(pages_in_g)))
            sections.append(
                f'<section class="page-group" data-group="{html.escape(g, quote=True)}">\n'
                f'<h2 class="group-title">{html.escape(g)}</h2>\n'
                f'<ul class="page-list">\n' + '\n'.join(items) + '\n</ul>\n'
                f'</section>'
            )
        else:
            sections.append(
                f'<h2 class="group-title">{html.escape(g)}</h2>\n'
                f'<div class="cards">\n' + '\n'.join(items) + '\n</div>'
            )

    list_js = ''
    if shown:
        body = chr(10).join(sections)
        lead = f'{html.escape(proj["desc"])}共 {len(shown)} 份。' if proj.get('desc') else f'共 {len(shown)} 份。'
        # desc already ends with 。
        desc = proj.get('desc') or ''
        lead = (html.escape(desc) + ('' if desc.endswith('。') else '。') + f'共 {len(shown)} 份。') if desc else f'共 {len(shown)} 份。'
        if use_list:
            toolbar, empty, list_js = _index_list_chrome(page_file, group_counts, len(shown))
            body = toolbar + body + '\n' + empty
    else:
        body = '''<div class="empty">
  <p>目前還沒有文件。</p>
  <p class="hint">發布時指定這個專案，文件就會出現在這裡。</p>
</div>'''
        lead = html.escape(proj.get('desc') or '目前還沒有文件。')
    out = page_chrome(page_file, title=f'{proj["title"]} — {SITE}',
                      desc=proj.get('desc') or f'{proj["title"]}的溝通文件。')
    nav = gallery_nav(page_file, proj)
    index_class = 'doc index' + (' index-list' if use_list else '')
    out += f'''<div class="docbar">
  <div class="docbar-in">
    <div class="crumb"><a href="{root_href}"><b>{SITE}</b></a> · {html.escape(proj['title'])}</div>
    {nav}
  </div>
</div>
<div class="{index_class}">
<header>
  <span class="eyebrow">{SITE}</span>
  <h1>{html.escape(proj['title'])}</h1>
  <p class="lead">{lead}</p>
</header>
{body}
<footer class="source"><p><a href="{root_href}">← 回到專案列表</a></p></footer>
</div>
{list_js}</body>
</html>
'''
    dest = ROOT / page_file
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(out)


def render_indexes():
    render_root_index()
    for proj in load_projects():
        render_project_index(proj)
        render_gallery(proj)
        print(f"{proj['id']}/index.html")
        print(f"{proj['id']}/gallery.html")
    print('index.html')


def write_legacy_redirects():
    """vercel.json + 根目錄的 HTML 轉向頁（給 GitHub Pages 和本機預覽用）。

    舊網址 /vcci-automation.html 會轉到 /notes/vcci-automation.html。
    根目錄若已有真正的頁面（例如版型範例），就不會覆寫。
    """
    redirects = []
    stubs = []
    real_root = {Path(p['file']).name for p in PAGES if Path(p['file']).parent.as_posix() in ('.', '')}
    for p in PAGES:
        rel = Path(p['file'])
        if rel.parent.as_posix() in ('.', ''):
            continue
        slug = rel.stem
        dest_html = '/' + posix(rel)
        dest_md = '/' + posix(rel.with_suffix('.md'))
        for src, dst in (
            (f'/{slug}.html', dest_html),
            (f'/{slug}.md', dest_md),
            (f'/{slug}', dest_html),
            (f'/{slug}/', dest_html),
        ):
            redirects.append({'source': src, 'destination': dst, 'permanent': True})
        if slug + '.html' not in real_root:
            stub = (
                '<!DOCTYPE html>\n'
                '<html lang="zh-Hant">\n'
                '<head>\n'
                '<meta charset="utf-8">\n'
                f'<meta http-equiv="refresh" content="0;url={html.escape(posix(rel), quote=True)}">\n'
                f'<link rel="canonical" href="{html.escape(posix(rel), quote=True)}">\n'
                f'<title>已搬到 {html.escape(posix(rel))}</title>\n'
                f'<script>location.replace("{posix(rel)}"+location.hash);</script>\n'
                '</head>\n'
                '<body>\n'
                f'<p><a href="{html.escape(posix(rel), quote=True)}">這份文件已搬到 {html.escape(posix(rel))}，請點這裡。</a></p>\n'
                '</body>\n'
                '</html>\n'
            )
            (ROOT / f'{slug}.html').write_text(stub)
            stubs.append(f'{slug}.html')
    (ROOT / 'vercel.json').write_text(json.dumps({'redirects': redirects}, ensure_ascii=False, indent=2) + '\n')
    return len(redirects), len(stubs)


def page_mds():
    """Markdown sources that belong to a registered page."""
    out = []
    for p in PAGES:
        md = ROOT / Path(p['file']).with_suffix('.md')
        if md.exists():
            out.append(md)
    return out


if __name__ == '__main__':
    args = sys.argv[1:]
    check_only = '--check' in args
    only = [a for a in args if not a.startswith('--')]
    errors = []
    mds = [f for f in page_mds() if not only or f.stem in only]
    for f in mds:
        check_emoji(posix(f.relative_to(ROOT)), f.read_text(), errors)
    if not only:                                   # 整站檢查：也掃獨立頁面（layout: html）
        for p in PAGES:
            if p.get('layout') == 'html':
                hp = ROOT / p['file']
                if hp.exists():
                    check_emoji(p['file'], hp.read_text(), errors)
                else:
                    errors.append(f'{p["file"]}: pages.json 有這一頁，但檔案不存在')
        check_manifest(errors)
        for extra in ['assets/doc/gallery.js', 'assets/doc/index-list.js', 'tools/gallery.py']:
            ep = ROOT / extra
            if ep.exists():
                check_emoji(extra, ep.read_text(), errors)
        for proj in load_projects():
            gp = ROOT / proj['id'] / 'gallery.html'
            if gp.exists():
                check_emoji(posix(gp.relative_to(ROOT)), gp.read_text(), errors)
    if errors:
        print('不可以有 emoji（改用 tools/icons.py 的 SVG 圖示）：', *errors, sep='\n  ')
        sys.exit(1)
    if check_only:
        print(f'OK：{len(mds)} 份 .md、{sum(1 for p in PAGES if p.get("layout") == "html")} 份獨立頁面，沒有 emoji；圖庫清單已檢查')
        sys.exit(0)
    for f in mds:
        print(*render_page(f))
    if not only:
        render_indexes()
        nred, nstub = write_legacy_redirects()
        print(f'vercel.json（{nred} 筆轉向）、根目錄轉向頁 {nstub} 份')
