"""Page registry + front matter for Comms Docs.

Source of truth for the index:
  * tools/pages.json      ordered list of pages (legacy pages and html passthrough pages live here)
  * <name>.md front matter  (optional) overrides the pages.json entry; a .md with front matter and
                            no pages.json entry is still listed automatically
  * tools/groups.json     ordered group names for the index (groups used by a listed page but missing here
                            are appended automatically)
  * unlisted: true         (front matter or pages.json) omits the page from the index;
                            a group with only unlisted pages is also omitted
"""
import json, re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LAYOUTS = {
    'doc': ('長文件', '長篇參考文件，左側目錄'),
    'article': ('文章', '單欄置中，無目錄'),
    'guide': ('步驟指南', '編號步驟與勾選清單'),
    'compare': ('比較', '寬版：比較表與卡片'),
    'brief': ('單頁摘要', '一螢幕摘要：主視覺、數字卡、短段落'),
    'html': ('獨立頁面', '其他 bot 做好的完整 HTML'),
}
FM_KEYS = ('title', 'description', 'group', 'icon', 'date', 'layout', 'start', 'toc', 'recommend', 'unlisted')
_FM = re.compile(r'\A---[ \t]*\n(.*?)\n---[ \t]*(?:\n|\Z)', re.S)


def _val(v):
    v = v.strip()
    if v[:1] == '"':
        try:
            return json.loads(v)
        except Exception:
            return v.strip('"')
    if v[:1] == "'" and v[-1:] == "'":
        return v[1:-1]
    if v.lower() in ('true', 'false'):
        return v.lower() == 'true'
    return v


def parse_front_matter(text):
    """-> (dict, body). Flat `key: value` only (values may be JSON-quoted)."""
    m = _FM.match(text)
    if not m:
        return {}, text
    fm = {}
    for ln in m.group(1).split('\n'):
        if not ln.strip() or ln.lstrip().startswith('#'):
            continue
        k, sep, v = ln.partition(':')
        if sep:
            fm[k.strip()] = _val(v)
    return fm, text[m.end():].lstrip('\n')


def dump_front_matter(fm):
    lines = ['---']
    for k in FM_KEYS:
        if k not in fm or fm[k] in (None, ''):
            continue
        v = fm[k]
        if isinstance(v, bool):
            v = 'true' if v else 'false'
        else:
            v = str(v)
            if re.search(r'^[\s"\'\[\]{}>|*&!%@`#-]|[:#]\s|\s$|^(true|false)$', v) or '\n' in v:
                v = json.dumps(v, ensure_ascii=False)
        lines.append(f'{k}: {v}')
    lines.append('---')
    return '\n'.join(lines) + '\n'


def load_json(name, default):
    p = ROOT / 'tools' / name
    return json.loads(p.read_text()) if p.exists() else default


def load_pages():
    """Merged registry, ordered. Each entry: file, title, desc, group, icon, date, start, layout, toc, recommend, unlisted."""
    entries = {}
    for p in load_json('pages.json', []):
        e = dict(p)
        e.setdefault('layout', 'html' if not (ROOT / (Path(e['file']).stem + '.md')).exists() else 'doc')
        entries[e['file']] = e
    for md in sorted(ROOT.glob('*.md')):
        fm, _ = parse_front_matter(md.read_text())
        f = md.stem + '.html'
        if not fm and f not in entries:
            continue
        e = entries.setdefault(f, {'file': f, 'layout': 'doc', 'start': False})
        for k, v in fm.items():
            e['desc' if k == 'description' else k] = v
        e['md'] = md.name
    for e in entries.values():
        e.setdefault('title', Path(e['file']).stem)
        e.setdefault('desc', '')
        e.setdefault('icon', 'book')
        e.setdefault('date', '')
        e.setdefault('group', '未分類')
        e.setdefault('start', False)
        e.setdefault('unlisted', False)
    return list(entries.values())


def is_listed(page):
    """True unless the page has unlisted: true (front matter or pages.json)."""
    return not page.get('unlisted')


def listed_pages(pages=None):
    pages = pages if pages is not None else load_pages()
    return [p for p in pages if is_listed(p)]


def groups_in_order(pages, *, listed_only=True):
    """Group names that have at least one (listed) page, in groups.json order."""
    names = list(load_json('groups.json', []))
    use = listed_pages(pages) if listed_only else pages
    for p in use:
        if p['group'] not in names:
            names.append(p['group'])
    return [g for g in names if any(p['group'] == g for p in use)]
