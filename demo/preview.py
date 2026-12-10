#!/usr/bin/env python3
"""Loopback-only gallery using a capture of the disposable Haazy fixture server."""
import argparse
import json
import mimetypes
import secrets
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qsl, unquote, urlencode, urlsplit

ROOT = Path(__file__).resolve().parents[1]
DIST = ROOT / "dist"
RECORDS = ROOT / "demo" / "responses.json"
TOKEN = secrets.token_urlsafe(40)

class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        pass

    def reply(self, status, mime, data):
        self.send_response(status)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Content-Security-Policy", "default-src 'self'; img-src 'self' blob: data:; connect-src 'self'; style-src 'self' 'unsafe-inline'; frame-src 'none'; base-uri 'none'; form-action 'self'")
        self.end_headers()
        self.wfile.write(data)

    def data(self, status, payload):
        self.reply(status, "application/json; charset=utf-8", json.dumps(payload, ensure_ascii=False).encode())

    def do_GET(self):
        url = urlsplit(self.path)
        path = unquote(url.path)
        if path == "/ws":
            return self.data(404, {"message":"오프라인 검수 모드입니다."})
        if path.startswith(("/api/", "/community/posts", "/lost/items", "/auth/")):
            if path == "/auth/user/google-config":
                return self.data(200, {"clientId":None})
            if path != "/api/info/public" and self.headers.get("Authorization") != "Bearer "+TOKEN:
                return self.data(401, {"message":"합성 학생 계정으로 로그인해주세요."})
            key = path + ("?"+urlencode(sorted(parse_qsl(url.query))) if url.query else "")
            record = self.server.records.get(key)
            if not record and path=="/api/errands":
                params=dict(parse_qsl(url.query))
                try:
                    page=int(params.get("page","0"));size=int(params.get("size","20"))
                    if page<0 or not 1<=size<=100:raise ValueError()
                except ValueError:
                    return self.data(400,{"message":"페이지 정보를 확인해주세요."})
                sample=self.server.records["/api/errands?page=0&size=20"]["json"]
                q=params.get("keyword","").casefold()
                items=[x for x in sample["content"] if q in (x["title"]+" "+x.get("content","")).casefold()]
                part=items[page*size:(page+1)*size]
                record={"json":{**sample,"content":part,"number":page,"size":size,"totalPages":(len(items)+size-1)//size,"totalElements":len(items),"numberOfElements":len(part),"last":(page+1)*size>=len(items),"first":page==0,"empty":not part,"pageable":{**sample["pageable"],"pageNumber":page,"pageSize":size,"offset":page*size}}}
            if not record:
                return self.data(404, {"message":"이 항목은 오프라인 검수 표본에 없습니다."})
            if "media" in record:
                media = ROOT / "demo" / "media" / Path(record["media"]).name
                return self.reply(200, record["type"], media.read_bytes())
            return self.data(200, record["json"])
        if path.startswith(("/assets/", "/brand/")):
            file = (DIST / path.lstrip("/")).resolve()
            if DIST not in file.parents or not file.is_file():
                return self.data(404, {"message":"파일을 찾을 수 없습니다."})
            return self.reply(200,mimetypes.guess_type(file.name)[0] or "application/octet-stream",file.read_bytes())
        html = (DIST / "index.html").read_bytes().replace(b"<head>",b'<head><meta name="haazy-fixture" content="read-only">')
        self.reply(200,"text/html; charset=utf-8",html)

    def do_POST(self):
        if self.path == "/auth/user/login":
            length = int(self.headers.get("Content-Length", "0"))
            if not 0 < length <= 2048:
                return self.data(400, {})
            try:
                credentials = json.loads(self.rfile.read(length))
            except (ValueError, UnicodeError):
                return self.data(400,{})
            if credentials == {"email":"demo@dgsw.hs.kr","password":"demo-only"}:
                return self.data(200,{"accessToken":TOKEN,"expiresIn":3600})
            return self.data(401,{"message":"합성 검수 계정만 사용할 수 있습니다."})
        if self.path=="/auth/user/logout":
            return self.reply(204,"text/plain",b"")
        return self.read_only()

    def read_only(self):
        self.data(409, {"message":"읽기 전용 합성 미리보기입니다. 실제 등록·변경은 격리 API 모드에서 확인할 수 있어요."})

    def do_PUT(self):
        if self.path.startswith("/api/chat/rooms/") and self.path.endswith("/read") and self.headers.get("Authorization")=="Bearer "+TOKEN:
            return self.reply(204,"text/plain",b"")
        self.read_only()

    do_PATCH = read_only
    do_DELETE = read_only

if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--port",type=int,default=4173)
    args=parser.parse_args()
    if not (DIST/"index.html").is_file() or not RECORDS.is_file():
        raise SystemExit("dist 및 demo/responses.json이 있는 검수 ZIP을 이용해주세요.")
    server=ThreadingHTTPServer(("127.0.0.1",args.port),Handler)
    server.records=json.loads(RECORDS.read_text())
    print(f"Haazy 합성 미리보기 · http://127.0.0.1:{server.server_port}/login\ndemo@dgsw.hs.kr / demo-only",flush=True)
    server.serve_forever()
