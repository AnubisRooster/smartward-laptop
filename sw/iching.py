"""I Ching: the three-coin cast, the 64 hexagrams, and Zhu Xi's rules for which text to read.
The cast is made here with the system's secure random source; the model only interprets what was cast."""
import json, os, re, secrets, time
from . import db

# lines are written bottom to top; 1 = solid (yang), 0 = broken (yin)
TRIGRAMS = {"111": "Qian", "100": "Zhen", "010": "Kan", "001": "Gen", "000": "Kun", "011": "Xun", "101": "Li", "110": "Dui"}
_ORDER = ["Qian", "Zhen", "Kan", "Gen", "Kun", "Xun", "Li", "Dui"]
_KING_WEN = [          # [lower trigram][upper trigram], in _ORDER
    [1, 34, 5, 26, 11, 9, 14, 43], [25, 51, 3, 27, 24, 42, 21, 17], [6, 40, 29, 4, 7, 59, 64, 47], [33, 62, 39, 52, 15, 53, 56, 31],
    [12, 16, 8, 23, 2, 20, 35, 45], [44, 32, 48, 18, 46, 57, 50, 28], [13, 55, 63, 22, 36, 37, 30, 49], [10, 54, 60, 41, 19, 61, 38, 58]]
NAMES = {     # number: (pinyin, English, one-line theme in our own words)
    1: ("Qian", "The Creative", "strong, initiating force; lead with persistence and without force"),
    2: ("Kun", "The Receptive", "yielding, supportive strength; follow, nourish, let things form"),
    3: ("Zhun", "Difficulty at the Beginning", "a messy start; keep going, find helpers, don't rush"),
    4: ("Meng", "Youthful Folly", "inexperience; ask sincerely, learn by being taught"),
    5: ("Xu", "Waiting", "patience with confidence; nourish yourself until the time is ripe"),
    6: ("Song", "Conflict", "a dispute; be cautious, seek a fair arbiter, don't press on"),
    7: ("Shi", "The Army", "disciplined collective effort under steady leadership"),
    8: ("Bi", "Holding Together", "alliance and commitment; join sincerely and in good time"),
    9: ("Xiao Chu", "Small Taming", "gentle restraint; small steps, a build-up not yet breaking"),
    10: ("Lu", "Treading", "careful conduct near danger; behave correctly and you are safe"),
    11: ("Tai", "Peace", "harmony and flow between above and below; use it well"),
    12: ("Pi", "Standstill", "blocked communication; withdraw, keep your integrity, wait"),
    13: ("Tong Ren", "Fellowship", "common cause with others; openness over cliques"),
    14: ("Da You", "Great Possession", "abundance held with modesty and clarity"),
    15: ("Qian", "Modesty", "humility that levels things out; steady and successful"),
    16: ("Yu", "Enthusiasm", "inspired readiness and harmony; rally others, prepare"),
    17: ("Sui", "Following", "adapting and following the right lead; win trust by being trustworthy"),
    18: ("Gu", "Work on the Decayed", "repairing what has spoiled; investigate causes, act with care"),
    19: ("Lin", "Approach", "growth is coming close; act with energy, stay mindful of the turn"),
    20: ("Guan", "Contemplation", "watching and being seen; observe clearly before acting"),
    21: ("Shi He", "Biting Through", "an obstruction to remove; decisive, fair resolution"),
    22: ("Bi", "Grace", "form and beauty; polish the small things, don't mistake it for substance"),
    23: ("Bo", "Splitting Apart", "decay from within; do not act, hold still and conserve"),
    24: ("Fu", "Return", "turning point; the light returns, go gently and let it grow"),
    25: ("Wu Wang", "Innocence", "acting without scheming; follow what is natural and true"),
    26: ("Da Chu", "Great Taming", "accumulated strength held back; store up, then act when ready"),
    27: ("Yi", "Nourishment", "what you take in and what you give out; watch both"),
    28: ("Da Guo", "Preponderance of the Great", "heavy load on a weak beam; act exceptionally, ready to go anywhere"),
    29: ("Kan", "The Abysmal", "repeated danger; be sincere, keep your inner course, don't be swallowed"),
    30: ("Li", "The Clinging", "brightness that depends on something to burn; clarity, devotion, tending"),
    31: ("Xian", "Influence", "mutual attraction; be open and receptive, not forceful"),
    32: ("Heng", "Duration", "lasting commitment; keep to your course and adapt within it"),
    33: ("Dun", "Retreat", "a strategic withdrawal while the tide is against you"),
    34: ("Da Zhuang", "Power of the Great", "strength is high; use it rightly, don't overreach"),
    35: ("Jin", "Progress", "rising in recognition; steady advance in clear daylight"),
    36: ("Ming Yi", "Darkening of the Light", "a dark time; protect your light, stay inwardly bright"),
    37: ("Jia Ren", "The Family", "order within the household; each person doing their own part"),
    38: ("Kui", "Opposition", "estrangement; find common ground in small matters"),
    39: ("Jian", "Obstruction", "an obstacle ahead; stop, reflect, seek help, turn inward"),
    40: ("Xie", "Deliverance", "release from tension; act promptly, then let the past go"),
    41: ("Sun", "Decrease", "giving up something to gain what matters; simplicity with sincerity"),
    42: ("Yi", "Increase", "a time to advance and improve; act, take on good works"),
    43: ("Guai", "Breakthrough", "resolute decision against a lingering fault; announce, don't use force"),
    44: ("Gou", "Coming to Meet", "an unexpected encounter; be wary of what gets a foothold"),
    45: ("Cui", "Gathering", "people coming together; focus on a shared purpose and be prepared"),
    46: ("Sheng", "Pushing Upward", "gradual, steady rise; effort now brings advancement"),
    47: ("Kun", "Oppression", "exhaustion and constraint; keep your word, stay composed"),
    48: ("Jing", "The Well", "a source that serves everyone; maintain it, don't leave the rope short"),
    49: ("Ge", "Revolution", "change at the right moment, with trust earned first"),
    50: ("Ding", "The Cauldron", "nourishing something of value; refine and give it a place"),
    51: ("Zhen", "The Arousing", "shock and thunder; stay composed, reflect, carry on"),
    52: ("Gen", "Keeping Still", "stopping at the right moment; calm the mind, rest before moving"),
    53: ("Jian", "Development", "gradual progress step by step, like a tree growing"),
    54: ("Gui Mei", "The Marrying Maiden", "a relationship out of order or subordinate; caution about haste"),
    55: ("Feng", "Abundance", "peak fullness; act now and don't dwell on the coming decline"),
    56: ("Lu", "The Wanderer", "a stranger in a strange place; be modest, careful, brief"),
    57: ("Xun", "The Gentle", "penetrating by persistence; gentle influence, clear direction"),
    58: ("Dui", "The Joyous", "shared joy and open exchange; sincerity with firmness"),
    59: ("Huan", "Dispersion", "dissolving rigidity and ego; bring people together over a shared purpose"),
    60: ("Jie", "Limitation", "healthy limits and budgets; do not carry them to excess"),
    61: ("Zhong Fu", "Inner Truth", "sincerity that moves even the unlikely; be genuine and open"),
    62: ("Xiao Guo", "Small Preponderance", "attend to the small things; be humble rather than ambitious"),
    63: ("Ji Ji", "After Completion", "success achieved; stay alert, trouble can return"),
    64: ("Wei Ji", "Before Completion", "almost there; careful effort at the last stretch"),
}

