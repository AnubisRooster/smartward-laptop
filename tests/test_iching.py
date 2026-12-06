import json, unittest
from unittest import mock
from sw import db, iching, llm
from tests import helpers as h

c = h.client


class CastTests(unittest.TestCase):
    def test_every_hexagram_is_reached_exactly_once(self):
        seen = {iching.hexagram([(n >> k) & 1 for k in range(6)])["n"] for n in range(64)}
        self.assertEqual(seen, set(range(1, 65)))

    def test_known_hexagrams_by_their_trigrams(self):
        hx = iching.hexagram
        self.assertEqual(hx([1] * 6)["name"], "The Creative")
        self.assertEqual(hx([0] * 6)["name"], "The Receptive")
        self.assertEqual(hx([1, 1, 1, 0, 0, 0])["n"], 11)       # Heaven below Earth: Peace
        self.assertEqual(hx([0, 0, 0, 1, 1, 1])["n"], 12)       # Earth below Heaven: Standstill
        self.assertEqual(hx([1, 0, 0, 0, 1, 0])["n"], 3)        # Thunder below Water: Difficulty at the Beginning
        self.assertEqual(hx([0, 1, 0, 0, 0, 1])["n"], 4)        # Water below Mountain: Youthful Folly
        self.assertEqual(hx([0, 1, 0, 1, 0, 0])["n"], 40)       # Water below Thunder: Deliverance
        self.assertEqual(hx([0, 1, 0, 0, 1, 0])["n"], 29)

    def test_a_toss_is_6_to_9_and_the_odds_are_one_three_three_one_eighths(self):
        counts = {6: 0, 7: 0, 8: 0, 9: 0}
        for _ in range(8000): counts[iching.toss()] += 1
        for v, expect in ((6, .125), (7, .375), (8, .375), (9, .125)): self.assertAlmostEqual(counts[v] / 8000, expect, delta=.03)

    def test_changing_lines_flip_into_the_relating_hexagram(self):
        k = iching.cast([9, 9, 9, 9, 9, 9])
        self.assertEqual((k["primary"]["n"], k["relating"]["n"], k["changing"]), (1, 2, [1, 2, 3, 4, 5, 6]))
        k = iching.cast([7, 7, 7, 8, 8, 8])
        self.assertEqual((k["primary"]["n"], k["relating"], k["changing"]), (11, None, []))
        k = iching.cast([6, 7, 7, 8, 8, 8])                         # Peace with its bottom line changing: becomes line yang->... bottom 6 = yin->yang
        self.assertEqual(k["relating"]["bits"], [1, 1, 1, 0, 0, 0])

    def test_zhu_xis_rules_for_which_text_to_read(self):
        def read(lines): return [(x["hex"], x["part"]) for x in iching.cast(lines)["read"]]
        self.assertEqual(read([7, 8, 7, 8, 7, 8]), [("primary", "judgment")])
        self.assertEqual(read([7, 8, 9, 8, 7, 8]), [("primary", "line 3")])
        self.assertEqual(read([9, 8, 7, 6, 7, 8]), [("primary", "line 4"), ("primary", "line 1")])      # upper first
        self.assertEqual(read([9, 6, 9, 8, 7, 8]), [("primary", "judgment"), ("relating", "judgment")])
        self.assertEqual(read([9, 6, 9, 6, 7, 8]), [("relating", "line 5"), ("relating", "line 6")])     # the unchanging lines
        self.assertEqual(read([9, 6, 9, 6, 9, 8]), [("relating", "line 6")])
        self.assertEqual(read([9, 6, 9, 6, 9, 6]), [("relating", "judgment")])
        self.assertEqual(read([9, 9, 9, 9, 9, 9]), [("primary", "all lines changing")])

    def test_typed_in_coins_must_be_six_values_of_6_to_9(self):
        for bad in ([7] * 5, [7] * 7, [7, 7, 7, 7, 7, 5], ["x"] * 6):
            with self.assertRaises(ValueError): iching.cast(bad)

    def test_the_description_names_the_lines_and_what_to_read(self):
        t = iching.describe(iching.cast([9, 8, 7, 8, 7, 8]), "Should I wait?")
        for want in ("Should I wait?", "(changing)", "Relating hexagram", "line 1"): self.assertIn(want, t)


