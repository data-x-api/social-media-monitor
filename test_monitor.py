"""python3 test_monitor.py：全部在本机跑，假服务端照 DataXAPI 的规矩收费、翻页、按编号重发，不连外网、不花钱。"""
import contextlib
import csv
import io
import json
import os
import random
import re
import runpy
import shlex
import sqlite3
import sys
import tempfile
import threading
import time
import traceback
import unittest
import uuid
from concurrent.futures import ProcessPoolExecutor
from datetime import datetime, timezone
from decimal import Decimal
from http.client import IncompleteRead
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qsl, urlsplit

import monitor
from monitor import DAY, HOUR

PRICES = {"xiaohongshu.notes.search": "0.02", "xiaohongshu.users.notes.list": "0.02", "xiaohongshu.users.search": "0.02", "xiaohongshu.users.get": "0.02",
          "xiaohongshu.notes.get": "0.02", "douyin.videos.search": "0.02", "douyin.users.videos.list": "0.002", "douyin.users.search": "0.002",
          "douyin.users.get": "0.002", "douyin.videos.get": "0.002", "douyin.videos.metrics": "0.002", "wechat.posts.search": "0.02",
          "wechat_mp.accounts.articles.list": "0.02", "wechat.accounts.search": "0.02", "wechat_mp.articles.get": "0.02", "wechat_mp.articles.metrics": "0.02"}
PLATFORM = {"xiaohongshu": "小红书", "douyin": "抖音", "wechat": "公众号", "wechat_mp": "公众号", "wechat_channels": "视频号", "bilibili": "B站",
            "kuaishou": "快手", "weibo": "微博", "tiktok": "TikTok", "instagram": "Instagram", "youtube": "YouTube", "x": "X"}
# 2026-12-24 每个接口真返回过的一条，去掉了普通用户的内容；假服务端照它有的字段回答。单价也是那天的
SHAPES = json.loads((Path(__file__).parent / "test_shapes.json").read_text(encoding="utf-8"))
PRICES.update({name.split()[0]: "0.002" for name in SHAPES}, **{
    "wechat_channels.videos.search": "0.02", "wechat_channels.users.videos.list": "0.02", "wechat_channels.users.search": "0.06", "wechat_channels.videos.get": "0.02",
    "kuaishou.users.videos.list": "0.02", "kuaishou.users.search": "0.02", "youtube.videos.get": "0.001", "x.posts.get": "0.0003"})
T0 = datetime(2026, 12, 20, 8, 0).timestamp()
# 2026-12-24 08:06 真查一次，每条是几分钟前发的，按返回的先后；小红书一页 20 条
REAL = {
    "热门词": [1, 1, 4, 14, 11, 19, 24, 27, 30, 38, 48, 42, 57, 57, 71, 88, 165, 175, 176, 180,
            208, 223, 243, 254, 434, 274, 288, 293, 306, 307, 363, 6281, 367, 378, 379, 381, 388, 396, 399, 402,
            405, 409, 421, 414, 420, 421, 589, 442, 440, 452, 456, 467, 470, 502, 472, 473, 645, 473, 474, 476],
    "冷门词": [488, 617, 663, 682, 949, 715, 754, 867, 928, 980, 1149, 1159, 1235, 1325, 854, 1406, 1406, 2038, 2078, 2137,
            2171, 2217, 2640, 2383, 2386, 2683, 2689, 2734, 2768, 2833, 3359, 2217, 6364, 3846, 3482, 3643, 3734, 3746, 3758, 3778,
            3785, 3807, 3846, 3866, 3841, 3917, 4035, 4041, 4133, 5113, 4160, 4188, 4199, 4364, 4930, 4917, 4976, 4989, 5001, 5027],
}
# 同一天搜账号名“喜茶”的真实返回，先后、名字、认证照原样，编号和公司名换过：(编号, 名字, 有没有认证, 主体)
FOUND = {
    "公众号": [("gh_a", "heytea喜茶", True, "甲公司"), ("gh_b", "喜茶", True, "乙公司"), ("gh_c", "茶茶星球站", True, "甲公司"),
            ("gh_d", "喜茶采购助手", False, "丙公司"), ("gh_e", "喜茶知产研究所", False, "甲公司")],
    "小红书": [(f"{n:024x}", name, verified, None) for n, (name, verified) in enumerate((
        ("喜茶", True), ("喜茶(华南)", True), ("喜茶（华东）", True), ("喜茶（华北）", True), ("喜茶(华中)", True), ("喜茶官方客服", True), ("喜茶", False),
        ("喜茶英国heyteauk", True), ("喜茶（华西）", True), ("喜茶", False), ("喜茶美国heyteausa", True), ("喜茶", False)), 1)],
}
NAMES = ("DATAXAPI_API_KEY", "DATAXAPI_CONFIG", "FEISHU_WEBHOOK", "FEISHU_SECRET", "WECOM_WEBHOOK", "DINGTALK_WEBHOOK", "DINGTALK_SECRET", "SLACK_WEBHOOK", "DISCORD_WEBHOOK")


def iso(at):
    return datetime.fromtimestamp(at, timezone.utc).isoformat().replace("+00:00", "Z") if at else None


def quick(connect, **more):
    """测试里不等硬盘落盘，快几倍；断电的顺序由 Killed 模拟。"""
    def opened(path, **kw):
        db = connect(path, **{**kw, **more})
        if Path(path).name != "lock.db":
            db.executescript("pragma synchronous=off; pragma journal_mode=memory")
        return db
    return type("shim", (), {**vars(sqlite3), "connect": staticmethod(opened)})


class Killed(BaseException):
    """电脑断电、进程被杀。"""


class Fake:
    """假的 DataXAPI：同一编号 24 小时内重发不再收费，翻页标记 1 小时过期，可重试的失败不留结果。"""

    def __init__(self, page=3):
        self.now, self.page, self.posts, self.accounts = T0, page, {}, []
        self.kept, self.cursors, self.calls, self.bill = {}, {}, [], {}
        self.balance, self.fault, self.hook_fault, self.pushed = Decimal(100), None, None, []
        self.shuffle, self.drop, self.key = None, 0, "dx_test"
        self.dead, self.turn, self.concurrent = False, threading.Lock(), 4

    def post(self, platform, pid, at, title=None, words=(), account=None, likes=10, pinned=False, dated=True, **more):
        url = {"公众号": f"http://mp.weixin.qq.com/s?__biz=B&mid={pid}&idx=1&sn=x", "小红书": f"https://www.xiaohongshu.com/discovery/item/{pid}?xsec_token=t",
               "抖音": f"https://www.douyin.com/video/{pid}"}.get(platform, f"https://example.com/{pid}")
        self.posts[platform, pid] = {"id": pid, "at": at, "title": title or f"帖子{pid}", "words": words, "account": account, "likes": likes,
                                     "pinned": pinned, "dated": dated, "url": url, "views": 1000, "made": self.now, **more}
        return pid

    def answer(self, url, headers):
        """返回 (状态码, 回答, 要不要存)。"""
        path, params = urlsplit(url).path[4:], dict(parse_qsl(urlsplit(url).query))
        fail = lambda status, code, retry="no", **more: (status, {"code": code, "message_zh": code, "charged": False, "retry": retry, **more})
        if path == "catalog/capabilities":
            return 200, {"code": "ok", "data": {"capabilities": [{"id": i, "pricing": {"max_charge": p}} for i, p in PRICES.items()]}}
        if headers.get("Authorization") != "Bearer " + self.key:
            return fail(401, "unauthorized")
        if path == "account":
            return 200, {"code": "ok", "data": {"balance": str(self.balance), "rate": {"concurrent": self.concurrent}}}
        if path.startswith("calls/"):
            return 200, {"code": "ok", "data": {"charged": str(self.bill[path[6:]])}}
        endpoint, key = path.replace("/", "."), headers["Idempotency-Key"]
        kept = self.kept.get(key)
        if kept and self.now - kept["at"] < DAY:
            if kept["asked"] != url:
                return fail(409, "idempotency_conflict")
            body = json.loads(json.dumps(kept["body"]))
            if body["code"] == "ok":
                body["meta"]["replayed"], body["meta"]["billing"]["amount"] = True, "0"
            return kept["status"], body
        self.calls.append((endpoint, params))
        price = Decimal(PRICES[endpoint])
        if price > Decimal(headers["X-Max-Price"]):
            return fail(400, "max_price_exceeded")
        if price > self.balance:
            return fail(402, "insufficient_balance", "after_fix", top_up_url="https://dataxapi.com/top-up")
        status, body = self.serve(endpoint, params, fail)
        if body["code"] == "ok":
            request = str(uuid.uuid4())
            self.balance -= price
            self.bill[request] = price
            body.update(request_id=request, meta={"fetched_at": iso(self.now), "replayed": False, "billing": {"amount": str(price)}}, warnings=body.get("warnings", []))
        if body["code"] == "ok" or body["retry"] == "no":
            self.kept[key] = {"at": self.now, "asked": url, "status": status, "body": json.loads(json.dumps(body))}
        return status, body

    def item(self, endpoint, p):
        likes = p["likes"](self.now) if callable(p["likes"]) else p["likes"]
        metrics = {"likes": likes, "comments": 2} if likes is not None else {"likes": None}
        shape = SHAPES.get(endpoint + " short" * bool(p.get("short_video"))) or SHAPES.get(endpoint)
        if shape:  # 新加的平台：有哪些字段，全照真返回的来
            out = json.loads(json.dumps(shape))
            told = {"id": "export/" + str(uuid.uuid4()) if endpoint == "wechat_channels.videos.search" else p["id"], "url": p["url"], "title": p["title"], "text": p["title"],
                    "published_at": iso(p["at"]) if p["dated"] else None, "is_pinned": p["pinned"]}
            out.update({k: v for k, v in told.items() if k in out})
            if "author" in out:
                out["author"].update({k: p["account"] if k != "name" else f"号{p['account']}" for k in ("id", "username", "name") if k in out["author"]})
            out["metrics"].update({k: v for k, v in {"likes": likes, "comments": 2, "favorites": 4, "shares": p.get("shares", 3), "reposts": 3, "views": p["views"]}.items() if out["metrics"].get(k) is not None})
            return out
        if endpoint.endswith("metrics"):
            return {"id": p["id"], "metrics": {"likes": likes, "views": p["views"]}}
        out = {"id": p["id"], "url": p["url"], "title": p["title"], "published_at": iso(p["at"] if p["dated"] else None),
               "author": {"id": p["account"], "name": f"号{p['account']}"}, "type": p.get("type")}
        if not endpoint.startswith("wechat"):
            out["metrics"] = metrics
        if endpoint.endswith("list") and not endpoint.startswith("wechat"):
            out["is_pinned"] = p["pinned"]
        if endpoint == "xiaohongshu.users.notes.list":
            del out["url"]
        return out

    def serve(self, endpoint, params, fail):
        platform = PLATFORM[endpoint.split(".")[0]]
        mine = [p for (where, _), p in self.posts.items() if where == platform and p["at"] <= self.now and not p.get("gone")]
        if "users.search" in endpoint or "accounts.search" in endpoint:
            known = self.accounts[platform] if isinstance(self.accounts, dict) else [a for a in self.accounts if params["query"] in a["name"]]
            return 200, {"code": "ok", "data": {"items": known}, "page": {"has_more": False, "next_cursor": None}}
        if endpoint.endswith("users.get"):
            return 200, {"code": "ok", "data": {"item": self.accounts[0]}}
        if endpoint.endswith((".get", ".metrics")):
            found = [p for p in mine if p["id"] == params.get("id") or ("url" in params and (p["url"] == params["url"] or p.get("short") == params["url"]))]
            return (200, {"code": "ok", "data": {"item": self.item(endpoint, found[0])}}) if found else fail(404, "not_found")
        asked, start = {k: v for k, v in params.items() if k != "cursor"}, 0
        if "cursor" in params:
            cursor = self.cursors.get(params["cursor"])
            if not cursor:
                return fail(410, "cursor_expired")
            assert cursor["asked"] == (endpoint, asked), "翻页时换了参数"
            if self.now - cursor["at"] > HOUR:
                return fail(410, "cursor_expired")
            rows, start = cursor["rows"], cursor["start"]
        elif "query" in params:
            assert params.get("sort") == "latest" or platform == "微博"
            day = params.get("published_within") == "day"
            assert not day or platform in ("抖音", "TikTok")
            rows = sorted((p for p in mine if params["query"] in p["words"] and p["at"] > self.now - (1 if day else 7) * DAY and (day or not p.get("only_day"))),
                          key=lambda p: p.get("rank", -p["at"]))
        else:
            who = params.get("id") or params["username"]
            rows = sorted((p for p in mine if p["account"] == who and params.get("type") in (None, "short" if p.get("short_video") else "video")),
                          key=lambda p: (not p["pinned"], p.get("rank", -p["at"])))
        page, more = rows[start:start + self.page], len(rows) > start + self.page
        if self.shuffle and "query" in params:  # 真的搜索也这样：同一页里前后差几小时，偶尔夹一条老的，但一页比一页旧
            if more and self.shuffle.random() < 0.3:
                page.append(self.shuffle.choice(rows[start + self.page:]))
            self.shuffle.shuffle(page)
        token = str(uuid.uuid4()) if more else None
        if more:
            self.cursors[token] = {"asked": (endpoint, asked), "at": self.now, "rows": rows, "start": start + self.page}
        body = {"code": "ok", "data": {"items": [self.item(endpoint, p) for p in page]}, "page": {"has_more": more, "next_cursor": token}}
        if self.drop:
            self.drop -= 1
            body["data"]["items"] = body["data"]["items"][:-1]
            body["warnings"] = [{"code": "items_dropped", "count": 1}]
        return 200, body

    def http(self, url, headers=None, data=None, timeout=0):
        with self.turn:  # 同时来的几个请求排着队答
            if self.dead:
                raise Killed
            try:
                return self.answer_http(url, headers, data)
            except Killed:
                self.dead = True  # 断电是整台机器，别的请求也一起断
                raise

    def answer_http(self, url, headers, data):
        """直接顶替 monitor.http。故障：没发到、发到了没回来、收了一半、网关报错、明说失败、断电。"""
        if data is not None:
            if self.hook_fault:
                raise OSError("群机器人连不上")
            body = json.loads(data)
            if "embeds" in body:
                assert len(body["embeds"][0]["description"]) <= 4096 and len(body["embeds"][0]["title"]) <= 256
            elif "text" in body:
                assert len(body["text"]) <= 4000
            else:
                size = len(json.dumps(body.get("card") or body["markdown"]).encode()) if "card" in body else len(body["markdown"].get("content", "").encode())
                assert size < (20000 if "card" in body else 4096)
            self.pushed.append((url, body))
            return (204, b"") if "embeds" in body else (200, b"ok") if "text" in body else (200, b'{"code":0}' if "card" in body else b'{"errcode":0}')
        fault = self.fault(url) if self.fault else None
        if fault == "lost":
            raise OSError("没发到")
        if fault == "kill before":
            raise Killed
        if fault == "refused":
            return 502, json.dumps({"code": "upstream_failed", "message_zh": "这次没取到", "charged": False, "retry": "once"}).encode()
        if fault == "busy":
            return 429, json.dumps({"code": "rate_limited", "message_zh": "太快了", "charged": False, "retry": "yes", "retry_after_seconds": 1}).encode()
        status, body = self.answer(url, headers or {})
        if fault == "kill after":
            raise Killed
        if fault == "cut":
            raise IncompleteRead(b"{")
        if fault == "gateway":
            return 504, b"<html>timeout</html>"
        if fault == "unknown":
            return 500, json.dumps({"code": "settlement_unknown", "message_zh": "?", "charged": None, "retry": "same_key"}).encode()
        return status, json.dumps(body, ensure_ascii=False).encode()

    @property
    def charged(self):
        return sum(self.bill.values(), Decimal(0))


