"""EPUB을 읽고 번역 단위(문단 조각)를 찾는 공용 모듈. 추출과 조립이 같은 규칙을 쓰므로 번호가 항상 일치한다."""
import copy, posixpath, re, sys, urllib.parse, zipfile
from lxml import etree

XHTML = "http://www.w3.org/1999/xhtml"
BLOCK = set("""html head body title div p h1 h2 h3 h4 h5 h6 ul ol li dl dt dd table thead tbody tfoot tr td th caption
colgroup col section article aside nav header footer main figure figcaption blockquote pre address hr details summary
form fieldset legend hgroup center""".split())
SKIP = {"script", "style", "math", "svg", "template"}          # 안의 글자는 번역하지 않고 통째로 보존
ATTRS = ("alt", "title", "aria-label", "aria-description")    # 사람이 읽는 속성
DOC_EXT = (".xhtml", ".html", ".htm")
ENC_OK = {"http://www.idpf.org/2008/embedding", "http://ns.adobe.com/pdf/enc#RC"}   # 글꼴 난독화는 DRM이 아님

MAX_FILES, MAX_FILE, MAX_TOTAL = 20_000, 512 * 2**20, 2 * 2**30   # 압축 폭탄 방지: 파일 수, 파일 하나, 전체의 푼 크기(바이트)
MAX_XML = 64 * 2**20                                             # 읽어 들일 XML 문서 하나의 크기

def local(tag): return tag.rsplit("}", 1)[-1] if isinstance(tag, str) else ""

def safe_names(z):
    names = z.namelist()
    for n in names:
        p = posixpath.normpath(n)
        if n.startswith("/") or "\\" in n or p.startswith("..") or re.match(r"^[A-Za-z]:", n):
            sys.exit(f"위험한 경로가 들어 있어 중단합니다: {n}")
    if len(names) != len(set(names)): sys.exit("같은 이름의 파일이 두 번 들어 있습니다")
    infos = z.infolist(); total = sum(i.file_size for i in infos)
    if len(infos) > MAX_FILES: sys.exit(f"파일이 너무 많아 중단합니다: {len(infos)}개 (한도 {MAX_FILES}개)")
    for i in infos:
        if i.file_size > MAX_FILE: sys.exit(f"압축을 풀면 너무 큰 파일이 있어 중단합니다: {i.filename} ({i.file_size / 2**20:.0f}MB, 한도 {MAX_FILE / 2**20:.0f}MB)")
    if total > MAX_TOTAL: sys.exit(f"압축을 풀면 너무 커서 중단합니다: {total / 2**20:.0f}MB (한도 {MAX_TOTAL / 2**20:.0f}MB)")
    return names

def drm_check(z):
    if "META-INF/encryption.xml" not in z.namelist(): return []
    root = parse(z.read("META-INF/encryption.xml"), "encryption.xml")
    algs = {e.get("Algorithm") for e in root.iter() if local(e.tag) == "EncryptionMethod"}
    if algs - ENC_OK:
        sys.exit("DRM(암호화)이 걸린 EPUB이라 번역할 수 없습니다. 암호화를 풀거나 우회하지 않습니다.")
    return sorted(algs)

PARSER = etree.XMLParser(resolve_entities=False, no_network=True, remove_blank_text=False, recover=False, huge_tree=False)

def parse(data, name):
    if len(data) > MAX_XML: sys.exit(f"{name}이 너무 커서 읽지 않습니다: {len(data) / 2**20:.0f}MB (한도 {MAX_XML / 2**20:.0f}MB)")
    try: return etree.fromstring(data, PARSER)
    except etree.XMLSyntaxError as e: sys.exit(f"{name}을 XML로 읽을 수 없습니다: {e}")

