#!/usr/bin/env python3
"""content.txt + layout.json -> 번역 PDF. 형식은 references/format.md 참고."""
import argparse, collections, html, json, re, shutil, statistics, subprocess, sys
from pathlib import Path
import pdfplumber
from PIL import Image
try:
    from playwright.sync_api import sync_playwright
except ImportError:
    sync_playwright = None
from source import load
from lang import profile, css_stack, font_check

ap = argparse.ArgumentParser()
ap.add_argument("pdf"); ap.add_argument("work", type=Path); ap.add_argument("-o", "--out", required=True)
ap.add_argument("--fallback", action="store_true", help="Chromium 대신 PyMuPDF 대체 조판(브라우저를 쓸 수 없을 때)")
ap.add_argument("--allow-unsandboxed", action="store_true", help="Chromium 샌드박스를 끈다. 호스트가 이미 격리한 일회용 환경에서 사용자가 동의했을 때만")
ap.add_argument("--lang", help="번역 언어 코드(ko, ja, en, es, ar …). layout.json의 lang보다 우선")
a = ap.parse_args()
if Path(a.out).resolve() == Path(a.pdf).resolve(): sys.exit("결과 파일이 원본과 같은 경로입니다. 원본을 덮어쓰지 않도록 -o에 다른 이름을 적으세요.")
W = a.work.resolve()
cfg = {"title": "", "columns": "auto", "margin": [48, 49, 62, 49], "gutter": 12, "font_size": "auto", "font_shrink": 0.4,
       "lh_max": 1.66, "lh_min": 1.46, "paragraph": "indent", "headings": "center", "stamp": "", "first_page_number": 1, "page_number": "bottom",
       "header": "", "footer": "", "repeat": [], "side": {}, "figures": {}, "page_overrides": {}, "body_font": "serif", "lang": None}
user = json.loads((W / "layout.json").read_text(encoding="utf-8")) if (W / "layout.json").exists() else {}
cfg.update(user)
LANG = profile(a.lang or cfg["lang"]); cfg["lang"] = LANG["lang"]
if "lh_max" not in user: cfg["lh_max"] = LANG["lh"][0]
if "lh_min" not in user: cfg["lh_min"] = LANG["lh"][1]
SERIF, SANS = css_stack(LANG["serif"], "serif"), css_stack(LANG["sans"], "sans-serif")
KEEP = "keep-all" if LANG["break"] == "keep-all" else "normal"
EMPH = f"font-style:normal;font-family:{SANS};font-weight:500;font-size:.96em" if LANG["script"] == "cjk" else "font-style:italic"
if len(cfg["margin"]) == 3: cfg["margin"].append(cfg["margin"][1])     # 위, 오른쪽, 아래, 왼쪽
source_pages = load(a.pdf)[1]
if cfg["columns"] == "auto":
    cfg["columns"] = collections.Counter(x["cols"] for x in source_pages).most_common(1)[0][0]
if cfg["font_size"] == "auto":
    # 한중일 글자는 네모칸을 꽉 채워 같은 pt의 로마자보다 커 보이므로 원문 본문의 0.92배, 그 밖의 언어는 같은 크기
    sz = [p["size"] for p in source_pages if p["size"]]
    cfg["font_size"] = round(min(11.5, max(8.5, statistics.median(sz) * LANG["scale"])), 1) if sz else 9.4
if (fw := font_check(cfg["lang"])): print("주의:", fw)
DPI, S = 400, 400 / 72
with pdfplumber.open(a.pdf) as d:
    PW, PH = float(d.pages[0].width), float(d.pages[0].height)
esc = html.escape
rendered, warns = {}, []

