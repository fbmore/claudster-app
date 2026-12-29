#!/usr/bin/env python3
"""Link previews: one 1200x630 picture per page, and the tags that point at it.

  og/build.py          draw every picture and write each page's tags
  og/build.py --check  fail if a page has none, or if one no longer matches the page

The headline is the page's own <h1>; the lines under it are in PAGES. The
picture's address carries a hash of everything it is made from, so a change
gets a new address and Slack, iMessage, X and the rest fetch it again.
Needs Google Chrome.
"""
import hashlib, html, pathlib, re, struct, subprocess, sys, tempfile

SITE = "https://claudster.dev"
ROOT = pathlib.Path(__file__).resolve().parent.parent
CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
# What the card shows besides the page's words: a new screenshot means a new picture.
ART = ["og/card.html", "assets/icon-256.png", "media/mac-expanded.webp", "assets/mascot-awake.jpg"]

PAGES = {
  "index.html": dict(kind="home", sub="See which are working, which are done, and which are waiting on you.",
    foot="Free for Mac, with an iPhone and iPad app",
    alt="The Claudster dashboard: a FreeView session waiting on a question, and a PhotoSendr session with an error"),
  "support.html": dict(kind="page", sub="Help with installing, missing projects and your phone.",
    foot="claudster.dev/support", alt="Claudster support, with the Claudster mascot"),
  "privacy.html": dict(kind="page", sub="What Claudster reads, what it stores, and where.",
    foot="claudster.dev/privacy", alt="Claudster's privacy policy, with the Claudster mascot"),
  "terms.html": dict(kind="page", sub="The terms for the Mac app, the iPhone app and Claudster Pro.",
    foot="claudster.dev/terms", alt="Claudster's terms of use, with the Claudster mascot"),
}

def first(pattern, text):
  m = re.search(pattern, text, re.S)
  return html.unescape(re.sub(r"<[^>]+>", "", m[1])).strip() if m else ""

def plan(name):
  page, text = PAGES[name], (ROOT / name).read_text()
  card = (ROOT / "og/card.html").read_text()
  for key, value in dict(page, title=first(r"<h1[^>]*>(.*?)</h1>", text)).items():
    card = card.replace("{{%s}}" % key, html.escape(value))
  digest = hashlib.sha256(card.encode() + b"".join((ROOT / a).read_bytes() for a in ART)).hexdigest()[:8]
  stem = name[:-5]
  image = "og/%s.png" % ("home" if stem == "index" else stem)
  title = first(r"<title>(.*?)</title>", text)
  about = first(r'<meta name="description" content="(.*?)">', text)
  e = lambda s: html.escape(s, quote=True)
  tags = "\n".join([
    '<meta property="og:type" content="website">',
    '<meta property="og:site_name" content="Claudster">',
    f'<meta property="og:title" content="{e(title)}">',
    f'<meta property="og:description" content="{e(about)}">',
    f'<meta property="og:url" content="{SITE}/{"" if stem == "index" else name}">',
    f'<meta property="og:image" content="{SITE}/{image}?v={digest}">',
    '<meta property="og:image:width" content="1200">',
    '<meta property="og:image:height" content="630">',
    f'<meta property="og:image:alt" content="{e(page["alt"])}">',
    '<meta name="twitter:card" content="summary_large_image">',
  ]) + "\n"
  return text, card, tags, ROOT / image

def build(name):
  text, card, tags, image = plan(name)
  with tempfile.NamedTemporaryFile("w", suffix=".html", dir=ROOT / "og") as f:
    f.write(card); f.flush()
    subprocess.run([CHROME, "--headless=new", "--hide-scrollbars", "--allow-file-access-from-files",
      "--force-device-scale-factor=1", "--window-size=1200,630", "--virtual-time-budget=3000",
      f"--screenshot={image}", f"file://{f.name}"], check=True, capture_output=True, timeout=60)
  text = re.sub(r'<meta (?:property="og:|name="twitter:)[^>]*>\n', "", text)
  text = re.sub(r'(<meta name="description"[^>]*>\n)', lambda m: m[1] + tags, text, count=1)
  (ROOT / name).write_text(text)
  print("drew", image.relative_to(ROOT))

def problems():
  for path in sorted(ROOT.glob("*.html")):
    if path.name not in PAGES:
      yield f"{path.name}: not in og/build.py's PAGES"; continue
    text, _, tags, image = plan(path.name)
    if tags not in text: yield f"{path.name}: its preview is out of date, run og/build.py"
    if not image.exists(): yield f"{path.name}: {image.name} is missing"; continue
    if struct.unpack(">II", image.read_bytes()[16:24]) != (1200, 630): yield f"{image.name}: not 1200x630"

if "--check" not in sys.argv:
  for name in PAGES: build(name)
bad = list(problems())
print("\n".join(bad) or "previews match their pages")
sys.exit(bool(bad))