def _trigram(bits): return TRIGRAMS["".join(map(str, bits))]

def hexagram(bits):
    """bits: six 0/1 values, bottom to top."""
    low, up = _trigram(bits[:3]), _trigram(bits[3:])
    n = _KING_WEN[_ORDER.index(low)][_ORDER.index(up)]
    py, en, theme = NAMES[n]
    return {"n": n, "pinyin": py, "name": en, "theme": theme, "lower": low, "upper": up, "bits": list(bits)}

def toss():
    """Three coins: heads = 3, tails = 2. 6 = old yin (changing), 7 = young yang, 8 = young yin, 9 = old yang (changing)."""
    return sum(3 if secrets.randbelow(2) else 2 for _ in range(3))

def _bits(lines): return [1 if t in (7, 9) else 0 for t in lines]
def _after(lines): return [1 if t in (7, 6) else 0 for t in lines]    # old yin becomes yang, old yang becomes yin

def plan(lines, primary, relating):
    """Which text to read, by Zhu Xi's rules (the most widely taught). Each item: which hexagram and which part, in order of weight."""
    ch = [i + 1 for i, t in enumerate(lines) if t in (6, 9)]
    unch = [i + 1 for i in range(6) if i + 1 not in ch]
    if not ch: return [{"hex": "primary", "part": "judgment"}], "No changing lines: read the primary hexagram's Judgment."
    if len(ch) == 1: return [{"hex": "primary", "part": f"line {ch[0]}"}], "One changing line: read that line."
    if len(ch) == 2: return [{"hex": "primary", "part": f"line {p}"} for p in reversed(ch)], "Two changing lines: read both, the upper one is the more important."
    if len(ch) == 3: return [{"hex": "primary", "part": "judgment"}, {"hex": "relating", "part": "judgment"}], "Three changing lines: read the Judgments of the primary and the relating hexagram, the primary first."
    if len(ch) == 4: return [{"hex": "relating", "part": f"line {p}"} for p in unch], "Four changing lines: read the two unchanging lines of the relating hexagram, the lower one the more important."
    if len(ch) == 5: return [{"hex": "relating", "part": f"line {unch[0]}"}], "Five changing lines: read the one unchanging line of the relating hexagram."
    if primary["n"] in (1, 2): return [{"hex": "primary", "part": "all lines changing"}], f"All six lines changing in {primary['name']}: read its special 'all lines' text."
    return [{"hex": "relating", "part": "judgment"}], "Six changing lines: read the relating hexagram's Judgment."

