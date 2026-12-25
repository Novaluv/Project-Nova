"""Source registry and evidence snapshots. Fetches references, never executes them."""
from datetime import datetime, timezone
from html.parser import HTMLParser
import base64
import hashlib
import json
import re
import sqlite3
import threading
import time
from contextlib import contextmanager
from urllib.parse import quote, urlencode, urlparse
import urllib.request
import xml.etree.ElementTree as ET

from research import github_get, REPO
from storage import data_dir

SEEDS = [
    ("The Art of Conversation", "https://www.gutenberg.org/ebooks/63995", "human conversation"),
    ("Plain language guide series", "https://digital.gov/guides/plain-language", "clear communication"),
    ("Roblox API", "https://create.roblox.com/docs/reference/engine/classes", "Roblox"),
    ("Roblox guides", "https://create.roblox.com/docs", "Roblox"),
    ("Roblox Luau", "https://create.roblox.com/docs/luau", "Roblox Luau"),
    ("Roblox animation", "https://create.roblox.com/docs/animation", "Roblox animation"),
    ("Roblox UI", "https://create.roblox.com/docs/ui", "Roblox interface"),
    ("Roblox particles", "https://create.roblox.com/docs/effects/particle-emitters", "Roblox VFX"),
    ("Roblox data stores", "https://create.roblox.com/docs/cloud-services/data-stores", "Roblox persistence"),
    ("Roblox release notes", "https://create.roblox.com/docs/release-notes", "Roblox releases"),
    ("Luau reference", "https://luau.org/", "Luau"),
    ("Lua manual", "https://www.lua.org/manual/5.4/", "Lua"),
    ("Roblox developer forum", "https://devforum.roblox.com/", "community"),
]
FETCH_LOCK = threading.Lock()
LAST_ARXIV = 0.

def timestamp():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")

def fetch(url, max_bytes=1_000_000):
    parsed = urlparse(url)
    if parsed.scheme not in ("https", "http") or not parsed.netloc:
        raise ValueError("Enter a complete HTTP or HTTPS source URL.")
    req = urllib.request.Request(url, headers={"User-Agent": "ProjectNova-Local/0.1"})
    with urllib.request.urlopen(req, timeout=25) as response:
        return response.read(max_bytes + 1)[:max_bytes], response.headers.get_content_type()

class TextParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.hidden = 0
        self.parts = []
    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style", "noscript"):
            self.hidden += 1
        if tag in ("p", "li", "h1", "h2", "h3", "pre", "br", "div") and not self.hidden:
            self.parts.append("\n")
    def handle_endtag(self, tag):
        if tag in ("script", "style", "noscript") and self.hidden:
            self.hidden -= 1
    def handle_data(self, data):
        if not self.hidden:
            self.parts.append(data)

def page_text(raw, mime):
    text = raw.decode("utf-8", "replace")
    if "html" in mime:
        parser = TextParser()
        parser.feed(text)
        text = "".join(parser.parts)
    return re.sub(r"[ \t]+", " ", text).strip()[:40000]