class Book:
    def __init__(self, path):
        self.z = zipfile.ZipFile(path); self.names = safe_names(self.z); self.drm = drm_check(self.z)
        c = parse(self.z.read("META-INF/container.xml"), "container.xml")
        self.opf = next(e.get("full-path") for e in c.iter() if local(e.tag) == "rootfile")
        self.opf_root = parse(self.z.read(self.opf), self.opf)
        base = posixpath.dirname(self.opf)
        res = lambda h: posixpath.normpath(posixpath.join(base, urllib.parse.unquote(h)))
        self.manifest = {e.get("id"): {"path": res(e.get("href")), "type": e.get("media-type", ""), "props": e.get("properties", "")}
                         for e in self.opf_root.iter() if local(e.tag) == "item"}
        spine = [self.manifest[e.get("idref")]["path"] for e in self.opf_root.iter() if local(e.tag) == "itemref" and e.get("idref") in self.manifest]
        docs = [m["path"] for m in self.manifest.values() if m["path"].lower().endswith(DOC_EXT) or m["type"] == "application/xhtml+xml"]
        self.docs = spine + [d for d in docs if d not in spine]           # 본문 순서, 그다음 목차 등 spine 밖 문서
        self.ncx = [m["path"] for m in self.manifest.values() if m["type"] == "application/x-dtbncx+xml"]
        self.images = [m["path"] for m in self.manifest.values() if m["type"].startswith("image/")]
    def read(self, n): return self.z.read(n)

def untranslated(root):
    """번역하지 않고 그대로 두는 SVG·수식 안의 글자"""
    return [" ".join("".join(e.itertext()).split())[:60] for e in root.iter()
            if isinstance(e.tag, str) and local(e.tag) in ("svg", "math") and "".join(e.itertext()).strip()]

def is_block(e):
    if not isinstance(e.tag, str): return False
    if local(e.tag) in BLOCK: return True
    return any(isinstance(d.tag, str) and local(d.tag) in BLOCK for d in e.iterdescendants())

def runs(root):
    """(부모, 앞 블록, 인라인 요소들) 목록. run은 블록 사이에 있는 글자와 인라인 요소의 묶음이다.
    앞 블록이 None이면 parent.text부터, 아니면 그 블록의 tail부터 시작한다."""
    out = []
    def walk(e):
        if not isinstance(e.tag, str) or local(e.tag) in SKIP: return
        kids = list(e); start = None; members = []
        def flush(start, members):
            txt = (e.text if start is None else start.tail) or ""
            if txt.strip() or any(has_text(m) for m in members): out.append((e, start, members))
        for i, k in enumerate(kids):
            if is_block(k):
                flush(start, members); walk(k); start, members = k, []
            else: members.append(k)
        flush(start, members)
    walk(root)
    return out

def has_text(e):
    if not isinstance(e.tag, str) or local(e.tag) in SKIP: return bool(e.tail and e.tail.strip())
    return bool("".join(e.itertext()).strip()) or bool(e.tail and e.tail.strip())

def encode(parent, start, members):
    """run을 '글자 ⟦1⟧굵게⟦/1⟧ ⟦2/⟧' 꼴의 문자열과 태그 목록으로 바꾼다."""
    tags = []; parts = []
    def put(t): parts.append(t.replace("⟦", "[[").replace("⟧", "]]"))
    put((parent.text if start is None else start.tail) or "")
    def enc(e, top):
        n = len(tags) + 1; tags.append(e)
        atomic = not isinstance(e.tag, str) or local(e.tag) in SKIP or (len(e) == 0 and not (e.text or ""))
        if atomic: parts.append(f"⟦{n}/⟧")
        else:
            parts.append(f"⟦{n}⟧"); put(e.text or "")
            for c in e: enc(c, False)
            parts.append(f"⟦/{n}⟧")
        put(e.tail or "")
    for m in members: enc(m, True)
    s = "".join(parts)
    lead = re.match(r"\s*", s)[0]; trail = re.search(r"\s*$", s)[0]
    body = re.sub(r"\s+", " ", s.strip())
    return body, tags, lead, trail

