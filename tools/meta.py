"""Page registry + front matter for Comms Docs.

Source of truth:
  * tools/projects.json   ordered project list (id, title, desc, icon;
                          optional index_layout: "list" for a compact article
                          list on the project index, default is the card grid)
  * tools/pages.json      ordered list of pages (html-only pages live here)
  * <project>/<name>.md   front matter overrides the pages.json entry;
                          a .md with front matter and no pages.json entry is listed automatically
  * tools/groups.json     {project_id: [group names...]}  (groups used by a listed page but
                          missing here are appended automatically)
  * unlisted: true        omits the page from project indexes and the root picker;
                          a group with only unlisted pages is also omitted
  * project               front matter or the folder the .md lives in (notes/engenius/…)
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
FM_KEYS = ('title', 'description', 'project', 'group', 'icon', 'date', 'layout',
           'start', 'toc', 'recommend', 'unlisted')
_FM = re.compile(r'\A---[ \t]*\n(.*?)\n---[ \t]*(?:\n|\Z)', re.S)
SKIP_MD = {'readme.md'}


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


def load_projects():
    return list(load_json('projects.json', []))


def project_ids():
    return [p['id'] for p in load_projects()]


def project_by_id(pid):
    for p in load_projects():
        if p['id'] == pid:
            return p
    return None


def posix(path):
    return Path(path).as_posix()


def iter_markdown():
    """All page .md files: root (layout demos) and each project folder. Skips README."""
    for md in sorted(ROOT.glob('*.md')):
        if md.name.lower() not in SKIP_MD:
            yield md
    for pid in project_ids():
        d = ROOT / pid
        if d.is_dir():
            yield from sorted(d.glob('*.md'))


def rel_html(md: Path):
    return posix(md.with_suffix('.html').relative_to(ROOT))


def project_of(path: Path):
    """Project id if this file lives in a project folder, else None (root / unlisted demos)."""
    try:
        rel = path.relative_to(ROOT)
    except ValueError:
        return None
    parts = rel.parts
    ids = set(project_ids())
    if len(parts) >= 2 and parts[0] in ids:
        return parts[0]
    return None


def href(from_file, to_file):
    """Relative URL from one repo-root path (posix) to another."""
    import os
    src = (ROOT / from_file).parent
    dst = ROOT / to_file
    return posix(os.path.relpath(dst, start=src))


def load_pages():
    """Merged registry, ordered. file is repo-root-relative (notes/foo.html or layout-doc.html)."""
    entries = {}
    for p in load_json('pages.json', []):
        e = dict(p)
        f = posix(e['file'])
        e['file'] = f
        md = ROOT / Path(f).with_suffix('.md')
        e.setdefault('layout', 'html' if not md.exists() else 'doc')
        e.setdefault('project', project_of(ROOT / f))
        entries[f] = e
    for md in iter_markdown():
        fm, _ = parse_front_matter(md.read_text())
        f = rel_html(md)
        if not fm and f not in entries:
            continue
        e = entries.setdefault(f, {'file': f, 'layout': 'doc', 'start': False})
        for k, v in fm.items():
            e['desc' if k == 'description' else k] = v
        e['md'] = posix(md.relative_to(ROOT))
        e['file'] = f
        e['project'] = project_of(md)  # folder wins over a stale front-matter project
    ids = set(project_ids())
    for e in entries.values():
        e.setdefault('title', Path(e['file']).stem)
        e.setdefault('desc', '')
        e.setdefault('icon', 'book')
        e.setdefault('date', '')
        e.setdefault('group', '未分類')
        e.setdefault('start', False)
        e.setdefault('unlisted', False)
        e.setdefault('project', project_of(ROOT / e['file']))
        if e['project'] not in ids:
            e['project'] = None
    return list(entries.values())


def is_listed(page):
    """True unless the page has unlisted: true (front matter or pages.json)."""
    return not page.get('unlisted')


def listed_pages(pages=None, project=None):
    pages = pages if pages is not None else load_pages()
    out = [p for p in pages if is_listed(p)]
    if project is not None:
        out = [p for p in out if p.get('project') == project]
    return out


def load_group_order(project=None):
    raw = load_json('groups.json', {})
    if isinstance(raw, list):          # legacy flat list
        return list(raw)
    if project:
        return list(raw.get(project, []))
    names = []
    for pid in project_ids() + list(raw):
        for g in raw.get(pid, []):
            if g not in names:
                names.append(g)
    return names


def groups_in_order(pages, *, listed_only=True, project=None):
    """Group names that have at least one (listed) page, in groups.json order."""
    names = load_group_order(project)
    use = listed_pages(pages, project=project) if listed_only else list(pages)
    if project is not None and not listed_only:
        use = [p for p in use if p.get('project') == project]
    for p in use:
        if p['group'] not in names:
            names.append(p['group'])
    return [g for g in names if any(p['group'] == g for p in use)]