def figure(name):
    if name not in cfg["figures"]:
        sys.exit(f"layout.json에 그림 '{name}'이 없습니다")
    f = cfg["figures"][name]; n = f["page"]
    if n not in rendered:
        subprocess.run(["pdftoppm", "-r", str(DPI), "-f", str(n), "-l", str(n), "-singlefile", "-png", a.pdf, str(W / f"_src{n}")], check=True)
        rendered[n] = Image.open(W / f"_src{n}.png").convert("RGB")
    im = rendered[n]; x0, y0, x1, y1 = f["box"]
    im.crop([round(v * S) for v in f["box"]]).save(W / f"_{name}.png")
    o = (f'<svg class="figure" viewBox="{x0} {y0} {x1-x0} {y1-y0}" style="width:{x1-x0}pt">'
         f'<image href="_{name}.png" x="{x0}" y="{y0}" width="{x1-x0}" height="{y1-y0}"/>')
    for l in f.get("labels", []):
        p, q, r, s = l["box"]; st = l.get("style", "").split(); sz = l.get("size", 8)
        bg = l.get("bg")
        if not bg:
            px = im.crop([round(v * S) for v in l["box"]])
            bg = "rgb%s" % (max(px.getcolors(px.width * px.height))[1],)
        o += f'<rect x="{p}" y="{q}" width="{r-p}" height="{s-q}" fill="{bg}"/>'
        anchor, x = ("end", r) if "right" in st else ("start", p) if "left" in st else ("middle", (p + r) / 2)
        lines = l["text"].split("\n") if l["text"] else []
        if sz < 5.5 and lines: warns.append(f"그림 {name}: 라벨 '{l['text']}'이 {sz}pt로 너무 작음. 캡션에서 설명할 것")
        if "vertical" in st:
            cx, cy = (p + r) / 2, (q + s) / 2
            o += (f'<text transform="translate({cx+sz*.36:.2f} {cy:.2f}) rotate(-90)" font-size="{sz}" text-anchor="middle" fill="{l.get("color", "#000")}" '
                  f'data-fit="{s-q}" class="{" ".join(st)}">{esc(" ".join(lines))}</text>')
            continue
        for i, t in enumerate(lines):
            y = (q + s) / 2 + (i - (len(lines) - 1) / 2) * sz * 1.22 + sz * .36
            o += (f'<text x="{x}" y="{y:.2f}" font-size="{sz}" text-anchor="{anchor}" fill="{l.get("color", "#000")}" '
                  f'data-fit="{r-p}" class="{" ".join(st)}">{esc(t)}</text>')
    return o + "</svg>"


def math(tex, block=False):              # 브라우저에서 KaTeX가 그린다
    return f'<span class="tex{" big" if block else ""}">{esc(tex)}</span>'

def inline(s):
    keep = []
    def hold(x):
        keep.append(x); return f"\x00{len(keep)-1}\x00"
    s = re.sub(r"`(.+?)`", lambda m: hold(f"<code>{esc(html.unescape(m[1]))}</code>"), s)
    s = re.sub(r"(?<!\\)\$(.+?)(?<!\\)\$", lambda m: hold(math(html.unescape(m[1]))), s)
    s = re.sub(r"\[([^\[\]]+)\]\((https?://[^\s)]+)\)", lambda m: hold(f'<a href="{esc(m[2])}">') + m[1] + hold("</a>"), s)
    def url(m):
        u = re.sub(r"\\([_*{}$])", r"\1", m[0]).rstrip(".,;"); return hold(f'<a href="{esc(html.unescape(u))}">{re.sub(r"([/_])(?=[^/])", r"\1<wbr>", u)}</a>') + re.search(r"[.,;]*$", m[0])[0]
    s = re.sub(r"https?://[^\s<>()\x00\u0080-\uffff]+", url, s)
    s = re.sub(r"\b10\.\d{4,}/[^\s<>()\x00\u0080-\uffff]+", lambda m: hold(f'<a href="https://doi.org/{m[0].rstrip(".,;")}">{m[0].rstrip(".,;")}</a>') + m[0][len(m[0].rstrip(".,;")):], s)
    s = re.sub(r"\\([_*{}`$\\\[])", lambda m: hold(esc(m[1])), s)
    s = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", s)
    s = re.sub(r"_(.+?)_", r"<i>\1</i>", s)
    s = re.sub(r"\{(.+?)\}", r"<span class=sc>\1</span>", s)
    s = re.sub(r" (?=\[\d)", "&nbsp;", s)
    s = re.sub(r"(\x00)\(", r"\1<wbr>(", s)
    while "\x00" in s:
        s = re.sub("\x00(\\d+)\x00", lambda m: keep[int(m[1])], s)
    return s