def segments(book):
    """문서 순서대로 번역 단위를 돌려준다. id는 '문서번호-순번'."""
    segs = []
    for di, d in enumerate(book.docs, 1):
        root = parse(book.read(d), d); order = {e: n for n, e in enumerate(root.iter())}; items = []
        def last(e): return order[list(e.iter())[-1]]
        for el in root.iter():
            if not isinstance(el.tag, str) or local(el.tag) in SKIP or any(local(x.tag) in SKIP for x in el.iterancestors()): continue
            for a in ATTRS:
                if el.get(a) and el.get(a).strip():
                    items.append((order[el], 0, {"doc": d, "kind": "attr", "attr": a, "node": el, "text": el.get(a).strip(), "root": root}))
        for parent, start, members in runs(root):
            body, tags, lead, trail = encode(parent, start, members)
            items.append((order[parent] if start is None else last(start), 1, {"doc": d, "kind": local(parent.tag), "parent": parent, "start": start,
                          "members": members, "tags": tags, "lead": lead, "trail": trail, "text": body, "root": root}))
        for k, (_, _, sg) in enumerate(sorted(items, key=lambda x: (x[0], x[1])), 1):   # 문서에 나오는 순서대로
            sg["id"] = f"{di:02d}-{k:04d}"; segs.append(sg)
    for ni, n in enumerate(book.ncx, 1):
        root = parse(book.read(n), n); k = 0
        for t in root.iter():
            if local(t.tag) == "text" and t.text and t.text.strip():
                k += 1; segs.append({"id": f"N{ni}-{k:04d}", "doc": n, "kind": "ncx", "node": t, "text": t.text.strip(), "root": root})
    k = 0
    for e in book.opf_root.iter():
        if local(e.tag) in ("title", "description", "subject") and e.text and e.text.strip():
            k += 1; segs.append({"id": f"M-{k:04d}", "doc": book.opf, "kind": "meta-" + local(e.tag), "node": e, "text": e.text.strip(), "root": book.opf_root})
    return segs

TOKEN = re.compile(r"⟦(/?)(\d+)(/?)⟧")

def check_tokens(src, tr):
    """번역문의 자리표시가 원문과 같은 짝으로 올바르게 겹쳐 있는지. 문제 목록을 돌려준다."""
    probs = []
    want = sorted(TOKEN.findall(src)); got = sorted(TOKEN.findall(tr))
    if want != got:
        miss = [f"⟦{a}{n}{b}⟧" for a, n, b in want if (a, n, b) not in got]
        extra = [f"⟦{a}{n}{b}⟧" for a, n, b in got if (a, n, b) not in want]
        if miss: probs.append("자리표시가 빠짐: " + " ".join(miss))
        if extra: probs.append("원문에 없는 자리표시: " + " ".join(extra))
    outside = lambda t: re.sub(r"⟦(\d+)⟧.*?⟦/\1⟧|⟦\d+/⟧", "", t, flags=re.S).strip()
    if src.startswith("⟦") and not outside(src) and outside(tr):
        probs.append(f"원문은 글자가 모두 태그 안에 있는데 번역에는 바깥 글자가 있음: '{outside(tr)[:20]}'")
    stack = []
    for close, n, empty in TOKEN.findall(tr):
        if empty: continue
        if not close: stack.append(n)
        elif not stack or stack.pop() != n: probs.append(f"자리표시 ⟦{n}⟧의 여닫는 순서가 어긋남"); break
    return probs

def decode(seg, tr):
    """번역문을 원래 태그 구조로 되돌려 run 자리에 끼운다."""
    parent, start = seg["parent"], seg["start"]
    shells = []
    for t in seg["tags"]:
        c = copy.deepcopy(t); c.tail = None
        if isinstance(t.tag, str) and local(t.tag) not in SKIP and not (len(t) == 0 and not (t.text or "")):
            for ch in list(c): c.remove(ch)
            c.text = None
        shells.append(c)
    holder = etree.Element("x"); cur = [holder]
    def add_text(s):
        if not s: return
        node = cur[-1]
        if len(node): node[-1].tail = (node[-1].tail or "") + s
        else: node.text = (node.text or "") + s
    pos = 0; text = seg["lead"] + tr + seg["trail"]
    for m in TOKEN.finditer(text):
        add_text(text[pos:m.start()]); pos = m.end()
        close, n, empty = m.groups(); el = shells[int(n) - 1]
        if close: cur.pop()
        else:
            cur[-1].append(el)
            if not empty: cur.append(el)
    add_text(text[pos:])
    # 원래 run 지우기
    for m in seg["members"]: parent.remove(m)
    if start is None: parent.text = holder.text; at = 0
    else: start.tail = holder.text; at = parent.index(start) + 1
    for i, c in enumerate(list(holder)): parent.insert(at + i, c)
