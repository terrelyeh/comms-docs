#!/usr/bin/env python3
"""Manage the per-project image gallery. Never commits or pushes.

  python3 tools/gallery.py add --project engenius --file photo.jpg \\
      --title "標題" --tag 素材 --note "一句說明" --date 2026-12-02
  python3 tools/gallery.py remove EG-001
  python3 tools/gallery.py add --project engenius --file brief.pdf \
      --title "說明書" --tag 素材
  python3 tools/gallery.py list [--project engenius]

add 會自動編號（EG-001、WL-001…），複製原檔、做縮圖，並寫入
tools/gallery.json。圖片用 Pillow；PDF 用 pdftoppm（poppler）轉第 1 頁，並自動加上「PDF」標籤。刪除的編號會列入 retired，之後不會重用。
沒有管理頁：刪圖就是告訴 bot 編號，bot 跑 remove 再重新建置。

Needs: pip install Pillow；PDF 縮圖需要 poppler 的 pdftoppm（Python 3.9+）
See README「圖庫」。
"""
from __future__ import annotations

import argparse, json, re, shutil, subprocess, sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from tools.emoji import find_emoji
from tools.meta import load_projects, project_ids, posix

MANIFEST = ROOT / 'tools' / 'gallery.json'
ASSET_ROOT = ROOT / 'assets' / 'gallery'

PREFIXES = {
    'engenius': 'EG',
    'wanderland': 'WL',
    'aikyo': 'AK',
    'mingchu': 'MC',
    'misc': 'MS',
    'notes': 'NT',
}
ID_RE = re.compile(r'^(' + '|'.join(PREFIXES.values()) + r')-(\d+)$')
ALLOWED_EXT = {'.jpg', '.jpeg', '.png', '.webp', '.gif', '.pdf'}
THUMB_EDGE = 720

# Preferred chip order; any other tag is appended after these.
TAG_ORDER = ['圖表', '示意圖', '截圖', '素材', '產品圖', 'PDF']


def die(msg, code=2):
    print(f'錯誤：{msg}', file=sys.stderr)
    sys.exit(code)


def today():
    try:
        from zoneinfo import ZoneInfo
        return datetime.now(ZoneInfo('Asia/Taipei')).strftime('%Y-%m-%d')
    except Exception:
        return datetime.now().strftime('%Y-%m-%d')


def empty_manifest():
    return {'next': {}, 'retired': [], 'items': []}


def load_manifest():
    if not MANIFEST.exists():
        return empty_manifest()
    data = json.loads(MANIFEST.read_text())
    data.setdefault('next', {})
    data.setdefault('retired', [])
    data.setdefault('items', [])
    return data


def save_manifest(data):
    MANIFEST.write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n')


def prefix_of(project):
    if project not in PREFIXES:
        die(f'未知專案 {project!r}。可用：{", ".join(PREFIXES)}')
    return PREFIXES[project]


def parse_id(gid):
    m = ID_RE.fullmatch(gid)
    if not m:
        return None, None
    return m.group(1), int(m.group(2), 10)


def project_of_prefix(prefix):
    for pid, pre in PREFIXES.items():
        if pre == prefix:
            return pid
    return None


def used_numbers(data, project):
    pre = prefix_of(project)
    nums = []
    for item in data['items']:
        p, n = parse_id(item.get('id', ''))
        if p == pre:
            nums.append(n)
    for rid in data['retired']:
        p, n = parse_id(rid if isinstance(rid, str) else '')
        if p == pre:
            nums.append(n)
    nxt = data.get('next', {}).get(project)
    if isinstance(nxt, int) and nxt > 1:
        nums.append(nxt - 1)
    return nums


def next_id(project, data):
    pre = prefix_of(project)
    nums = used_numbers(data, project)
    n = max(nums) + 1 if nums else 1
    return f'{pre}-{n:03d}'


def items_for_project(project, data=None):
    data = data or load_manifest()
    items = [i for i in data['items'] if i.get('project') == project]
    items.sort(key=lambda x: (x.get('date') or '', x.get('id') or ''), reverse=True)
    return items


def sort_tags(tags):
    seen, out = set(), []
    for t in TAG_ORDER + list(tags):
        if t in tags and t not in seen:
            seen.add(t)
            out.append(t)
    return out