def cite(h, refs):
    """본문 인용을 참고문헌 항목으로 잇는다. 태그 밖의 글자만 건드린다."""
    parts = re.split(r"(<(?:a|code)\b.*?</(?:a|code)>|<span class=.tex.*?</span>|<[^>]+>)", h, flags=re.S)
    def num(m): return re.sub(r"\d+", lambda d: f'<a href="#{refs[d[0]]}">{d[0]}</a>' if d[0] in refs else d[0], m[0])
    def auth(m):
        k = refs.get((m[1], m[2])); return f'<a href="#{k}">{m[0]}</a>' if k else m[0]
    for i in range(0, len(parts), 2):
        t = re.sub(r"\[\d+(?:[,–-]\s?\d+)*\]", num, parts[i])
        parts[i] = re.sub(r"([A-Z][\w’'@-]+)(?: et al\.| (?:&amp;|&|and) [A-Z][\w’'-]+)?,? \(?((?:19|20)\d\d[a-z]?)", auth, t) if t == parts[i] else t
    return "".join(parts)

from content import parse
pages, _ = parse(W / "content.txt")
def page_config(idx):
    c = {**cfg, **cfg["page_overrides"].get(str(idx), {})}
    # @page가 원본 쪽의 순서와 1:1이면 크기를 자동 보존한다.
    src = source_pages[idx-1] if len(pages) == len(source_pages) else source_pages[0]
    w, h = c.get("size", [src["w"], src["h"]])
    margin = list(c["margin"])
    if len(margin) == 3: margin.append(margin[1])
    if len(margin) != 4 or c["columns"] not in (1, 2): sys.exit(f"잘못된 쪽 설정: {idx}")
    t, r, b, l = margin
    if min(w,h) <= 0 or min(margin) < 0 or w-l-r-(c["columns"]-1)*c["gutter"] <= 0 or h-t-b <= 0:
        sys.exit(f"쪽 크기/여백 오류: {idx}")
    return c, w, h, t, r, b, l
for idx, p in enumerate(pages, 1):
    if page_config(idx)[0]["columns"] == 1 and (p["right"] or p["footR"]):
        sys.exit(f"{idx}쪽: 1단 문서에서는 @right, @footR을 쓸 수 없습니다")
refs = {}
for p in pages:
    for bl in (x for v in p.values() for x in v if x["kind"] == "ref"):
        t = re.sub(r"[_*\\]", "", bl["text"]); bl["anchor"] = f"ref{len(refs)}_{len(bl['text'])}"
        if m := re.match(r"\[(\d+)\]", t): refs[m[1]] = bl["anchor"]
        elif m := re.match(r"(?:[A-Z]\.[ -]?(?:-?[A-Z]\.[ -]?)*)?([A-Z][\w’'@-]+)", t):   # 'Tukey, J.' 와 'J. Tukey' 모두
            ys = re.findall(r"\(((?:19|20)\d\d[a-z]?)\)", t) or re.findall(r"(?<![\w./:-])((?:19|20)\d\d[a-z]?)(?![\w/-]|\.\d)", re.sub(r"https?://\S+", "", t))[-1:]
            if ys: refs.setdefault((m[1], ys[0]), bl["anchor"])

def render(bl):
    k, t = bl["kind"], bl["text"]
    if k == "fig":
        name, _, cap = t.partition("|")
        return f'<div class=figbox>{figure(name)}' + (f'<div class=figcap>{cite(inline(cap), refs)}</div>' if cap else "") + "</div>"
    if k == "eq":
        tex, no = t, ""
        if m := re.search(r"\|\s*\(([\w.]+)\)\s*$", t): tex, no = t[:m.start()], f"({m[1]})"
        return f'<div class=eq><span></span><div class=eqm>{math(tex, True)}</div><span class=eqn>{no}</span></div>'
    if k == "code": return f"<pre>{esc(t)}</pre>"
    if k == "html": return t
    h = inline(t); run = " runin" if k in ("p", "c") and t.startswith("**") else ""   # 문단 첫머리 소제목
    return f'<div class="{k}{run}"' + (f' id="{bl["anchor"]}"' if k == "ref" else "") + f'>{h if k == "ref" else cite(h, refs)}</div>'