class Case(unittest.TestCase):
    def setUp(self):
        self.fake, self.folder = Fake(), tempfile.TemporaryDirectory()
        self.dir, self.saved = Path(self.folder.name), {k: getattr(monitor, k) for k in ("now", "http", "BASE", "sqlite3", "time")}
        self.env = {k: os.environ.pop(k, None) for k in NAMES}
        os.environ["DATAXAPI_API_KEY"], os.environ["DATAXAPI_CONFIG"] = "dx_test", str(self.dir / "login.json")
        monitor.sqlite3 = quick(sqlite3.connect)
        monitor.now, monitor.http = lambda: self.fake.now, self.fake.http
        monitor.time = type("shim", (), {"sleep": staticmethod(lambda seconds: None)})

    def tearDown(self):
        for name, value in self.saved.items():
            setattr(monitor, name, value)
        for name, value in self.env.items():
            os.environ.pop(name, None)
            if value is not None:
                os.environ[name] = value
        self.folder.cleanup()

    def list(self, text):
        (self.dir / "watchlist.txt").write_text(text, encoding="utf-8")

    def go(self, *args, command="run"):
        """像用户那样跑一次，返回打印出来的字。"""
        out, self.fake.dead = io.StringIO(), False
        with contextlib.redirect_stdout(out):
            self.code = monitor.main([command, "--list", str(self.dir / "watchlist.txt"), *args])
        return out.getvalue()

    def later(self, hours=24):
        self.fake.now += hours * HOUR

    def sql(self, text, *values):
        db = sqlite3.connect(self.dir / "data" / "monitor.db")
        try:
            return db.execute(text, values).fetchall()
        finally:
            db.close()

    def honest(self):
        """最近两趟里写了查完的：上次到这一趟开始之间的内容全在库里；作品的数字是这一趟取的。"""
        for run, started, obj, base in self.sql("select r.id, r.started, obj, o.base from checks c join runs r on r.id=c.run left join objects o using(obj)"
                                                " where c.status='查全' and c.why not like '%少给了%' and r.id>=(select max(id)-1 from runs)"):
            platform, mode, ref = obj.split("|")
            if mode == "作品":
                at = self.sql("select at from stats where platform=? and id=? and run=?", platform, ref, run)
                self.assertTrue(at and at[0][0] >= started - 1, f"{obj} 用的是以前的数字")
                continue
            hits = {i for i, in self.sql("select id from hits where obj=?", obj)}
            for (where, pid), p in self.fake.posts.items():
                if where == platform and base < p["at"] <= started and p["made"] <= started and not p.get("only_day"):
                    if ref in p["words"] if mode == "关键词" else p["account"] == ref:
                        self.assertIn(pid, hits, f"第 {run} 趟说 {obj} 查完了，其实没看到这条")

    def part(self, text, name):
        """日报里某一类下面的那几行。"""
        return "\n".join(re.findall(rf"\*\*{name}\*\*[^\n]*\n\n((?:- .*(?:\n    .*)*\n?)+)", text))


class OnlyNew(Case):
    def setUp(self):
        super().setUp()
        self.folder_new = self.dir / "data/only-new/watchlist.txt"
        self.watch = "[公众号 账号]\ngh_a\n"
        self.list(self.watch)
        self.start = datetime(2026, 12, 20, tzinfo=timezone.utc).timestamp() - 8 * HOUR
        self.fake.now = self.start + 12 * HOUR

    def fetch(self, *args, since="2026-12-20"):
        return self.go("--since", since, *args, command="only-new")

    def ids(self, run):
        with (self.folder_new / f"reports/{run}.csv").open(encoding="utf-8-sig", newline="") as f:
            return [r["文章编号"] for r in csv.DictReader(f)]

    def post(self, n, account="gh_a", **args):
        self.fake.post("公众号", str(n), self.start + n, account=account, **args)

    def test_date_then_second_page_then_zero(self):
        self.list(self.watch + "gh_b\n[设置]\n账号最多翻几页 = 3")
        for i in range(-3, 6):
            self.post(i)
        self.post(20, "gh_b", title=" =1+2")
        self.assertIn("最多 $0.12", self.fetch())
        self.assertFalse(self.fake.calls)
        first = self.fetch("--yes")
        self.assertIn("这次只是定起点，下次才报新增", first.splitlines()[0])
        self.assertIn("历史 7 篇，新增 0 篇，0 个号没对齐，实扣 $0.08，本次最多 $0.12", first)
        self.assertEqual(self.ids(1), ["5", "4", "3", "2", "1", "0", "20"])
        self.assertIn("' =1+2", (self.folder_new / "reports/1.csv").read_text("utf-8"))
        self.later(2)
        for i in range(6, 10):
            self.post(i)
        self.assertIn("实扣 $0.06", self.fetch("--yes"))
        self.assertEqual(self.ids(2), ["9", "8", "7", "6"])
        self.assertIn("新增 0 篇，0 个号没对齐，实扣 $0.04", self.fetch("--yes"))
        self.assertEqual(self.ids(3), [])
        self.assertEqual(self.fake.charged, Decimal("0.18"))
        with sqlite3.connect(self.folder_new / "monitor.db") as db:
            self.assertFalse(db.execute("select 1 from calls where params like '%cursor%'").fetchall())
        self.assertIn("要换日期", self.fetch("--yes", since="2026-12-19"))
        self.assertEqual(self.code, 1)
        self.assertEqual(self.fake.charged, Decimal("0.18"))

    def test_pin_is_not_a_watermark(self):
        self.post(1, pinned=True)
        self.post(2)
        self.fetch("--yes")
        for i in range(3, 8):
            self.post(i)
        self.fetch("--yes")
        self.assertEqual(self.ids(2), list("76543"))
        self.fake.posts["公众号", "1"]["pinned"] = False
        self.fake.posts["公众号", "2"]["pinned"] = True
        self.post(8)
        self.fetch("--yes")
        self.assertEqual(self.ids(3), ["8"])
        self.fetch("--yes")
        self.assertEqual(self.ids(4), [])

    def test_pin_before_since_does_not_end_history(self):
        self.post(-40, pinned=True)
        for i in range(1, 6):
            self.post(i)
        self.fetch("--yes")
        self.assertEqual(self.ids(1), list("54321"))

    def test_late_sibling_after_head_and_page_break(self):
        self.post(2)
        self.post(1)
        self.fetch("--yes")
        for i in range(5):
            self.fake.post("公众号", f"b{i}", self.start + 2, account="gh_a")
        report = self.fetch("--yes")
        self.assertEqual(self.code, 0)
        self.assertEqual(self.ids(2), [f"b{i}" for i in range(5)])
        self.assertIn("实扣 $0.06", report)
        self.fetch("--yes")
        self.assertEqual(self.ids(3), [])

    def test_only_new_after_export_and_after_retry(self):
        base = self.dir / "有 空格"
        base.mkdir()
        index = base / "index.csv"
        args = ["only-new", "--from-export", str(index), "gh_a"]

        def invoke(*more):
            with contextlib.redirect_stdout(io.StringIO()) as output:
                result = monitor.main(args + list(more))
            self.assertEqual(result, 0, output.getvalue())
            return output.getvalue()

        def ids(run):
            with (base / f"data/only-new/index.csv.gh_a/reports/{run}.csv").open(encoding="utf-8-sig") as f:
                return [r["文章编号"] for r in csv.DictReader(f)]

        index.write_text("编号,发布时间\n1,2026-12-20 00:00\n", encoding="utf-8-sig")
        self.post(1)
        self.post(2)
        self.assertIn("没花钱", invoke())
        self.assertFalse(self.fake.calls)
        self.assertIn("新增 1 篇", invoke("--yes"))
        self.assertEqual(ids(1), ["2"])
        self.assertIn("新增 0 篇", invoke("--yes"))
        self.assertEqual(ids(2), [])
        index.write_text("ID,Published (Beijing time)\n3,2026-12-20 00:00\n1,2026-12-20 00:00\n", encoding="utf-8-sig")
        self.post(3)
        self.post(4)
        self.assertIn("新增 1 篇，0 个号没对齐，实扣 $0.04", invoke("--yes"))
        self.assertEqual(ids(3), ["4"])
        self.assertEqual(self.fake.charged, Decimal("0.08"))
        index.write_text("来源,编号,发布时间\ngh_b,2,2026-12-20T00:10:00+08:00\n", encoding="utf-8")
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(monitor.main(args + ["--yes"]), 1)
        self.assertEqual(self.fake.charged, Decimal("0.08"))

    def test_partial_table_excludes_unexported_older_posts(self):
        index = self.dir / "内容.csv"
        index.write_text("来源,编号,发布时间\ngh_a,2,2026-12-19T16:00:02Z\ngh_b,3,2026-12-19T16:00:03Z\n", encoding="utf-8-sig")
        for i in range(1, 4):
            self.post(i)
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(monitor.main(["only-new", "--from-export", str(index), "gh_a", "--yes"]), 0)
        with (self.dir / "data/only-new/内容.csv.gh_a/reports/1.csv").open(encoding="utf-8-sig") as f:
            self.assertEqual([r["文章编号"] for r in csv.DictReader(f)], ["3"])

    def test_keeps_old_boundary_on_gaps(self):
        self.post(1)
        self.post(2)
        self.fetch("--yes")
        self.list(self.watch + "[设置]\n账号最多翻几页 = 1")
        for i in range(3, 8):
            self.post(i)
        self.assertIn("这个号可能还有没取到的", self.fetch("--yes"))
        self.assertEqual(self.code, 1)
        self.assertEqual(self.ids(2), ["7", "6", "5"])
        self.list(self.watch)
        self.fake.posts["公众号", "2"]["gone"] = True
        third = self.fetch("--yes")
        self.assertIn("上次首篇 2 本次没看到，可能已删除", third)
        self.assertIn("已用更早交过的文章 1 接上", third)
        self.assertEqual(self.code, 0)
        self.assertEqual(self.ids(3), ["4", "3"])
        self.fake.posts["公众号", "2"]["gone"] = False
        self.assertIn("新增 0 篇，0 个号没对齐", self.fetch("--yes"))
        self.assertEqual(self.code, 0)
        self.assertIn("实扣 $0.02", self.fetch("--yes"))

    def test_missing_head_needs_an_older_delivered_id(self):
        self.post(4)
        self.fake.post("公众号", "sibling", self.start + 4, account="gh_a")
        self.fetch("--yes")
        self.fake.posts["公众号", "4"]["gone"] = True
        self.post(2)
        self.post(5)
        self.assertIn("1 个号没对齐", self.fetch("--yes"))
        self.assertEqual(self.ids(2), ["5", "2"])
        self.assertEqual(self.code, 1)
        self.assertIn("已用更早交过的文章 2 接上", self.fetch("--yes"))
        self.assertEqual(self.code, 0)
        self.assertNotIn("可能已删除", self.fetch("--yes"))

    def test_next_command_is_copyable(self):
        self.post(1)
        path = self.dir / "a b.txt"
        path.write_text(self.watch, encoding="utf-8")
        words = ["only-new", "--since", "2026-12-20", "--list", str(path)]
        command = monitor.command_line(words + ["--yes"])
        for args in (words, words + ["--yes"]):
            with contextlib.redirect_stdout(io.StringIO()) as out:
                self.assertEqual(monitor.main(args), 0)
            self.assertIn(command, out.getvalue().splitlines())
        if os.name != "nt":
            executable = ["social-media-monitor"] if monitor.__package__ else ["python3", sys.argv[0]]
            self.assertEqual(shlex.split(command), executable + words + ["--yes"])

    def test_interrupted_csv_and_cursor_expiry(self):
        for i in range(5):
            self.post(i)
        self.fake.fault = lambda url: "kill after" if "cursor=" in url else None
        with self.assertRaises(Killed):
            self.fetch("--yes")
        self.later(2)
        self.fake.fault = None
        self.post(6)
        report = self.fetch("--yes")
        self.assertIn("先补写", report)
        self.assertIn("最多 $0.02 待核", report)
        self.assertNotIn("cursor", self.fake.calls[2][1])
        self.assertEqual(self.ids(1), ["4", "3", "2"])
        self.assertEqual(self.ids(2), ["6", "1", "0"])
        self.assertEqual(self.code, 0)
        self.assertEqual(self.fake.charged, Decimal("0.08"))

    def test_budgets_and_aliases(self):
        self.fake.accounts = [{"id": "gh_a", "name": "测试号"}]
        self.list(self.watch + "测试号\ngh_b\n[设置]\n每次最多花 = 0.04\n每月最多花 = 0.08")
        self.post(1)
        self.post(2, "gh_b")
        self.assertIn("1 个号没对齐，实扣 $0.04，本次最多 $0.04", self.fetch("--yes"))
        self.assertEqual(self.ids(1), ["1"])
        self.assertIn("0 个号没对齐，实扣 $0.04", self.fetch("--yes"))
        self.assertEqual(self.ids(2), ["2"])
        self.assertIn("2 个号没对齐，实扣 $0，本次最多 $0", self.fetch("--yes"))
        self.assertEqual(self.fake.charged, Decimal("0.08"))

    def test_incomplete_page_does_not_advance(self):
        self.post(1)
        self.fetch("--yes")
        self.post(2)
        self.post(3)
        self.fake.drop = 1
        self.assertIn("缺条目", self.fetch("--yes"))
        self.assertEqual(self.code, 1)
        self.fake.posts["公众号", "1"]["dated"] = False
        self.assertIn("缺编号和时间", self.fetch("--yes"))
        self.assertEqual(self.code, 1)
        self.fake.posts["公众号", "1"]["dated"] = True
        self.assertIn("0 个号没对齐", self.fetch("--yes"))
        self.assertEqual(self.ids(4), [])

    def test_isolated_from_daily_and_mixed_lists(self):
        self.list(self.watch + "[小红书 关键词]\n咖啡")
        self.assertIn("单独建", self.fetch("--yes"))
        self.assertFalse(self.fake.calls)
        self.list(self.watch)
        self.post(1)
        self.go()
        before = (self.dir / "data/monitor.db").read_bytes()
        os.environ["FEISHU_WEBHOOK"] = "https://example.com"
        self.fetch("--yes")
        self.assertEqual(self.ids(1), ["1"])
        self.assertEqual(before, (self.dir / "data/monitor.db").read_bytes())
        self.assertFalse(self.fake.pushed)

    def test_uncertain_charge_is_separate(self):
        self.post(1)
        self.fake.fault = lambda url: "cut" if "/articles/list" in url else None
        report = self.fetch("--yes")
        self.assertIn("实扣 $0（另有最多 $0.02 待核", report)
        self.assertNotIn("不会多扣", report)
        self.assertEqual(self.fake.charged, Decimal("0.02"))
        self.assertEqual(self.code, 1)
        self.fake.fault = None
        self.fetch("--yes")
        self.assertEqual(self.ids(2), ["1"])

    def test_missing_billing_never_reported_as_actual(self):
        self.post(1)

        def missing(url, *args, **kwargs):
            status, raw = self.fake.http(url, *args, **kwargs)
            if "/articles/list" in url:
                body = json.loads(raw)
                del body["meta"]["billing"]
                return status, json.dumps(body).encode()
            return status, raw

        monitor.http = missing
        self.assertIn("实扣 $0（另有最多 $0.02 待核", self.fetch("--yes"))
        self.assertEqual(self.code, 1)

    def test_same_second_different_articles_and_repeated_page(self):
        self.post(1)
        self.fake.post("公众号", "second", self.start + 1, account="gh_a")
        self.post(-1)
        self.fake.page = 2
        serve = self.fake.serve

        def duplicate(endpoint, params, fail):
            status, body = serve(endpoint, params, fail)
            if "cursor" in params:
                body["data"]["items"].insert(0, self.fake.item(endpoint, self.fake.posts["公众号", "second"]))
            return status, body

        self.fake.serve = duplicate
        self.fetch("--yes")
        self.assertEqual(self.ids(1), ["1", "second"])
        self.fake.posts["公众号", "1"]["url"] = "https://example.com/changed"
        self.assertIn("新增 0 篇，0 个号没对齐", self.fetch("--yes"))

    def test_broken_first_page_does_not_become_a_boundary(self):
        for n in range(6):
            self.post(n)
        serve = self.fake.serve

        def broken(endpoint, params, fail):
            status, body = serve(endpoint, params, fail)
            body["page"]["next_cursor"] = None
            return status, body

        self.fake.serve = broken
        self.assertIn("这个号可能还有没取到的", self.fetch("--yes"))
        self.assertEqual(self.code, 1)
        self.fake.serve = serve
        self.assertIn("历史 3 篇，新增 0 篇，0 个号没对齐", self.fetch("--yes"))
        self.assertEqual(self.ids(2), ["2", "1", "0"])


