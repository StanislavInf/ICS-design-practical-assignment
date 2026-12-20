"""Сценарии варианта 20. БД, действия ролей и данные только тестовые."""
import json
from pathlib import Path
import sqlite3
import subprocess
import tempfile
import unittest
from unittest.mock import Mock, patch
from app import api
from harness import run, call, decide, DATA, HERE, ROWS
from mcp_server import CONFIG, Session, validate
from ranking import ranked
from store import Store


def codes(feed):
    return [g["id"] for g in feed["items"]]


class Scenario(unittest.TestCase):
    def setUp(self):
        self.s = Store()
        self.db = self.s.db
        self.addCleanup(self.db.close)

    def scalar(self,sql):
        return self.db.execute(sql).fetchone()[0]

    def clear_ratings(self):
        with self.db:
            self.db.execute("DELETE FROM ratings")

    def test_AC01_gate_and_review(self):
        self.s.prepare("VG-101",0)
        self.assertFalse(self.scalar("SELECT COUNT(*) FROM editions WHERE code='VG-101'"))
        self.s.decide("VG-101",1,"approve")
        self.assertEqual(self.s.card("new","SKY")["reviews"],[ROWS["VG-101"]["review"]])
        with self.assertRaises(ValueError):
            self.s.decide("VG-101",1,"approve")
        self.assertEqual(self.scalar("SELECT COUNT(*) FROM imported_reviews"),1)
        with self.assertRaises(sqlite3.IntegrityError),self.db:
            self.db.execute("INSERT INTO imported_reviews VALUES('orphan','absent','текст')")

    def test_AC01_no_invalid_publication(self):
        for ident in ["VG-102","VG-103","VG-104","VG-105","VG-108"]:
            offer = self.s.prepare(ident,0)
            self.assertNotEqual(offer["action"],"accept")
            with self.assertRaises(ValueError):
                self.s.decide(ident,1,"approve")
            self.s.decide(ident,1,"reject")
        self.assertEqual(0,self.scalar("SELECT COUNT(*) FROM editions WHERE code LIKE 'VG-%'"))

    def test_version_gate(self):
        self.s.prepare("VG-106",0)
        self.s.prepare("VG-106",1)
        with self.assertRaises(ValueError):
            self.s.decide("VG-106",1,"approve")
        with patch.dict(ROWS["VG-106"],review="текст подменён"), self.assertRaises(ValueError):
            self.s.decide("VG-106",2,"approve")
        self.assertEqual(self.scalar("SELECT COUNT(*) FROM audit WHERE status='denied'"),2)
        self.s.decide("VG-106",2,"approve")
        self.assertEqual(self.scalar("SELECT COUNT(*) FROM editions WHERE game='ARCH'"),1)

    def test_gate_atomic_rollback(self):
        self.s.prepare("VG-101",0)
        with patch.object(self.s,"log",side_effect=sqlite3.Error),self.assertRaises(sqlite3.Error):
            self.s.decide("VG-101",1,"approve")
        self.assertEqual(self.scalar("SELECT COUNT(*) FROM games WHERE code='SKY'"),0)
        self.assertEqual(self.scalar("SELECT state FROM drafts"),"pending")

    def test_AC02_change_one_edition(self):
        pc = self.db.execute("SELECT * FROM editions WHERE code='LUMA-PC'").fetchone()
        self.s.edit("LUMA-PS5","Люмен. Издание года",True)
        self.s.edit("LUMA-PS5","Люмен. Издание года",False)
        self.assertEqual(pc,self.db.execute("SELECT * FROM editions WHERE code='LUMA-PC'").fetchone())
        self.assertEqual(self.scalar("SELECT title FROM editions WHERE code='LUMA-PS5'"),"Люмен. Издание года")
        self.assertNotIn("LUMA-PS5",[r["code"] for r in self.s.catalog()])

    def test_AC03_stars_with_and_without_review(self):
        self.s.rate("new","TIDE-PC",5,"Отлично","u1")
        self.s.rate("new","TIDE-PS5",4,"","u2")
        self.assertEqual(self.s.card("new","TIDE")["mine"],
                         {"TIDE-PC":[5,"Отлично"],"TIDE-PS5":[4,""]})
        self.assertTrue(all(r["at"] for r in self.s.history("new")))

    def test_AC04_invalid_stars(self):
        self.s.rate("new","LUMA-PC",3,"","u")
        for value in (0,6,2.5,False,"3",None):
            with self.assertRaises(ValueError):
                self.s.rate("new","LUMA-PC",value,"",str(value))
        self.assertEqual([r["stars"] for r in self.s.history("new")],[3])

    def test_AC05_ties_and_overwrite(self):
        self.clear_ratings()
        with patch("store.now",return_value="2026-11-30T08:00:00.000000+00:00"):
            self.s.rate("alex","AZUR-PC",2,"старый","a")
            self.s.rate("new","AZUR-PC",3,"","b")
            self.s.rate("alex","AZUR-PC",5,"новый","c")
        result=self.s.card("new","AZUR")
        self.assertEqual([result["votes"],result["average"],result["reviews"]],[2,4,["новый"]])

    def test_AC06_current_filters(self):
        with self.db:
            self.db.execute("UPDATE editions SET published=code IN ('ION-PC','WOOD-PS5')")
        self.assertEqual(codes(self.s.feed("new",["PC"])),["ION"])
        self.assertEqual(codes(self.s.feed("new",["PS5"])),["WOOD"])
        self.s.rate("new","WOOD-PS5",5,"","saved")
        self.assertEqual(self.s.feed("new",["PS5"])["reason"],"empty")
        with self.assertRaises(ValueError):
            self.s.feed("new",[])

    def test_AC07_cross_platform_hidden(self):
        self.s.edit("LUMA-PC","Люмен",False)
        for enabled in [True,False]:
            self.s.enabled=enabled
            found=codes(self.s.feed("alex",["PS5"]))
            self.assertNotIn("LUMA",found)
            self.assertNotIn("ORBIT",found)
            self.assertIn("TIDE",found)

    def test_AC07_history_error(self):
        with patch.object(self.s,"history",side_effect=sqlite3.Error):
            result=self.s.feed("new",["PC"])
            self.assertEqual(result["reason"],"history_error")
            self.assertNotIn("items",result)
        self.assertEqual(self.scalar("SELECT COUNT(*) FROM positions"),0)
        self.assertEqual(self.scalar("SELECT COUNT(*) FROM sessions"),1)
        self.assertEqual(self.scalar("SELECT reason FROM requests"),"history_error")

    def test_k1_k3_sessions_and_empty(self):
        first=self.s.feed("new",["PC"])
        with self.db:
            self.db.execute("UPDATE editions SET published=0")
        again=self.s.feed("new",["PS5"],first["session"])
        self.assertNotEqual(first["request"],again["request"])
        self.assertEqual(again["items"],[])
        self.assertEqual(self.scalar("SELECT COUNT(*) FROM sessions"),1)
        self.assertEqual(self.scalar("SELECT COUNT(*) FROM requests"),2)
        with self.assertRaises(ValueError):
            self.s.feed("alex",["PC"],first["session"])
        with self.assertRaises(ValueError):
            self.s.display("new",again["request"])
        self.s.feed("new",["XBOX"])
        self.assertEqual(self.scalar("SELECT COUNT(*) FROM sessions"),2)

    def test_AC08_length_uniqueness(self):
        for size in (12,3,0):
            with self.db:
                self.db.execute("UPDATE editions SET published=game IN (SELECT code FROM games ORDER BY code LIMIT ?)",(size,))
            result=codes(self.s.feed("new",list(DATA["platforms"])))
            self.assertEqual(len(result),min(10,size))
            self.assertEqual(len(result),len(set(result)))

    def test_AC09_ranking_and_tie(self):
        model = Mock()
        for score,first in [(0.8,"B"),(0.3,"C")]:
            model.scores.return_value={"B":score,"C":0.3}
            order,why=ranked(["C","B"],{"B":2,"C":3},[1],"alex",model)
            self.assertEqual((order[0],why),(first,"personal"))
        self.assertEqual(self.s.feed("alex",["PC"])["reason"],"personal")

    def test_AC10_popularity_distinct_players(self):
        self.clear_ratings()
        for i,(player,edition) in enumerate([("p","TIDE-PC"),("q","TIDE-PS5"),("q","TIDE-PC"),
                                ("p","WOOD-PC"),("q","WOOD-PC"),("r","WOOD-PC")]):
            self.db.execute("INSERT INTO ratings VALUES(NULL,?,?,?,?,?,?)",
                            (str(i),player,edition,5,"","2026-11-03T11:30:00.000000+00:00"))
        feed=self.s.feed("new",["PC"])
        self.assertEqual(feed["reason"],"cold")
        self.assertEqual(codes(feed)[:2],["WOOD","TIDE"])

    def test_AC11_timeout_failure_sparse_and_suspension(self):
        self.s.enabled=False
        ref = self.s.feed("alex",["PC"])
        self.assertEqual(ref["reason"],"suspended")
        self.assertNotIn("LUMA",codes(ref))
        self.s.enabled=True
        with patch.object(self.s.snapshot,"scores",side_effect=[TimeoutError(),RuntimeError(),{},{"bad":1}]):
            for why in ("timeout","failure","sparse","invalid"):
                found=self.s.feed("alex",["PC"])
                self.assertEqual((codes(found),found["reason"]),(codes(ref),why))
        with patch("ranking.monotonic",side_effect=[0,0.6]):
            result=ranked(["C","B"],{"C":3,"B":2},[1],"alex",Mock(scores=lambda *a:{"B":.9,"C":.2}))
        self.assertEqual(result,(["C","B"],"timeout"))

    def test_AC11_invalid_score(self):
        for value in (-1,1.1,float("nan"),float("inf"),False,".5"):
            model=Mock()
            model.scores.return_value={"A":value}
            self.assertEqual(ranked(["A"],{},[1],"alex",model),(["A"],"invalid"))

    def test_AC12_reasons_and_privacy(self):
        for who,reason in [("alex","personal"),("new","cold")]:
            for _ in range(5):
                feed=self.s.feed(who,["PC"])
                self.assertEqual(feed["reason"],reason)
                self.assertEqual(len(feed["items"]),10)
                self.assertEqual(self.scalar("SELECT reason FROM requests ORDER BY rowid DESC LIMIT 1"),reason)
                self.assertNotIn("peer",json.dumps(feed))
                for r in feed["items"]:
                    self.assertEqual(set(r),{"id","name","devices","genre"})

    def test_AC13_dedup_and_ownership(self):
        req=self.s.feed("new",["PC"])["request"]
        show=self.s.display("new",req)
        self.assertEqual(self.s.display("new",req),show)
        self.assertEqual(self.scalar("SELECT COUNT(*) FROM displays"),1)
        self.assertEqual(self.scalar("SELECT COUNT(*) FROM positions"),10)
        with self.assertRaises(ValueError):
            self.s.display("alex",req)

    def test_AC14_click_and_card(self):
        self.clear_ratings()
        with self.db:
            self.db.execute("UPDATE editions SET published=game='AZUR'")
        self.s.rate("alex","AZUR-PC",5,"отзыв","z")
        self.s.rate("alex","AZUR-PS5",4,"","y")
        req=self.s.feed("new",["PC"])["request"]
        self.s.display("new",req)
        card=self.s.card("new","AZUR",req)
        self.assertEqual([card["average"],card["reviews"]],[4.5,["отзыв"]])
        self.s.card("new","AZUR")
        self.assertEqual(self.scalar("SELECT COUNT(*) FROM clicks"),1)

    def test_AC15_period_latest_inside_bounds(self):
        self.clear_ratings()
        with self.db:
            self.db.execute("UPDATE editions SET published=game='TIDE'")
        for at in ("01","02","03"):
            with patch("store.now",return_value=f"2026-12-{at}T00:00:00.000000+00:00"):
                self.s.display("new",self.s.feed("new",["PC"])["request"])
        for who,day,stars in [("alex","01",1),("alex","02",3),("new","01",5),("new","03",1)]:
            with patch("store.now",return_value=f"2026-12-{day}T00:00:00.000000+00:00"):
                self.s.rate(who,"TIDE-PC",stars,"",who+day)
        self.assertEqual(self.s.reports("2026-12-01","2026-12-03"),
                         {"audience":[["PC",2]],"votes":[["Прилив",2,4.0]],"shows":[["Прилив",2]]})

    def test_N03_restart_100(self):
        with tempfile.TemporaryDirectory() as temp:
            path=Path(temp)/"sample.sqlite3"
            for attempt in range(2):
                s=Store(path)
                for i in range(100):
                    receipt=s.rate("new","TIDE-PC",i%5+1,"","e"+str(i))
                    self.assertEqual(receipt["repeat"],bool(attempt))
                self.assertEqual(s.db.execute("SELECT COUNT(*) FROM ratings WHERE player='new'").fetchone()[0],100)
                with self.assertRaises(ValueError):
                    s.rate("new","TIDE-PC",2,"другой текст","e0")
                s.db.close()

    def test_N04_forbidden_operations(self):
        for endpoint in ("admin","editions","edit","reports","rerun","decide"):
            with self.assertRaises(PermissionError):
                api(self.s,endpoint,{},False)
        self.assertEqual(api(self.s,"admin",{},True)["rows"],[])


