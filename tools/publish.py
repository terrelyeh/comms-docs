#!/usr/bin/env python3
"""Publish a page to Comms Docs in the site's style. Never commits or pushes.

  python3 tools/publish.py --list-projects
  python3 tools/publish.py --list-groups --project notes
  python3 tools/publish.py --src note.md --project notes --group "行銷工具操作指南" --name my-note --layout article
  python3 tools/publish.py --src guide.md --project engenius --new-group "新分類" --name setup-x --layout guide
  python3 tools/publish.py --src page.html --project misc --group "未分類" --name my-artifact --layout html
  python3 tools/publish.py ... --check        # 只檢查、不寫檔

Needs: pip install markdown-it-py mdit-py-plugins beautifulsoup4 lxml   (Python 3.9+)
See README「版型與發布」.
"""
import argparse, json, re, shutil, subprocess, sys
from datetime import datetime
from pathlib import Path
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from tools.meta import (LAYOUTS, load_pages, load_json, parse_front_matter, dump_front_matter,
                       load_projects, project_by_id, project_ids, href, posix)
from tools.emoji import find_emoji, strip_emoji

BASE_URL = 'https://comms-docs-terrel.vercel.app'
FA_URL = 'https://cdn.jsdelivr.net/npm/@fortawesome/fontawesome-free@6.7.2/svgs/solid/{}.svg'
DEFAULT_ICON = {'doc': 'book', 'article': 'newspaper', 'guide': 'list-check',
                'compare': 'table-columns', 'brief': 'bolt', 'html': 'window-maximize'}
RESERVED = {'index', 'readme', 'assets', 'tools', 'middleware', 'api', 'vercel', 'package', 'node_modules', 'gallery'}
FONTS = ('https://fonts.googleapis.com/css2?family=Source+Serif+4:opsz,wght@8..60,600;8..60,700'
         '&family=Noto+Serif+TC:wght@600;700&family=Noto+Sans:wght@400;600;700'
         '&family=Noto+Sans+TC:wght@400;500;700&family=JetBrains+Mono:wght@400;500&display=swap')
NORMALIZE_CSS = '''/* comms-docs: 把字體統一成站台字體（Noto Sans / Source Serif 4 / JetBrains Mono），行高 1.8 */
html body, html body :where(div,p,li,td,th,span,a,button,input,textarea,select,label,small,dd,dt,figcaption,blockquote):not(pre *):not(code *):not(svg *) {
  font-family: "Noto Sans", "Noto Sans TC", -apple-system, "PingFang TC", sans-serif !important; }
html body :where(h1,h2,h3,h4,h5,h6) { font-family: "Source Serif 4", "Noto Serif TC", Georgia, serif !important; }
html body :where(p,li,td,dd) { line-height: 1.8; }
html body :where(code,pre,kbd,samp) { font-family: "JetBrains Mono", ui-monospace, monospace; }'''


def die(msg, code=2):
    print(f'錯誤：{msg}', file=sys.stderr)
    sys.exit(code)


def today():
    try:
        from zoneinfo import ZoneInfo
        return datetime.now(ZoneInfo('Asia/Taipei')).strftime('%Y-%m-%d')
    except Exception:
        return datetime.now().strftime('%Y-%m-%d')


# ── icons ───────────────────────────────────────────────────────────
def installed_icons():
    ns = {}
    exec((ROOT / 'tools' / 'icons.py').read_text(), ns)
    return ns['ICONS']


def norm_icon(name):
    name = name.strip().lower()
    name = re.sub(r'^(fa-solid|fas|fa)\s+', '', name)
    return re.sub(r'^fa-', '', name)


def fetch_icon(name):
    """Font Awesome Free 6.7.2 solid SVG → (viewBox, path d)."""
    if not re.fullmatch(r'[a-z0-9-]+', name):
        die(f'圖示名稱不合法：{name!r}（只能是 Font Awesome Free solid 的名稱，例如 book、list-check）')
    try:
        svg = urlopen(FA_URL.format(name), timeout=20).read().decode()
    except Exception as e:
        die(f'圖示 {name!r} 不在 tools/icons.py，也抓不到 Font Awesome Free solid 版本（{e}）。\n'
            f'  用 --list-icons 看已有的圖示，或到 https://fontawesome.com/search?ic=free-collection&s=solid 找 Free 的名稱。')
    vb = re.search(r'viewBox="([^"]+)"', svg)
    ds = re.findall(r'<path[^>]*\sd="([^"]+)"', svg)
    if not vb or len(ds) != 1:
        die(f'圖示 {name!r} 不是單一路徑的 SVG，這個工具不支援，請換一個圖示。')
    return vb.group(1), ds[0]