class Rules(Case):
    def test_the_table_has_no_formulas(self):
        titles = ["=1+1", " =1+1", "\t+SUM(1)", "-好看", "@小王 看这个", "＝1+1", "-5", "买了, \"真香\"", "3-2=1"]
        self.fake.post("小红书", "a0", T0 - HOUR, words=["咖啡"])
        self.list("[小红书 关键词]\n咖啡\n")
        self.go()
        for n, title in enumerate(titles):
            self.fake.post("小红书", f"b{n}", T0 + HOUR + n, title=title, words=["咖啡"], account="=1")
        self.later()
        self.go()
        with sorted((self.dir / "data/reports").glob("*.csv"))[-1].open(encoding="utf-8-sig", newline="") as file:
            rows = [r for r in csv.DictReader(file) if r["情况"] == "新发"]
        self.assertEqual({r["标题"] for r in rows}, {f"'{t}" for t in titles[:6]} | set(titles[6:]))
        self.assertEqual({r["赞"] for r in rows}, {"10"})

    def test_first_run_is_a_starting_point(self):
        for i in range(5):
            self.fake.post("小红书", f"a{i}", T0 - i * HOUR, words=["咖啡"])
        self.list("[小红书 关键词]\n咖啡\n")
        plan = self.go(command="plan")
        self.assertIn("最多花 $0.02", plan)
        self.assertEqual(self.fake.charged, 0)
        text = self.go()
        self.assertLess(text.index("最多花 $0.02，到了就停"), text.index("名单上 1 个"))  # 没先看报价就跑的，头一次也先把价说了
        self.assertIn("第一次查，记下了 3 条现有内容当起点", text)
        self.assertNotIn("没查完", text)
        self.assertNotIn("**新发**", text)
        self.assertIn("这次花了 $0.02", text)
        self.assertTrue((self.dir / "data/reports/2026-12-20_0800.csv").read_bytes().startswith(b"\xef\xbb\xbf"))
        self.later()
        self.assertIn("一般花 $0.02，最多花 $0.06", self.go(command="plan"))
        text = self.go()
        self.assertNotIn("这次要查：", text)  # 以后定时跑，不再说
        self.assertIn("没有变化。关键词看完了搜索给的新内容。", text)
        self.assertIn("看了 5 条，接上了上次（12-20 08:00），没有变化", text)  # 第二页中间那条是 T0-4 小时
        self.assertNotIn("查全", text)

    def test_out_of_order_two_words_same_day_and_old_ones(self):
        """乱序、同一篇在两个词里、一天多发几篇、旧内容补录、发布时间缺失、改标题。"""
        self.fake.shuffle, self.fake.page = random.Random(1), 20
        for i in range(7):
            self.fake.post("小红书", f"old{i}", T0 - i * 20 * HOUR, words=["咖啡"])
        self.list("[小红书 关键词]\n咖啡\n拿铁\n")
        self.go()
        for i in range(3):
            self.fake.post("小红书", f"new{i}", T0 + (i + 1) * HOUR, words=["咖啡", "拿铁"] if i else ["咖啡"])
        self.fake.post("小红书", "late", T0 - 30 * HOUR, words=["咖啡"])
        self.fake.post("小红书", "nodate", T0 + HOUR, words=["拿铁"], dated=False)
        self.fake.posts["小红书", "old1"]["title"] = "官宣降价"
        self.fake.posts["小红书", "old2"]["title"] = "帖子 old2！"  # 只多了标点空格，不算改
        self.later()
        self.list((self.dir / "watchlist.txt").read_text("utf-8") + "[设置]\n关键词最多翻几页 = 9\n")
        text = self.go()
        new = self.part(text, "新发")
        self.assertEqual([new.count(f"帖子new{i}]") for i in range(3)], [1, 1, 1])
        self.assertEqual(new.count("- "), 3)
        self.assertIn("也在 小红书 · 关键词「拿铁」", new)
        self.assertNotIn("帖子late", text)  # 开始盯之前就有的，默默记下
        self.assertIn("帖子nodate", self.part(text, "时间不明"))
        changed = self.part(text, "改了标题")
        self.assertRegex(changed, "官宣降价.*原来叫《帖子old1》")
        self.assertEqual(changed.count("- "), 1)
        self.later()
        self.assertIn("没有变化", self.go())
        self.fake.post("小红书", "gap", T0 + 40 * HOUR, words=["咖啡"])  # 开始盯之后发的，上次却没看到
        self.later()
        text = self.go()
        self.assertIn("帖子gap", self.part(text, "补录"))
        self.assertNotIn("**新发**", text)

    def test_pinned_and_three_days_off(self):
        """置顶照判新，但不因为碰到置顶就不翻了；停三天再跑能补上。"""
        fake = self.fake
        fake.post("抖音", "1" * 19, T0 - 300 * DAY, account="MS4wA", pinned=True)
        for i in range(12):
            fake.post("抖音", f"{70000000000000000 + i}", T0 - i * DAY - HOUR, account="MS4wA")
        self.list("[抖音 账号]\nMS4wA\n[设置]\n账号最多翻几页 = 9\n")
        self.go()
        self.assertEqual(len(fake.calls), 1)
        for i in range(8):
            fake.post("抖音", f"{80000000000000000 + i}", T0 + i * 8 * HOUR + 1, account="MS4wA", pinned=i == 0)
        self.later(72)
        text = self.go()
        self.assertEqual(self.part(text, "新发").count("- "), 8)
        self.assertIn("查全了", text)
        self.later()
        before = len(fake.calls)
        self.assertIn("没有变化", self.go())
        self.assertLessEqual(len(fake.calls) - before, 3)

    def test_three_days_at_the_page_cap(self):
        """天天翻满、接不上：每次都从最新一条看起，三天的新内容各报一次；“上次”一直是最早那次，调大页数就补齐。"""
        old = "[小红书 关键词]\n咖啡\n[抖音 关键词]\n茶\n[抖音 账号]\nMS4wA\n[设置]\n关键词最多翻几页 = 2\n账号最多翻几页 = 2\n"
        self.list(old)
        for i in range(9):
            self.fake.post("小红书", f"o{i}", T0 - 1 - i * HOUR, words=["咖啡"])
            self.fake.post("抖音", f"{50000000000000000 + i}", T0 - 1 - i * HOUR, words=["茶"], account="MS4wA")
        self.go()
        told = ""
        for day in range(3):
            for i in range(9):
                self.fake.post("小红书", f"d{day}n{i}", self.fake.now + (i + 1) * HOUR, words=["咖啡"])
                self.fake.post("抖音", f"{60000000000000000 + day * 10 + i}", self.fake.now + (i + 1) * HOUR, words=["茶"], account="MS4wA")
            self.later()
            before, text = len(self.fake.calls), self.go()
            self.assertEqual(sum("cursor" not in c[1] for c in self.fake.calls[before:]), 3)
            self.assertEqual(text.count("还没接上上次（12-20 08:00）"), 6)  # 进度行和日报各写一次
            new = self.part(text, "新发")
            self.assertEqual([f"帖子d{day}n{i}]" in new for i in range(9)], [i > 2 for i in range(9)])
            self.assertNotRegex(text, "没有变化。|接上了上次|都看了|查全")
            told += new
            self.assertEqual({r[0] for r in self.sql("select line from objects")}, {T0})
            if day == 0:  # 马上再跑一次也从第一页看起，已经报过的不再报
                before = len(self.fake.calls)
                self.assertNotIn("**新发**", self.go())
                self.assertEqual(sum("cursor" not in c[1] for c in self.fake.calls[before:]), 3)
        self.list(old.replace("= 2", "= 20") + "每次最多花 = 5\n")
        self.later(0.1)
        text = self.go()
        self.assertEqual(text.count("接上了上次（12-20 08:00）"), 4)
        self.assertIn("查全了", text)
        told += self.part(text, "新发")
        ids = [f"d{day}n{i}" for day in range(3) for i in range(9)] + [60000000000000000 + day * 10 + i for day in range(3) for i in range(9)]
        self.assertEqual({told.count(f"帖子{i}]") for i in ids}, {1})
        self.honest()

    def test_stopped_half_way_then_run_again(self):
        """第二页没查成（到了花费上限，或者请求没发到），十分钟后再跑：翻页标记还没过期，也从最新一条看起，新发的不漏。"""
        self.list("[小红书 关键词]\n咖啡\n[设置]\n关键词最多翻几页 = 6\n")
        for i in range(4):
            self.fake.post("小红书", f"old{i}", T0 - (i + 1) * HOUR, words=["咖啡"])
        self.go()
        for day, (settings, fault) in enumerate((("每次最多花 = 0.02\n", None), ("", lambda url: "lost" if "cursor=" in url else None))):
            since = monitor.clock(self.sql("select line from objects")[0][0])
            for i in range(7):
                self.fake.post("小红书", f"d{day}n{i}", self.fake.now + (i + 1) * HOUR, words=["咖啡"])
            self.later()
            self.list("[小红书 关键词]\n咖啡\n[设置]\n关键词最多翻几页 = 6\n" + settings)
            self.fake.fault = fault
            self.assertIn("有 1 个没查完", self.go())
            self.fake.fault = None
            self.fake.post("小红书", f"late{day}", self.fake.now + 60, words=["咖啡"])
            self.later(1 / 6)
            self.list("[小红书 关键词]\n咖啡\n[设置]\n关键词最多翻几页 = 6\n")
            text = self.go()
            self.assertIn(f"帖子late{day}]", self.part(text, "新发"))
            self.assertIn(f"接上了上次（{since}）", text)
            self.honest()

    def test_cursor_gone_while_turning(self):
        """翻到一半翻页标记失效：当场从头再翻，一趟里就查全。"""
        self.list("[小红书 关键词]\n咖啡\n[设置]\n关键词最多翻几页 = 6\n")
        for i in range(4):
            self.fake.post("小红书", f"old{i}", T0 - (i + 1) * HOUR, words=["咖啡"])
        self.go()
        for i in range(4):
            self.fake.post("小红书", f"n{i}", T0 + (i + 1) * HOUR, words=["咖啡"])
        self.later()
        gone = []
        self.fake.fault = lambda url: (gone.append(1), self.fake.cursors.clear())[1] if "cursor=" in url and not gone else None
        self.assertIn("接上了上次（12-20 08:00）", self.go())
        self.honest()

    def test_request_that_never_arrived(self):
        """请求没发到，20 小时后用同一个编号才真的执行：看到的就是现在的，不用再花一次，也算刚查过。"""
        work = self.fake.post("抖音", "8" * 19, T0 - DAY)
        self.list(f"[小红书 关键词]\n咖啡\n[抖音 作品]\n{work}\n")
        self.fake.post("小红书", "a", T0 - HOUR, words=["咖啡"])
        self.go()
        self.later()
        self.fake.fault = lambda url: "lost" if "search" in url or "metrics" in url or "videos" in url else None
        charged = self.fake.charged
        self.go()
        self.assertEqual(self.fake.charged, charged)
        self.fake.fault = None
        self.later(20)
        self.go()
        self.assertEqual(self.fake.charged - charged, Decimal("0.022"))
        self.assertIn("刚查过，这次没重查，没花钱", self.go())
        self.assertEqual(self.fake.charged - charged, Decimal("0.022"))

    def test_old_answers_are_not_todays(self):
        """昨天没等到的第一页和作品数字，今天取回来只算昨天看的：钱不白花，今天的照样从头看。"""
        work = "8" * 19
        self.fake.post("抖音", work, T0 - DAY, account="MS4wB", likes=lambda t: 500 if t < T0 + 30 * HOUR else 900)
        self.list(f"[小红书 关键词]\n咖啡\n[抖音 账号]\nMS4wA\n[抖音 作品]\n{work}\n")
        self.go()
        self.later()
        self.fake.post("小红书", "a", T0 + HOUR, words=["咖啡"])
        self.fake.post("抖音", "70000000000000001", T0 + HOUR, account="MS4wA")
        self.fake.fault = lambda url: "cut" if "calls" not in url and "account" not in url and "catalog" not in url else None
        self.assertIn("有 3 个没查完", self.go())
        charged, self.fake.fault = self.fake.charged, None
        self.later(20)
        self.fake.post("小红书", "b", T0 + 40 * HOUR, words=["咖啡"])
        self.fake.post("抖音", "70000000000000002", T0 + 40 * HOUR, account="MS4wA")
        text = self.go()
        new = self.part(text, "新发")
        self.assertEqual([new.count(f"帖子{i}]") for i in ("a", "b", "70000000000000001", "70000000000000002")], [1] * 4)
        self.assertIn("20 小时里 赞 500 → 900", text)
        self.assertEqual(self.fake.charged - charged, Decimal("0.024"))  # 旧的取回不再收，新的各一次
        self.honest()

    def test_incomplete_page_does_not_advance(self):
        self.list("[小红书 关键词]\n咖啡\n")
        self.fake.post("小红书", "a", T0 - HOUR, words=["咖啡"])
        self.go()
        for i in range(2):
            self.fake.post("小红书", f"n{i}", T0 + HOUR + i, words=["咖啡"])
        self.later()
        self.fake.drop = 1
        text = self.go()
        self.assertIn("平台这次少给了 1 条", text)
        self.assertEqual(self.sql("select line from objects")[0][0], T0)
        text += self.go()
        self.assertEqual(self.part(text, "新发").count("- "), 2)
        self.later()
        self.fake.posts.clear()
        self.assertIn("以前明明有", self.go())

    def test_another_word_added_later_does_not_hide_news(self):
        """新加的词把一条当起点记过，对老的词它仍然是新发。"""
        self.list("[小红书 关键词]\n咖啡\n")
        self.go()
        self.later()
        self.fake.post("小红书", "x", self.fake.now - HOUR, words=["咖啡", "拿铁"])
        self.fake.fault = lambda url: "refused" if "notes/search" in url and "%E5%92%96" in url else None  # 咖啡这次取不到
        self.list("[小红书 关键词]\n拿铁\n咖啡\n")
        self.assertNotIn("**新发**", self.go())
        self.fake.fault = None
        self.assertIn("帖子x", self.part(self.go(), "新发"))

    def test_growth_says_how_long_and_from_what(self):
        self.fake.post("小红书", "a", T0 - HOUR, words=["咖啡"], likes=lambda t: 80 if t < T0 + HOUR else 310)
        self.fake.post("小红书", "b", T0 - HOUR, words=["咖啡"], likes=lambda t: None if t < T0 + HOUR else 900)  # 缺数不当 0
        self.fake.post("小红书", "c", T0 - HOUR, words=["咖啡"], likes=lambda t: 9000 if t < T0 + HOUR else 9200)  # 涨了但不快
        self.list("[小红书 关键词]\n咖啡\n")
        self.go()
        self.later()
        text = self.go()
        fast = self.part(text, "涨得快")
        self.assertEqual(fast.count("- "), 1)
        self.assertIn("24 小时里 赞 80 → 310", fast)
        self.assertIn("先看：《帖子a》24 小时里赞 80 → 310", text)

    def test_what_to_read_first(self):
        """先看 3 条：标了 [重点] 的对象在前，其余赞评藏转加起来多的在前，没有数字的看时间；一个对象只写一次名字。"""
        self.list("[小红书 关键词]\n咖啡\n[公众号 关键词]\n咖啡\n[设置]\n重点词 = 帖子\n")
        self.go()
        for i, likes in enumerate((12, 4, 0)):  # 越新的赞越少
            self.fake.post("小红书", f"n{i}", T0 + (i + 1) * HOUR, words=["咖啡"], likes=likes)
        for i in range(2):
            self.fake.post("公众号", f"w{i}", T0 + (i + 5) * HOUR, words=["咖啡"], type="article")
        self.later()
        self.assertIn("**先看：小红书 · 关键词「咖啡」 有新的《帖子n0》（赞 12 评 2）、《帖子n1》（赞 4 评 2）、《帖子n2》（评 2）。一共新发 5 条。", self.go())
        self.list("[小红书 关键词]\n咖啡\n[公众号 关键词]\n咖啡 [重点]\n[设置]\n重点词 = 帖子\n")
        self.fake.post("小红书", "n3", self.fake.now + HOUR, words=["咖啡"], likes=900)
        for i in (2, 3):
            self.fake.post("公众号", f"w{i}", self.fake.now + i * HOUR, words=["咖啡"], type="article")
        self.later()
        self.assertIn("**先看：公众号 · 关键词「咖啡」 有新的《帖子w3》、《帖子w2》；小红书 · 关键词「咖啡」 有新的《帖子n3》（赞 900 评 2）。一共", self.go())

    def test_less_than_an_hour_is_told_in_minutes(self):
        work = self.fake.post("抖音", "8" * 19, T0 - DAY, likes=lambda t: 1 if t < T0 + 60 else 2)
        self.list(f"[抖音 作品]\n{work}\n")
        self.go()
        for minutes, told in ((14.5, "14 分钟里 赞 1 → 2"), (59.9, "59 分钟里 数字没动"), (60, "1 小时里 数字没动")):
            self.later(minutes / 60)
            self.assertIn(told, self.go("--again"))

    def test_works_use_numbers_already_listed(self):
        """列表里已有数字的作品不再单查；没有的才查，写明从多少到多少。"""
        a, b = "7" * 19, "8" * 19
        self.fake.post("抖音", a, T0 - DAY, account="MS4wA")
        self.fake.post("抖音", b, T0 - DAY, account="MS4wB", likes=lambda t: 500 if t < T0 + HOUR else 540)
        self.list(f"[抖音 账号]\nMS4wA\n[抖音 作品]\nhttps://www.douyin.com/video/{a}\n8.97 复制打开抖音 https://www.douyin.com/video/{b} 看看\n")
        self.go()
        self.assertEqual([c[0] for c in self.fake.calls], ["douyin.users.videos.list", "douyin.videos.get", "douyin.videos.metrics"])
        self.later()
        text = self.go()
        self.assertEqual([c[0] for c in self.fake.calls[3:]], ["douyin.users.videos.list", "douyin.videos.metrics"])
        self.assertIn("24 小时里 赞 500 → 540", text)
        self.fake.posts["抖音", b]["gone"] = True
        for _ in range(3):
            self.later()
            text = self.go()
        self.assertIn("连着两次查不到", text)
        self.assertEqual([c[0] for c in self.fake.calls].count("douyin.videos.metrics"), 4)

    def test_wechat_reads_once_after_a_day_for_marked_ones(self):
        self.list("[公众号 账号]\ngh_a 甲 [重点]\ngh_b 乙\n[公众号 关键词]\n咖啡\n")
        self.fake.post("公众号", "v", T0 - HOUR, words=["咖啡"], type="video")
        self.go()
        self.fake.post("公众号", "1", T0 + 20 * HOUR, account="gh_a", type="article")
        self.fake.post("公众号", "2", T0 + 20 * HOUR, account="gh_b", type="article")
        self.later()
        self.assertIn("「甲」 有新的《帖子1》", self.go())
        self.assertNotIn("wechat_mp.articles.metrics", [c[0] for c in self.fake.calls])
        self.later()
        self.fake.posts["公众号", "1"]["views"] = 100001
        self.assertIn("发出 28 小时｜赞 10 阅读 10 万+", self.part(self.go(), "重点文章的阅读数"))
        self.later()
        self.go()
        self.assertEqual([c[0] for c in self.fake.calls].count("wechat_mp.articles.metrics"), 1)
        self.assertEqual(self.sql("select count(*) from posts where id='v'"), [(0,)])

    def test_real_order_of_a_search(self):
        """真实的先后：同页里会乱，还夹着四天前的。冷门词第二页就接上；热门词翻满了，写清连着看到哪一刻。"""
        self.fake.page = 20
        self.list("[小红书 关键词]\n热门词\n冷门词\n")
        self.go()
        self.later()
        for word, ages in REAL.items():
            for rank, age in enumerate(ages + [6000]):  # 后面还有
                self.fake.post("小红书", f"{word}{rank}", self.fake.now - age * 60, words=[word], rank=rank)
        text = self.go()
        self.assertIn("「冷门词」：看了 40 条，接上了上次（12-20 08:00）", text)
        self.assertEqual(self.part(text, "新发").count("[帖子冷门词"), sum(age < 1440 for age in REAL["冷门词"]))
        self.assertIn("「热门词」：翻满 3 页，还没接上上次（12-20 08:00），只连着看到 12-21 00:24。要接上大约得翻 11 页", text)
        self.assertIn("有 1 个没查完", text)
        self.assertNotIn("补录", text)
        self.assertEqual(self.sql("select line from objects order by obj"), [(T0 + DAY,), (T0,)])

    def test_pages_run_out_past_the_last_check(self):
        """看过了上次查完的时刻、但多看的两小时没看完：写清差的是哪一段，不写成“没接上”又看到更早。"""
        self.fake.page = 5
        self.list("[设置]\n关键词最多翻几页 = 1\n[微博 关键词]\n热门词\n")
        self.go()
        self.later(8)
        for i in range(30):
            self.fake.post("微博", f"{5379589727846880 + i}", self.fake.now - i * 255 * 60, words=["热门词"])
        text = self.go()
        self.assertIn("翻满 1 页，看到 12-20 07:30。", text)
        self.assertIn("之前的 2 小时也要看一遍，这段还没看完", text)
        self.assertNotIn("还没接上", text)

    def test_douyin_words_are_asked_twice(self):
        """近一天和近一周给的不完全一样：两遍都查，去重；第一次只看一页。"""
        self.fake.page = 7
        for i in range(15):
            self.fake.post("抖音", f"{70000000000000000 + i}", T0 - (18 + i * 5) * HOUR, words=["茶"])
        self.list("[抖音 关键词]\n茶\n")
        self.assertIn("最多花 $0.02，", self.go(command="plan"))
        self.go()
        self.later()
        self.fake.post("抖音", "7722373695486533626", T0 + 6 * HOUR, words=["茶"])
        self.fake.post("抖音", "7722335147533964794", T0 + 3 * HOUR, words=["茶"], only_day=True)
        self.assertIn("一般花 $0.04，最多花 $0.08", self.go(command="plan"))
        text = self.go()
        self.assertEqual([c[1]["published_within"] for c in self.fake.calls], ["week", "day", "week"])
        self.assertEqual(self.part(text, "新发").count("- "), 2)
        self.assertIn("看了 8 条，接上了上次", text)
        for post in self.fake.posts.values():
            post["at"] = max(post["at"], self.fake.now - HOUR)
        self.later()
        self.assertIn("搜索给的 16 条都看了", self.go())

    def test_whose_account_it_is(self):
        """拿真实的搜索结果认“喜茶”：公众号排第一的不叫这个名字，要人选；小红书同名的里只有第一个有认证，认它。"""
        self.fake.accounts = {where: [{"id": i, "name": n, "verified": v, "username": "x" + i, "ext": {"owner_name": o}, "url": f"https://e.com/{i}"} for i, n, v, o in rows]
                              for where, rows in FOUND.items()}
        self.list("[公众号 账号]\n喜茶\n[小红书 账号]\n喜茶\n")
        text = self.go()
        self.assertIn("名单里有 1 行还没对上", text)
        self.assertIn("最省事：把名单里这一行换成这个号任意一篇文章的链接", text)
        self.assertRegex(text, r"编号:gh_a heytea喜茶｜【有认证】｜主体 甲公司.*\n    编号:gh_b 喜茶｜【有认证】｜主体 乙公司.*\n    编号:gh_c")
        self.assertIn("编号:gh_d 喜茶采购助手｜没认证", text)
        one = FOUND["小红书"][0][0]
        told = f"喜茶｜【有认证】｜小红书号 x{one}｜https://e.com/{one}"
        self.assertLess(text.index("看一眼认没认错"), text.index("## 名单里还没对上的"))
        self.assertIn(f"- 小红书「喜茶」→ {told}", text)
        self.assertIn(f"盯的是：【有认证】｜小红书号 x{one}", text)
        self.assertEqual([c[1] for c in self.fake.calls if "list" in c[0]], [{"id": one}])
        # 挑好以后整行贴回名单
        line = re.search(r"编号:gh_a .*", text)[0]
        self.list(f"[公众号 账号]\n{line} [重点]\n[小红书 账号]\n喜茶\n")
        self.later()
        text = self.go()
        self.assertIn("公众号 · 账号「heytea喜茶」：", text)
        self.assertIn("盯的是：【有认证】｜主体 甲公司", text)
        self.assertNotIn("认没认错", text)
        self.assertEqual(sum("search" in c[0] for c in self.fake.calls), 2)
        # 小红书去掉第一名的认证、或者又多一个有认证的同名号，都不自动选
        for change in ((0, False), (6, True)):
            self.fake.accounts["小红书"][change[0]]["verified"] = change[1]
            self.list("[小红书 账号]\n喜茶\n")
            self.later()
            with contextlib.closing(sqlite3.connect(self.dir / "data" / "monitor.db")) as db:
                db.execute("delete from names")
                db.commit()
            self.assertIn("拿不准是哪个", self.go())
            self.fake.accounts["小红书"][0]["verified"] = True

    def test_names_and_links(self):
        """对不上就让人选，不每天重复花钱问；只有它叫这个名字才认；从文章链接认出的号存下来。"""
        self.fake.accounts = [{"id": "gh_1", "name": "咖啡说"}, {"id": "gh_2", "name": "咖啡说"}, {"id": "gh_3", "name": "咖啡说说"}]
        self.fake.post("公众号", "9", T0 - HOUR, account="gh_9", short="https://mp.weixin.qq.com/s/abc")
        self.list("[公众号 账号]\n咖啡说\n咖啡说说\nhttps://mp.weixin.qq.com/s/abc\n没有的号\n")
        text = self.go()
        self.assertIn("搜到 3 个号，拿不准是哪个", text)
        self.assertIn("没搜到这个名字，换成这个号任意一篇文章的链接试试", text)
        self.assertIn("「咖啡说说」→ 咖啡说说", text)
        self.later()
        before = len(self.fake.calls)
        self.go()
        self.assertEqual(sorted(c[1]["id"] for c in self.fake.calls[before:]), ["gh_3", "gh_9"])
        self.list("[公众号 账号]\n咖啡说\n")
        before = self.fake.charged
        self.go("--again")  # 再问一次就一次，不会一直问下去
        self.assertEqual(self.fake.charged - before, Decimal("0.02"))

    def test_same_post_from_two_endpoints(self):
        """两个接口给的标题写法不同，不算改标题；标了重点的小红书笔记，没有链接的补一次。"""
        self.list("[小红书 关键词]\n咖啡\n[小红书 账号]\n" + "a" * 24 + " [重点]\n")
        self.go()
        for pid, words in (("x", ["咖啡"]), ("y", [])):
            self.fake.post("小红书", pid, T0 + HOUR, title=f"完整标题 {pid}", words=words, account="a" * 24)
        item = self.fake.item
        self.fake.item = lambda endpoint, p: {**item(endpoint, p), **({"title": "卡片上的短标题"} if "search" in endpoint else {})}
        for _ in range(2):
            self.later()
            text = self.go()
            self.assertNotIn("改了标题", text)
        self.assertEqual([c[1]["id"] for c in self.fake.calls if c[0] == "xiaohongshu.notes.get"], ["y"])
        self.assertIn("/item/y?xsec_token", dict(self.sql("select id, url from posts"))["y"])

    def test_list_mistakes_are_told_by_line(self):
        for text, said in (("咖啡", "第 1 行前面少了一行"), ("[小红薯 关键词]\n咖啡", "第 1 行看不懂"), ("[设置]\n每次最多花 = 一块", "第 2 行，每次最多花 要填数字"),
                           ("[设置]\n上限 = 1", "第 2 行没有这个设置：上限"), ("[小红书 关键词]\n# 咖啡", "还没有要盯的对象")):
            self.list(text)
            with self.assertRaises(SystemExit) as stop:
                self.go()
            self.assertIn(said, str(stop.exception))
        (self.dir / "watchlist.txt").write_bytes("\r\n[小红书 关键词]\r\n咖啡\r\n".encode("gb18030"))
        self.assertIn("「咖啡」", self.go())