def cast(lines=None):
    """Six line values (6 to 9), bottom to top. Made here unless the user threw physical coins and typed them in."""
    if lines is None: lines = [toss() for _ in range(6)]
    if len(lines) != 6 or any(t not in (6, 7, 8, 9) for t in lines): raise ValueError("A cast is six lines, each 6, 7, 8 or 9.")
    primary = hexagram(_bits(lines))
    changing = [i + 1 for i, t in enumerate(lines) if t in (6, 9)]
    relating = hexagram(_after(lines)) if changing else None
    reads, how = plan(lines, primary, relating)
    return {"lines": list(lines), "primary": primary, "relating": relating, "changing": changing, "read": reads, "how": how}

_LEGGE = None
def legge():
    """James Legge's 1899 translation (public domain): the Judgment and line texts for all 64 hexagrams, see scripts/build_legge.py for where each came from."""
    global _LEGGE
    if _LEGGE is None:
        try: _LEGGE = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "legge.json"), encoding="utf-8"))["hexagrams"]
        except Exception: _LEGGE = {}
    return _LEGGE

def source_text(c, item):
    """The words Legge gives for one thing the cast points to, or None when we do not have them."""
    h = c["primary"] if item["hex"] == "primary" else c["relating"]
    t = legge().get(str(h["n"]))
    if not t: return None
    part = item["part"]
    if part == "judgment": return t["judgment"]
    if part == "all lines changing": return t["lines"].get("7")
    m = re.match(r"line (\d)$", part)
    return t["lines"].get(m.group(1)) if m else None

def describe(c, question=""):
    """The cast as plain text for the model."""
    p, r = c["primary"], c["relating"]
    rows = ["  " + ("———" if t in (7, 9) else "— —") + ("  (changing)" if t in (6, 9) else "") + f"   line {i + 1}" for i, t in reversed(list(enumerate(c["lines"])))]
    out = [f"Question: {question or '(none: a daily cast)'}", f"Primary hexagram {p['n']}: {p['name']} ({p['pinyin']}); {p['upper']} above {p['lower']}. Theme: {p['theme']}.",
           "Lines, top to bottom:\n" + "\n".join(rows)]
    out.append(f"Changing lines: {', '.join(map(str, c['changing']))}." if c["changing"] else "No changing lines.")
    if r: out.append(f"Relating hexagram {r['n']}: {r['name']} ({r['pinyin']}); {r['upper']} above {r['lower']}. Theme: {r['theme']}.")
    out.append("How to read it (Zhu Xi's rules): " + c["how"] + " Focus on: " + "; ".join(f"{x['part']} of the {x['hex']} hexagram" for x in c["read"]) + ".")
    texts = []
    for x in c["read"]:
        h = c["primary"] if x["hex"] == "primary" else c["relating"]
        t = source_text(c, x)
        texts.append(f"- {x['part']} of hexagram {h['n']}, {h['name']}: " + (f"\"{t}\"" if t else "(we do not have Legge's wording for this one: interpret from the trigrams and theme, and say that you are doing so)"))
    out.append("Source text (James Legge's 1899 translation), quote it faithfully:\n" + "\n".join(texts))
    return "\n".join(out)