class DailyTests(unittest.TestCase):
    def setUp(self): h.reset(); db.x("DELETE FROM iching_casts")

    def test_one_cast_a_day_and_asking_again_returns_it(self):
        a = c.post("/api/iching/cast", json={"question": "How should I use today?"}).json()["cast"]
        b = c.post("/api/iching/cast", json={"question": "something else"}).json()["cast"]
        self.assertEqual((a["id"], a["lines"], b["question"]), (b["id"], b["lines"], "How should I use today?"))
        self.assertEqual(c.get("/api/iching/today").json()["cast"]["id"], a["id"])
        self.assertEqual(len(c.get("/api/iching/history").json()), 1)

    def test_nothing_is_cast_until_asked_and_bad_coins_are_refused(self):
        self.assertIsNone(c.get("/api/iching/today").json()["cast"])
        self.assertEqual(c.post("/api/iching/cast", json={"lines": [1, 2, 3]}).status_code, 400)
        self.assertEqual(c.get("/api/iching/999").status_code, 404)

    def test_the_conversation_is_kept_uses_the_chosen_model_and_is_not_graphed(self):
        cast = c.post("/api/iching/cast", json={"lines": [9, 8, 7, 8, 7, 8], "question": "q"}).json()["cast"]
        with mock.patch.object(llm, "stream", lambda *a, **k: iter(["A reading."])), mock.patch.object(llm, "text", return_value="A reading."):
            cid = c.post(f"/api/iching/{cast['id']}/chat").json()["id"]
            for _ in range(100):
                conv = c.get(f"/api/conversations/{cid}").json()
                if conv["status"] == "idle" and conv["messages"] and conv["messages"][-1]["content"]: break
                import time; time.sleep(.05)
        self.assertEqual((conv["mode"], conv["off_record"], conv["project_id"]), ("iching", 0, None))
        self.assertEqual(conv["messages"][-1]["content"], "A reading.")
        self.assertEqual(c.post(f"/api/iching/{cast['id']}/chat").json()["id"], cid)          # opening it again reuses it
        from sw import chat
        self.assertIn("Relating hexagram", iching.context_for(cid))
        self.assertEqual(len(c.get(f"/api/conversations/{cid}").json()["messages"]), 2)       # the question and the answer are kept
        with mock.patch.object(chat, "_graph_from_turn") as graph, mock.patch.object(llm, "stream", lambda *a, **k: iter(["More."])):
            chat._turn(cid, "and what about work?")
            import time; time.sleep(.2)
        graph.assert_not_called()


class PhoneTests(unittest.TestCase):
    def test_a_phone_can_cast_and_read_but_the_rules_are_tight(self):
        from sw import remote
        ok = [("GET", "/api/iching/today"), ("GET", "/api/iching/history"), ("GET", "/api/iching/4"), ("POST", "/api/iching/cast"), ("POST", "/api/iching/4/chat")]
        for m, p in ok: self.assertTrue(remote._matches(remote.ALLOW, m, p), p)
        self.assertFalse(remote._matches(remote.ALLOW, "DELETE", "/api/iching/4"))