def item_kind(item):
    """'pdf' or 'image', from kind field or file extension."""
    if str(item.get('kind') or '').lower() == 'pdf':
        return 'pdf'
    ext = Path(item.get('file') or '').suffix.lower()
    return 'pdf' if ext == '.pdf' else 'image'


def all_tags(items):
    tags = []
    for i in items:
        tags.extend(i.get('tags') or [])
    return sort_tags(tags)


def group_by_month(items, *, many=8):
    """Newest first. Group by YYYY-MM when there are many items, or they span months."""
    if not items:
        return [('', items)]
    months = sorted({(it.get('date') or '')[:7] for it in items}, reverse=True)
    if len(items) < many and len(months) <= 1:
        return [('', items)]
    groups = []
    for m in months:
        chunk = [it for it in items if (it.get('date') or '')[:7] == m]
        if chunk:
            groups.append((m, chunk))
    return groups


def month_label(ym):
    if not ym or len(ym) < 7:
        return '日期未標'
    y, mo = ym.split('-', 1)
    try:
        return f'{int(y)}年{int(mo)}月'
    except ValueError:
        return ym


def check_text(field, value, errors):
    if not value:
        return
    hits = find_emoji(value)
    if hits:
        errors.append(f'{field} 含有 emoji：{value!r}')


def check_manifest(errors=None):
    errors = errors if errors is not None else []
    data = load_manifest()
    seen = set()
    for item in data['items']:
        gid = item.get('id', '')
        loc = f'tools/gallery.json {gid or "(無編號)"}'
        pfx, num = parse_id(gid)
        if not pfx:
            errors.append(f'{loc}: 編號不合法')
            continue
        if gid in seen:
            errors.append(f'{loc}: 編號重複')
        seen.add(gid)
        if gid in data['retired']:
            errors.append(f'{loc}: 編號已在 retired，不該再出現在 items')
        proj = item.get('project', '')
        if proj not in PREFIXES:
            errors.append(f'{loc}: 未知專案 {proj!r}')
        elif PREFIXES[proj] != pfx:
            errors.append(f'{loc}: 編號前綴與專案 {proj} 不符')
        for key in ('title', 'date', 'file'):
            if not item.get(key):
                errors.append(f'{loc}: 缺少 {key}')
        date = item.get('date') or ''
        if date and not re.fullmatch(r'\d{4}-\d{2}-\d{2}', date):
            errors.append(f'{loc}: 日期應為 YYYY-MM-DD（目前：{date}）')
        for field in ('title', 'note', 'source'):
            check_text(f'{loc} {field}', item.get(field, ''), errors)
        for tag in item.get('tags') or []:
            check_text(f'{loc} tag', tag, errors)
        for key in ('file', 'thumb'):
            rel = item.get(key)
            if rel and not (ROOT / rel).is_file():
                errors.append(f'{loc}: 找不到檔案 {rel}')
    for rid in data['retired']:
        if not parse_id(rid)[0]:
            errors.append(f'tools/gallery.json retired {rid!r}: 編號不合法')
    return errors


def flatten(im):
    from PIL import Image
    if im.mode in ('RGBA', 'LA') or (im.mode == 'P' and 'transparency' in im.info):
        bg = Image.new('RGB', im.size, (255, 255, 255))
        rgba = im.convert('RGBA')
        bg.paste(rgba, mask=rgba.getchannel('A'))
        return bg
    if im.mode == 'P':
        return im.convert('RGB')
    if im.mode != 'RGB':
        return im.convert('RGB')
    return im


def make_image_thumb(src: Path, dest: Path):
    from PIL import Image
    with Image.open(src) as im:
        if getattr(im, 'n_frames', 1) > 1:
            im.seek(0)
        im = flatten(im)
        im.thumbnail((THUMB_EDGE, THUMB_EDGE), Image.Resampling.LANCZOS)
        dest.parent.mkdir(parents=True, exist_ok=True)
        im.save(dest, 'JPEG', quality=85, optimize=True, progressive=True)