def add_icon_to_file(name, vb, d):
    p = ROOT / 'tools' / 'icons.py'
    lines = p.read_text().split('\n')
    start = next(i for i, l in enumerate(lines) if l.startswith('ICONS = {'))
    end = next(i for i in range(start, len(lines)) if lines[i] == '}')
    new = f"    '{name}': ('{vb}', '{d}'),"
    pos = end
    for i in range(start + 1, end):
        m = re.match(r"    '([^']+)':", lines[i])
        if m and m.group(1) > name:
            pos = i
            break
    lines.insert(pos, new)
    p.write_text('\n'.join(lines))


# ── helpers ─────────────────────────────────────────────────────────
def first_paragraph(body):
    for blk in re.split(r'\n\s*\n', body):
        b = blk.strip()
        if not b or b.startswith(('#', '>', '|', '```', ':::', '-', '*', '1.', '!')):
            continue
        b = re.sub(r'[`*_\[\]]|\(https?://[^)]*\)', '', b).replace('\n', ' ')
        return b[:90] + ('…' if len(b) > 90 else '')
    return ''


def html_title(text):
    m = re.search(r'<title[^>]*>(.*?)</title>', text, re.S | re.I)
    if m:
        return re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', '', m.group(1))).strip()
    m = re.search(r'<h1[^>]*>(.*?)</h1>', text, re.S | re.I)
    return re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', '', m.group(1))).strip() if m else ''


def wrap_html(text, title, normalize, bar=True, page_file='index.html'):
    """Passthrough: keep the page as is; add a small 'back to Comms Docs' pill (+ optional font normalisation)."""
    text = re.sub(r'<!-- comms-docs:begin -->.*?<!-- comms-docs:end -->\s*', '', text, flags=re.S)
    is_doc = re.search(r'<html[\s>]', text, re.I) is not None
    embed = href(page_file, 'assets/doc/embed.css')
    root_index = href(page_file, 'index.html')
    # project index if the page lives in a project folder
    parent = str(Path(page_file).parent)
    proj_index = href(page_file, f'{parent}/index.html') if parent not in ('.', '') else root_index
    head_add = f'<!-- comms-docs:begin -->\n<link rel="stylesheet" href="{embed}">\n'
    if normalize:
        head_add += (f'<link rel="preconnect" href="https://fonts.googleapis.com">\n'
                     f'<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>\n'
                     f'<link rel="stylesheet" href="{FONTS}">\n<style id="comms-normalize">\n{NORMALIZE_CSS}\n</style>\n')
    head_add += '<!-- comms-docs:end -->\n'
    pill = (f'<!-- comms-docs:begin -->\n<a class="cd-pill" href="{root_index}">← Comms Docs</a>\n<!-- comms-docs:end -->\n'
            if bar else '')
    if not is_doc:                                    # a fragment: put it inside the site's article shell
        esc = title.replace('&', '&amp;').replace('<', '&lt;')
        css, site, lay, js = (href(page_file, f'assets/doc/{n}') for n in ('doc.css', 'site.css', 'layouts.css', 'doc.js'))
        return f'''<!DOCTYPE html>
<html lang="zh-Hant" class="icons-duotone" data-font="serif">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc} — Comms Docs</title>
<link rel="stylesheet" href="{FONTS}">
<link rel="stylesheet" href="{css}">
<link rel="stylesheet" href="{site}">
<link rel="stylesheet" href="{lay}">
</head>
<body class="layout-article">
<div class="docbar"><div class="docbar-in"><div class="crumb"><a href="{root_index}"><b>Comms Docs</b></a> · 獨立頁面</div>
<div class="controls"><button class="print-btn" type="button">列印 / 存 PDF</button></div></div></div>
<div class="doc layout-article">
<header><span class="eyebrow">Comms Docs</span><h1>{esc}</h1></header>
{text}
<footer class="source"><p><a href="{proj_index}">← 回到專案</a></p></footer>
</div>
<script src="{js}" defer></script>
</body>
</html>
'''
    if not re.search(r'<title[^>]*>', text, re.I):
        esc = title.replace('&', '&amp;').replace('<', '&lt;')
        text = re.sub(r'(<head[^>]*>)', rf'\1\n<title>{esc} — Comms Docs</title>', text, count=1, flags=re.I) \
            if re.search(r'<head[\s>]', text, re.I) else re.sub(r'(<html[^>]*>)', rf'\1\n<head><title>{esc}</title></head>', text, count=1, flags=re.I)
    if re.search(r'</head>', text, re.I):
        text = re.sub(r'</head>', head_add + '</head>', text, count=1, flags=re.I)
    else:
        text = re.sub(r'(<body[^>]*>)', head_add + r'\1', text, count=1, flags=re.I) if re.search(r'<body', text, re.I) else head_add + text
    if bar:
        text = re.sub(r'(<body[^>]*>)', r'\1\n' + pill.replace('\\', '\\\\'), text, count=1, flags=re.I) if re.search(r'<body', text, re.I) else text + pill
    return text