class SourceTextTests(unittest.TestCase):
    def test_legge_covers_all_sixty_four_hexagrams_with_every_line(self):
        t = iching.legge()
        self.assertEqual(sorted(map(int, t)), list(range(1, 65)))
        for n, h in t.items():
            self.assertEqual(len(h["lines"]), 7 if n in ("1", "2") else 6, n)
            for part in [h["judgment"], *h["lines"].values()]:
                self.assertTrue(12 < len(part) < 500, (n, part[:40]))
                self.assertNotRegex(part, r"Retrieved|##|Wikisource|\{|\}|\[|\]|\b(?:SIX|NINE)\b|Whincup|Pearson|Redmond|Christensen")
            for k in range(1, 7):
                self.assertRegex(h["lines"][str(k)][:60], r"\b(" + ["", "first|lowest", "second", "third", "fourth", "fifth", "sixth|topmost|top|uppermost"][k] + r")\b", (n, k))

    def test_the_cast_carries_the_words_it_points_to(self):
        t = iching.describe(iching.cast([9, 7, 7, 7, 7, 7]))                 # Creative, line 1 changing
        self.assertIn("the dragon lying hid", t)
        self.assertIn("Legge", t)
        t = iching.describe(iching.cast([9] * 6))
        self.assertIn("host of dragons", t)                                    # the 'all lines' text

    def test_a_hexagram_without_text_says_so_instead_of_inventing_it(self):
        k = iching.cast([8, 7, 7, 7, 7, 7])
        with mock.patch.object(iching, "_LEGGE", {}), mock.patch.object(iching, "legge", return_value={}):
            self.assertIn("we do not have Legge's wording", iching.describe(k))


class ChatCastTests(unittest.TestCase):
    def setUp(self): h.reset(); db.x("DELETE FROM iching_casts")

    def ask(self, cid, text, answer="A reading."):
        from sw import chat
        with mock.patch.object(llm, "stream", lambda *a, **k: iter([answer])):
            chat._turn(cid, text)
        return c.get(f"/api/conversations/{cid}").json()["messages"][-1]

    def test_a_question_in_the_chat_is_answered_with_a_fresh_cast_shown_with_the_answer(self):
        cid = c.post("/api/conversations", json={"mode": "iching"}).json()["id"]
        m = self.ask(cid, "Should I take the new job?")
        cast = m["meta"]["iching"]
        self.assertEqual((len(cast["lines"]), cast["question"]), (6, "Should I take the new job?"))
        self.assertIn("primary", cast); self.assertEqual(m["content"], "A reading.")
        self.assertIn("Should I take the new job?", iching.context_for(cid))
        self.assertIn(f"hexagram {cast['primary']['n']}", iching.context_for(cid))

    def test_follow_ups_reuse_the_cast_and_asking_for_another_makes_a_new_one(self):
        cid = c.post("/api/conversations", json={"mode": "iching"}).json()["id"]
        first = self.ask(cid, "Should I take the new job?")["meta"]["iching"]
        follow = self.ask(cid, "What does the changing line mean for my team?")
        self.assertNotIn("iching", follow["meta"])
        self.assertEqual(iching.current(cid)["lines"], first["lines"])
        with mock.patch.object(iching, "toss", side_effect=[7] * 6):
            again = self.ask(cid, "Please cast again for the same question")["meta"]["iching"]
        self.assertEqual((again["lines"], again["primary"]["n"]), ([7] * 6, 1))
        self.assertEqual(iching.current(cid)["lines"], [7] * 6)

    def test_a_greeting_is_not_a_question_and_casts_nothing(self):
        cid = c.post("/api/conversations", json={"mode": "iching"}).json()["id"]
        self.assertNotIn("iching", self.ask(cid, "hello")["meta"])
        self.assertIsNone(iching.current(cid))

    def test_the_daily_card_conversation_keeps_its_own_cast_and_does_not_recast(self):
        cast = c.post("/api/iching/cast", json={"lines": [9, 7, 7, 7, 7, 7], "question": "daily"}).json()["cast"]
        with mock.patch.object(llm, "stream", lambda *a, **k: iter(["Ok."])), mock.patch.object(llm, "text", return_value="Ok."):
            cid = c.post(f"/api/iching/{cast['id']}/chat").json()["id"]
            import time
            for _ in range(100):
                if c.get(f"/api/conversations/{cid}").json()["status"] == "idle": break
                time.sleep(.05)
        self.assertEqual(iching.current(cid)["lines"], [9, 7, 7, 7, 7, 7])
        self.assertNotIn("iching", c.get(f"/api/conversations/{cid}").json()["messages"][-1]["meta"])