def make_pdf_thumb(src: Path, dest: Path):
    """Render page 1 with pdftoppm (poppler), then shrink with Pillow."""
    import tempfile
    exe = shutil.which('pdftoppm')
    if not exe:
        die('做 PDF 縮圖需要 poppler 的 pdftoppm（Debian/Ubuntu：sudo apt install poppler-utils）')
    dest.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as td:
        prefix = Path(td) / 'page'
        try:
            subprocess.run(
                [exe, '-f', '1', '-l', '1', '-singlefile', '-jpeg', '-r', '144',
                 str(src), str(prefix)],
                check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE,
            )
        except subprocess.CalledProcessError as e:
            err = (e.stderr or b'').decode('utf-8', 'replace').strip()
            die(f'pdftoppm 無法轉第 1 頁：{err or e}')
        produced = Path(td) / 'page.jpg'
        if not produced.is_file():
            alt = Path(td) / 'page.jpeg'
            if alt.is_file():
                produced = alt
            else:
                die('pdftoppm 沒有產出縮圖')
        make_image_thumb(produced, dest)


def make_thumb(src: Path, dest: Path):
    if src.suffix.lower() == '.pdf':
        make_pdf_thumb(src, dest)
    else:
        make_image_thumb(src, dest)


def ext_of(path: Path):
    ext = path.suffix.lower()
    if ext == '.jpeg':
        ext = '.jpg'
    if ext not in ALLOWED_EXT:
        die(f'不支援的檔案格式 {path.suffix}（可用：jpg、png、webp、gif、pdf）')
    return ext


def rebuild():
    py = sys.executable
    subprocess.check_call([py, str(ROOT / 'tools' / 'build.py')])


def cmd_add(args):
    projects = set(project_ids()) if (ROOT / 'tools' / 'projects.json').exists() else set(PREFIXES)
    if args.project not in projects:
        die(f'未知專案 {args.project!r}。先跑 python3 tools/gallery.py list 看專案，或確認 tools/projects.json。')
    src = Path(args.file).expanduser().resolve()
    if not src.is_file():
        die(f'找不到檔案：{args.file}')
    ext = ext_of(src)
    title = (args.title or '').strip()
    if not title:
        die('請提供 --title')
    tags = [t.strip() for t in (args.tag or []) if t.strip()]
    kind = 'pdf' if ext == '.pdf' else 'image'
    if kind == 'pdf' and 'PDF' not in tags:
        tags.append('PDF')
    if not tags:
        die('請至少提供一個 --tag（例如 圖表、示意圖、截圖、素材、產品圖）。PDF 會自動加上 PDF 標籤。')
    date = (args.date or today()).strip()
    if not re.fullmatch(r'\d{4}-\d{2}-\d{2}', date):
        die(f'日期應為 YYYY-MM-DD（目前：{date}）')
    note = (args.note or '').strip()
    source = (args.source or src.name).strip()
    errors = []
    for field, value in (('title', title), ('note', note), ('source', source)):
        check_text(field, value, errors)
    for t in tags:
        check_text('tag', t, errors)
    if errors:
        die('內容不可以有 emoji：\n  ' + '\n  '.join(errors))

    data = load_manifest()
    gid = next_id(args.project, data)
    folder = ASSET_ROOT / args.project
    folder.mkdir(parents=True, exist_ok=True)
    dest = folder / f'{gid}{ext}'
    thumb = folder / f'{gid}.thumb.jpg'
    if dest.exists() or thumb.exists():
        die(f'目標檔已存在（{dest.relative_to(ROOT)}），先檢查 tools/gallery.json')
    shutil.copy2(src, dest)
    try:
        make_thumb(dest, thumb)
    except Exception as e:
        dest.unlink(missing_ok=True)
        thumb.unlink(missing_ok=True)
        die(f'做縮圖失敗：{e}')

    item = {
        'id': gid,
        'project': args.project,
        'title': title,
        'date': date,
        'tags': sort_tags(tags),
        'note': note,
        'source': source,
        'file': posix(dest.relative_to(ROOT)),
        'thumb': posix(thumb.relative_to(ROOT)),
        'kind': kind,
    }
    data['items'].append(item)
    _, n = parse_id(gid)
    data['next'][args.project] = max(data.get('next', {}).get(args.project, 1), n + 1)
    save_manifest(data)
    print(f'已加入 {gid}')
    print(f'  專案  {args.project}')
    print(f'  標題  {title}')
    print(f'  標籤  {"、".join(item["tags"])}')
    print(f'  檔案  {item["file"]}')
    print(f'請把編號 {gid} 回報給 Terrel。')
    if args.rebuild:
        rebuild()
    return gid


