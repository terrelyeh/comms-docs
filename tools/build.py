#!/usr/bin/env python3
"""Comms Docs — 由 .md 原稿產生每一頁 .html 和 index.html。

用法：  python3 tools/build.py            # 產生全部
        python3 tools/build.py vcci-automation   # 只產生一頁
需要：  pip install markdown-it-py mdit-py-plugins beautifulsoup4 lxml
輸出檔名、網址和原本一樣（<name>.html）。改內容請改 <name>.md，再重新跑這支。
樣式在 assets/doc/doc.css（版面寬度：--content-width）和 assets/doc/site.css（主色等）。
"""
import html, json, re, subprocess, sys
from pathlib import Path
from bs4 import BeautifulSoup
from markdown_it import MarkdownIt
from mdit_py_plugins.tasklists import tasklists_plugin

ROOT = Path(__file__).resolve().parent.parent
SITE = 'Comms Docs'
PAGES = json.loads((ROOT / 'tools' / 'pages.json').read_text())
BY_FILE = {p['file']: p for p in PAGES}

FONTS = ('https://fonts.googleapis.com/css2?family=Source+Serif+4:opsz,wght@8..60,600;8..60,700'
         '&family=Noto+Serif+TC:wght@600;700&family=Noto+Sans:wght@400;600;700'
         '&family=Noto+Sans+TC:wght@400;500;700&family=JetBrains+Mono:wght@400;500&display=swap')
MERMAID = 'https://cdn.jsdelivr.net/npm/mermaid@11.4.1/dist/mermaid.min.js'

md = MarkdownIt('commonmark', {'html': False, 'linkify': False}).enable(['table', 'strikethrough'])
md.use(tasklists_plugin, enabled=True)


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


def old_ids(name):
    """舊版 HTML 裡的 id → 所屬標題文字（為了讓舊的 #錨點 連結繼續有效）。"""
    try:
        old = subprocess.run(['git', 'show', f'main:{name}.html'], cwd=ROOT, capture_output=True, text=True, check=True).stdout
    except Exception:
        return {}
    soup = BeautifulSoup(old, 'lxml')
    out = {}
    for el in soup.find_all(id=True):
        h = el if el.name in ('h2', 'h3') else el.find(['h2', 'h3'])
        if h:
            out[el['id']] = h.get_text(' ', strip=True)
    return out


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


CALL = [('⚠', 'caution', '注意'), ('🚨', 'caution', '注意'), ('❗', 'caution', '注意'),
        ('💡', 'note', '說明'), ('ℹ', 'note', '說明'), ('📌', 'note', '說明'),
        ('✅', 'tip', '提示'), ('👍', 'tip', '提示'),
        ('❌', 'dont', '不要'), ('🚫', 'dont', '不要'), ('⛔', 'dont', '不要')]


def convert(body_html, name, headings_md):
    soup = BeautifulSoup(f'<div id="root">{body_html}</div>', 'lxml')
    root = soup.find(id='root')
    uid = set()
    olds = old_ids(name)
    # 標題 id
    for h in root.find_all(['h2', 'h3', 'h4']):
        text = h.get_text(' ', strip=True)
        h['id'] = slug(text, uid)
        for oid, otext in olds.items():
            if oid not in uid and norm(otext) and (norm(otext) == norm(text) or norm(text).startswith(norm(otext))):
                uid.add(oid)
                a = soup.new_tag('a', id=oid); h.insert(0, a)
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
            p.replace_with(fig); fig.append(img)
            if cap:
                fc = soup.new_tag('figcaption'); fc.string = cap; fig.append(fc)
    # 引用 → 提示框
    for bq in root.find_all('blockquote'):
        first = bq.find('p')
        txt = first.get_text() if first else ''
        kind = None
        for emo, k, label in CALL:
            if txt.startswith(emo):
                kind, lab = k, label
                # 去掉開頭 emoji（含變體選擇字元）
                for node in first.descendants:
                    if isinstance(node, str) and node.strip():
                        node.replace_with(re.sub(r'^[^\w\s*「（(\[]*\uFE0F?\s*', '', str(node), count=1))
                        break
                break
        div = soup.new_tag('div')
        if kind:
            div['class'] = ['callout', kind]
            t = soup.new_tag('p', **{'class': 'callout-t'}); t.string = lab; div.append(t)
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
    return root, soup


