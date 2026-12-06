#!/usr/bin/env python3
"""Turn the Wikisource pages of Legge's Yi King (public domain, 1899) into sw/data/legge.json.
Usage: scripts/build_legge.py <wikisource folder with h1.html .. h64.html> [<baharna folder with h32.htm .. h64.htm>]
Wikisource pages: en.wikisource.org/wiki/Sacred_Books_of_the_East/Volume_16/Hexagram_N (proofread, hexagrams 1 to 31).
Baharna pages: baharna.com/iching/legge/<six digits, bottom line first, 1 = solid>.htm (typed Legge; hexagrams 32 to 64, with the diacritics
dropped and 'The first SIX' for 'The first line'; the other translators on those pages are never read)."""
import html, json, os, re, sys
from html.parser import HTMLParser

class Text(HTMLParser):
    """Visible text of the page body only (not tags, attributes, scripts or page furniture)."""
    def __init__(self): super().__init__(); self.depth = 0; self.skip = 0; self.out = []
    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag in ("script", "style", "sup", "table") or "mw-editsection" in (a.get("class") or "") or "pagenum" in (a.get("class") or ""): self.skip += 1; self.stack = getattr(self, "stack", []) + [tag]
        elif self.skip: self.stack = getattr(self, "stack", []) + [tag]
        if "mw-parser-output" in (a.get("class") or "") and not self.depth: self.depth = 1
        if tag in ("p", "div", "br", "li", "dd", "dt", "h1", "h2", "h3"): self.out.append("\n")
    def handle_endtag(self, tag):
        if self.skip and getattr(self, "stack", None):
            t = self.stack.pop()
            if not self.stack: self.skip = 0
    def handle_data(self, d):
        if self.depth and not self.skip: self.out.append(d)

def page_text(path):
    p = Text(); p.feed(open(path, encoding="utf-8").read())
    return html.unescape("".join(p.out)).replace("​", "")

def one_paragraph(t):
    """A line's text is one paragraph, which may run across a page break; whatever follows it (Legge's notes, page furniture) is not part of it."""
    got = ""
    for piece in t.split("\n"):
        if not piece.strip(): continue
        got = (got + " " + piece.strip()).strip()
        if re.search(r"[.;?!)'\u2019\u201d]$", got): break
    return re.sub(r"\s+", " ", got)

def parse(t, n):
    m = re.search(r"[\u4dc0-\u4dff]", t)                     # the hexagram's own symbol starts the Text
    if not m: raise ValueError(f"hexagram {n}: no hexagram symbol")
    t = t[m.end():]
    first = re.search(r"(?m)^\s*1\.\s", t)
    if not first: raise ValueError(f"hexagram {n}: no line texts")
    judgment = re.sub(r"\s+", " ", re.sub(r"(?m)^\s*Explanation of .*$", "", t[:first.start()])).strip()
    rest = re.split(r"\n\s*(?:Footnotes|Notes?)\s*\n|\n\s*(?:←|→)|\n\s*This work", t[first.start():])[0]
    lines = {}
    for m in re.finditer(r"(?m)^\s*(\d)\.\s+(.*?)(?=^\s*\d\.\s|\Z)", rest, re.S):
        k = int(m.group(1)); body = one_paragraph(re.sub(r"(?m)^\s*Explanation of .*$", "", m.group(2)))
        if k not in lines: lines[k] = body
    return {"judgment": judgment, "lines": {str(k): v for k, v in sorted(lines.items())}}

def baharna(path, n):
    t = re.sub(r"<(script|style)[^>]*>.*?</\1>", "", open(path, encoding="utf-8", errors="replace").read(), flags=re.S)
    t = html.unescape(re.sub(r"<[^>]+>", "", re.sub(r"</?(?:br|p|div|li|tr|h\d)[^>]*>", "\n", t))).replace("\ufeff", "")
    a = t.find("Overall Judgment"); mb = re.search(r"(?m)^\s*(Line Statements[^\n]*|Lines)\s*$", t)
    if a < 0 or not mb: raise ValueError(f"hexagram {n}: markers not found")
    judgment = t[a:mb.start()].split("\n", 1)[1]
    judgment = re.sub(r"\s+", " ", re.split(r"\n\s*\[(?:Whincup|Christensen|Pearson|Redmond|Legge)\]|\nComments on the Thwan|\nGreat Symbolism", judgment)[0]).strip()
    lines = {}
    for m in re.finditer(r"(?m)^\s*(\d) ?\.\s+(.{0,80}?\b(?:first|second|third|fourth|fifth|sixth|topmost|top|uppermost|lowest)\b[^\n]{0,30}?\b(?:SIX|NINE|line)\b.*?)\s*$", t[mb.start():].split("\n", 1)[1]):
        if int(m.group(1)) not in lines:
            lines[int(m.group(1))] = re.sub(r"\b(first|second|third|fourth|fifth|sixth|topmost|top|uppermost|lowest) (?:SIX|NINE)\b", r"\1 line", re.sub(r"\s+", " ", m.group(2)))
    lines = {k: v if re.search(r"[.;?!)'\u2019\u201d]$", v) else v + "." for k, v in lines.items()}      # one line on that site ends without its full stop
    return {"judgment": judgment, "lines": {str(k): v for k, v in sorted(lines.items())}}

def main(folder, bfolder=None):
    out = {"source": "James Legge, The Yî King, Sacred Books of the East vol. 16 (1899), public domain; text via Wikisource", "hexagrams": {}}
    for n in range(1, 65):
        f = os.path.join(folder, f"h{n}.html")
        if not os.path.exists(f) or "noarticletext" in open(f, encoding="utf-8").read(): continue      # Wikisource has transcribed hexagrams 1 to 31 completely (32 stops partway)
        h = parse(page_text(f), n)
        if len(h["lines"]) == (7 if n in (1, 2) else 6): out["hexagrams"][str(n)] = h       # a page left half-transcribed is skipped, not shipped
    if bfolder:
        for n in range(32, 65):
            h = baharna(os.path.join(bfolder, f"h{n}.htm"), n)
            if len(h["lines"]) != 6 or len(h["judgment"]) < 20: raise ValueError(f"hexagram {n}: incomplete")
            out["hexagrams"][str(n)] = h
        out["source"] += "; hexagrams 32 to 64 from the typed copy at baharna.com (diacritics dropped)"
    json.dump(out, open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "sw", "data", "legge.json"), "w"), ensure_ascii=False, indent=1)

if __name__ == "__main__": main(*sys.argv[1:3])