def cmd_remove(args):
    gid = args.id.strip().upper()
    # allow eg-001
    m = ID_RE.fullmatch(gid)
    if not m:
        die(f'編號不合法：{args.id!r}（例如 EG-001）')
    # normalize to padded form if someone typed EG-1? we require the stored form
    data = load_manifest()
    item = next((i for i in data['items'] if i.get('id') == gid), None)
    if not item:
        # try zero-padded match EG-1 vs EG-001
        pfx, n = parse_id(gid)
        item = next((i for i in data['items'] if parse_id(i.get('id', '')) == (pfx, n)), None)
        if item:
            gid = item['id']
    if not item:
        if gid in data['retired']:
            die(f'{gid} 已經刪過，編號不會重用')
        die(f'找不到 {gid}')
    for key in ('file', 'thumb'):
        rel = item.get(key)
        if rel:
            path = ROOT / rel
            if path.is_file():
                path.unlink()
                print(f'已刪檔案 {rel}')
    data['items'] = [i for i in data['items'] if i.get('id') != gid]
    if gid not in data['retired']:
        data['retired'].append(gid)
    save_manifest(data)
    print(f'已移除 {gid}（編號列入 retired，不會重用）')
    if args.rebuild:
        rebuild()


def cmd_list(args):
    data = load_manifest()
    items = data['items']
    if args.project:
        if args.project not in PREFIXES:
            die(f'未知專案 {args.project!r}')
        items = items_for_project(args.project, data)
    else:
        items = sorted(items, key=lambda x: (x.get('id') or ''))
    if not items:
        if args.project:
            print(f'{args.project} 圖庫是空的。下一個編號是 {next_id(args.project, data)}。')
        else:
            print('圖庫是空的。')
            for pid, pre in PREFIXES.items():
                print(f'  {pre}  {pid:12}  下一號 {next_id(pid, data)}')
        if data['retired']:
            print('已刪除、不會重用：' + '、'.join(data['retired']))
        return
    width = max(len(i['id']) for i in items)
    for i in items:
        tags = ','.join(i.get('tags') or [])
        note = i.get('note') or ''
        print(f"{i['id']:<{width}}  {i.get('date') or '        '}  {i.get('project'):10}  {i.get('title')}  [{tags}]  {note}")
    if not args.project:
        print()
        for pid in PREFIXES:
            print(f'  下一號 {pid}: {next_id(pid, data)}')
    if data['retired']:
        print('已刪除、不會重用：' + '、'.join(data['retired']))


def main(argv=None):
    ap = argparse.ArgumentParser(description='Comms Docs 專案圖庫：新增、刪除、列出。沒有管理頁。')
    sub = ap.add_subparsers(dest='cmd', required=True)

    add = sub.add_parser('add', help='加入一張圖，自動編號')
    add.add_argument('--project', required=True, help='專案 id（engenius、wanderland、aikyo、mingchu、misc、notes）')
    add.add_argument('--file', required=True, help='圖片或 PDF 檔案路徑')
    add.add_argument('--title', required=True, help='標題')
    add.add_argument('--tag', action='append', default=[], help='標籤，可重複（圖表／示意圖／截圖／素材／產品圖；PDF 會自動加上 PDF）')
    add.add_argument('--note', default='', help='一行說明，顯示在卡片上')
    add.add_argument('--date', default=None, help='YYYY-MM-DD，預設今天（台北）')
    add.add_argument('--source', default='', help='來源說明（檔名或出處）')
    add.add_argument('--no-rebuild', dest='rebuild', action='store_false', help='只寫清單與檔案，不跑 build.py')
    add.set_defaults(rebuild=True)

    rm = sub.add_parser('remove', help='依編號刪除（編號不會重用）')
    rm.add_argument('id', help='例如 EG-001')
    rm.add_argument('--no-rebuild', dest='rebuild', action='store_false')
    rm.set_defaults(rebuild=True)

    ls = sub.add_parser('list', help='列出圖庫')
    ls.add_argument('--project', help='只列這個專案')

    args = ap.parse_args(argv)
    if args.cmd == 'add':
        cmd_add(args)
    elif args.cmd == 'remove':
        cmd_remove(args)
    elif args.cmd == 'list':
        cmd_list(args)


if __name__ == '__main__':
    main()