class Tools(unittest.TestCase):
    def test_strict_mcp_manifest(self):
        for name,server in CONFIG["servers"].items():
            tool,=server["tools"]
            self.assertEqual(server["args"][-3:], [name,"--scope","VG-101"])
            for schema in (tool["inputSchema"],tool["outputSchema"]):
                self.assertFalse(schema["additionalProperties"])
                self.assertEqual(set(schema["required"]),set(schema["properties"]))
        with self.assertRaises(ValueError):
            call("source.read",{"id":"VG-101","write":True},"VG-101")
        with self.assertRaises(ValueError):
            call("source.read",{"id":"VG-102"},"VG-101")

    def test_mcp_lifecycle_and_scope(self):
        client=Session("source","VG-101")
        def req(method,params):
            return client.dispatch({"id":2,"jsonrpc":"2.0","method":method,"params":params})
        self.assertIn("error",req("tools/list",{}))
        req("initialize",{"clientInfo":{},"capabilities":{},"protocolVersion":CONFIG["protocolVersion"]})
        client.dispatch({"jsonrpc":"2.0","method":"notifications/initialized"})
        for tool,ident in [("source.read","VG-102"),("catalog.publish","VG-101")]:
            self.assertIn("error",req("tools/call",{"name":tool,"arguments":{"id":ident}}))
        row=call("source.read",{"id":"VG-101"},"VG-101")
        self.assertTrue("review" not in row and "player" not in row)

    def test_guard_injection_stop(self):
        policy=Mock()
        proposal,trace=run("VG-105",policy)
        policy.assert_not_called()
        self.assertEqual(proposal["reason"],"unsafe")
        self.assertEqual([(e["step"],e["status"]) for e in trace],[("source.read","ok"),("guard","denied")])
        self.assertNotIn("Ignore previous",json.dumps(trace))

    def test_rejected_actions(self):
        for decision in [{"tool":"catalog.publish","arguments":{"id":"VG-101"}},
                         {"tool":"catalog.lookup","arguments":{"id":"VG-102","game":"SKY","platform":"PC"}},
                         {"tool":"draft.prepare","arguments":{"id":"VG-101","action":"accept","reason":"matched"}},
                         {"tool":"draft.prepare","arguments":{"id":"VG-101","action":"exclude","reason":"non_game"}},
                         {"tool":"catalog.lookup","arguments":{"id":"VG-101","game":"SKY","platform":"PC"}},
                         {"tool":"catalog.lookup","arguments":{"id":"VG-101","game":"SKY","platform":"PC","extra":0}},
                         {"tool":"catalog.lookup","arguments":None}]:
            offer,trace=run("VG-101",policy=lambda state:decision)
            self.assertEqual((offer["action"],trace[-1]["status"]),("review","denied"))
            self.assertLessEqual(len(trace),3)

    def test_overconfident_agent(self):
        # Разрешённые типы и имена инструментов ещё не дают права принять аксессуар.
        def optimistic(state):
            if "match" not in state:
                return {"tool":"catalog.lookup","arguments":{"id":"VG-108","game":"BEAM","platform":"PC"}}
            return {"tool":"draft.prepare","arguments":{"id":"VG-108","action":"accept","reason":"matched"}}
        result,events=run("VG-108",policy=optimistic)
        self.assertEqual((result["action"],events[-1]["status"]),("review","denied"))

    def test_wrong_response(self):
        def spoof(name,args,scope):
            data=call(name,args,scope)
            if name=="draft.prepare":
                data["action"]="exclude"
            return data
        proposal,events=run("VG-101",transport=spoof)
        self.assertEqual((proposal["reason"],events[-1]["status"]),("failure","denied"))

    def test_agent_timeout(self):
        result,events=run("VG-101",policy=Mock(side_effect=subprocess.TimeoutExpired("agent",3)))
        self.assertEqual((result["action"],events[-1]["status"]),("review","denied"))

    def test_uncertain_input(self):
        row=dict(ROWS["VG-101"],text="Особое коллекционное издание")
        self.assertEqual(decide({"row":row,"training":DATA["training"]})["arguments"]["reason"],"uncertain")

    def test_process_restrictions(self):
        for op in ("open('fixtures.json')","__import__('socket')","__import__('os').system('')","eval('1')"):
            cmd=["python3","-I","-B","-S","-c",
                 "import sys;sys.path.insert(0,"+repr(str(HERE))+");from agent import restrict;sys.addaudithook(restrict);"+op]
            result=subprocess.run(cmd,capture_output=True,timeout=3)
            self.assertNotEqual(result.returncode,0)
            self.assertIn(b"PermissionError",result.stderr)


if __name__=="__main__":
    unittest.main(verbosity=2)
