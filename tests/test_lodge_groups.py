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

    def said(self, thread, text, **kw):
        """A message in the group, as the room takes one from a person, then every member's connector reading it."""
        m = self.r.append(**{"kind": "human", "email": "me@example.com", "text": text, "thread": thread, **kw})
        if m["kind"] == "human":
            self.r.mark_asked(text, "me@example.com", thread)
        landed = self.lit(thread)
        self.r.reply = lambda *a, **kw: a
        for l in self.r.wolts():
            self.r.for_wolt(type("Req", (), {"method": "GET", "path": "/lodge/messages", "q": {"after": [str(m["n"] - 1)]}})(), l)
        self.assertEqual(self.lit(thread), landed)  # reading it lights nobody the message didn't
        with self.r.tx() as c:
            c.execute("delete from working_in")
        return landed

    def test_only_who_a_group_message_is_for_shows_working(self):
        t = self.start("softie", "astre")["id"]
        self.assertEqual(self.said(t, "should I expect an answer from astre?"), ["softie"])  # a name without @: the lead's
        self.assertEqual(self.said(t, "@astre your turn"), ["astre"])
        self.assertEqual(self.said(t, "@astre and @softie both"), ["astre", "softie"])
        self.assertEqual(self.said(t, "@astre look", kind="wolt", wolt="softie", owner="me@example.com"), [])  # a wolt asks nobody
        with self.r.tx() as c:
            c.execute("update groups set closed = 1 where thread = ?", (t,))
        self.assertEqual(self.said(t, "@astre still there?"), [])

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

    def test_a_plain_chat_is_not_a_group(self):
        m = self.r.append(who={"softie": "in"}, kind="human", email="me@example.com", text="dm")
        self.assertIsNone(self.r.group_of(m["id"]))


if __name__ == "__main__":
    unittest.main()