class Registry:
    def __init__(self, path=None):
        self.path = path or data_dir() / "knowledge.sqlite3"
        with self.db() as db:
            db.executescript("""
            CREATE TABLE IF NOT EXISTS sources (
              url TEXT PRIMARY KEY, title TEXT, topic TEXT, category TEXT, provider TEXT,
              access TEXT, terms TEXT, reliability TEXT, cadence TEXT, fetched TEXT,
              digest TEXT, body TEXT, status TEXT, version TEXT);
            CREATE TABLE IF NOT EXISTS records (
              id INTEGER PRIMARY KEY, topic TEXT, source TEXT, finding TEXT, version TEXT,
              status TEXT, created TEXT, project TEXT);
            CREATE TABLE IF NOT EXISTS evaluations (
              id INTEGER PRIMARY KEY, name TEXT, result TEXT, created TEXT);
            """)
            for title, url, topic in SEEDS:
                db.execute("""INSERT OR IGNORE INTO sources
                  (url,title,topic,category,provider,access,terms,reliability,cadence,status)
                  VALUES (?,?,?,?,?,?,?,?,?,?)""", (url, title, topic,
                  "community" if topic == "community" else "documentation",
                  urlparse(url).netloc, "HTTP page", "Consult publisher terms",
                  "community" if topic == "community" else "maintainer reference",
                  "manual or daily opt-in", "not fetched"))
            from pathlib import Path
            lessons = json.loads((Path(__file__).parent / "research_lessons.json").read_text(encoding="utf-8"))
            for lesson in lessons:
                body = (lesson["finding"] + "\nNova application: " + lesson["nova_application"]
                        + "\nLimit: " + lesson["limit"])
                db.execute("""INSERT OR IGNORE INTO sources
                  (url,title,topic,category,provider,access,terms,reliability,cadence,fetched,digest,body,status,version)
                  VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                  (lesson["url"], lesson["title"], lesson["topic"], "research", "Anthropic",
                   "public research", "Original Nova summary; consult source terms", "primary research",
                   "manual", "", hashlib.sha256(body.encode()).hexdigest(), body, "curated summary", ""))

    @contextmanager
    def db(self):
        db = sqlite3.connect(self.path, timeout=15)
        db.row_factory = sqlite3.Row
        try:
            with db:
                yield db
        finally:
            db.close()

    def add(self, url, title="", topic="general", category="documentation"):
        p = urlparse(url)
        if p.scheme not in ("http", "https") or not p.netloc:
            raise ValueError("Enter a complete source URL.")
        if category not in ("documentation", "community", "research", "tutorial", "reference"):
            raise ValueError("Unknown source category.")
        with self.db() as db:
            db.execute("""INSERT OR IGNORE INTO sources
              (url,title,topic,category,provider,access,terms,reliability,cadence,status)
              VALUES (?,?,?,?,?,?,?,?,?,?)""", (url, title or p.netloc, topic, category, p.netloc,
              "HTTP page", "Consult publisher terms", "unreviewed", "manual", "not fetched"))
        return url

    def save(self, url, title, topic, category, body, provider, access, terms, reliability, version=""):
        digest = hashlib.sha256(body.encode("utf-8")).hexdigest()
        with self.db() as db:
            db.execute("""INSERT OR REPLACE INTO sources
              (url,title,topic,category,provider,access,terms,reliability,cadence,fetched,digest,body,status,version)
              VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
              (url, title, topic, category, provider, access, terms, reliability, "manual",
               timestamp(), digest, body[:40000], "retrieved", version))

    def retrieve(self, url):
        try:
            raw, mime = fetch(url)
            body = page_text(raw, mime)
            if not body:
                raise ValueError("The page contained no readable text.")
            with self.db() as db:
                row = db.execute("SELECT * FROM sources WHERE url=?", (url,)).fetchone()
            if not row:
                self.add(url)
                with self.db() as db:
                    row = db.execute("SELECT * FROM sources WHERE url=?", (url,)).fetchone()
            self.save(url, row["title"], row["topic"], row["category"], body, row["provider"],
                      row["access"], row["terms"], row["reliability"], row["version"] or "")
            return {"url": url, "characters": len(body), "status": "retrieved"}
        except Exception as exc:
            with self.db() as db:
                db.execute("UPDATE sources SET status=? WHERE url=?", ("Error: " + str(exc)[:200], url))
            raise

    def refresh_due(self):
        from datetime import timedelta
        for row in self.list():
            if row["category"] not in ("documentation", "community"):
                continue
            try:
                last = datetime.fromisoformat(row["fetched"]) if row["fetched"] else None
                if last and datetime.now(timezone.utc) - last < timedelta(days=1):
                    continue
                self.retrieve(row["url"])
            except Exception:
                continue

    def list(self, full=False):
        with self.db() as db:
            rows = [dict(r) for r in db.execute("SELECT * FROM sources ORDER BY title")]
        if not full:
            for row in rows:
                row.pop("body", None)
        return rows

    def search(self, query, limit=5):
        from retriever_freshness import BM25Index, RetrievableChunk, infer_source_tier, is_possibly_stale_release_note, load_chunks
        chunks = load_chunks()
        rows = {}
        for row in self.list(True):
            if not row.get("body"):
                continue
            key = 'registry:' + row['url']
            chunks.append(RetrievableChunk(key, row['title'] + ' ' + row['topic'], row['body'], row['url'],
                source_tier=infer_source_tier(row['url']),
                stale_warning=is_possibly_stale_release_note(row['title'], row['body'])))
            rows[key] = row
        result = []
        for score, chunk in BM25Index(chunks).search(query, limit):
            row = dict(rows.get(chunk.chunk_id, {'title': chunk.heading, 'url': chunk.url,
                'topic': chunk.heading, 'body': chunk.text}))
            row['stale_warning'] = chunk.stale_warning
            row['source_tier'] = chunk.source_tier
            if chunk.stale_warning:
                row['body'] = '[Possibly stale release notes]\n' + row['body']
            result.append(row)
        return result

    def record(self, topic, source, finding, version, status, project):
        if status not in ("unverified", "documented", "tested"):
            raise ValueError("Unknown evidence status.")
        with self.db() as db:
            db.execute("INSERT INTO records(topic,source,finding,version,status,created,project) VALUES (?,?,?,?,?,?,?)",
                       (topic[:160], source[:1000], finding[:16000], version[:200], status, timestamp(), project))

    def records(self, project):
        with self.db() as db:
            return [dict(r) for r in db.execute(
                "SELECT * FROM records WHERE project=? ORDER BY id DESC LIMIT 100", (project,))]

    def evaluate(self, name, result):
        with self.db() as db:
            db.execute("INSERT INTO evaluations(name,result,created) VALUES (?,?,?)",
                       (name, json.dumps(result), timestamp()))

    def evaluations(self):
        with self.db() as db:
            return [dict(r) for r in db.execute("SELECT * FROM evaluations ORDER BY id DESC LIMIT 50")]