def protect_in_middleware(slug, add=True):
    p = ROOT / 'middleware.js'
    s = p.read_text()
    m = re.search(r'const PROTECTED = \[\n(.*?)\n\];', s, re.S)
    if not m:
        die('middleware.js 找不到 PROTECTED 清單')
    items = [l for l in m.group(1).split('\n') if l.strip() and not l.strip().startswith('//')]
    entry = f"  '{slug}',"
    if any(l.strip().startswith(f"'{slug}'") for l in items):
        return False
    items.append(entry)
    s = s[:m.start(1)] + '\n'.join(items) + s[m.end(1):]
    p.write_text(s)
    return True


def _group_label(pages, group, project=None):
    n = [p for p in pages if p['group'] == group and (project is None or p.get('project') == project)]
    listed = sum(1 for p in n if not p.get('unlisted'))
    hidden = len(n) - listed
    if hidden and listed:
        return f'{listed} 頁列在專案首頁，{hidden} 頁不列出'
    if hidden:
        return f'{hidden} 頁，不列入首頁'
    return f'{listed} 頁'


def list_projects():
    pages = load_pages()
    print('目前的專案（--project 必填，要用其中一個）：')
    for proj in load_projects():
        n = sum(1 for p in pages if p.get('project') == proj['id'] and not p.get('unlisted'))
        hidden = sum(1 for p in pages if p.get('project') == proj['id'] and p.get('unlisted'))
        extra = f'，另有 {hidden} 頁不列出' if hidden else ''
        print(f'  - {proj["id"]:12s}  {proj["title"]}  （{n} 頁{extra}）')
        print(f'      {proj["desc"]}')
    print('\n先問使用者要放哪個專案，再用 --list-groups --project <id> 看該專案的分類。')


def list_groups(project=None):
    pages = load_pages()
    raw = load_json('groups.json', {})
    if project:
        if project not in project_ids():
            die(f'沒有「{project}」這個專案。現有專案：{"、".join(project_ids())}。見 --list-projects。')
        names = list(raw.get(project, []) if isinstance(raw, dict) else raw)
        for p in pages:
            if p.get('project') == project and p['group'] not in names:
                names.append(p['group'])
        title = project_by_id(project)['title']
        print(f'「{title}」（{project}）目前的分類（--group 要用其中一個，或用 --new-group 新增）：')
        for g in names:
            print(f'  - {g}  （{_group_label(pages, g, project)}）')
    else:
        print('各專案的分類（建議加 --project <id> 只看一個專案）：')
        for proj in load_projects():
            pid = proj['id']
            names = list(raw.get(pid, []) if isinstance(raw, dict) else [])
            for p in pages:
                if p.get('project') == pid and p['group'] not in names:
                    names.append(p['group'])
            if not names:
                print(f'  [{pid}  {proj["title"]}]  （尚無分類）')
                continue
            print(f'  [{pid}  {proj["title"]}]')
            for g in names:
                print(f'    - {g}  （{_group_label(pages, g, pid)}）')
    print('\n版型（--layout）：')
    for k, (label, desc) in LAYOUTS.items():
        print(f'  - {k:8s} {label}：{desc}')