def render_page(path: Path):
    name = path.stem
    src = path.read_text()
    lines = src.split('\n')
    # 標題
    i = next(k for k, l in enumerate(lines) if l.startswith('# '))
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
    headings = re.findall(r'^##+\s+(.*)$', body_md, flags=re.M)
    root, soup = convert(body, name, headings)

    lead = None
    spec = []
    for k, v in meta:
        v_html = md.renderInline(v)
        if k in ('副標',):
            lead = v_html
        else:
            spec.append((k, v_html))
    n_h2 = len(root.find_all('h2'))
    layout = 'doc outline' if n_h2 >= 5 else 'doc'
    info = BY_FILE.get(f'{name}.html', {})
    desc = info.get('desc', '')
    has_mermaid = bool(root.find('pre', class_='mermaid'))
    has_tasks = bool(root.find('ul', class_='tasks'))

    spec_html = ''.join(f'<dt>{html.escape(k)}</dt><dd>{v}</dd>' if k else f'<dt></dt><dd>{v}</dd>' for k, v in spec)
    out = f'''<!DOCTYPE html>
<html lang="zh-Hant" data-font="serif" data-pdf-name="{html.escape(name)}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{html.escape(title)} — {SITE}</title>
<meta name="description" content="{html.escape(desc)}">
<meta name="color-scheme" content="light dark">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="{FONTS}">
<link rel="stylesheet" href="assets/doc/doc.css">
<link rel="stylesheet" href="assets/doc/site.css">
</head>
<body>
<div class="docbar{' outline' if 'outline' in layout else ''}">
  <div class="docbar-in">
    <div class="crumb"><a href="index.html"><b>{SITE}</b></a> · 文件</div>
    <div class="controls"><button class="print-btn" type="button">列印 / 存 PDF</button></div>
  </div>
</div>
<div class="{layout}">
<header>
  <span class="eyebrow">{SITE}</span>
  <h1>{html.escape(title)}</h1>
  {f'<p class="lead">{lead}</p>' if lead else ''}
  {f'<dl class="spec">{spec_html}</dl>' if spec_html else ''}
</header>
{''.join(str(c) for c in root.children)}
<footer class="source"><p><a href="index.html">← 回到文件列表</a></p></footer>
</div>
<script src="assets/doc/doc.js" defer></script>
{'<script src="assets/doc/site.js" defer></script>' if has_tasks else ''}
{f'<script src="{MERMAID}"></script><script>mermaid.initialize({{startOnLoad:true,theme:"neutral"}});</script>' if has_mermaid else ''}
</body>
</html>
'''
    (ROOT / f'{name}.html').write_text(re.sub(r'\n{3,}', '\n\n', out))
    return name, n_h2, layout


def render_index():
    groups = []
    for p in PAGES:
        if p['group'] not in groups:
            groups.append(p['group'])
    sections = []
    for g in ['AI 顧問與 Agent', '行銷工具操作指南', '工具開發與部署']:
        cards = []
        for p in [x for x in PAGES if x['group'] == g]:
            star = '<span class="star">★ 從這開始</span>' if p['start'] else ''
            cards.append(f'''<a class="card-link" href="{p['file']}">
  <span class="ico" aria-hidden="true">{p['icon']}</span>{star}
  <h3 class="t">{html.escape(p['title'])}</h3>
  <p class="d">{html.escape(p['desc'])}</p>
  <p class="m">{html.escape(p['date'])}</p>
</a>''')
        sections.append(f'<h2 class="group-title">{html.escape(g)}</h2>\n<div class="cards">\n' + '\n'.join(cards) + '\n</div>')
    out = f'''<!DOCTYPE html>
<html lang="zh-Hant" data-font="serif">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{SITE} — 工作溝通文件彙整</title>
<meta name="description" content="工作溝通文件彙整：AI 顧問與 Agent、行銷工具操作指南、工具開發與部署。">
<meta name="color-scheme" content="light dark">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="{FONTS}">
<link rel="stylesheet" href="assets/doc/doc.css">
<link rel="stylesheet" href="assets/doc/site.css">
</head>
<body>
<div class="doc index">
<header>
  <span class="eyebrow">文件列表</span>
  <h1>{SITE}</h1>
  <p class="lead">工作溝通文件彙整，共 {len(PAGES)} 份。</p>
</header>
{chr(10).join(sections)}
</div>
</body>
</html>
'''
    (ROOT / 'index.html').write_text(out)


if __name__ == '__main__':
    only = sys.argv[1:]
    for f in sorted(ROOT.glob('*.md')):
        if f'{f.stem}.html' not in BY_FILE:
            continue
        if only and f.stem not in only:
            continue
        print(*render_page(f))
    if not only:
        render_index()
        print('index.html')