NEW = {  # 平台: (英文, 账号编号, 作品编号)
    "视频号": ("WeChat Channels", "v2_0600002310abc@finder", "14571826329523853431"), "B站": ("Bilibili", "1943556735", "BV1G4SszvEdV"),
    "快手": ("Kuaishou", "917792206", "3xetiuuzk4qb3km"), "微博": ("Weibo", "5652018762", "5379589727846880"),
    "TikTok": ("TikTok", "starbucks", "7722653498218695950"), "Instagram": ("Instagram", "starbucks", "DhTGp7rt5-5"),
    "YouTube": ("YouTube", "starbucks", "ZoJOSmHYyTk"), "X": ("X", "starbucks", "1888733671663993010")}


class Platforms(Case):
    def watch(self, platform, english):
        """一个平台能盯的都写上，返回名单和能盯几种。"""
        name, account, work = NEW[platform]
        heads = (("[{} keywords]", "[{} accounts]", "[{} posts]") if english else ("[{} 关键词]", "[{} 账号]", "[{} 作品]"))
        lines = [(h.format(name if english else platform), v) for h, v, on in zip(heads, ("latte", account, work), ("搜索" in monitor.PLATFORMS[platform], 1, 1)) if on]
        return "\n".join(f"{h}\n{v}" for h, v in lines) + "\n", len(lines)

    def test_each_platform_both_languages(self):
        """真实返回的样子：第一天当起点，第二天新发的各报一次，数字从多少到多少；英文名单出来的全是英文，换语言不丢历史。"""
        for platform, (name, account, work) in NEW.items():
            with self.subTest(platform):
                self.tearDown()
                self.setUp()
                self.fake.post(platform, work, T0 - 2 * DAY, account="someone", title="old post", likes=lambda t: 1000 if t < T0 + HOUR else 1500)
                self.fake.post(platform, "old1", T0 - 3 * HOUR, words=["latte"], account=account, title="before")
                text, ways = self.watch(platform, True)
                self.list(text)
                first = self.go()
                self.assertIn("First check:", first)
                self.assertNotIn("**New**", first)
                self.later()
                self.fake.post(platform, "new1", self.fake.now - HOUR, words=["latte"], account=account, title="fresh post")
                second = self.go()
                self.assertEqual(self.part(second, "New").count("fresh post"), 1, second)
                self.assertEqual(self.part(second, "New").count("\n"), 1)
                self.assertIn("likes 1,000 → 1,500", self.part(second, "Posts you follow"))
                self.assertNotIn("Not finished", second)
                self.assertNotRegex((first + second).replace("号", ""), r"[\u4e00-\u9fff，。：（）《》｜、]")
                self.assertEqual(len(self.sql("select * from objects")), ways)
                self.later()
                self.fake.post(platform, "new2", self.fake.now - HOUR, words=["latte"], account=account, title="第三天的")
                self.list(self.watch(platform, False)[0])
                third = self.go()
                self.assertEqual((third.count("fresh post"), self.part(third, "新发").count("第三天的")), (0, 1), third)
                self.assertEqual(len(self.sql("select * from objects")), ways)
                self.honest() if platform != "视频号" else None  # 搜视频号的编号每次不同，库里用的是自己算的

    def test_youtube_videos_and_shorts(self):
        """视频和 Shorts 是两个列表，每次都看；只发 Shorts 的频道也查得全；频道编号和 @账号名都认。"""
        self.list("[YouTube accounts]\n@Starbucks\nhttps://www.youtube.com/channel/UCj4nCgtjKJppK_IZeY8TUJg\n")
        for i in range(7):
            self.fake.post("YouTube", f"s{i}", T0 - i * DAY, account="starbucks", short_video=True)
        self.assertIn("read the latest 3, the starting point", self.go())
        self.assertEqual({c[1].get("username") or c[1].get("id") for c in self.fake.calls}, {"starbucks", "UCj4nCgtjKJppK_IZeY8TUJg"})
        self.later()
        self.fake.post("YouTube", "v1", T0 + HOUR, account="starbucks")
        self.fake.post("YouTube", "s9", T0 + HOUR, account="starbucks", short_video=True)
        text = self.go()
        self.assertEqual([self.part(text, "New").count(f"帖子{i}]") for i in ("v1", "s9")], [1, 1])
        self.assertIn("complete", text)
        self.assertNotIn("Not finished", text)

    def test_youtube_list_without_times(self):
        """2026-12-24 真遇到的：频道视频列表有时整页不给发布时间。看上下是谁：在见过的上面是新发，在老的下面是早就有的。"""
        self.fake.page = 6
        self.list("[YouTube accounts]\n@ndtv\n")
        for i in range(20):
            self.fake.post("YouTube", f"o{i}", T0 - (i + 1) * 3 * HOUR, account="ndtv", dated=i > 2)
        self.go()
        self.later()
        for i in range(3):
            self.fake.post("YouTube", f"n{i}", T0 + (i + 1) * HOUR, account="ndtv", dated=False)
        for i in range(9, 13):
            self.fake.posts["YouTube", f"o{i}"]["dated"] = False  # 第一次没翻到的老视频，这次也没给时间
        text = self.go()
        self.assertEqual(sorted(re.findall(r"帖子(\w+)\]", self.part(text, "New"))), ["n0", "n1", "n2"], text)
        self.assertNotIn("No publish time", text)
        self.assertNotIn("Found late", text)
        self.later()
        for post in self.fake.posts.values():
            post["dated"] = True
        self.assertIn("No change", self.go())

    def test_youtube_premiere(self):
        """2026-12-24 真遇到的：预告时就在列表里、没有时间，公开后才给。公开了报一次，不当成早就有的。"""
        self.list("[YouTube accounts]\n@ndtv\n")
        self.fake.post("YouTube", "WRu4VYG3TGQ", T0, account="ndtv", dated=False, title="premiere")
        self.fake.post("YouTube", "old", T0 - HOUR, account="ndtv", title="no time at first", dated=False)
        self.fake.post("YouTube", "older", T0 - 2 * HOUR, account="ndtv")
        self.assertNotIn("No publish time", self.go())
        self.later()
        for pid in ("WRu4VYG3TGQ", "old"):
            self.fake.posts["YouTube", pid]["dated"] = True
        self.fake.posts["YouTube", "WRu4VYG3TGQ"]["at"] = T0 + HOUR
        self.assertEqual(re.findall(r"\[(.*?)\]\(", self.part(self.go(), "New")), ["premiere"])
        self.later()
        self.assertIn("No change", self.go())

    def test_numbers_that_do_not_compare(self):
        """2026-12-24 真遇到的：TikTok 同一条的分享数几分钟里 4,233 和 5,802 轮着给；YouTube 藏起来的赞数给的是 0。"""
        self.fake.post("TikTok", "7722545448229031181", T0 - HOUR, account="starbucks", shares=4233)
        self.fake.post("YouTube", "ZoJOSmHYyTk", T0 - HOUR, account="starbucks", likes=0)
        self.list("[TikTok posts]\n7722545448229031181\n[YouTube posts]\nZoJOSmHYyTk\n[settings]\ngrowing fast from percent = 1\n")
        text = self.go()
        self.assertIn("4,233 shares", text)
        self.assertNotIn("0 likes,", text.replace("10 likes,", ""))
        self.later()
        self.fake.posts["TikTok", "7722545448229031181"]["shares"] = 9000
        self.assertNotIn("shares", self.go())

    def test_weibo_emoji_is_not_an_edit(self):
        """2026-12-24 真遇到的：同一条微博，前一次带 [亲亲]，后一次没带。改了字的照样报。"""
        self.list("[微博 账号]\n5652018762\n")
        self.fake.post("微博", "1", T0 - HOUR, account="5652018762", title="明天周五[亲亲]")
        self.fake.post("微博", "2", T0 - HOUR, account="5652018762", title="明天周六[亲亲]")
        self.go()
        self.later()
        self.fake.posts["微博", "1"]["title"], self.fake.posts["微博", "2"]["title"] = "明天周五", "明天周日"
        self.assertEqual(self.part(self.go(), "改了标题").count("- "), 1)

    def test_what_is_not_an_edit(self):
        """2026-12-24 真遇到的：X 的链接这次是短的、下次是展开的；YouTube 频道列表给的标题两次不同，视频页的没变。"""
        self.list("[X accounts]\n@Reuters\n[YouTube accounts]\n@CNN\n")
        self.fake.post("X", "1", T0 - HOUR, account="reuters", title="WIN a card https://t.co/Y5LrzhaiCa today")
        self.fake.post("X", "2", T0 - HOUR, account="reuters", title="Ministers stay https://t.co/Y5LrzhaiCa")
        self.fake.post("YouTube", "EkySJvVHlIw", T0 - HOUR, account="cnn", title="Former Olympian moves to sue")
        self.go()
        self.later()
        self.fake.posts["X", "1"]["title"] = "WIN a card https://www.royaldraw.com/" + "WIN-a-50-eGift-Card-" * 12 + " today"
        self.fake.posts["X", "2"]["title"] = "Ministers go https://t.co/Y5LrzhaiCa"
        self.fake.posts["YouTube", "EkySJvVHlIw"]["title"] = "Former Olympian fights back"
        text = self.go()
        self.assertEqual(self.part(text, "Title changed").count("- "), 1, text)
        self.assertIn("was “Ministers stay", text)

    def test_views_weigh_less(self):
        """100 次播放抵 1 个赞：播放 101 → 276 不算涨得快，排先看也不会被播放数带跑。"""
        self.list("[X accounts]\n@Reuters\n")
        for i, (likes, views) in enumerate((((0, 0), (101, 276)), ((50, 200), (9000, 15000)), ((5, 5), (20000, 60000)))):
            self.fake.post("X", str(i), T0 - HOUR, account="reuters", title=f"post {i}", likes=lambda t, p=likes: p[t > T0 + HOUR], views=views[0])
        self.go()
        self.later()
        for i, views in enumerate((276, 15000, 60000)):
            self.fake.posts["X", str(i)]["views"] = views
        text = self.go()
        self.assertEqual(set(re.findall(r"post (\d)\]", self.part(text, "Growing fast"))), {"1", "2"})
        self.assertIn("“post 2” views 20,000 → 60,000", text)

    def test_a_list_that_lags(self):
        """2026-12-24 真遇到的：X、Instagram 的账号列表有时一个多小时都是同一份，再一下跳到新的。
        同一份不说“没有变化”，新帖出来照样报新发；隔得近的两次不拿来说涨得快；单独盯的作品用单查的数，照报。"""
        for platform, name in (("X", "2136046477520543977"), ("Instagram", "DhVGIPth8gw")):
            with self.subTest(platform):
                self.tearDown()
                self.setUp()
                self.list(f"[{platform} accounts]\n@cnn\n[{platform} posts]\n{name}\n")
                self.fake.post(platform, name, T0 - HOUR, account="cnn", title="followed", likes=lambda t: 100 if t < T0 + 1800 else 900)
                self.fake.post(platform, "p2", T0 - 2 * HOUR, account="cnn", title="in the list", likes=300)
                self.go()
                self.later(1)
                text = self.go("--again")
                self.assertIn("likes 100 → 900 in 1 hour", self.part(text, "Growing fast"))
                self.fake.posts[platform, "p2"]["likes"] = 3000
                self.later(1)
                text = self.go("--again")
                self.assertNotIn("in the list](", self.part(text, "Growing fast"))  # 离哪次都不到 3 小时
                self.later(1)
                text = self.go("--again")  # 和上一次一模一样
                self.assertIn("gave the same copy of the list as last time", text)
                self.assertNotIn("every account read in full", text)
                self.fake.post(platform, "p3", self.fake.now - HOUR / 2, account="cnn", title="came with the next copy")
                self.later(6)
                text = self.go()
                self.assertIn("came with the next copy", self.part(text, "New"))
                self.assertIn("complete", text)
                self.assertIn("can be an hour or two behind", text)

    def test_a_quiet_account_is_not_a_lagging_list(self):
        """没人看的老号，数字本来就不动：照写没有变化。"""
        self.list("[Instagram accounts]\n@quiet\n")
        self.fake.post("Instagram", "a", T0 - 9 * DAY, account="quiet", likes=80)
        self.fake.post("Instagram", "b", T0 - DAY, account="quiet", likes=3)
        self.go()
        self.later()
        self.assertIn("No change", self.go())

    def test_instagram_grid_is_not_in_order(self):
        """主页的格子可以自己排：一页里还有新的就接着翻，不会看到一条老的就停。"""
        self.list("[Instagram accounts]\nstarbucks\n")
        for i in range(9):
            self.fake.post("Instagram", f"o{i}", T0 - (i + 3) * DAY, account="starbucks", rank=i + 10)
        self.go()
        for i, rank in enumerate((1, 3, 11)):
            self.fake.post("Instagram", f"n{i}", T0 + (i + 1) * HOUR, account="starbucks", rank=rank)
        self.fake.post("Instagram", "moved", T0 - 40 * DAY, account="starbucks", rank=2)
        self.later()
        text = self.part(self.go(), "New")
        self.assertEqual([text.count(f"帖子n{i}]") for i in range(3)], [1, 1, 1])
        self.assertNotIn("moved", text)

    def test_left_out_every_time(self):
        """平台有一条本来就给不全：第一次不算查全；连着少就往前走，写明少了，不说“查全”，也不说“没有变化”。"""
        self.list("[快手 账号]\n917792206\n")
        for i in range(3):
            self.fake.post("快手", f"3xaaaaaaaaaa{i}", T0 - (i + 1) * DAY, account="917792206")
        for day in range(3):
            self.fake.drop = 9
            text = self.go()
            if day:
                self.assertIn("平台这次少给了 1 条，上次也是，看不出是哪条", text)
                self.assertNotRegex(text, "查全|没查完的|[*，]没有变化")
            else:
                self.assertIn("有 1 个没查完", text)
            self.later()
        self.assertEqual(self.sql("select line from objects")[0][0], T0 + DAY)  # 第三趟推进到第二趟开始的时候

    def test_left_out_twice_then_given(self):
        """接连两次少给的是新发的那条：第三次给了，照样报出来，不会被进度越过去。"""
        self.list("[快手 账号]\n917792206\n")
        self.fake.page = 20
        for i in range(12):
            self.fake.post("快手", f"3xaaaaaaaaa{i:02}", T0 - (i + 1) * DAY, account="917792206")
        self.go()
        self.fake.post("快手", "3xbbbbbbbbbb", T0 + HOUR, account="917792206", rank=10 ** 6)  # 排在最后，少给的就是它
        for day in range(2):
            self.later(30)
            self.fake.drop = 1
            self.assertNotIn("3xbbbbbbbbbb", self.go())
        self.later(30)
        self.assertIn("帖子3xbbbbbbbbbb]", self.go())

    def test_one_more_try_at_the_end(self):
        """有一个词平台一时没给，这一趟最后再试一轮；没给的不收钱。"""
        self.list("[X keywords]\nlatte\n[TikTok accounts]\nstarbucks\n")
        self.fake.post("X", "1", T0 - HOUR, words=["latte"])
        self.fake.post("TikTok", "2", T0 - HOUR, account="starbucks")
        tries = []
        self.fake.fault = lambda url: (tries.append(1), "refused" if len(tries) <= 2 else None)[1] if "/x/" in url else None
        text = self.go()
        self.assertNotIn("Not finished", text)
        self.assertEqual(self.fake.charged, Decimal("0.004"))

    def test_lines_people_paste(self):
        for platform, mode, line, ref in (
                ("TikTok", "账号", "@Duo.lingo", "duo.lingo"), ("TikTok", "账号", "https://www.tiktok.com/@starbucks?lang=en", "starbucks"),
                ("TikTok", "作品", "https://www.tiktok.com/@starbucks/video/7722653498218695950?x=1", "7722653498218695950"),
                ("Instagram", "账号", "https://www.instagram.com/Starbucks/?hl=en", "starbucks"), ("Instagram", "账号", "https://www.instagram.com/p/DhTGp7rt5-5/", None),
                ("Instagram", "作品", "https://www.instagram.com/starbucks/reel/DhTGp7rt5-5/", "DhTGp7rt5-5"),
                ("YouTube", "账号", "https://www.youtube.com/@Starbucks/videos", "starbucks"), ("YouTube", "账号", "UCj4nCgtjKJppK_IZeY8TUJg", "UCj4nCgtjKJppK_IZeY8TUJg"),
                ("YouTube", "作品", "https://youtu.be/ZoJOSmHYyTk?si=abc", "ZoJOSmHYyTk"), ("YouTube", "作品", "https://www.youtube.com/watch?app=desktop&v=ZoJOSmHYyTk", "ZoJOSmHYyTk"),
                ("YouTube", "作品", "https://www.youtube.com/shorts/HSNdGUPuH3Y", "HSNdGUPuH3Y"), ("YouTube", "作品", "-EAPBopvqrw", "-EAPBopvqrw"),
                ("X", "账号", "https://x.com/Starbucks", "starbucks"), ("X", "账号", "https://twitter.com/Starbucks?s=20", "starbucks"),
                ("X", "账号", "https://x.com/Starbucks/status/1888733671663993010", None), ("X", "作品", "https://x.com/Starbucks/status/1888733671663993010?s=20", "1888733671663993010"),
                ("B站", "账号", "https://space.bilibili.com/1943556735?spm=1", "1943556735"), ("B站", "作品", "【标题】 https://www.bilibili.com/video/BV1G4SszvEdV/?a=1", "BV1G4SszvEdV"),
                ("B站", "作品", "https://b23.tv/abc123", None), ("快手", "作品", "https://www.kuaishou.com/short-video/3xetiuuzk4qb3km?a=1", "3xetiuuzk4qb3km"),
                ("微博", "账号", "https://weibo.com/u/5652018762", "5652018762"), ("微博", "作品", "https://m.weibo.cn/detail/5379589727846880", "5379589727846880"),
                ("微博", "作品", "https://weibo.com/5652018762/RxouwwVkA", None), ("视频号", "作品", "https://weixin.qq.com/sph/AbCd", None)):
            with self.subTest(line):
                self.list("[TikTok accounts]\nstarbucks\n")
                one = monitor.Monitor(self.dir / "watchlist.txt")
                self.assertEqual(one.resolve(platform, mode, line)[0], ref)
                one.close()

    def test_lines_that_need_another_link(self):
        """换不了编号的，不花钱，说清要贴什么。"""
        self.list("[TikTok accounts]\nStarbucks Coffee\nhttps://vm.tiktok.com/ZM123/\n[Weibo accounts]\nhttps://weibo.com/starbucks\n")
        text = self.go()
        self.assertEqual(text[text.index("# Competitor watch"):].count("use the @handle or the profile link instead"), 2)
        self.assertIn("use the profile link (weibo.com/u/number) instead", text)
        self.assertEqual(self.fake.charged, 0)

    def test_what_a_platform_cannot_do(self):
        for heading, said in (("[Instagram keywords]", "not by keyword"), ("[YouTube 关键词]", "不能盯关键词"), ("[快手 关键词]", "不能盯关键词"), ("[Facebook accounts]", "Platforms: "),
                              ("[settings]\nmax pages = 3", "max keyword pages")):
            self.list(f"{heading}\nlatte\n")
            with self.assertRaises(SystemExit) as stop:
                self.go()
            self.assertIn(said, str(stop.exception))

    def test_settings_in_english_and_for_one_platform(self):
        self.list("[Settings]\nMax per run = 0.3\nmax keyword pages = 2\nX max keyword pages = 4\npriority words = new drink, sale\n[X keywords]\nlatte\n[TikTok keywords]\nlatte [priority]\n")
        settings, rows = monitor.read_list(self.dir / "watchlist.txt")
        self.assertEqual((settings["每次最多花"], settings["重点词"], [r[3] for r in rows]), (0.3, ["new drink", "sale"], [False, True]))
        self.assertEqual([monitor.has("new", t) for t in ("New drink", "news", "it's new!", "renew")], [True, False, True, False])
        self.list("[设置]\n微博 关键词最多翻几页 = 30\n[微博 关键词]\n咖啡\n[X 关键词]\n咖啡\n")
        one = monitor.Monitor(self.dir / "watchlist.txt")
        self.assertEqual((one.limit("微博", "关键词"), one.limit("X", "关键词"), one.limit("TikTok", "关键词")), (30, 3, 4))
        one.close()

    def test_slack_and_discord(self):
        """两家的写法不一样：链接、粗体、转义、长度；推不出去下次只补推，不重新花钱。"""
        self.list("[TikTok accounts]\nstarbucks\n[settings]\npriority words = deal\n")
        self.fake.post("TikTok", "0", T0 - HOUR, account="starbucks")
        self.go()
        self.later()
        for i in range(25):
            self.fake.post("TikTok", f"n{i}", self.fake.now - 60 * (i + 1), account="starbucks", title=f"deal {i} R&D <!channel> **x** " + "long " * 12, likes=i)
        os.environ.update(SLACK_WEBHOOK="https://hooks.slack.example/T/B/x", DISCORD_WEBHOOK="https://discord.example/api/webhooks/1/x")
        self.fake.hook_fault = True
        self.assertIn("Could not post to Slack", self.go())
        charged, self.fake.hook_fault = self.fake.charged, None
        self.go(command="push")
        self.assertEqual((self.fake.charged, len(self.fake.pushed)), (charged, 2))
        slack, discord = (body for _, body in self.fake.pushed)
        self.assertRegex(slack["text"], r"\A\*Competitor watch Dec 21 08:00\*\n\*Look at first: ")
        self.assertRegex(slack["text"], r"<https://example.com/n24\|deal 24 R&amp;D ＜!channel＞ ")
        self.assertNotRegex(slack["text"], r"\*\*|<!|\]\(")
        self.assertRegex(discord["embeds"][0]["description"], r"\[deal 24 R&D [^\]]*\]\(https://example.com/n24\)")
        self.assertEqual((discord["embeds"][0]["title"], discord["allowed_mentions"]), ("Competitor watch Dec 21 08:00", {"parse": []}))
        for text in (slack["text"], discord["embeds"][0]["description"]):
            self.assertIn("more in the saved report", text)
            self.assertIn("This run cost", text)
        self.fake.answer_http = lambda *a: (404, b"no_service")
        self.fake.http = lambda url, headers=None, data=None, timeout=0: (404, b"no_service")
        db = sqlite3.connect(self.dir / "data" / "monitor.db")
        db.execute("update pushes set state='等'")
        db.commit()
        db.close()
        monitor.http = self.fake.http
        self.assertIn("404 no_service", self.go(command="push"))