slots = [{s: [render(b) for b in v] for s, v in p.items()} for p in pages]

mt, mr, mb, ml = cfg["margin"]; nc = cfg["columns"]
colw = (PW - ml - mr - (nc - 1) * cfg["gutter"]) / nc
css = f"""@page{{size:{PW}pt {PH}pt;margin:0}}*{{box-sizing:border-box}}
body{{margin:0;font-family:{SERIF};word-break:normal;overflow-wrap:break-word}}.pg{{direction:{LANG["dir"]}}}.katex,code,pre,.eqm{{direction:ltr;unicode-bidi:isolate}}.pg a{{unicode-bidi:plaintext}}
.title,.author,.affil,.cap,.h1,.h2,.h3,.figcap{{word-break:{KEEP}}}
.head-left .h1{{font-family:{SANS}}}.h2,.h3,.body-sans{{font-family:{SANS}}}svg text{{font-family:{SERIF}}}svg .sans{{font-family:{SANS}}}i{{{EMPH}}}
.pg{{width:{PW}pt;height:{PH}pt;position:relative;padding:{mt}pt {mr}pt {mb}pt {ml}pt;font-size:var(--fs);break-after:page;overflow:hidden;display:flex;flex-direction:column}}.pg:last-child{{break-after:auto}}
.cols{{display:flex;gap:{cfg['gutter']}pt;flex:1;min-height:0}}.col{{width:{colw}pt;height:100%;display:flex;flex-direction:column;text-align:justify;line-height:var(--lh)}}
.flow{{flex:1;min-height:0}}.fixed,.foots,.top{{flex:none}}""" + """
.title{font-size:21pt;text-align:center;line-height:1.35}.author{text-align:center;font-size:11pt;margin-top:10pt}.affil{text-align:center;font-size:8.8pt;line-height:1.45;margin:3pt 0 14pt}
.p{text-indent:1em}.li{padding-inline-start:18pt;position:relative}.li:not(.cont):before{content:"•";position:absolute;inset-inline-start:8pt}.abs{font-weight:700;font-size:.9em;text-indent:1em}
.ref{font-size:.85em;padding-inline-start:2em;text-indent:-2em}.cont{text-indent:0}.part{text-align-last:justify}
.h1{text-align:center;margin:7pt 0 3pt;font-size:1.04em;font-weight:500}.head-left .h1{text-align:start;font-weight:700;font-size:1.2em}.h2,.h3{margin:6pt 0 2pt;font-weight:500;font-size:.98em}
.eq{display:flex;align-items:center;margin:.45em 0}.eq>span{flex:0 1 auto;min-width:1.8em}.eqm{flex:1;min-width:0}.eqn{text-align:right}.katex{font-size:1.06em;line-height:1.2;text-indent:0}.eqm{text-align:center}.eqm .katex-display{margin:0;white-space:nowrap}
pre{font-family:"DejaVu Sans Mono","Noto Sans Mono",monospace;font-size:.82em;line-height:1.45;margin:.7em 0;white-space:pre-wrap;text-align:left}a{color:#1a4f9c;text-decoration:none}a:has(code){color:inherit}
.ref i{font-family:inherit;font-weight:400;font-style:italic;font-size:1em}.para-space .p{text-indent:0}.para-space .p:not(.part),.para-space .c:not(.part){margin-bottom:.55em}.hd i,.ft i{font-family:inherit;font-weight:400;font-style:italic}
.side{position:absolute;font-size:7.4pt;line-height:1.5}.side .p{text-indent:0;margin-bottom:.5em}.rep{position:absolute}.hd,.ft{position:absolute;font-size:7.6pt;line-height:1.35}.hd{top:22pt;text-align:center;border-bottom:.5pt solid;padding-bottom:2pt}.ft{border-top:.5pt solid;padding-top:3pt}
.foot{font-size:7.2pt;line-height:1.4;padding-top:5pt}
b i,i b{font-weight:700}em{font-style:italic}
code{font-family:"DejaVu Sans Mono","Liberation Mono",monospace;font-size:.82em}.sc{font-variant:small-caps}sup,sub{font-size:.7em;line-height:0}
.figure{display:block;margin:0 auto;max-width:100%}.figcap{text-align:center;font-size:.87em;margin:6pt 0 12pt;line-height:1.4}.runin:not(.cont):not(:first-child){margin-top:.7em}table+.cap{margin:5pt 0 11pt!important}.li+.p,.li+.c{margin-top:.35em}.cap{text-align:center;font-size:.87em;line-height:1.45;margin-bottom:4pt}
table{border-collapse:collapse;width:100%;font-size:7.3pt;line-height:1.35;border-top:1pt solid;border-bottom:1pt solid;margin-bottom:11pt;text-align:center}td,th{padding:1pt 2pt;white-space:nowrap}table.wrap td,table.wrap th{white-space:normal}.h td{border-bottom:.5pt solid}.l{text-align:left}.v{border-bottom:.5pt solid;width:14pt}.v span{writing-mode:vertical-rl;transform:rotate(180deg)}
svg .bold{font-weight:700}
.n{position:absolute;bottom:32pt;left:0;width:100%;text-align:center;font-size:9pt}.stamp{position:absolute;left:13pt;top:215pt;writing-mode:vertical-rl;transform:rotate(180deg);font:19pt "Liberation Serif",serif;color:#7f7f7f;white-space:nowrap}"""