# ---- the daily cast ----
def today(): return time.strftime("%Y-%m-%d")

def _row(r):
    if not r: return None
    c = cast(json.loads(r["lines"]))
    return {"id": r["id"], "day": r["day"], "question": r["question"], "conv_id": r["conv_id"], **c}

def get_today(): return _row(db.q("SELECT * FROM iching_casts WHERE day=?", (today(),), one=True))
def get(cid): return _row(db.q("SELECT * FROM iching_casts WHERE id=?", (cid,), one=True))
def history(limit=60):
    return [{"id": r["id"], "day": r["day"], "question": r["question"], "primary": hexagram(_bits(json.loads(r["lines"])))["name"], "n": hexagram(_bits(json.loads(r["lines"])))["n"]}
            for r in db.q("SELECT * FROM iching_casts ORDER BY id DESC LIMIT ?", (limit,))]

def cast_today(question="", lines=None):
    """One cast a day: asking again the same day returns the cast already made."""
    have = get_today()
    if have: return have
    c = cast(lines)
    db.x("INSERT INTO iching_casts(day,question,lines,ts) VALUES(?,?,?,?)", (today(), question.strip()[:300], json.dumps(c["lines"]), db.now()))
    return get_today()

def conversation(cid):
    """Open (once) the conversation about a cast: kept like any chat, answered by the chosen model (cloud is fine), and never added to the knowledge graph."""
    from . import chat
    c = get(cid)
    if not c: return None
    if c["conv_id"] and db.q("SELECT id FROM conversations WHERE id=?", (c["conv_id"],), one=True): return c["conv_id"]
    conv = chat.new_conversation("iching", None, False, title=f"I Ching: {c['primary']['name']} ({c['day']})")
    db.x("UPDATE iching_casts SET conv_id=? WHERE id=?", (conv, cid))
    return conv

RECAST = re.compile(r"\b(cast|throw|toss)\b.{0,25}\b(again|another|new)\b|\b(new|another|fresh) (cast|hexagram|reading|throw)\b|\bcast (me )?(a )?(new|another)\b", re.I)

def current(conv_id):
    """The cast this conversation is talking about: the latest one made in the chat, else the daily cast it was opened from."""
    for m in db.q("SELECT meta FROM messages WHERE conv_id=? AND role='assistant' AND meta LIKE '%\"iching\"%' ORDER BY id DESC LIMIT 1", (conv_id,)):
        c = (json.loads(m["meta"] or "{}")).get("iching")
        if c: return c
    r = db.q("SELECT id FROM iching_casts WHERE conv_id=?", (conv_id,), one=True)
    return get(r["id"]) if r else None

def cast_for_turn(conv_id, text):
    """A question put to the oracle in chat is answered by a fresh cast, made here (never by the model). Follow-up talk about it is not cast again,
    unless the user asks for another. Returns the cast to show and keep with this answer, or None."""
    text = (text or "").strip()
    if current(conv_id) is not None and not RECAST.search(text): return None
    if current(conv_id) is None and not ("?" in text or len(text.split()) >= 3): return None        # a greeting is not a question
    c = cast(); c["question"] = text[:300]
    return c

def context_for(conv_id):
    c = current(conv_id)
    return describe(c, c.get("question", "")) if c else "No cast has been made for this chat yet. Ask the user for their question; the app will cast the coins for it."