def main():
    ap = argparse.ArgumentParser(description='發布一頁到 Comms Docs（不會 commit / push）')
    ap.add_argument('--src', help='來源檔：.md 或 .html')
    ap.add_argument('--project', help='專案 id（必填，見 --list-projects）：engenius / wanderland / aikyo / mingchu / misc / notes')
    ap.add_argument('--group', help='分類（見 --list-groups --project <id>）')
    ap.add_argument('--new-group', help='在該專案新增一個分類並放進去')
    ap.add_argument('--name', help='網址 slug：小寫英數與連字號，例如 my-note → /<project>/my-note.html')
    ap.add_argument('--layout', choices=list(LAYOUTS), help='版型；預設 .md=doc、.html=html')
    ap.add_argument('--title'); ap.add_argument('--description'); ap.add_argument('--icon', help='Font Awesome Free solid 名稱，例如 book')
    ap.add_argument('--date', help='YYYY-MM-DD（預設今天，台北時間）')
    ap.add_argument('--protect', action='store_true', help='這一頁要密碼（加進 middleware.js 的 PROTECTED）')
    ap.add_argument('--unlisted', action='store_true', help='不列入專案首頁（網址仍可直接開；front matter / pages.json 寫 unlisted: true）')
    ap.add_argument('--strip-emoji', action='store_true', help='自動移除 emoji（沒加就遇到 emoji 直接失敗）')
    ap.add_argument('--normalize-fonts', action='store_true', help='（html）把頁面字體統一成站台字體')
    ap.add_argument('--no-bar', action='store_true', help='（html）不要加「回到 Comms Docs」小標籤')
    ap.add_argument('--asset', action='append', default=[], help='（md）要一起放進 assets/pages/<project>/<name>/ 的圖片檔，可重複')
    ap.add_argument('--overwrite', action='store_true', help='同名頁面已存在時覆蓋')
    ap.add_argument('--check', action='store_true', help='只檢查，不寫任何檔')
    ap.add_argument('--list-projects', action='store_true')
    ap.add_argument('--list-groups', action='store_true')
    ap.add_argument('--list-icons', action='store_true')
    a = ap.parse_args()

    if a.list_projects:
        return list_projects()
    if a.list_groups:
        return list_groups(a.project)
    if a.list_icons:
        print(' '.join(sorted(installed_icons())))
        return
    try:
        import markdown_it, mdit_py_plugins, bs4, lxml  # noqa
    except ImportError as e:
        die(f'缺少 Python 套件（{e.name}）。請先安裝：\n  pip install markdown-it-py mdit-py-plugins beautifulsoup4 lxml')

    if not a.src or not a.name:
        die('需要 --src、--name 和 --project（也要 --group 或 --new-group）。\n'
            '  先跑 --list-projects，問使用者要放哪個專案；再跑 --list-groups --project <id> 問分類。')

    src = Path(a.src).expanduser()
    if not src.is_file():
        die(f'找不到來源檔：{src}')
    ext = src.suffix.lower()
    if ext not in ('.md', '.html', '.htm'):
        die('來源必須是 .md 或 .html')
    is_html = ext in ('.html', '.htm')
    layout = a.layout or ('html' if is_html else 'doc')
    if is_html != (layout == 'html'):
        die('.html 來源要用 --layout html；.md 來源請用 doc/article/guide/compare/brief')
    slug = a.name.lower()
    if not re.fullmatch(r'[a-z0-9][a-z0-9-]{0,60}', slug):
        die('--name 只能是小寫英數和連字號（開頭不能是連字號），例如 my-note')
    reserved = RESERVED | set(project_ids())
    if slug in reserved or (ROOT / slug).is_dir():
        die(f'--name {slug!r} 是保留名稱，換一個')

    if not a.project:
        die('請指定專案：--project <id>。現有專案見 --list-projects。先問使用者要放哪個專案。')
    project = a.project.strip()
    if project not in project_ids():
        die(f'沒有「{project}」這個專案。現有專案：{"、".join(project_ids())}。見 --list-projects。')
    proj = project_by_id(project)
    rel_html = f'{project}/{slug}.html'
    rel_md = f'{project}/{slug}.md'

    pages = load_pages()
    raw_groups = load_json('groups.json', {})
    if not isinstance(raw_groups, dict):
        raw_groups = {project: list(raw_groups)}
    groups = list(raw_groups.get(project, []))
    for pge in pages:
        if pge.get('project') == project and pge['group'] not in groups:
            groups.append(pge['group'])
    if a.new_group:
        group = a.new_group.strip()
        new_group = group not in groups
    elif a.group:
        group = a.group.strip()
        if group not in groups:
            die(f'「{proj["title"]}」沒有「{group}」這個分類。現有分類：{"、".join(groups) or "（尚無）"}。要新增請改用 --new-group "名稱"。')
        new_group = False
    else:
        die(f'請指定分類：--group（「{proj["title"]}」現有：{"、".join(groups) or "尚無，請用 --new-group"}）或 --new-group "名稱"。先問使用者要放哪一類。')

    existing = next((pge for pge in pages if Path(pge['file']).stem == slug), None)
    if existing and existing.get('project') not in (project, None) and existing.get('project'):
        die(f'slug {slug!r} 已在 {existing["project"]}/ 使用（全站 slug 不可重複，以免舊網址轉向衝突）。換一個 --name。')
    if existing and existing.get('project') == project and not a.overwrite:
        die(f'/{rel_html} 已經存在。要更新請加 --overwrite，或換一個 --name。')
    if (ROOT / rel_md).exists() and not a.overwrite and not existing:
        die(f'/{rel_md} 已經存在。要更新請加 --overwrite，或換一個 --name。')

    text = src.read_text(encoding='utf-8')
    emo = find_emoji(text)
    if emo and not a.strip_emoji:
        print('來源裡有 emoji，本站不允許（用 Font Awesome Free 的 SVG 圖示，見 --list-icons）：', file=sys.stderr)
        for n, ch, line in emo[:20]:
            print(f'  第 {n} 行 {ch!r}：{line}', file=sys.stderr)
        die(f'共 {len(emo)} 處。改掉再發布，或加 --strip-emoji 自動移除。', 1)
    if emo:
        text = strip_emoji(text)

    # metadata
    fm, body = ({}, text) if is_html else parse_front_matter(text)
    if is_html:
        title = a.title or html_title(text) or slug
        desc = a.description or ''
    else:
        h1 = re.search(r'^# (.+)$', body, re.M)
        title = a.title or fm.get('title') or (h1.group(1).strip() if h1 else slug)
        desc = a.description or fm.get('description') or first_paragraph(body)
    icon = norm_icon(a.icon or fm.get('icon') or DEFAULT_ICON[layout])
    date = a.date or fm.get('date') or today()
    if not re.fullmatch(r'\d{4}-\d{2}-\d{2}', str(date)):
        die('--date 格式是 YYYY-MM-DD')
    icons = installed_icons()
    icon_fetch = None
    if icon not in icons:
        icon_fetch = fetch_icon(icon)            # dies with a clear message when not a Free solid icon

    if not is_html:
        for img in re.findall(r'!\[[^\]]*\]\(([^)\s]+)', body):
            if not re.match(r'(https?:|data:|/|#)', img) and not (ROOT / img).exists() and not any(Path(x).name == Path(img).name for x in a.asset):
                print(f'  ! 圖片 {img} 在 repo 裡找不到；用 --asset 帶進來（會放在 assets/pages/{slug}/，然後原稿連結要寫成 assets/pages/{slug}/檔名）')

    if a.unlisted:
        unlisted = True
    elif existing:
        unlisted = bool(existing.get('unlisted') or fm.get('unlisted'))
    else:
        unlisted = bool(fm.get('unlisted'))

    url = f'{BASE_URL}/{rel_html}'
    print(f'{"[檢查]" if a.check else "[發布]"} {src.name} → {rel_html}   專案={project}（{proj["title"]}）  版型={layout}（{LAYOUTS[layout][0]}）  分類={group}{"（新）" if new_group else ""}')
    print(f'  標題：{title}\n  說明：{desc or "(空)"}\n  圖示：{icon}{"（從 Font Awesome Free 補進 icons.py）" if icon_fetch else ""}\n  日期：{date}  密碼保護：{"是" if a.protect else "否"}  首頁：{"不列出（unlisted）" if unlisted else "列出"}')
    if a.check:
        print('檢查通過，沒有寫入任何檔案。')
        return

    # ── write (with rollback on failure) ──
    target = ROOT / (rel_html if is_html else rel_md)
    touched = [ROOT / n for n in ('tools/pages.json', 'tools/groups.json', 'tools/icons.py', 'middleware.js')] + [target, ROOT / f'{slug}.html']
    backup = {p: (p.read_bytes() if p.exists() else None) for p in touched}
    created = []
    try:
        if icon_fetch:
            add_icon_to_file(icon, *icon_fetch)
        if is_html:
            out = ROOT / rel_html
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_text(wrap_html(text, title, a.normalize_fonts, bar=not a.no_bar, page_file=rel_html), encoding='utf-8')
            created.append(out)
        else:
            if a.asset:
                adir = ROOT / 'assets' / 'pages' / project / slug
                adir.mkdir(parents=True, exist_ok=True)
                for f in a.asset:
                    shutil.copy(Path(f).expanduser(), adir / Path(f).name)
                    created.append(adir / Path(f).name)
            front = {'title': title, 'description': desc, 'project': project, 'group': group, 'icon': icon, 'date': date, 'layout': layout}
            for k in ('start', 'toc', 'recommend'):
                if k in fm:
                    front[k] = fm[k]
            if unlisted:
                front['unlisted'] = True
            if not re.search(r'^# ', body, re.M):
                body = f'# {title}\n\n{body}'
            out = ROOT / rel_md
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_text(dump_front_matter(front) + '\n' + body.lstrip('\n'), encoding='utf-8')
            created.append(out)
        # registry
        reg = load_json('pages.json', [])
        entry = {'file': rel_html, 'icon': icon, 'title': title, 'desc': desc, 'date': date,
                 'start': bool(fm.get('start', False)), 'project': project, 'group': group, 'layout': layout}
        if unlisted:
            entry['unlisted'] = True
        idx = next((i for i, e in enumerate(reg) if e['file'] == entry['file']), None)
        if idx is None:
            reg.append(entry)
        else:
            reg[idx] = entry                     # 覆蓋時保留原本的排序位置
        (ROOT / 'tools' / 'pages.json').write_text(json.dumps(reg, ensure_ascii=False, indent=2) + '\n')
        if new_group:
            groups.append(group)
        raw_groups[project] = list(dict.fromkeys(groups))
        for pid in project_ids():
            raw_groups.setdefault(pid, [])
        (ROOT / 'tools' / 'groups.json').write_text(json.dumps(raw_groups, ensure_ascii=False, indent=2) + '\n')
        if a.protect:
            protect_in_middleware(f'{project}/{slug}')
        r = subprocess.run([sys.executable, str(ROOT / 'tools' / 'build.py')], capture_output=True, text=True, cwd=ROOT)
        if r.returncode:
            raise RuntimeError(((r.stderr or r.stdout).strip())[-800:])
    except BaseException as e:
        for p, b in backup.items():
            if b is None:
                p.unlink(missing_ok=True)
            else:
                p.write_bytes(b)
        for c in created:
            if c not in backup:
                c.unlink(missing_ok=True)
        if isinstance(e, SystemExit):
            raise
        die(f'發布失敗，已還原：{e}', 1)

    print(f'\n完成（尚未 commit / push）。')
    print(f'  檔案：{out.relative_to(ROOT)}  並已更新 index.html、tools/pages.json' + ('、tools/groups.json' if new_group else '') + ('、middleware.js' if a.protect else ''))
    print(f'  上線後網址：{url}')
    print('  下一步：git add -A && git commit && git push（推到分支會有預覽網址；合併到 main 才是正式站）')


if __name__ == '__main__':
    main()