# Named page rules let the same PDF contain portrait, landscape, and other page sizes.
for idx in range(1, len(pages)+1):
    c,w,h,t,r,b,l = page_config(idx)
    cw = (w-l-r-(c["columns"]-1)*c["gutter"])/c["columns"]
    css += f"@page page{idx}{{size:{w}pt {h}pt;margin:0}}.pg.page{idx}{{page:page{idx};width:{w}pt;height:{h}pt;padding:{t}pt {r}pt {b}pt {l}pt}}.page{idx} .cols{{gap:{c['gutter']}pt}}.page{idx} .col{{width:{cw}pt}}"
css += '.pg .n.hidden{display:none}'
KATEX = (Path(__file__).resolve().parent.parent / "assets/katex").as_uri()
def J(x): return "".join(x)
def reps(no):                             # "logo"는 모든 쪽, "logo@1,3"은 그 쪽에만
    o = ""
    for r in cfg["repeat"]:
        n, _, only = r.partition("@")
        if not only or str(no) in only.split(","): x, y = cfg["figures"][n]["box"][:2]; o += f'<div class=rep style="left:{x}pt;top:{y}pt">{figure(n)}</div>'
    return o
def page(p, no, first, idx):
    c, PW, PH, mt, mr, mb, ml = page_config(idx)
    nc = c["columns"]
    wide = f"left:{ml}pt;right:{mr}pt"
    cs = "".join(f'<div class=col><div class=fixed>{J(p.get(s, []))}</div><div class=flow></div><div class=foots>{J(p.get(f, []))}</div></div>'
                 for s, f in [("left", "footL"), ("right", "footR")][:nc])
    sd = c["side"]
    return (f'<div class="pg page{idx} para-{c["paragraph"]} head-{c["headings"]} body-{c["body_font"]}">{reps(no)}'
            + (f'<div class=hd dir=auto style="{wide}">{inline(c["header"])}</div>' if c["header"] else "")
            + (f'<div class=side style="left:{sd.get("x", 28)}pt;top:{sd.get("y", mt)}pt;width:{sd.get("width", ml - 40)}pt">{J(p["side"])}</div>' if p.get("side") else "")
            + f'<div class=top>{J(p.get("top", []))}</div><div class=cols>{cs}</div><template>{J(p.get("body", []))}</template>'
            + (f'<div class=ft dir=auto style="{wide};top:{PH-mb+14}pt">{inline(c["footer"])}</div>' if c["footer"] else "")
            + ('' if c["page_number"] == "none" else f'<div class=n>{no}</div>' if c["page_number"] == "bottom" else f'<div class=n style="text-align:right;right:{mr-18}pt;width:auto;left:auto;bottom:auto;top:{PH-mb+16}pt">{no}</div>')
            + (f'<div class=stamp>{esc(cfg["stamp"])}</div>' if first and cfg["stamp"] else "") + "</div>")