class Money(Case):
    def test_caps(self):
        for i in range(30):
            self.fake.post("小红书", f"p{i}", T0 - i, words=["咖啡", "拿铁"])
        self.list("[小红书 关键词]\n咖啡\n拿铁\n茶\n[设置]\n每次最多花 = 0.05\n")
        text = self.go()
        self.assertIn("到了你设的“每次最多花”$0.05", text)
        self.assertEqual((self.fake.charged, self.code), (Decimal("0.04"), 1))
        self.assertEqual(text.count("：停在它前面了"), 1)
        self.assertRegex(text, r"\d\d:\d\d:\d\d 小红书 · 关键词「咖啡」：看了最新的 3 条，当起点｜\$0.02\n")  # 查完一个说一声
        self.list("[小红书 关键词]\n咖啡\n拿铁\n[设置]\n每月最多花 = 0.07\n")
        self.later()
        self.assertIn("到了你设的“每月最多花”$0.07", self.go())
        self.assertEqual(self.fake.charged, Decimal("0.06"))
        self.fake.now += 20 * DAY  # 下个月重新算
        self.go()
        self.assertGreater(self.fake.charged, Decimal("0.06"))

    def test_bad_key_no_balance_offline(self):
        self.list("[小红书 关键词]\n咖啡\n")
        os.environ["DATAXAPI_API_KEY"] = "wrong"
        self.assertIn("Key 不对，或者已经停用、过期", self.go())
        os.environ["DATAXAPI_API_KEY"] = "dx_test"
        self.fake.balance = Decimal("0.01")
        text = self.go()
        self.assertIn("余额不够了。充值后再跑一次，查完的不重查：https://dataxapi.com/top-up", text)
        self.assertIn("这次没查成", text)
        self.fake.fault = lambda url: "lost"
        self.assertIn("连不上 DataXAPI", self.go())
        del os.environ["DATAXAPI_API_KEY"]
        with self.assertRaises(SystemExit) as stop:
            self.go()
        self.assertIn("还没设 Key", str(stop.exception))
        self.assertEqual(self.fake.charged, 0)
        (self.dir / "login.json").write_text('{"api_key": "dx_test"}', encoding="utf-8")  # npx dataxapi login 存的
        os.environ.pop("DATAXAPI_API_KEY", None)
        self.fake.fault, self.fake.balance = None, Decimal(1)
        self.go()
        self.assertGreater(self.fake.charged, 0)

    def test_answer_never_came_then_fetched_with_the_same_number(self):
        self.fake.post("小红书", "a", T0 - HOUR, words=["咖啡"])
        self.list("[小红书 关键词]\n咖啡\n")
        self.fake.fault = lambda url: "cut" if "search" in url else None
        text = self.go()
        self.assertIn("另有 1 次没等到回答，最多 $0.02", text)
        self.assertEqual(self.fake.charged, Decimal("0.02"))
        self.fake.fault = None
        self.later(2)
        self.assertIn("最多花 $0.04", self.go(command="plan"))
        self.assertIn("这次花了 $0.04。", self.go())  # 上次那 $0.02 取回来不再收，再从最新一条看一遍
        self.assertEqual(self.fake.charged, Decimal("0.04"))

    def test_second_page_lost_and_its_cursor_gone(self):
        """加 --again 重查时第二页断了，两小时后翻页标记已经过期：不再花钱，日报里照样有它。"""
        for i in range(9):
            self.fake.post("小红书", f"p{i}", T0 - HOUR + i, words=["咖啡"])
        self.list("[小红书 关键词]\n咖啡\n")
        self.go()
        self.later(0.1)
        self.fake.fault = lambda url: "lost" if "cursor=" in url else None
        self.go("--again")
        charged, self.fake.fault = self.fake.charged, None
        self.later(2)
        self.assertIn("6 小时内刚查过，没重查", self.go())
        self.assertEqual(self.fake.charged, charged)

    def test_a_run_that_missed_something_does_not_exit_as_done(self):
        """没设推送、只看退出码的定时任务，也要知道没查齐。"""
        self.fake.post("小红书", "a", T0 - HOUR, words=["咖啡"])
        self.list("[小红书 关键词]\n咖啡\n茶\n")
        self.assertEqual((self.go().count("没查完"), self.code), (0, 0))
        self.later()
        self.fake.fault = lambda url: "lost" if "%E8%8C%B6" in url else None  # 茶：一直没等到回答
        self.assertIn("有 1 个没查完", self.go())
        self.assertEqual(self.code, 1)
        self.fake.fault = None
        self.later()
        self.go()
        self.assertEqual(self.code, 0)
        self.later()
        self.list("[小红书 关键词]\n咖啡\n[小红书 作品]\n不是链接\n")
        self.assertIn("还没对上", self.go())
        self.assertEqual(self.code, 1)

    def test_no_second_charge_when_run_twice(self):
        self.fake.post("小红书", "a", T0 - HOUR, words=["咖啡"])
        self.list("[小红书 关键词]\n咖啡\n")
        self.go()
        self.assertIn("刚查过，这次没重查，没花钱", self.go())
        self.assertEqual((self.fake.charged, self.code), (Decimal("0.02"), 0))
        self.later(0.1)
        other = monitor.Monitor(self.dir / "watchlist.txt")
        with self.assertRaises(SystemExit) as stop:  # 定时的和手动的撞在一起，后来的让开
            self.go("--again")
        self.assertIn("另一次运行还没结束", str(stop.exception))
        other.close()
        self.go("--again")
        self.assertEqual(self.fake.charged, Decimal("0.04"))

    def test_push_failure_only_pushes_again(self):
        self.list("[小红书 关键词]\n咖啡\n[设置]\n重点词 = 降价\n")
        self.go()
        for name in ("FEISHU", "WECOM", "DINGTALK"):
            os.environ[name + "_WEBHOOK"] = f"https://hook.example/{name}?x=1"
        os.environ["FEISHU_SECRET"] = os.environ["DINGTALK_SECRET"] = "s"
        for i in range(60):
            self.fake.post("小红书", f"n{i}", T0 + HOUR + i, title=f"降价 <@all> [第{i}条] " + "长" * 40, words=["咖啡"])
        self.fake.page, self.fake.hook_fault = 60, True
        self.later()
        self.assertIn("飞书没推成功", self.go())
        charged, self.fake.hook_fault = self.fake.charged, None
        self.assertIn("没推的都推完了", self.go(command="push"))
        self.assertEqual((self.fake.charged, len(self.fake.pushed)), (charged, 3))
        self.go(command="push")
        self.assertEqual(len(self.fake.pushed), 3)
        (_, card), (_, wecom), (url, ding) = self.fake.pushed
        self.assertTrue(card["sign"] and "&sign=" in url)
        for text in ("\n".join(x["content"] for x in card["card"]["body"]["elements"]), wecom["markdown"]["content"], ding["markdown"]["text"]):
            self.assertIn("同行早报", text)
            self.assertIn("这次花了 $0.02", text)
            self.assertRegex(text, r"还有 \d+ 条，在本地日报里")
            self.assertNotIn("<@", text)

    def test_a_report_that_was_not_posted_is_never_called_posted(self):
        self.list("[小红书 关键词]\n咖啡\n")
        self.assertIn("没有等着推的日报", self.go(command="push"))
        self.assertEqual(self.code, 0)
        os.environ.update(FEISHU_WEBHOOK="https://hook.example/FEISHU?x=1", WECOM_WEBHOOK="https://hook.example/WECOM?x=1")
        self.fake.hook_fault = True
        self.go()
        self.assertEqual(self.code, 1)
        self.fake.hook_fault = None
        del os.environ["WECOM_WEBHOOK"]
        text = self.go(command="push")  # 一个推成，一个没有地址
        self.assertIn("企业微信没推成功：没有找到群机器人地址 WECOM_WEBHOOK。日报在 data/reports/2026-12-20_0800.md", text)
        self.assertIn("推成了 1 条，1 条没推成", text)
        self.assertEqual((self.code, len(self.fake.pushed)), (1, 1))
        self.assertIn("推成了 0 条，1 条没推成", self.go(command="push"))
        os.environ["WECOM_WEBHOOK"] = "https://hook.example/WECOM?x=1"  # 地址填回来，补推得上，推过的不再推
        self.assertIn("没推的都推完了，共 1 条", self.go(command="push"))
        self.assertEqual((self.code, len(self.fake.pushed)), (0, 2))
        self.assertIn("没有等着推的日报", self.go(command="push"))
        self.fake.hook_fault = True
        self.later()
        self.go()
        self.fake.hook_fault = None
        self.later(73)
        text = self.go(command="push")
        self.assertEqual(text.count("过了三天，不再推。它在 data/reports/2026-12-21_0800.md"), 2)
        self.assertEqual((self.code, len(self.fake.pushed)), (1, 2))
        self.assertIn("没有等着推的日报", self.go(command="push"))  # 说过一次就不再说
        self.assertEqual(self.code, 0)
        self.assertTrue((self.dir / "data/reports/2026-12-21_0800.md").exists())

    def test_the_command_to_post_again_can_be_copied_as_it_is(self):
        """名单在别处、路径带空格，照抄提示里的命令也补推得上，只推一次。"""
        self.dir = self.dir / "我的 名单"
        self.dir.mkdir()
        self.list("[小红书 关键词]\n咖啡\n")
        os.environ["FEISHU_WEBHOOK"] = "https://hook.example/FEISHU?x=1"
        self.fake.hook_fault = True
        said = self.go().split("现在就想补推：")[1].splitlines()[0]
        words = shlex.split(said)
        self.assertEqual(words, ["python3", sys.argv[0], "push", "--list", str(self.dir / "watchlist.txt")])
        hook = os.environ.pop("FEISHU_WEBHOOK")
        self.assertIn("再运行这一条就会补推：" + said, self.go(command="push"))
        os.environ["FEISHU_WEBHOOK"], self.fake.hook_fault = hook, None
        self.later(71.9)
        for posted in ("没推的都推完了，共 1 条", "没有等着推的日报"):
            with contextlib.redirect_stdout(io.StringIO()) as out:
                self.assertEqual(monitor.main(words[2:]), 0)
            self.assertIn(posted, out.getvalue())
        self.assertEqual(len(self.fake.pushed), 1)
        self.assertEqual(shlex.split(monitor.push_by_hand(None)), ["python3", sys.argv[0], "push"])  # 没给名单就不写

    def test_an_answer_cut_short_costs_what_it_says(self):
        """内容缺了但写着扣多少，按写着的记；连扣多少都没写，才按上限记。"""
        whole = monitor.http
        for says, cost in (("0.01", "0.01"), (None, "0.02"), ("NaN", "0.02")):
            def cut(url, *args, **more):
                status, raw = whole(url, *args, **more)
                body = json.loads(raw)
                if "page" in body:
                    del body["page"]
                    body["meta"]["billing"] = {"amount": says} if says else {}
                return status, json.dumps(body).encode()
            with self.subTest(says=says), tempfile.TemporaryDirectory() as folder:
                self.dir, monitor.http = Path(folder), cut
                self.list("[小红书 关键词]\n咖啡\n")
                self.assertIn(f"这次花了 ${cost}。", self.go())
                self.assertEqual(self.sql("select state, charged, reserve from calls"), [("failed", cost, "0.02")])

    def test_what_is_sent_and_kept_is_said_and_unanswered_money_is_apart(self):
        self.fake.post("小红书", "a0", T0 - HOUR, words=["咖啡"])
        self.list("[小红书 关键词]\n咖啡\n")
        text = self.go(command="plan")
        self.assertIn("会发给 DataXAPI 去查；名单里别的内容和群机器人地址不发", text)
        self.assertIn(f"存在 {(self.dir / 'data').resolve()}，一直留着", text)
        self.assertIn("本月已花 $0，上限", text)
        self.fake.fault = lambda url: "lost" if "/notes/search" in url else None
        self.assertIn("本月 $0（另有最多 $0.02 没等到回答，先占着上限），上限 $10", self.go())
        self.assertIn("本月已花 $0（另有最多 $0.02 没等到回答，先占着上限），上限", self.go(command="plan"))
        self.fake.fault = None
        self.later()
        text = self.go()
        self.assertRegex(text, r"这次花了 \$0\.02，另有 1 次超过一天没等到回答，最多 \$0\.02，扣没扣在控制台的调用记录里看")
        self.assertIn("本月 $0.02（另有最多 $0.02 没等到回答，先占着上限），上限 $10", text)

    def test_a_hot_word_does_not_push_the_rest_out(self):
        """一个热词几十条，群里只留最热的几条、写明还有几条，后面的对象和花费照样看得到。"""
        self.list("[小红书 关键词]\n咖啡\n奶茶\n")
        self.go()
        os.environ["WECOM_WEBHOOK"] = "https://hook.example/WECOM?x=1"
        for i in range(40):
            self.fake.post("小红书", f"n{i}", T0 + HOUR + i, title=f"第{i}条" + "长" * 40, words=["咖啡"], likes=900 if i == 3 else 0)
        self.fake.post("小红书", "m0", T0 + HOUR, title="后面这个词的新内容", words=["奶茶"])
        self.fake.page = 60
        self.later()
        report = self.go()
        text = self.fake.pushed[-1][1]["markdown"]["content"]
        self.assertIn("第3条", text.split("关键词「咖啡」", 2)[-1])
        self.assertIn("后面这个词的新内容", text)
        self.assertRegex(text, r"还有 3[0-9] 条，在本地日报里")
        self.assertIn("第39条", report)
        self.assertLessEqual(len(text.encode()), 4000)

    def test_over_the_wire(self):
        """真走一遍 HTTP：GET、请求头、报错状态码、断开的连接；账户只许同时两个，就只同时查两个。"""
        fake, cut, busy, most = self.fake, [], [], []
        fake.concurrent = 2

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                busy.append(1)
                most.append(len(busy))
                time.sleep(0.05)
                with fake.turn:
                    status, body = fake.answer(self.path, self.headers)
                busy.pop()
                raw = json.dumps(body, ensure_ascii=False).encode()
                self.send_response(status)
                self.send_header("Content-Length", str(len(raw)))
                self.end_headers()
                if "search" in self.path and not cut:  # 第一次只给一半
                    cut.append(1)
                    raw = raw[:20]
                self.wfile.write(raw)

            def log_message(self, *args):
                pass

        server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        monitor.http, monitor.BASE = self.saved["http"], f"http://127.0.0.1:{server.server_port}/v1/"
        try:
            fake.post("小红书", "a", T0 - HOUR, words=["咖啡 店"])
            self.list("[小红书 关键词]\n咖啡 店\n拿铁\n茶\n奶茶\n[小红书 作品]\n" + "f" * 24 + "\n")
            text = self.go()
        finally:
            server.shutdown()
            server.server_close()
        self.assertIn("记下了 1 条", text)
        self.assertIn("查不到：不存在、设为私密或已经删了", text)
        self.assertIn("这次花了 $0.08。", text)
        self.assertEqual((fake.charged, max(most)), (Decimal("0.08"), 2))


    def test_key_stays_with_us(self):
        """Key 只发给自己的域名：地址是写死的，环境变量改不了；被跳转也不跟，跳到的那一头什么都收不到。"""
        got = {"here": [], "there": []}

        def serve(name, status, headers):
            class Handler(BaseHTTPRequestHandler):
                def do_GET(self):
                    got[name].append(self.headers.get("Authorization"))
                    self.send_response(status)
                    for pair in headers.items():
                        self.send_header(*pair)
                    self.end_headers()

                def log_message(self, *args):
                    pass

            server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
            threading.Thread(target=server.serve_forever, daemon=True).start()
            self.addCleanup(server.server_close)
            self.addCleanup(server.shutdown)
            return f"http://127.0.0.1:{server.server_port}"

        there = serve("there", 200, {})
        for code in (301, 302, 303, 307, 308):
            here = serve("here", code, {"Location": there + "/v1/account"})
            self.assertEqual(self.saved["http"](here + "/v1/account", {"Authorization": "Bearer dx_test"})[0], code)
        self.assertEqual((got["here"], got["there"]), (["Bearer dx_test"] * 5, []))
        os.environ["DATAXAPI_API_BASE"] = there
        self.addCleanup(os.environ.pop, "DATAXAPI_API_BASE", None)
        self.assertEqual(runpy.run_path(monitor.__file__)["BASE"], "https://api.dataxapi.com/v1/")


