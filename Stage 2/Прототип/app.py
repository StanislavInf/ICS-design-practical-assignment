"""Локальный стенд. Запуск: python3 app.py --open"""
import argparse
import hmac
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import secrets
import sqlite3
import sys
from urllib.parse import urlsplit
import webbrowser
from store import HERE, DATA, Store, require

STATIC = {"index.html":"text/html", "app.js":"application/javascript", "style.css":"text/css",
          "art.js":"application/javascript"}
ADMIN = {"admin", "rerun", "decide", "reports", "edit", "editions"}


def api(store, name, body, admin):
    if name in ADMIN and not admin:
        raise PermissionError
    if name == "init":
        return {"admin":admin,"platforms":DATA["platforms"],"batch":DATA["batch"]}
    if name == "admin":
        return store.admin()
    if name == "editions":
        return store.catalog(hidden=True)
    if name == "catalog":
        return store.catalog()
    routes = {"rerun":store.prepare,"decide":store.decide,"feed":store.feed,
              "display":store.display,"card":store.card,"rate":store.rate,
              "reports":store.reports,"edit":store.edit}
    require(name in routes, "Нет такого действия")
    return routes[name](**body)


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def send(self, data, status=200, kind="application/json"):
        if isinstance(data, (dict,list)):
            data = json.dumps(data,ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type",kind+"; charset=utf-8")
        self.send_header("Content-Length",str(len(data)))
        self.send_header("Cache-Control","no-store")
        self.send_header("Referrer-Policy","no-referrer")
        self.send_header("X-Content-Type-Options","nosniff")
        self.send_header("Content-Security-Policy","default-src 'self'; object-src 'none'; "
                         "frame-ancestors 'none'; base-uri 'none'; form-action 'none'")
        self.end_headers()
        self.wfile.write(data)

    def local(self):
        return self.headers.get("Host")==self.server.authority

    def do_GET(self):
        filename = urlsplit(self.path).path[1:] or "index.html"
        if not self.local() or filename not in STATIC:
            return self.send({"error":"Ресурс недоступен"},404)
        self.send((HERE/"static"/filename).read_bytes(),kind=STATIC[filename])

    def do_POST(self):
        if not self.local() or self.headers.get("Origin")!="http://"+self.server.authority:
            return self.send({"error":"Недопустимый источник"},403)
        if self.headers.get_content_type()!="application/json" or not self.path.startswith("/api/"):
            return self.send({"error":"Ожидается JSON"},400)
        try:
            size = int(self.headers.get("Content-Length",0))
            require(0<size<=16384,"Недопустимый размер запроса")
            params = json.loads(self.rfile.read(size).decode())
            require(type(params) is dict,"Неверный формат")
            token = self.headers.get("X-Demo-Admin","").encode()
            operator = hmac.compare_digest(token,self.server.token.encode())
            result = api(self.server.store,self.path[5:],params,operator)
            self.send(result)
        except PermissionError:
            self.send({"error":"Требуются права администратора"},403)
        except (TypeError,KeyError,UnicodeError,RecursionError,json.JSONDecodeError,sqlite3.ProgrammingError):
            self.send({"error":"Проверьте параметры"},400)
        except ValueError as err:
            self.send({"error":str(err)},400)
        except sqlite3.Error:
            self.send({"error":"Хранилище недоступно. Повторите запрос."},503)


def server(store, port):
    http = ThreadingHTTPServer(("127.0.0.1",port),Handler)
    http.store = store
    http.authority = "127.0.0.1:"+str(http.server_port)
    http.token = secrets.token_urlsafe(32)
    return http


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port",type=int,default=8765,help="Укажите 0 для выбора свободного порта")
    parser.add_argument("--open",action="store_true",help="Открыть оба режима в браузере")
    parser.add_argument("--temporary",action="store_true",help="Не сохранять изменения после остановки")
    options = parser.parse_args()
    if not options.temporary:
        (HERE/".data").mkdir(exist_ok=True)
    store = Store(":memory:" if options.temporary else HERE/".data"/"demo.sqlite3")
    try:
        http = server(store,options.port)
    except OSError as err:
        sys.exit(f"Не удалось открыть порт ({err}). Попробуйте --port 0")
    with http:
        print("Проверка учебной партии AV-20…",flush=True)
        store.queue()
        url = "http://"+http.authority+"/"
        print("Игрок                 ",url)
        print("Игрок и администратор ",url+"#"+http.token)
        print("Ссылка с ключом действует до остановки. Не пересылайте её. Для выхода нажмите Ctrl+C.",flush=True)
        if options.open:
            webbrowser.open(url+"#"+http.token)
        try:
            http.serve_forever()
        except KeyboardInterrupt:
            pass
        finally:
            store.db.close()


if __name__ == "__main__":
    main()