n0 = cfg["first_page_number"]
body = J(page(p, n0 + i, i == 0, i+1) for i, p in enumerate(slots))
blank = page({}, "@NO@", False, len(slots))
# Only local files load, and scripts inside the document never run. The route below does not see WebSockets; this policy does.
CSP = "default-src 'none'; script-src file:; style-src file: 'unsafe-inline'; img-src file: data:; font-src file: data:"
(W / "_out.html").write_text(f'<!DOCTYPE html><html lang="{cfg["lang"]}" dir="{LANG["dir"]}"><meta charset=utf-8><meta http-equiv="Content-Security-Policy" content="{CSP}"><title>{esc(cfg["title"])}</title><link rel=stylesheet href="{KATEX}/katex.min.css"><script src="{KATEX}/katex.min.js"></script><style>{css}</style>{body}<template id=blank>{blank}</template></html>', encoding="utf-8")

MATH = """()=>{const bad=[],roots=[document,...[...document.querySelectorAll('template')].map(t=>t.content)];
for(const r of roots)for(const e of r.querySelectorAll('.tex')){const t=e.textContent;
  try{katex.render(t,e,{displayMode:e.classList.contains('big'),output:'html',throwOnError:true,strict:false})}catch(x){bad.push(t+'  ('+x.message+')')}}
return bad}"""
LAYOUT = r"""(cfg)=>{
const EPS=1.5;
function split(el,limit){               // limit 아래로 넘어가는 첫 줄부터 새 블록으로 떼어낸다
  const w=document.createTreeWalker(el,NodeFilter.SHOW_TEXT),r=document.createRange();let n;
  const top=el.getBoundingClientRect().top,lh=parseFloat(getComputedStyle(el).lineHeight);
  if(limit-top<2*lh)return null;        // 한 줄만 남기지 않는다
  while(n=w.nextNode())for(let i=0;i<n.length;i++){
    r.setStart(n,i);r.setEnd(n,i+1);const b=r.getBoundingClientRect();if(!b.height)continue;
    const m=n.parentElement.closest('.base'),box=m?m.getBoundingClientRect():b;
    if((box.top+box.bottom)/2+lh/2>limit+EPS){
      const q=document.createRange();m?q.setStartBefore(m):q.setStart(n,i);q.setEndAfter(el.lastChild);
      const rest=el.cloneNode(false);rest.append(q.extractContents());rest.removeAttribute('id');
      if(!el.textContent.trim()){el.replaceChildren(...rest.childNodes);return null}
      rest.classList.add('cont');el.classList.add('part');return rest}}
  return null}
const heads=e=>e&&/\b(h[123]|cap)\b/.test(e.className);
function lay(pg,items,fs,lh){           // 넣고 남은 블록을 돌려준다
  pg.style.setProperty('--lh',lh);pg.style.setProperty('--fs',fs+'pt');
  const src=items.map(e=>e.cloneNode(true));
  const flows=[...pg.querySelectorAll('.flow')];flows.forEach(f=>f.replaceChildren());
  let k=0;const slack=[];
  for(const f of flows){
    const limit=f.getBoundingClientRect().bottom;
    while(k<src.length){
      const el=src[k];f.append(el);
      if(el.classList.contains('eq')){  // 긴 수식은 75%까지 줄여 단 폭에 맞춘다
        const m=el.querySelector('.eqm'),h=m.querySelector('.katex-html');m.style.fontSize='';
        const w=Math.max(0,...[...h.querySelectorAll(':scope>.base')].map(b=>b.getBoundingClientRect().right))-Math.min(...[...h.querySelectorAll(':scope>.base')].map(b=>b.getBoundingClientRect().left)),a=m.clientWidth;
        if(w>a)m.style.fontSize=Math.max(.75,a/w*.985).toFixed(3)+'em'}
      if(el.getBoundingClientRect().bottom<=limit+EPS){k++;continue}
      const rest=/\b(p|c|abs|li|ref)\b/.test(el.className)?split(el,limit):null;
      if(rest)src[k]=rest;else{el.remove();
        while(heads(f.lastElementChild)){src[--k]=f.lastElementChild;f.lastElementChild.remove()}}
      break}
    const e=f.lastElementChild;slack.push(Math.round((limit-(e?e.getBoundingClientRect().bottom:f.getBoundingClientRect().top))*.75))}
  const fixedOver=[...pg.querySelectorAll('.col')].some(c=>c.scrollHeight>c.clientHeight+2)||pg.scrollHeight>pg.clientHeight+2||pg.querySelector('.cols').getBoundingClientRect().height<=0;
  return{left:src.slice(k).map(e=>e.cloneNode(true)),slack,fixedOver,fs,lh}}
const base=[...document.querySelectorAll('body>.pg')],own=base.map(p=>[...p.querySelector('template').content.children]);
const blank=document.getElementById('blank');
const h=els=>els.reduce((s,e)=>s+e.textContent.length,0);
function run(fs,lh,flow){               // 글자 크기는 문서 전체에서 하나, 줄 간격은 쪽마다 0.08까지만 줄인다
  document.querySelectorAll('.extra').forEach(e=>e.remove());
  let carry=[],out=[],pgs=[...base];
  for(let i=0;i<pgs.length;i++){
    const items=[...carry,...(own[i]||[])];let r;
    for(let d=0;d<=.0801;d+=.02){if(lh-d<cfg.min-1e-6&&d)break;r=lay(pgs[i],items,fs,+(lh-d).toFixed(2));if(!r.left.length)break}
    if(r.left.length&&!flow)return null;
    if(r.left.length&&r.left.length===items.length&&!r.slack.some(s=>s<cfg.colh*.9)){r.stuck=true;out.push({...r,carry:h(r.left),remaining:r.left.length});break}
    carry=r.left;out.push({...r,left:undefined,carry:h(carry),remaining:carry.length});
    if(carry.length&&i===pgs.length-1&&pgs.length<base.length*2+3){
      const e=blank.content.firstElementChild.cloneNode(true);e.classList.add('extra');
      e.innerHTML=e.innerHTML.replace('@NO@',cfg.no+i+1);blank.before(e);pgs.push(e)}}
  return out}
let res=null;
for(let fs=cfg.fs;fs>=cfg.fs-cfg.shrink-1e-6&&!res;fs-=.2)for(let lh=cfg.max;lh>=cfg.min-1e-6&&!res;lh-=.02)res=run(+fs.toFixed(1),+lh.toFixed(2),false);
if(!res){                               // 크기를 더 줄이지 않고 다음 쪽으로 넘긴다
  let best=null;for(const lh of [1.6,1.56,1.52,1.48,cfg.min].filter(x=>x<=cfg.max&&x>=cfg.min)){const r=run(cfg.fs,lh,true);const moved=r.reduce((s,x)=>s+(x.carry||0),0);
    if(!best||r.length<best.n||r.length===best.n&&moved<best.moved*.7)best={n:r.length,moved,lh}}
  res=run(cfg.fs,best.lh,true)}
const warn=[];
document.querySelectorAll('svg text[data-fit]').forEach(t=>{const w=t.getComputedTextLength();if(w>+t.dataset.fit+.5)warn.push(`그림 라벨 '${t.textContent}'이 상자보다 ${(w-t.dataset.fit).toFixed(1)}pt 넓음`)});
document.querySelectorAll('body>.pg').forEach((p,i)=>{
  p.querySelectorAll('.col').forEach(c=>{const R=c.getBoundingClientRect().right;c.querySelectorAll('table,.katex,pre,.figure').forEach(e=>{const o=e.getBoundingClientRect().right-R;if(o>4)warn.push(`${cfg.no+i}쪽: ${{TABLE:'표',PRE:'코드'}[e.tagName]||(e.matches('.katex')?'수식':'그림')}이 단 폭을 ${(o*.75).toFixed(0)}pt 넘음 (${e.textContent.slice(0,20)})`)})});
  const s=p.querySelector('.side');if(s&&s.scrollHeight&&s.getBoundingClientRect().bottom>p.getBoundingClientRect().bottom-30)warn.push(`${cfg.no+i}쪽: 옆단이 쪽을 넘음`)});
blank.remove();
return{res:res.map(r=>({fs:r.fs,lh:r.lh,slack:r.slack,carry:r.carry||0,remaining:r.remaining||0,fixedOver:r.fixedOver,stuck:!!r.stuck})),warn,n:base.length}}"""
def fallback(reason):
    if LANG["dir"] == "rtl" or cfg["lang"].split("-")[0] in ("hi", "bn", "ta", "te", "mr", "gu", "kn", "ml", "pa", "ne", "si", "th", "lo", "km", "my"):
        sys.exit(f"대체 조판({reason})은 {cfg['lang']} 글자의 이어 쓰기·오른쪽에서 왼쪽 배치를 처리하지 못해 쓸 수 없습니다. "
                 "브라우저가 있는 환경에서 조판하거나, 사용자에게 설치 동의를 받으세요(python3 -m playwright install chromium).")
    from build_fallback import build_fallback
    build_fallback(W, a.out, cfg, slots, page_config, inline, a.pdf, reason)
    sys.exit(0)