class Crash(Case):
    """数得出的每一步都断一次：请求前后、每次存盘前后、写日报前后、推送前后。"""

    WATCH = ("[小红书 关键词]\n咖啡\n拿铁\n[抖音 关键词]\n茶\n[抖音 账号]\nMS4wA\n[公众号 账号]\n甲号 [重点]\n[抖音 作品]\n" + "8" * 19 + "\n[设置]\n关键词最多翻几页 = 9\n每次最多花 = 5\n")

    def steps(self, at=None):
        """第 at 步断电；返回一共有几步。"""
        count, fake, lock = [0], self.fake, threading.Lock()

        def step():
            with lock:
                count[0] += 1
                fake.dead = fake.dead or count[0] == at
                if fake.dead:
                    raise Killed

        class Db(sqlite3.Connection):
            def __exit__(self, *error):
                if not error[0]:
                    try:
                        step()
                    except Killed:
                        self.rollback()
                        raise
                super().__exit__(*error)
                if not error[0]:
                    step()

        replace = os.replace

        def http(*args, **kw):
            step()
            answer = fake.http(*args, **kw)
            step()
            return answer

        def swap(*args):
            step()
            replace(*args)
            step()

        monitor.sqlite3 = quick(sqlite3.connect, factory=Db)
        monitor.http, os.replace = http, swap
        try:
            self.go()
        except Killed:
            pass
        finally:
            monitor.sqlite3, monitor.http, os.replace = quick(sqlite3.connect), fake.http, replace
        return count[0]

    def world(self, kill=None):
        self.fake = Fake()
        self.fake.concurrent = self.together
        self.fake.accounts = [{"id": "gh_a", "name": "甲号"}]
        for i in range(4):
            self.fake.post("小红书", f"o{i}", T0 - i * DAY, words=["咖啡"])
            self.fake.post("抖音", f"{60000000000000000 + i}", T0 - i * DAY, account="MS4wA")
        self.fake.post("抖音", "8" * 19, T0 - DAY, account="MS4wB")
        self.list(self.WATCH)
        os.environ["FEISHU_WEBHOOK"] = "https://hook.example/f"
        first = self.steps(kill)
        if kill:
            self.go()
        self.fake.post("小红书", "n1", T0 + HOUR, words=["咖啡", "拿铁"])
        self.fake.post("小红书", "n2", T0 + 2 * HOUR, words=["咖啡"])
        self.fake.post("抖音", "90000000000000001", T0 + HOUR, account="MS4wA")
        self.fake.post("公众号", "w", T0 + HOUR, account="gh_a")
        self.fake.post("抖音", "90000000000000002", T0 + HOUR, words=["茶"], only_day=True)
        self.fake.post("抖音", "90000000000000003", T0 + 2 * HOUR, words=["茶"])
        self.fake.posts["小红书", "o1"]["title"] = "官宣降价"
        self.later()
        return first

    def outcome(self):
        text = "\n".join(p.read_text("utf-8") for p in sorted((self.dir / "data/reports").glob("*.md")))
        rows = sorted(re.findall(r"帖子\w+(?=\])", self.part(text, "新发")) + re.findall("原来叫《帖子o1》", text))
        told = sum(Decimal(x) for x in re.findall(r"这次花了 \$([\d.]+\d)", text))
        self.assertEqual(told, self.fake.charged)
        return rows, self.fake.charged

    def again(self):
        self.folder.cleanup()
        self.folder = tempfile.TemporaryDirectory()
        self.dir = Path(self.folder.name)

    def test_every_step(self):
        for self.together in (1, 4):
            self.again()
            self.world()
            total = self.steps()
            right = self.outcome()
            self.assertEqual(right[0], sorted(["帖子n1", "帖子n2", "帖子90000000000000001", "帖子90000000000000002", "帖子90000000000000003", "帖子w", "原来叫《帖子o1》"]))
            self.assertGreater(total, 60)
            for at in range(1, total + 1):
                with self.subTest(step=at, together=self.together):
                    self.again()
                    self.world()
                    self.steps(at)
                    self.later(5 / 60)
                    self.go()
                    self.assertEqual(self.outcome(), right)
                    self.assertIn(len(self.fake.pushed), (2, 3))  # 刚推出去就断电，只能再推一次；别的时候都只推一次

    def test_every_step_then_twenty_hours_later(self):
        """断在任何一步，20 小时后才重跑：断的前后发的都报一次，写进日报的钱就是扣的钱。"""
        self.together = 4
        self.world()
        total = self.steps()
        gone = "帖子90000000000000002"  # 只有近一天的搜索给它；隔了 44 小时才跑，本来就搜不到了
        rows = [row for row in self.outcome()[0] if row != gone]
        for at in range(1, total + 1):
            with self.subTest(step=at):
                self.again()
                self.world()
                self.steps(at)
                self.fake.post("小红书", "z1", T0 + 40 * HOUR, words=["咖啡"])
                self.fake.post("抖音", "90000000000000009", T0 + 40 * HOUR, account="MS4wA", words=["茶"])
                self.later(20)
                self.go()
                self.assertEqual([row for row in self.outcome()[0] if row != gone], sorted(rows + ["帖子z1", "帖子90000000000000009"]))
                self.honest()

    def test_every_step_of_the_first_run(self):
        for self.together in (1, 4):
            self.again()
            first = self.world()
            self.go()
            right = self.outcome()
            for at in range(1, first + 1):
                with self.subTest(step=at, together=self.together):
                    self.again()
                    self.world(at)
                    self.go()
                    self.assertEqual(self.outcome(), right)


