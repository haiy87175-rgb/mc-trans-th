import json
import os
import sqlite3
import subprocess
import threading
import time
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

BASE = Path(__file__).resolve().parent
DB = None
ROOTS = []
SKIP = {".git", "node_modules", "venv", ".venv", "__pycache__", ".pnpm-store", ".cache"}
lock = threading.Lock()
status = {"running": False, "count": 0, "errors": 0, "finished": None}


@contextmanager
def connect():
    db = sqlite3.connect(DB, timeout=30)
    db.row_factory = sqlite3.Row
    try:
        with db:
            yield db
    finally:
        db.close()


def configure(folders, storage):
    import hashlib

    global ROOTS, DB
    roots = sorted(set(Path(p).resolve(strict=True) for p in folders))
    if not roots or not all(p.is_dir() for p in roots):
        raise ValueError("Choose at least one directory")
    if any(a in b.parents for a in roots for b in roots):
        raise ValueError("Overlapping roots")
    storage = Path(storage).resolve()
    if any(storage == r or r in storage.parents for r in roots):
        raise ValueError("Choose --storage outside indexed directories")
    storage.mkdir(parents=True, exist_ok=True)
    key = hashlib.sha256(json.dumps(list(map(str, roots))).encode()).hexdigest()
    ROOTS = roots
    DB = storage / (key + ".sqlite")
    initialize()


def initialize():
    with connect() as db:
        db.execute(
            "CREATE TABLE IF NOT EXISTS files(path TEXT PRIMARY KEY,name TEXT,ext TEXT,size INTEGER,modified REAL,root TEXT,seen REAL)"
        )
        db.execute("CREATE TABLE IF NOT EXISTS favorites(path TEXT PRIMARY KEY)")
        db.execute(
            "CREATE TABLE IF NOT EXISTS notes(id INTEGER PRIMARY KEY,body TEXT,created REAL)"
        )
        db.execute(
            "CREATE TABLE IF NOT EXISTS workspace(key TEXT PRIMARY KEY,value TEXT)"
        )


