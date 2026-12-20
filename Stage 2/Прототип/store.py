"""Прикладные операции прототипа. SQLite хранит только учебные данные."""
from datetime import datetime, timezone
import json
import sqlite3
import threading
import uuid
from harness import DATA, HERE, ROWS, eligible, run
from ranking import Snapshot, ranked

LAYOUT = {
    "LUMA": ("Головоломка", "PC PS5"), "TIDE": ("Приключения", "PC PS5 XBOX"),
    "ION": ("Гонки", "PC XBOX"), "WOOD": ("Исследование", "PC PS5"),
    "NIGHT": ("Детектив", "PC PS5 XBOX"), "POLE": ("Стратегия", "PC XBOX"),
    "AZUR": ("Приключения", "PC PS5"), "RIDGE": ("Исследование", "PC XBOX"),
    "ORBIT": ("Симулятор", "PC PS5"), "EMBER": ("Головоломка", "PC PS5 XBOX"),
    "RELAY": ("Гонки", "PC XBOX"), "SAND": ("Стратегия", "PC PS5"),
    "PORT": ("Детектив", "PC PS5"), "PATH": ("Исследование", "XBOX")
}
PLAYERS = {"alex", "new"}


def now():
    return datetime.now(timezone.utc).isoformat(timespec="microseconds")


def uid():
    return uuid.uuid4().hex


def require(ok, message):
    if not ok:
        raise ValueError(message)


def frozen(row):
    return json.dumps(row, ensure_ascii=False, sort_keys=True)


def connect(path):
    db = sqlite3.connect(path, check_same_thread=False)
    db.row_factory = sqlite3.Row
    db.executescript((HERE / "schema.sql").read_text(encoding="utf-8"))
    return db



def seed(db):
    if db.execute("SELECT 1 FROM games LIMIT 1").fetchone():
        return
    for g, (genre, platforms) in LAYOUT.items():
        title = DATA["registry"][g]
        db.execute("INSERT INTO games VALUES(?,?,?)", (g, title, genre))
        for p in platforms.split():
            db.execute("INSERT INTO editions VALUES(?,?,?,?,1)", (g+"-"+p,g,p,title))
    # Две группы предпочтений. Первая предпочитает исследования и головоломки.
    favorites = {"LUMA","WOOD","TIDE","AZUR","RIDGE","EMBER","PORT","PATH"}
    texts = {"TIDE":"Понравился маршрут через затопленный город.",
             "WOOD":"Можно идти в своём темпе. Особенно хороша музыка.",
             "RIDGE":"Красивые горы и интересные развилки на тропе.",
             "PORT":"Улики легко пропустить, хочется пройти ещё раз."}
    for index in range(12):
        for j,g in enumerate(LAYOUT):
            if index % 6 in (2,5) and (index+2*j)%5 < 2:
                continue
            stars = (5-(j+index)%2 if (g in favorites)==(index<6) else 1+(index+j)%3)
            ed = g+"-"+LAYOUT[g][1].split()[0]
            date = "2026-11-%02dT10:00:00.000000+00:00" % (index+1)
            review = texts.get(g,"") if index == 0 else ""
            db.execute("INSERT INTO ratings VALUES(NULL,?,?,?,?,?,?)",
                       (uid(),f"peer{index}",ed,stars,review,date))
    for i,(edition,stars) in enumerate([("LUMA-PC",5),("ORBIT-PC",2)]):
        db.execute("INSERT INTO ratings VALUES(NULL,?,?,?,?,?,?)",
                   (uid(),"alex",edition,stars,"",f"2026-12-0{i+1}T10:00:00.000000+00:00"))


