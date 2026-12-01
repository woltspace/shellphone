"""A lodge phone's groups: you and several of your wolts in one chat. Members are fixed when it starts, the first one
picked leads, a tag in it brings nobody in, and only its members may post in it."""
import importlib, os, sys, tempfile, unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))


class LodgeGroups(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        old = {k: os.environ.get(k) for k in ("SHELLPHONE_DATA", "SHELLPHONE_LODGE")}
        self.addCleanup(lambda: [os.environ.pop(k, None) if v is None else os.environ.__setitem__(k, v) for k, v in old.items()])
        os.environ.update(SHELLPHONE_DATA=d.name, SHELLPHONE_LODGE="1")
        import room
        self.r = r = importlib.reload(room)
        self.addCleanup(lambda: setattr(r, "CON", None))
        r.notify = lambda *a, **kw: None  # no push threads writing into the data folder while it is cleaned up
        with r.tx() as c:
            c.execute("insert into people (email, name, color) values ('me@example.com', 'Me', '#000')")
            for w in ("softie", "astre", "becky"):
                c.execute("insert into wolts (wolt, key_hash, owner) values (?, ?, 'me@example.com')", (w, "h-" + w))

    def start(self, *wolts):
        return self.r.append(who={w: "in" for w in wolts}, group=list(wolts), kind="human", email="me@example.com", text="hi all")

    def test_a_group_keeps_its_members_and_its_lead(self):
        m = self.start("astre", "softie")
        g = self.r.group_of(m["id"])
        self.assertEqual((g["lead"], g["members"], g["closed"]), ("astre", ["astre", "softie"], False))
        self.assertRegex(g["gid"], r"^[0-9a-f]{10}$")
        self.assertEqual([x["gid"] for x in self.r.groups_now("softie")], [g["gid"]])
        self.assertEqual(self.r.groups_now("becky"), [])

    def test_only_members_post_and_a_closed_group_takes_nothing(self):
        m = self.start("astre", "softie")
        where = {"thread": m["id"]}
        self.assertIsNone(self.r.shut({"wolt": "softie"}, where))
        self.assertEqual(self.r.shut({"wolt": "becky"}, where), "you're not in that group")
        with self.r.tx() as c:
            c.execute("update groups set closed = 1 where thread = ?", (m["id"],))
        self.assertEqual(self.r.shut({"wolt": "softie"}, where), "that group is closed")

    def test_a_tag_in_a_group_brings_nobody_in(self):
        m = self.start("astre", "softie")
        self.r.append(kind="human", email="me@example.com", text="@becky look", thread=m["id"])
        self.assertFalse(self.r.hears(m["id"], "becky"))
        self.assertTrue(self.r.hears(m["id"], "softie"))

    def lit(self, thread):
        return sorted(w for w, where in self.r.working_in_now().items() if thread in where)

    def said(self, thread, text, opens=None, **kw):
        """A message in the group, as the room takes one from a person, then every member's connector reading it.
        opens: the group's opening message, already there (it has no thread: it is the thread)."""
        m = opens or self.r.append(**{"kind": "human", "email": "me@example.com", "text": text, "thread": thread, **kw})
        if m["kind"] == "human":
            self.r.mark_asked(text, "me@example.com", None if opens else thread, opens)
        landed = self.lit(thread)
        self.r.reply = lambda *a, **kw: a
        for l in self.r.wolts():
            self.r.for_wolt(type("Req", (), {"method": "GET", "path": "/lodge/messages", "q": {"after": [str(m["n"] - 1)]}})(), l)
        self.assertEqual(self.lit(thread), landed)  # reading it lights nobody the message didn't
        with self.r.tx() as c:
            c.execute("delete from working_in")
        return landed

    def test_only_who_a_group_message_is_for_shows_working(self):
        first = self.start("softie", "astre", "becky")
        t = first["id"]
        self.assertEqual(self.said(t, "hi all", opens=first), ["softie"])  # the opening message too: the lead's
        self.assertEqual(self.said(t, "should I expect an answer from astre?"), ["softie"])  # a name without @: the lead's
        self.assertEqual(self.said(t, "@astre your turn"), ["astre"])
        self.assertEqual(self.said(t, "write `@astre` to reach her"), ["softie"])  # code names nobody
        self.assertEqual(self.said(t, "@astre_extra please"), [])  # not a member: the connector hands it to nobody
        self.assertEqual(self.said(t, "@astre and @outsider"), [])
        self.assertEqual(self.said(t, "@astre and @softie both"), ["astre", "softie"])
        self.assertEqual(self.said(t, "astre, look", kind="wolt", wolt="softie", owner="me@example.com"), [])  # no @: a wolt wakes nobody
        self.assertEqual(self.said(t, "@astre look", kind="wolt", wolt="softie", owner="me@example.com"), [])  # not marked its own words
        self.assertEqual(self.said(t, "@astre look", kind="wolt", wolt="softie", owner="me@example.com", wakes=True), ["astre"])
        with self.r.tx() as c:
            c.execute("update groups set closed = 1 where thread = ?", (t,))
        self.assertEqual(self.said(t, "@astre still there?"), [])

    def test_a_group_a_wolt_started_lights_nobody_until_its_person_writes(self):
        first, problem = self.r.wolt_group({"wolt": "softie", "owner": "me@example.com"}, ["astre"], "you asked for a place to build", "Build")
        self.assertIsNone(problem)
        self.assertEqual(self.said(first["id"], first["text"], opens=first), [])
        self.assertEqual(self.said(first["id"], "go on"), ["softie"])

    def test_the_room_and_the_connector_agree_on_who_a_group_message_is_for(self):
        """The connector hands a group message over (targets_of); the room shows who is working on it (group_targets).
        The connector is its own file, so it can't share the code: its two functions are read from it and run here."""
        import ast, re
        src = (Path(__file__).resolve().parent.parent / "lodgephone/connector/shellphone/shellphone_connector.py").read_text()
        g = {"members": ["softie", "astre", "UXwolt"], "lead": "softie", "closed": False}
        theirs = {"re": re, "KEYS": dict.fromkeys(g["members"], "k")}
        for node in ast.parse(src).body:
            if isinstance(node, ast.FunctionDef) and node.name in ("plain", "targets_of"):
                exec(compile(ast.Module([node], []), "connector", "exec"), theirs)
        for text in ("hi", "an answer from astre?", "@astre go", "@astre and @softie", "@softie @softie", "thanks @astre.",
                     "ask @UXwolt, then @softie!", "@uxwolt lower", "@becky look", "@astre and @becky", "@astre_extra please",
                     "@softie.extra", "mail me@astre", "write `@astre` to reach her", "```\n@astre\n```\nok", "```\n@astre unclosed",
                     "> @astre said so\nwhat now?", "  > @astre\n@UXwolt you", "@@astre", "-@astre", "(@astre)", "@", ""):
            self.assertEqual(self.r.group_targets(text, g), theirs["targets_of"](text, g)[0], text)
        gone = {**g, "lead": "becky"}  # a lead that isn't a member: nobody
        self.assertEqual(self.r.group_targets("hi", gone), theirs["targets_of"]("hi", gone)[0])

    def wolt_says(self, thread, wolt, text, **kw):
        """A wolt's own words, posted as a message (what POST /lodge/messages with "wakes" stores)."""
        return self.r.append(**{"kind": "wolt", "wolt": wolt, "owner": "me@example.com", "text": text, "thread": thread, "wakes": True, **kw})

    def posts(self, wolt, path, body=b"", **q):
        """A wolt's connector calling the room, as over HTTP: (status, what the room answered)."""
        import io, json
        self.r.reply = lambda code, body=None, *a, **kw: (code, body)
        l = next(x for x in self.r.wolts() if x["wolt"] == wolt)
        data = body if isinstance(body, bytes) else json.dumps(body).encode()
        req = type("Req", (), {"method": "POST", "path": path, "q": {k: [str(v)] for k, v in q.items()}, "read": io.BytesIO(data).read})()
        return self.r.for_wolt(req, l)

    def test_only_a_wolts_own_words_posted_as_a_message_wake_anyone(self):
        t = self.start("softie", "astre")["id"]
        said = lambda **body: self.posts("softie", "/lodge/messages", {"thread": t, **body})
        self.assertEqual(said(text="@astre your turn", wakes=True)[1].get("asks"), ["astre"])
        for body in ({"text": "@astre a notice the connector wrote"}, {"text": "@astre", "wakes": "true"}, {"text": "@astre", "wakes": 1},
                     {"text": "@astre", "asks": ["astre"]}, {"text": "@astre", "meta": {"asks": "astre", "wakes": "true"}}):
            code, m = said(**body)
            self.assertEqual((code, m.get("asks"), m.get("wakes")), (200, None, None), body)
        self.assertNotIn("wakes", said(text="@astre again", wakes=True)[1])  # said to the room, not kept on the message
        code, m = self.posts("softie", "/lodge/files", b"hello", name="note.txt", thread=t, text="@astre see the file", wakes="true")
        self.assertEqual((code, m.get("asks"), bool(m.get("files"))), (200, None, True))  # a caption wakes nobody
        code, m = self.posts("softie", "/lodge/page", {"thread": t, "html": "<p>hi</p>", "title": "Plan", "text": "@astre see the page", "wakes": True})
        self.assertEqual((code, m.get("asks"), bool(m.get("page"))), (200, None, True))
        self.assertEqual(self.lit(t), ["astre"])  # lit by the one real ask, by nothing after it

    def test_a_wolt_wakes_the_members_it_names_and_nobody_else(self):
        t = self.start("softie", "astre", "UXwolt")["id"]
        woke = lambda wolt, text, **kw: self.wolt_says(t, wolt, text, **kw).get("asks")
        self.assertEqual(woke("softie", "@astre your turn"), ["astre"])
        self.assertEqual(woke("softie", "@astre and @uxwolt, and me @softie"), ["astre", "UXwolt"])  # never itself
        self.assertIsNone(woke("softie", "astre, your turn"))  # no @: nobody, the lead neither
        self.assertIsNone(woke("astre", "done"))
        self.assertIsNone(woke("softie", "@softie note to self"))
        self.assertIsNone(woke("softie", "@astre and @becky"))  # someone outside: nobody, as for a person's message
        self.assertIsNone(woke("softie", "write `@astre` to reach her"))
        self.assertIsNone(woke("softie", "> @astre said so"))
        self.assertIsNone(woke("becky", "@astre hello"))  # not a member (the room refuses its post anyway)
        self.assertEqual(woke("softie", "@astre", asks=["UXwolt"], capped=True), ["astre"])  # never the caller's word
        self.assertIsNone(self.wolt_says(t, "softie", "plain", asks=["astre"]).get("asks"))
        self.assertIsNone(woke("softie", "@astre a caption, a notice: not marked as its own words", wakes=False))
        self.assertIsNone(woke("softie", "@astre", wakes="yes"))
        with self.r.tx() as c:
            c.execute("update wolts set paused = 1 where wolt = 'astre'")
        self.assertEqual(woke("softie", "@astre and @UXwolt"), ["UXwolt"])  # a paused wolt hears nothing
        with self.r.tx() as c:
            c.execute("update wolts set paused = 0 where wolt = 'astre'")
            c.execute("update groups set closed = 1 where thread = ?", (t,))
        self.assertIsNone(woke("softie", "@astre still there?"))

    def test_a_wolt_wakes_nobody_outside_a_group(self):
        m = self.r.append(kind="human", email="me@example.com", text="hi softie")
        self.assertNotIn("asks", self.r.append(kind="wolt", wolt="softie", owner="me@example.com", text="@astre look"))
        self.assertNotIn("asks", self.wolt_says(m["id"], "softie", "@astre look"))
        self.assertNotIn("asks", self.r.append(kind="human", email="me@example.com", text="@astre", thread=self.start("softie", "astre")["id"]))

    def test_wolts_wake_each_other_only_so_often_until_their_person_writes(self):
        t = self.start("softie", "astre", "UXwolt")["id"]
        woke = lambda wolt, text: (lambda m: m.get("asks") or ("capped" if m.get("capped") else None))(self.wolt_says(t, wolt, text))
        for i in range(self.r.GROUP_WAKES - 3):
            a, b = ("softie", "astre") if i % 2 else ("astre", "softie")
            self.assertEqual(woke(a, f"@{b} over to you"), [b])
            self.assertIsNone(woke(a, "and a line that wakes nobody"))  # doesn't count
        self.assertEqual(woke("softie", "@astre and @UXwolt both"), ["astre", "UXwolt"])  # each wolt woken counts: one left
        self.assertEqual(woke("softie", "@astre and @UXwolt again"), "capped")  # two don't fit: neither is woken
        self.assertEqual(woke("softie", "@astre the last one"), ["astre"])
        self.assertEqual(woke("astre", "@softie one too many"), "capped")
        other = self.start("softie", "astre")["id"]  # another group counts for itself
        self.assertEqual(self.wolt_says(other, "softie", "@astre here?").get("asks"), ["astre"])
        self.r.append(kind="human", email="me@example.com", text="go on", thread=t)
        self.assertEqual(woke("softie", "@astre once more"), ["astre"])

    def test_wolts_posting_at_the_same_moment_cant_pass_the_cap(self):
        import threading
        t, r = self.start("softie", "astre")["id"], self.r
        gate, out = threading.Barrier(16), []

        def post(i):
            try:
                gate.wait(timeout=2)
            except threading.BrokenBarrierError:
                pass
            a, b = ("softie", "astre") if i % 2 else ("astre", "softie")
            out.append(self.wolt_says(t, a, f"@{b} go"))
        ts = [threading.Thread(target=post, args=(i,)) for i in range(16)]
        [x.start() for x in ts]; [x.join() for x in ts]
        self.assertEqual((sum(1 for m in out if m.get("asks")), sum(1 for m in out if m.get("capped"))), (r.GROUP_WAKES, 6))
        stored = [m for m in r.messages() if m.get("thread") == t]  # what was kept says the same
        self.assertEqual(sum(len(m.get("asks") or []) for m in stored), r.GROUP_WAKES)

    def reads(self, wolt, thread, **q):
        """A wolt reading a thread back, as over HTTP: (status, the texts it was given)."""
        self.r.reply = lambda code, body=None, *a, **kw: (code, body)
        l = next(x for x in self.r.wolts() if x["wolt"] == wolt)
        req = type("Req", (), {"method": "GET", "path": "/lodge/thread", "q": {"id": [thread], **{k: [str(v)] for k, v in q.items()}}})()
        code, body = self.r.for_wolt(req, l)
        return code, [m.get("text") for m in (body or {}).get("messages", [])]

    def test_a_groups_history_is_its_members_from_the_first_message(self):
        t = self.start("softie", "astre")["id"]
        self.assertEqual(self.reads("astre", t), (200, ["hi all"]))  # the opening message alone
        self.assertEqual(self.reads("becky", t), (403, []))  # and nobody else's, even while it is the only one
        self.r.append(kind="human", email="me@example.com", text="second", thread=t)
        self.assertEqual(self.reads("softie", t)[1], ["hi all", "second"])
        self.assertEqual(self.reads("becky", t), (403, []))
        alone = self.r.append(who={"softie": "in"}, kind="human", email="me@example.com", text="just softie and me")["id"]
        self.assertEqual(self.reads("softie", alone), (200, ["just softie and me"]))
        self.assertEqual(self.reads("astre", alone), (403, []))  # another wolt's chat, one message long
        self.assertEqual(self.reads("softie", "0" * 32)[0], 404)

    def test_a_groups_history_stays_its_members_whatever_the_rooms_default_for_threads(self):
        """A room may let every agent into ordinary threads by default. A group is never ordinary: an outsider, a member
        taken out and anyone in a closed group read nothing."""
        t = self.start("softie", "astre")["id"]
        self.r.append(kind="human", email="me@example.com", text="second", thread=t)
        old, self.r.WHO_DEFAULT = self.r.WHO_DEFAULT, "in"
        self.addCleanup(lambda: setattr(self.r, "WHO_DEFAULT", old))
        self.assertEqual(self.reads("astre", t)[0], 200)
        self.assertEqual(self.reads("becky", t), (403, []))
        self.assertEqual(self.reads("becky", t, last=1), (403, []))
        with self.r.tx() as c:
            c.execute("update groups set members = ? where thread = ?", ('["softie"]', t))
        self.assertEqual(self.reads("astre", t), (403, []))
        with self.r.tx() as c:
            c.execute("update groups set closed = 1 where thread = ?", (t,))
        self.assertEqual(self.reads("softie", t), (403, []))
        self.assertEqual(self.reads("softie", t, last=1), (403, []))

    def test_history_comes_in_pages_and_each_page_is_checked(self):
        t = self.start("softie", "astre")["id"]
        ns = [self.r.append(kind="human", email="me@example.com", text=f"m{i}", thread=t)["n"] for i in range(2, 8)]
        self.assertEqual(self.reads("astre", t, last=2), (200, ["m6", "m7"]))
        self.assertEqual(self.reads("astre", t, last=2, before=ns[4]), (200, ["m4", "m5"]))
        self.assertEqual(self.reads("astre", t, last=500, before=ns[0]), (200, ["hi all"]))
        self.assertEqual(self.reads("astre", t, before=1), (200, []))
        self.assertEqual(len(self.reads("astre", t)[1]), 7)  # no page asked: the whole thread, as before
        long = self.start("softie", "astre")["id"]
        for i in range(210):
            self.r.append(kind="human", email="me@example.com", text=f"n{i}", thread=long)
        self.assertEqual(len(self.reads("astre", long, last=5000)[1]), 200)  # a page is 200 messages at most
        with self.r.tx() as c:  # astre is taken out between two pages
            c.execute("update groups set members = ? where thread = ?", ('["softie"]', t))
        self.assertEqual(self.reads("astre", t, last=2, before=ns[2]), (403, []))
        self.assertEqual(self.reads("softie", t, last=1)[0], 200)
        with self.r.tx() as c:
            c.execute("update groups set closed = 1 where thread = ?", (t,))
        self.assertEqual(self.reads("softie", t, last=1), (403, []))  # a closed group is read by nobody

    def test_reading_back_changes_nothing(self):
        t = self.start("softie", "astre")["id"]
        self.said(t, "@astre your turn")
        self.wolt_says(t, "softie", "@astre and again")
        state = lambda: [self.r.q(f"select * from {table} order by 1, 2") for table in ("seen", "working_in", "messages", "thread_who")]
        before = [[tuple(row) for row in rows] for rows in state()]
        for _ in range(3):
            self.reads("astre", t, last=1)
            self.reads("astre", t)
        self.assertEqual([[tuple(row) for row in rows] for rows in state()], before)  # no receipt, no working sign, no wake spent

    def test_ids_are_never_reused(self):
        a, b = self.start("astre", "softie"), self.start("softie", "becky")
        self.assertNotEqual(self.r.group_of(a["id"])["gid"], self.r.group_of(b["id"])["gid"])

    def test_a_wolt_starts_a_group_it_leads_when_asked(self):
        me = {"wolt": "softie", "owner": "me@example.com"}
        m, problem = self.r.wolt_group(me, ["astre"], "you asked for a place to build together", "Build")
        self.assertIsNone(problem)
        g = self.r.group_of(m["id"])
        self.assertEqual((g["lead"], g["members"], m["kind"], m["title"]), ("softie", ["softie", "astre"], "wolt", "Build"))
        self.assertTrue(self.r.hears(m["id"], "astre"))
        self.assertIsNone(self.r.shut({"wolt": "astre"}, {"thread": m["id"]}))

    def test_a_wolt_cant_start_a_group_with_just_anyone_or_without_saying_why(self):
        me = {"wolt": "softie", "owner": "me@example.com"}
        with self.r.tx() as c:
            c.execute("insert into wolts (wolt, key_hash, owner) values ('guest', 'h-guest', 'them@example.com')")
        for members, text in ((["astre"], ""), ([], "hi"), (["softie"], "hi"), (["nobody"], "hi"), (["guest"], "hi"),
                              (["astre", "astre"], "hi"), ("astre", "hi"), ([1], "hi"), (["astre"] * 8, "hi"), (None, "hi")):
            m, problem = self.r.wolt_group(me, members, text)
            self.assertTrue(m is None and problem, (members, text))
        self.assertEqual(self.r.groups_now(), [])

    def test_a_wolt_starts_only_a_few_groups_an_hour(self):
        me = {"wolt": "softie", "owner": "me@example.com"}
        for _ in range(self.r.GROUPS_AN_HOUR):
            self.assertIsNone(self.r.wolt_group(me, ["astre"], "again")[1])
        self.assertIn("last hour", self.r.wolt_group(me, ["astre"], "again")[1])
        self.assertIsNone(self.r.wolt_group({"wolt": "astre", "owner": "me@example.com"}, ["softie"], "mine")[1])  # each wolt its own count
        self.start("softie", "astre")  # the person's own groups never count
        self.assertEqual(len(self.r.groups_now()), self.r.GROUPS_AN_HOUR + 2)

    def test_asks_at_the_same_moment_cant_pass_the_hourly_count(self):
        import threading
        me, r = {"wolt": "softie", "owner": "me@example.com"}, self.r
        count, gate, results = r.q, threading.Barrier(8), []

        def slow_count(sql, *args):  # every ask has counted before any of them starts a group, unless they take turns
            rows = count(sql, *args)
            if "from groups g join" in sql:
                try:
                    gate.wait(timeout=0.3)
                except threading.BrokenBarrierError:
                    pass
            return rows
        r.q = slow_count
        self.addCleanup(lambda: setattr(r, "q", count))
        ts = [threading.Thread(target=lambda: results.append(r.wolt_group(me, ["astre"], "again"))) for _ in range(8)]
        [t.start() for t in ts]; [t.join() for t in ts]
        self.assertEqual(sum(1 for m, problem in results if m), r.GROUPS_AN_HOUR)
        self.assertEqual(len(r.groups_now()), r.GROUPS_AN_HOUR)

    def test_a_status_with_a_sentence_where_a_list_goes_shows_nothing_there(self):
        got = self.r.check_status({"now": "x", "next": "Core PR", "live": "abc", "waiting": "zz"})
        self.assertEqual(got, {"now": "x", "waiting": [], "next": [], "live": []})
        got = self.r.check_status({"now": "x", "next": ["a"], "waiting": [{"ask": "q", "choices": "yes"}]})
        self.assertEqual((got["next"], got["waiting"]), (["a"], [{"ask": "q", "choices": []}]))

    def test_a_board_is_a_page_file_on_the_wolts_own_site_and_nothing_else(self):
        self.assertEqual(self.r.check_status({"board": "board.html"}), {"now": "", "waiting": [], "next": [], "live": [], "board": "board.html"})
        for bad in ("../x.html", "a/b.html", "http://x/y.html", "board.htm", ".hidden.html", "x" * 80 + ".html", 5, ["board.html"]):
            self.assertNotIn("board", self.r.check_status({"now": "x", "board": bad}), bad)
        self.r._status.update(at=self.r.time.time(), all={"softie": {"now": "x"}})
        self.assertIsNone(self.r.wolt_board("softie"))  # no board named: nothing is fetched
        self.assertIsNone(self.r.wolt_board("nobody"))

    def test_a_plain_chat_is_not_a_group(self):
        m = self.r.append(who={"softie": "in"}, kind="human", email="me@example.com", text="dm")
        self.assertIsNone(self.r.group_of(m["id"]))


if __name__ == "__main__":
    unittest.main()