def one_storm(seed):
    case = Storm("storm")
    case.setUp()
    try:
        case.storm(random.Random(seed), 100)
        return None
    except Exception:
        return f"种子 {seed}：{traceback.format_exc()}"
    finally:
        case.tearDown()


class Storm(Case):
    """随机故障、随机断电、随机隔多久跑一次；每一轮都对账单、进度、报告。"""

    def test_storms(self):
        """30 个种子各 100 轮；换一批：SEEDS=1000 python3 test_monitor.py Storm"""
        first = int(os.environ.get("SEEDS", "0"))
        with ProcessPoolExecutor(min(6, os.cpu_count() or 1)) as pool:
            self.assertEqual([e for e in pool.map(one_storm, range(first, first + 30)) if e], [])

    def storm(self, dice, rounds):
        fake, made = self.fake, 0
        fake.shuffle = dice
        mark = dice.choice(["", " [重点]"])  # 没有重点时，“最多花”是一项项加出来的，不是上限
        fake.concurrent = dice.choice([1, 2, 4])
        self.list("[小红书 关键词]\n咖啡\n拿铁\n[抖音 关键词]\n茶\n[小红书 账号]\n" + "a" * 24 + mark + "\n[抖音 账号]\nMS4wA\n[公众号 账号]\ngh_a" + mark + "\n[抖音 作品]\n" + "8" * 19
                  + "\n[设置]\n每次最多花 = 1\n每月最多花 = 1000\n关键词最多翻几页 = 30\n账号最多翻几页 = 30\n")
        fake.post("抖音", "8" * 19, T0 - DAY, account="MS4wB")
        fake.balance = Decimal(100000)
        os.environ["FEISHU_WEBHOOK"] = "https://hook.example/f"
        clean_at, kinds = fake.now, ["lost", "refused", "busy", "cut", "gateway", "unknown", "kill before", "kill after"]
        for number in range(rounds + 1):
            fake.now += DAY if number == rounds else 0
            for _ in range(dice.randrange(4)):
                made += 1
                where = dice.choice([("小红书", dict(words=["咖啡"])), ("小红书", dict(words=["咖啡", "拿铁"], account="a" * 24)), ("小红书", dict(account="a" * 24)),
                                     ("抖音", dict(account="MS4wA", pinned=dice.random() < 0.1)), ("抖音", dict(words=["茶"], only_day=dice.random() < 0.2)), ("公众号", dict(account="gh_a"))])
                fake.post(where[0], f"{10 ** 16 + made}", fake.now - dice.random() * 2 * HOUR, likes=dice.choice([None, 5, 500]), **where[1])
            calm = number == rounds or fake.now - clean_at > 3 * DAY  # 隔几天给一次太平，免得搜索的一周窗口把没查到的带走
            rate = 0 if calm else dice.choice([0, 0.02, 0.1, 0.4])
            fake.fault = lambda url: dice.choice(kinds) if dice.random() < rate else None
            fake.hook_fault = dice.random() < rate
            fake.drop = int(dice.random() < rate / 2)
            for _ in range(3 if calm else 1):
                try:
                    again, before = ["--again"] if dice.random() < 0.1 else [], fake.charged
                    most = re.search(r"最多花 \$([\d.]+\d|\d+)", self.go(*again, command="plan"))[1] if calm else "inf"
                    self.go(*again)
                    self.assertLessEqual(fake.charged - before, Decimal(most))
                except Killed:
                    pass
                fake.now += 60
            if calm:
                clean_at = fake.now
            self.reconcile()
            fake.now += dice.choice([60, HOUR / 2, 3 * HOUR, 20 * HOUR, DAY, DAY, 2 * DAY])
        texts = [p.read_text("utf-8") for p in (self.dir / "data/reports").glob("*.md")]
        told = re.findall(r"帖子(\d+)", re.sub(r"\]\(.*", "", self.part("\n".join(texts), "新发") + self.part("\n".join(texts), "补录")))
        self.assertEqual(len(told), len(set(told)), "同一条报了两次")
        base = dict(self.sql("select obj, base from objects"))
        for (platform, pid), p in fake.posts.items():
            objs = [f"{platform}|关键词|{w}" for w in p["words"]] + [f"{platform}|账号|{p['account']}"]
            if pid not in told and not p.get("only_day") and any(p["at"] > base.get(o, 1e99) for o in objs):
                self.fail(f"漏了 {platform} {pid}")
        self.assertEqual({row[0] for row in self.sql("select state from pushes")} - {"推了", "没推"}, set())

    def reconcile(self):
        """账单：服务端扣的每一笔都在本机账上，报告里写的加起来也是这个数。进度：推进到哪，哪之前的都见过。"""
        if not (self.dir / "data/monitor.db").exists():
            return
        fake, ledger = self.fake, {k: (state, Decimal(charged or reserve)) for k, state, charged, reserve in self.sql("select key,state,charged,reserve from calls")}
        for key, kept in fake.kept.items():
            if kept["body"]["code"] == "ok":
                state, amount = ledger[key]
                self.assertIn(state, ("done", "sent", "lost"))
                self.assertEqual(amount, fake.bill[kept["body"]["request_id"]])
        settled = sum(a for s, a in ledger.values() if s not in ("sent", "lost"))
        lost = [k for k, (s, _) in ledger.items() if s in ("sent", "lost") and (k not in fake.kept or fake.kept[k]["body"]["code"] != "ok")]  # 其实没扣，先按最多记着
        self.assertEqual(sum(a for s, a in ledger.values()) - sum(ledger[k][1] for k in lost), fake.charged)
        if not self.sql("select 1 from runs where state='open'"):
            told = sum(Decimal(x) for p in (self.dir / "data/reports").glob("*.md") for x in re.findall(r"这次花了 \$([\d.]+\d)", p.read_text("utf-8")))
            self.assertEqual(told, settled)
        self.honest()


if __name__ == "__main__":
    unittest.main(verbosity=1)
