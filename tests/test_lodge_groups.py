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

    def test_ids_are_never_reused(self):
        a, b = self.start("astre", "softie"), self.start("softie", "becky")
        self.assertNotEqual(self.r.group_of(a["id"])["gid"], self.r.group_of(b["id"])["gid"])

    def test_a_plain_chat_is_not_a_group(self):
        m = self.r.append(who={"softie": "in"}, kind="human", email="me@example.com", text="dm")
        self.assertIsNone(self.r.group_of(m["id"]))


if __name__ == "__main__":
    unittest.main()
