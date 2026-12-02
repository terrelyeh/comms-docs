// Page-level password gate for Comms Docs (Vercel Routing Middleware, no framework, no build).
//
// The site is PUBLIC by default. Only the pages listed in PROTECTED need the password.
// To protect a page, add ONE line to PROTECTED below and redeploy:
//     'vcci-automation',            // a page: covers /vcci-automation.html and /vcci-automation.md
//     'internal/',                  // a folder (trailing slash): covers everything under /internal/
// To make a page public again, delete its line.
//
// The password is the Vercel environment variable SITE_PASSWORD (never stored in this repo).
// If a protected page is requested while SITE_PASSWORD is missing, it answers 503 (fails closed).
// Open pages keep working either way. Sign out: /__logout

export const config = { matcher: '/:path*' };

const PROTECTED = [
  // (empty: everything is public)
];

const COOKIE = 'cd_pass';
const DAYS = 30;
const SAFE = /^\/(?!\/)[\w\-./%~]*$/;   // a path on this site only (blocks open redirects)

async function sha(text) {
  const d = await crypto.subtle.digest('SHA-256', new TextEncoder().encode(text));
  return [...new Uint8Array(d)].map(b => b.toString(16).padStart(2, '0')).join('');
}

// Constant-time comparison of two equal-length hex digests.
function same(a, b) {
  if (a.length !== b.length) return false;
  let r = 0;
  for (let i = 0; i < a.length; i++) r |= a.charCodeAt(i) ^ b.charCodeAt(i);
  return r === 0;
}

// '/VCCI-automation.html', '/vcci-automation.md', '/vcci-automation/' → 'vcci-automation'
// Returns null for undecodable paths, which are treated as protected.
function slug(path) {
  let p;
  try { p = decodeURIComponent(path); } catch { return null; }
  p = p.toLowerCase().replace(/\/{2,}/g, '/').replace(/^\//, '');
  return p.replace(/\.(html?|md)$/, '').replace(/\/(index)?$/, '');
}

function isProtected(path) {
  const s = slug(path);
  if (s === null) return true;
  return PROTECTED.some(raw => {
    const e = String(raw).toLowerCase().replace(/^\//, '');
    if (e.endsWith('/')) return s === e.slice(0, -1) || s.startsWith(e);
    return s === e.replace(/\.(html?|md)$/, '');
  });
}

async function cookieToken(pass) { return sha(`comms-docs:${pass}`); }

async function signedIn(req, pass) {
  const c = (req.headers.get('cookie') || '').split(/;\s*/).find(x => x.startsWith(COOKIE + '='));
  if (!c) return false;
  return same(c.slice(COOKIE.length + 1), await cookieToken(pass));
}

function page(title, body, status) {
  return new Response(`<!doctype html><html lang="zh-Hant"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><meta name="robots" content="noindex, nofollow">
<title>${title}</title>
<style>
:root{--bg:#f5f6fa;--card:#fff;--ink:#1a1a2e;--muted:#6b6b85;--line:#e2e4ea;--brand:#2563eb;--brand-dark:#1d4ed8;--bad:#b4401f;--ring:rgba(37,99,235,.18)}
@media (prefers-color-scheme:dark){:root{--bg:#14161d;--card:#1d2029;--ink:#e8eaf0;--muted:#9a9db0;--line:#2f3340;--brand:#6c9bff;--brand-dark:#8fb2ff;--bad:#fb923c;--ring:rgba(108,155,255,.25)}}
*{box-sizing:border-box}
body{margin:0;min-height:100vh;min-height:100dvh;display:flex;align-items:center;justify-content:center;padding:24px 16px;
background:var(--bg);color:var(--ink);font:16px/1.6 -apple-system,BlinkMacSystemFont,"Segoe UI","Noto Sans TC","PingFang TC","Microsoft JhengHei",sans-serif}
form{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:28px;width:min(380px,100%);box-shadow:0 12px 40px rgba(20,20,40,.08)}
h1{font-size:21px;line-height:1.3;margin:0 0 6px}p{margin:0 0 20px;color:var(--muted);font-size:14px}
label{display:block;font-size:13px;font-weight:600;margin:0 0 6px}
input[type=password]{width:100%;font:inherit;padding:11px 12px;border:1px solid var(--line);border-radius:8px;background:transparent;color:inherit}
input:focus{outline:none;border-color:var(--brand);box-shadow:0 0 0 3px var(--ring)}
button{margin-top:14px;width:100%;font:inherit;font-weight:600;padding:11px;border:0;border-radius:8px;background:var(--brand);color:#fff;cursor:pointer}
button:hover{background:var(--brand-dark)}
.bad{color:var(--bad);margin:12px 0 0}
</style></head><body>${body}</body></html>`, {status, headers: {
    'Content-Type': 'text/html; charset=utf-8', 'Cache-Control': 'no-store', 'X-Robots-Tag': 'noindex, nofollow'}});
}

function gate(path, note) {
  return `<form method="post" action="/__pass">
<h1>此頁需要密碼</h1>
<p>這份文件不公開，請輸入密碼後繼續。</p>
<label for="pw">密碼</label>
<input id="pw" type="password" name="password" autocomplete="current-password" autofocus required>
<input type="hidden" name="path" value="${SAFE.test(path) ? path : '/'}"><input type="hidden" name="hash" id="h">
<button>繼續</button>${note ? `<p class="bad">${note}</p>` : ''}
</form><script>document.getElementById('h').value=location.hash</script>`;
}

export default async function middleware(req) {
  const url = new URL(req.url);
  const path = url.pathname;
  const endpoint = path.replace(/\/+$/, '');
  const pass = process.env.SITE_PASSWORD || '';

  // sign out always works
  if (endpoint === '/__logout') {
    return new Response(null, {status: 303, headers: {'Location': '/',
      'Set-Cookie': `${COOKIE}=; Path=/; HttpOnly; Secure; SameSite=Lax; Max-Age=0`}});
  }

  // sign-in form target
  if (endpoint === '/__pass') {
    if (!pass) return new Response('Not available.', {status: 503});
    if (req.method !== 'POST') return new Response(null, {status: 303, headers: {'Location': '/'}});
    const form = await req.formData();
    const given = String(form.get('password') || '');
    const want = String(form.get('path') || '/');
    const back = SAFE.test(want) && !want.startsWith('/__') ? want : '/';
    const hash = String(form.get('hash') || '');
    if (!same(await sha(given), await sha(pass))) return page('需要密碼', gate(back, '密碼不正確。'), 401);
    return new Response(null, {status: 303, headers: {
      'Location': back + (/^#[\w-]*$/.test(hash) ? hash : ''),
      'Set-Cookie': `${COOKIE}=${await cookieToken(pass)}; Path=/; HttpOnly; Secure; SameSite=Lax; Max-Age=${DAYS * 86400}`}});
  }

  // open pages: pass straight through to the static file
  if (!isProtected(path)) return;

  // protected page
  if (!pass) return new Response('Not available.', {status: 503, headers: {'Cache-Control': 'no-store'}});
  if (!(await signedIn(req, pass))) return page('需要密碼', gate(path), 401);
  return;   // signed in: serve the file
}
