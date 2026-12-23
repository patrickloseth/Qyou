"""Builds the web version (for GitHub Pages) from qyou.html: the same page, plus what a browser needs to install it.
Usage: python3 build_web.py path/to/qyou.html path/to/repo/docs"""
import sys, os, re, json, hashlib, base64
from playwright.sync_api import sync_playwright
src, out = sys.argv[1:3]; os.makedirs(out, exist_ok=True)
s = open(src, encoding='utf-8').read()
ver = re.search(r"const VERSION = '([^']+)'", s).group(1)
def rep(a, b):
    global s
    assert s.count(a) == 1, a; s = s.replace(a, b)
# The page may load its own icon, manifest and offline copy, and still nothing else
rep("img-src data: blob:; connect-src 'none';", "img-src 'self' data: blob:; manifest-src 'self'; worker-src 'self'; connect-src 'none';")
rep('<style>\n', '<link rel="manifest" href="qyou.webmanifest">\n<meta name="description" content="Qyou: one plain, reorderable list of what you are working on. Your tasks stay on your own computer.">\n<style>\n')
rep('</body>', "<script>if ('serviceWorker' in navigator) navigator.serviceWorker.register('sw.js', { updateViaCache: 'none' }).catch(() => {});</script>\n</body>")
rep('<meta charset="utf-8">', '<meta charset="utf-8">\n<script>if (self !== top) document.documentElement.style.display = "none";   // never shown inside another page</script>')
# Only the scripts that are here now may run, each known by its fingerprint. Code that sneaks in from a file is refused.
marks = ' '.join("'sha256-" + base64.b64encode(hashlib.sha256(c.encode()).digest()).decode() + "'" for c in re.findall(r'<script[^>]*>(.*?)</script>', s, re.S))
rep("script-src 'unsafe-inline';", f'script-src {marks};')
write = lambda n, t: open(os.path.join(out, n), 'w', encoding='utf-8').write(t)
write('index.html', s)
icons = [('icon-192.png', 192, 'any'), ('icon-512.png', 512, 'any'), ('icon-maskable-512.png', 512, 'maskable')]
write('qyou.webmanifest', json.dumps({
    'id': './', 'name': 'Qyou', 'short_name': 'Qyou', 'description': 'One plain, reorderable list of what you are working on.',
    'lang': 'en', 'start_url': './', 'scope': './', 'display': 'standalone', 'background_color': '#ebeae6', 'theme_color': '#ebeae6',
    'icons': [{'src': n, 'sizes': f'{z}x{z}', 'type': 'image/png', 'purpose': p} for n, z, p in icons]}, indent=2) + '\n')
with sync_playwright() as p:
    b = p.chromium.launch()
    for n, z, purpose in icons:
        full = purpose == 'maskable'
        bars = ''.join(f"<rect x='7' y='{y}' width='{w}' height='3' fill='#fff'/>" for y, w in ((9, 18), (15, 18), (21, 11)))
        svg = f"<svg xmlns='http://www.w3.org/2000/svg' viewBox='{'-4 -4 40 40' if full else '0 0 32 32'}' width='{z}' height='{z}'><rect x='{-4 if full else 0}' y='{-4 if full else 0}' width='{40 if full else 32}' height='{40 if full else 32}' rx='{0 if full else 6}' fill='#1c1c1a'/>{bars}</svg>"
        pg = b.new_page(viewport={'width': z, 'height': z}); pg.set_content(f'<style>body{{margin:0}}svg{{display:block}}</style>{svg}')
        pg.screenshot(path=os.path.join(out, n), omit_background=True); pg.close()
    b.close()
files = ['./', 'qyou.webmanifest'] + [n for n, _, _ in icons]
write('sw.js', f"""// Keeps a copy of Qyou in the browser, so it opens without a network. It never sees your tasks.
// A new version is fetched in the background and used the next time Qyou is started.
const CACHE = 'qyou-{ver}-{hashlib.sha256(s.encode()).hexdigest()[:8]}';
const FILES = {json.dumps(files)};
self.addEventListener('install', e => e.waitUntil(caches.open(CACHE).then(c => c.addAll(FILES.map(f => new Request(f, {{ cache: 'reload' }}))))));
self.addEventListener('activate', e => e.waitUntil(caches.keys().then(ks => Promise.all(ks.filter(k => k.startsWith('qyou-') && k !== CACHE).map(k => caches.delete(k))))));
self.addEventListener('fetch', e => {{
  if (e.request.method !== 'GET' || !e.request.url.startsWith(self.registration.scope)) return;
  const page = e.request.mode === 'navigate';
  e.respondWith(caches.open(CACHE).then(c => c.match(page ? './' : e.request, {{ ignoreSearch: true }})).then(hit => hit || fetch(e.request)));
}});
""")
write('.nojekyll', '')
print(ver, sorted(os.listdir(out)))