def arxiv_search(query):
    global LAST_ARXIV
    if not query.strip():
        raise ValueError("Enter a paper topic.")
    with FETCH_LOCK:
        wait = 3.1 - (time.monotonic() - LAST_ARXIV)
        if wait > 0:
            time.sleep(wait)
        params = urlencode({"search_query": "all:" + query[:150], "start": 0, "max_results": 5})
        raw, _ = fetch("https://export.arxiv.org/api/query?" + params)
        LAST_ARXIV = time.monotonic()
    root = ET.fromstring(raw)
    ns = {"a": "http://www.w3.org/2005/Atom"}
    return [{"title": " ".join((e.findtext("a:title", "", ns)).split()),
             "url": e.findtext("a:id", "", ns),
             "published": e.findtext("a:published", "", ns),
             "authors": [a.findtext("a:name", "", ns) for a in e.findall("a:author", ns)],
             "abstract": " ".join(e.findtext("a:summary", "", ns).split())}
            for e in root.findall("a:entry", ns)]

def repo_inspect(name, file_path=""):
    name = name.removeprefix("https://github.com/").removesuffix(".git").strip("/")
    if not REPO.fullmatch(name) or ".." in name:
        raise ValueError("Enter a GitHub owner/repository.")
    meta = github_get("repos/" + name)
    result = {"name": name, "url": meta["html_url"], "description": meta.get("description"),
              "license": (meta.get("license") or {}).get("spdx_id"),
              "updated": meta.get("updated_at"), "language": meta.get("language"),
              "default_branch": meta.get("default_branch")}
    if file_path:
        if any(part in ("", ".", "..") for part in file_path.split("/")):
            raise ValueError("Enter a repository-relative file path.")
        data = github_get("repos/" + name + "/contents/" + quote(file_path, safe="/"))
        if not isinstance(data, dict) or data.get("encoding") != "base64":
            raise ValueError("Choose a text file smaller than the GitHub contents limit.")
        result.update({"path": file_path, "source": data.get("html_url"),
                       "excerpt": base64.b64decode(data["content"]).decode("utf-8", "replace")[:16000]})
    else:
        tree = github_get("repos/" + name + "/git/trees/" + quote(meta["default_branch"], safe="") + "?recursive=1")
        result["files"] = [r["path"] for r in tree.get("tree", []) if r["type"] == "blob"][:500]
        result["truncated"] = bool(tree.get("truncated")) or len(tree.get("tree", [])) > 500
    return result