if a.fallback:
    fallback("--fallback 지정")
if sync_playwright is None:
    fallback("Playwright 미설치")
with sync_playwright() as p:
    # Prefer an actual browser and try Playwright-managed Chromium if the system wrapper fails.
    # Playwright turns the Chromium sandbox off unless asked, so ask for it.
    b = None; blocked = False
    for exe in dict.fromkeys([shutil.which("google-chrome"), shutil.which("chromium"), None]):
        try:
            b = p.chromium.launch(executable_path=exe, chromium_sandbox=not a.allow_unsandboxed)
            break
        except Exception as e:
            blocked = blocked or not a.allow_unsandboxed and "sandbox" in str(e).lower()
    if b is None:
        fallback("이 환경에서는 Chromium 샌드박스를 켤 수 없음. 호스트가 이미 격리한 일회용 환경이고 사용자가 동의하면 --allow-unsandboxed로 다시 실행" if blocked
                 else "Chromium 실행 파일 없음 또는 시작 실패")
    g = b.new_page(); g.route("**/*", lambda route: route.continue_() if route.request.url.startswith(("file:", "data:", "blob:")) else route.abort()); g.goto((W / "_out.html").as_uri()); g.emulate_media(media="print")
    if bad := g.evaluate(MATH): sys.exit("수식을 읽을 수 없습니다:\n" + "\n".join(bad))
    # 글꼴이 늦게 붙으면 단 나누기가 어긋나므로 모두 읽은 뒤 배치한다
    g.evaluate("async()=>{await Promise.all([...document.fonts].map(f=>f.load().catch(()=>0)));await document.fonts.ready}")
    r = g.evaluate(LAYOUT, {"fs": cfg["font_size"], "shrink": cfg["font_shrink"], "max": cfg["lh_max"], "min": cfg["lh_min"], "no": n0, "colh": PH - mt - mb})
    g.pdf(path=a.out, prefer_css_page_size=True, print_background=True); b.close()
bad = False; res = r["res"]
print(f"본문 {res[0]['fs']}pt (문서 전체 동일)")
for i, x in enumerate(res):
    msg = f"{n0+i}쪽 줄간격 {x['lh']} 단별 남은 높이(pt) {x['slack']}"
    if i >= r["n"]: msg += "  (추가된 쪽)"
    if x["carry"]: msg += f"  → {x['carry']}자를 다음 쪽으로 넘김"
    if x["fixedOver"] or x["stuck"]: bad = True; msg += "  넘침: 고정 자리의 그림·표·각주나 나눌 수 없는 블록이 너무 큼. 내용이 잘림"
    print(msg)
if res[-1]["remaining"]: bad = True; print("넘침: 마지막 쪽 뒤에도 내용이 남음")
for w in warns + r["warn"]: print("주의:", w)
(W / "build-report.json").write_text(json.dumps({"result":r,"warnings":warns,"overflow":bad}, ensure_ascii=False, indent=2), encoding="utf-8")
sys.exit(1 if bad else 0)