def scan():
    if not lock.acquire(False):
        return
    status.update(running=True, count=0, errors=0)
    stamp = time.time()

    def error(_):
        status["errors"] += 1

    try:
        with connect() as db:
            for root in ROOTS:
                if not root.exists():
                    error(None)
                    continue
                for folder, dirs, names in os.walk(
                    root, onerror=error, followlinks=False
                ):
                    dirs[:] = [
                        d
                        for d in dirs
                        if d.lower() not in SKIP
                        and not Path(folder, d).is_symlink()
                        and not Path(folder, d).is_junction()
                    ]
                    for name in names:
                        p = Path(folder, name)
                        try:
                            if p.is_symlink() or p.is_junction() or not p.is_file():
                                continue
                            s = p.stat()
                            db.execute(
                                "INSERT OR REPLACE INTO files VALUES(?,?,?,?,?,?,?)",
                                (
                                    str(p),
                                    name,
                                    p.suffix.lower(),
                                    s.st_size,
                                    s.st_mtime,
                                    str(root),
                                    stamp,
                                ),
                            )
                            status["count"] += 1
                            if status["count"] % 1000 == 0:
                                db.commit()
                        except OSError:
                            error(None)
            if not status["errors"]:
                db.execute("DELETE FROM files WHERE seen != ?", (stamp,))
        status["finished"] = time.time()
    finally:
        status["running"] = False
        lock.release()


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def send(self, data, code=200):
        raw = json.dumps(data, ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def allowed(self):
        return self.headers.get("Host") == f"127.0.0.1:{self.server.server_port}"

    def do_GET(self):
        if not self.allowed():
            return self.send({"error": "Invalid Host"}, 403)
        url = urlparse(self.path)
        q = parse_qs(url.query)
        if url.path in ("/", "/desk.js", "/desk.css"):
            raw = (
                BASE
                / {"/": "index.html", "/desk.js": "desk.js", "/desk.css": "desk.css"}[
                    url.path
                ]
            ).read_bytes()
            self.send_response(200)
            self.send_header(
                "Content-Security-Policy",
                "default-src 'self'; frame-ancestors 'none'; base-uri 'none'",
            )
            self.send_header(
                "Content-Type",
                {
                    "/": "text/html",
                    "/desk.js": "text/javascript",
                    "/desk.css": "text/css",
                }[url.path]
                + "; charset=utf-8",
            )
            self.end_headers()
            self.wfile.write(raw)
            return
        with connect() as db:
            if url.path == "/api/board":
                projects = []
                for root in ROOTS:
                    title, path = root.name or str(root), str(root)
                    prefix = os.path.join(path, "")
                    summary = db.execute(
                        "SELECT COUNT(*) AS n, SUM(size) AS bytes FROM files WHERE root=?",
                        (path,),
                    ).fetchone()
                    rows = db.execute(
                        "SELECT name,path,ext,size,modified FROM files WHERE root=? ORDER BY modified DESC LIMIT 2",
                        (path,),
                    ).fetchall()
                    if rows:
                        projects.append(
                            {
                                "id": path,
                                "title": title,
                                "prefix": prefix,
                                "count": summary["n"],
                                "bytes": summary["bytes"],
                                "modified": rows[0]["modified"],
                                "recent": [dict(r) for r in rows[:2]],
                            }
                        )
                return self.send(
                    {
                        "projects": projects,
                        "state": {
                            r["key"]: json.loads(r["value"])
                            for r in db.execute("SELECT * FROM workspace")
                        },
                    }
                )
            if url.path == "/api/status":
                totals = dict(
                    db.execute(
                        "SELECT COUNT(*) total,COALESCE(SUM(size),0) bytes FROM files"
                    ).fetchone()
                )
                return self.send({**status, **totals, "roots": [str(r) for r in ROOTS]})
            if url.path == "/api/notes":
                return self.send(
                    [
                        dict(r)
                        for r in db.execute("SELECT * FROM notes ORDER BY id DESC")
                    ]
                )
            if url.path == "/api/files":
                clauses, args = ["1=1"], []
                if q.get("prefix", [""])[0]:
                    prefix = q["prefix"][0]
                    clauses.append("substr(f.path,1,?)=?")
                    args.extend([len(prefix), prefix])
                for word in q.get("q", [""])[0].split():
                    clauses.append("instr(lower(f.path),lower(?))>0")
                    args.append(word)
                category = q.get("type", [""])[0]
                groups = {
                    "docs": [
                        ".pdf",
                        ".doc",
                        ".docx",
                        ".ppt",
                        ".pptx",
                        ".xls",
                        ".xlsx",
                        ".txt",
                        ".md",
                    ],
                    "images": [".jpg", ".jpeg", ".png", ".webp", ".bmp", ".tif"],
                    "code": [".py", ".js", ".ts", ".cpp", ".c", ".h", ".ipynb", ".m"],
                    "data": [".csv", ".json", ".xml", ".parquet", ".npy", ".mat"],
                    "video": [".mp4", ".avi", ".mov", ".mkv"],
                }
                if category in groups:
                    clauses.append(
                        "ext IN (" + ",".join("?" for _ in groups[category]) + ")"
                    )
                    args.extend(groups[category])
                if q.get("favorite") == ["1"]:
                    clauses.append("v.path IS NOT NULL")
                if q.get("root", [""])[0]:
                    clauses.append("f.root=?")
                    args.append(q["root"][0])
                order = "size DESC" if q.get("sort") == ["size"] else "modified DESC"
                where = " AND ".join(clauses)
                count = db.execute(
                    "SELECT COUNT(*) FROM files f LEFT JOIN favorites v ON v.path=f.path WHERE "
                    + where,
                    args,
                ).fetchone()[0]
                try:
                    offset = min(count, max(0, int(q.get("offset", ["0"])[0])))
                except ValueError:
                    return self.send({"error": "Invalid offset"}, 400)
                rows = db.execute(
                    "SELECT f.*,v.path IS NOT NULL favorite FROM files f LEFT JOIN favorites v ON v.path=f.path WHERE "
                    + where
                    + " ORDER BY "
                    + order
                    + " LIMIT 100 OFFSET ?",
                    args + [offset],
                )
                return self.send({"total": count, "items": [dict(r) for r in rows]})
        self.send({"error": "不存在"}, 404)

    def do_POST(self):
        if (
            not self.allowed()
            or self.headers.get("Origin")
            not in (None, "http://" + self.headers.get("Host", ""))
            or self.headers.get("Content-Type") != "application/json"
        ):
            return self.send({"error": "请求来源不允许"}, 403)
        try:
            data = json.loads(
                self.rfile.read(min(int(self.headers.get("Content-Length", 0)), 65536))
            )
            with connect() as db:
                if self.path == "/api/scan":
                    threading.Thread(target=scan, daemon=True).start()
                elif self.path == "/api/workspace":
                    key = data.get("key")
                    if key not in ("pins", "todos", "progress"):
                        raise ValueError("设置项不支持")
                    db.execute(
                        "INSERT OR REPLACE INTO workspace VALUES(?,?)",
                        (key, json.dumps(data.get("value"), ensure_ascii=False)),
                    )
                elif self.path == "/api/notes":
                    body = str(data.get("body", "")).strip()
                    if not body:
                        raise ValueError("记录不能为空")
                    db.execute(
                        "INSERT INTO notes(body,created) VALUES(?,?)",
                        (body[:20000], time.time()),
                    )
                elif self.path in ("/api/favorite", "/api/reveal"):
                    path = data.get("path", "")
                    if not db.execute(
                        "SELECT 1 FROM files WHERE path=?", (path,)
                    ).fetchone():
                        raise ValueError("文件未收录")
                    if self.path == "/api/favorite":
                        if data.get("value"):
                            db.execute(
                                "INSERT OR IGNORE INTO favorites VALUES(?)", (path,)
                            )
                        else:
                            db.execute("DELETE FROM favorites WHERE path=?", (path,))
                    else:
                        p = Path(path)
                        if os.name != "nt":
                            raise ValueError("Explorer requires Windows")
                        if not p.is_file() or not any(
                            r in p.resolve().parents for r in ROOTS
                        ):
                            raise ValueError("文件已移动或删除，请更新索引")
                        subprocess.Popen(["explorer.exe", "/select,", str(p)])
                else:
                    return self.send({"error": "不存在"}, 404)
            self.send({"ok": True})
        except Exception as e:
            self.send({"error": str(e)}, 400)


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=8766)
    parser.add_argument("folders", nargs="+", type=Path)
    parser.add_argument("--storage", type=Path, default=Path.home() / ".file-desk")
    args = parser.parse_args()
    configure(args.folders, args.storage)
    server = ThreadingHTTPServer(("127.0.0.1", args.port), Handler)
    scan()
    print(f"http://127.0.0.1:{server.server_port}", flush=True)
    server.serve_forever()