class Store:
    def __init__(self, path=":memory:"):
        self.db = connect(path)
        self.lock = threading.RLock()
        self.enabled = True
        with self.db:
            seed(self.db)
        self.snapshot = Snapshot(self.db.execute(
            "SELECT * FROM current_ratings WHERE player LIKE 'peer%'"))

    def queue(self):
        for ident in ROWS:
            with self.lock:
                exists = self.db.execute("SELECT 1 FROM drafts WHERE source=?",(ident,)).fetchone()
            if not exists:
                self.prepare(ident,0)

    def log(self, run_id, source, rev, actor, step, status, detail, ms=None):
        self.db.execute("INSERT INTO audit VALUES(NULL,?,?,?,?,?,?,?,?,?)",
                        (run_id,source,rev,actor,step,status,detail,ms,now()))

    def prepare(self, ident, rev):
        require(ident in ROWS and type(rev) is int, "Нет такой записи")
        proposal,events = run(ident)
        run_id = uid()
        with self.lock, self.db:
            old = self.db.execute("SELECT * FROM drafts WHERE source=?", (ident,)).fetchone()
            current = (old is None and rev==0) or (old and old["revision"]==rev and old["state"]=="pending")
            for event in events:
                self.log(run_id,ident,rev+1,"harness",**event)
            if current:
                self.db.execute("INSERT OR REPLACE INTO drafts VALUES(?,?,?,?,?,?,?)",
                                (ident,rev+1,proposal["action"],proposal["reason"],"pending",
                                 frozen(ROWS[ident]),run_id))
            self.log(run_id,ident,rev+1,"agent","proposal",proposal["action"] if current else "denied",
                     proposal["reason"] if current else "stale")
        require(current, "Версия устарела или решение уже принято")
        return proposal

    def decide(self, ident, rev, decision):
        require(ident in ROWS and type(rev) is int and decision in ("approve","reject"),
                "Неверное действие")
        error = None
        with self.lock, self.db:
            d = self.db.execute("SELECT * FROM drafts WHERE source=?", (ident,)).fetchone()
            row = ROWS[ident]
            if not d or d["revision"] != rev or d["state"]!="pending" or frozen(row)!=d["snapshot"]:
                error = "stale"
            elif decision == "approve":
                if d["action"]!="accept" or d["reason"]!="matched" or not eligible(row):
                    error = "ineligible"
                else:
                    self.db.execute("INSERT OR IGNORE INTO games VALUES(?,?,?)",
                                    (row["game"], row["title"], "Приключения"))
                    self.db.execute("INSERT INTO editions VALUES(?,?,?,?,1)",
                                    (ident,row["game"],row["platform"],row["title"]))
                    if row["review"]:
                        self.db.execute("INSERT INTO imported_reviews VALUES(?,?,?)",
                                        (ident,ident,row["review"]))
            state = "accepted" if decision=="approve" else "rejected"
            if not error:
                self.db.execute("UPDATE drafts SET state=? WHERE source=?", (state,ident))
            self.log(d["run_id"] if d else uid(),ident,rev,"admin","gate",
                     "denied" if error else state,error or decision)
        require(not error,"Публикация запрещена или версия устарела. Обновите очередь.")
        return {"state":state}

    def admin(self):
        with self.lock:
            rows = []
            for d in self.db.execute("SELECT * FROM drafts ORDER BY source"):
                row = json.loads(d["snapshot"])
                rows.append({**row,**{k:d[k] for k in ("action","reason","state","revision","run_id")},
                             "match": DATA["registry"].get(row["game"]),
                             "canApprove": d["action"]=="accept" and d["state"]=="pending"
                                           and eligible(row) and frozen(ROWS[row["id"]])==d["snapshot"]})
            events = [dict(r) for r in self.db.execute("SELECT * FROM audit ORDER BY seq DESC LIMIT 500")]
            return {"rows":rows,"events":events}

    def edit(self, code, title, published):
        require(type(title) is str and 1<=len(title.strip())<=90 and type(published) is bool,
                "Укажите название и статус")
        with self.lock, self.db:
            n = self.db.execute("UPDATE editions SET title=?,published=? WHERE code=?",
                                (title.strip(),int(published),code)).rowcount
            require(n==1, "Нет издания")
            self.log(uid(),code,0,"admin","edition","ok","published" if published else "hidden")
        return {"edition":code}

    def catalog(self, hidden=False):
        with self.lock:
            rows = self.db.execute("""SELECT e.code,e.title,e.platform,e.game,e.published,
                 g.title AS name, g.genre FROM editions e JOIN games g ON g.code=e.game
                 WHERE e.published OR ? ORDER BY g.title,e.code""", (hidden,))
            return [dict(r) for r in rows]

    def rate(self, player, edition, stars, review, event):
        require(player in PLAYERS and type(event) is str and 1<=len(event)<=80, "Неверный ключ")
        require(type(stars) is int and 1<=stars<=5, "Допустим только целый балл от 1 до 5")
        require(type(review) is str and len(review)<=1000, "Текст длиннее 1000 знаков")
        data = (player,edition,stars,review.strip())
        with self.lock, self.db:
            old = self.db.execute("SELECT player,edition,stars,review FROM ratings WHERE event=?",
                                  (event,)).fetchone()
            if old:
                require(tuple(old)==data, "Этот ключ уже связан с другой оценкой")
                return {"saved":True,"repeat":True}
            require(self.db.execute("SELECT 1 FROM editions WHERE code=? AND published",
                                    (edition,)).fetchone(), "Издание недоступно")
            self.db.execute("INSERT INTO ratings VALUES(NULL,?,?,?,?,?,?)", (event,*data,now()))
            return {"saved":True,"repeat":False}

    def history(self, player):
        return list(self.db.execute("SELECT * FROM current_ratings WHERE player=?", (player,)))

    def feed(self, player, platforms, session=None):
        require(player in PLAYERS and type(platforms) is list and platforms
                and all(type(p) is str and p in DATA["platforms"] for p in platforms),
                "Выберите хотя бы одну доступную платформу")
        with self.lock, self.db:
            request = uid()
            if session is None:
                session=uid()
                self.db.execute("INSERT INTO sessions VALUES(?,?,?)",(session,player,now()))
            else:
                require(self.db.execute("SELECT 1 FROM sessions WHERE code=? AND player=?",
                                        (session,player)).fetchone(), "Неизвестный сеанс")
            try:
                history = self.history(player)
            except sqlite3.Error:
                self.db.execute("INSERT INTO requests VALUES(?,?,?,?,?)",
                                (request,session,frozen(platforms),"history_error",now()))
                return {"session":session,"reason":"history_error"}
            rated = {r["game"] for r in history}
            choices = {}
            for r in self.catalog():
                g = r["game"]
                if g not in rated and r["platform"] in platforms:
                    entry = choices.setdefault(g, {"id":g, "name":r["name"], "genre":r["genre"], "devices":[]})
                    if r["platform"] not in entry["devices"]:
                        entry["devices"].append(r["platform"])
            pop = dict(self.db.execute("""SELECT game, COUNT(DISTINCT player)
                                        FROM current_ratings GROUP BY game"""))
            order,why = ranked(choices,pop,history,player,self.snapshot,enabled=self.enabled)
            self.db.execute("INSERT INTO requests VALUES(?,?,?,?,?)",
                            (request,session,frozen(platforms),why,now()))
            self.db.executemany("INSERT INTO positions VALUES(?,?,?)",
                                [(request,i,g) for i,g in enumerate(order,1)])
            return {"session":session,"request":request,"reason":why,"items":[choices[g] for g in order]}

    def check_request(self, player, request):
        require(self.db.execute("""SELECT 1 FROM requests r JOIN sessions s ON r.session=s.code
                              JOIN positions p ON p.request=r.code WHERE r.code=? AND s.player=?""",
                              (request,player)).fetchone(),"Подборка недоступна")

    def display(self, player, request):
        with self.lock, self.db:
            self.check_request(player,request)
            self.db.execute("INSERT OR IGNORE INTO displays VALUES(?,?,?)",(uid(),request,now()))
            return {"show":self.db.execute("SELECT code FROM displays WHERE request=?",
                                           (request,)).fetchone()[0]}

    def card(self, player, game, request=None):
        require(player in PLAYERS,"Профиль не найден")
        with self.lock, self.db:
            editions = [r for r in self.catalog() if r["game"]==game]
            require(editions, "Игра недоступна")
            if request:
                self.check_request(player,request)
                require(self.db.execute("SELECT 1 FROM positions WHERE request=? AND game=?",
                                        (request,game)).fetchone(), "Игра отсутствует в подборке")
                self.db.execute("INSERT INTO clicks VALUES(?,?,?,?)", (uid(),request,game,now()))
            rows = list(self.db.execute("SELECT * FROM current_ratings WHERE game=? ORDER BY at DESC,seq DESC",
                                        (game,)))
            reviews = [r["review"] for r in rows if r["review"]]
            reviews += [r[0] for r in self.db.execute("""SELECT body FROM imported_reviews i
                          JOIN editions e ON e.code=i.edition WHERE e.game=? AND e.published""",(game,))]
            avg = sum(r["stars"] for r in rows)/len(rows) if rows else None
            return {"editions":editions, "average":avg, "votes":len(rows), "reviews":reviews,
                    "mine":{r["edition"]:[r["stars"],r["review"]] for r in rows if r["player"]==player}}

    def reports(self, start, end):
        period = tuple(datetime.strptime(x,"%Y-%m-%d").replace(tzinfo=timezone.utc)
                       .isoformat(timespec="microseconds") for x in (start,end))
        require(period[0]<period[1], "Конец периода должен быть позже начала")
        with self.lock:
            def rows(sql):
                return [list(r) for r in self.db.execute(sql,period)]

            return {
                "audience": rows("""SELECT e.platform,COUNT(DISTINCT r.player)
                     FROM ratings r JOIN editions e ON r.edition=e.code WHERE r.at>=? AND r.at<?
                     GROUP BY e.platform ORDER BY 2 DESC,1"""),
                "votes": rows("""WITH within_period AS (
                    SELECT r.*,row_number() OVER (PARTITION BY player,edition ORDER BY at DESC,seq DESC) n
                    FROM ratings r WHERE r.at>=? AND r.at<?)
                    SELECT g.title,COUNT(*),AVG(stars) FROM within_period r
                    JOIN editions e ON e.code=r.edition JOIN games g ON g.code=e.game
                    WHERE r.n=1 GROUP BY g.code ORDER BY 2 DESC,1,g.code"""),
                "shows": rows("""SELECT g.title,COUNT(DISTINCT d.code) FROM displays d
                    JOIN positions p ON d.request=p.request JOIN games g ON g.code=p.game
                    WHERE d.at>=? AND d.at<? GROUP BY g.code ORDER BY 2 DESC,1,g.code""")}
