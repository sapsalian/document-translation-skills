"""Offline PyMuPDF fallback for the browser typesetter; prioritize completeness."""
from pathlib import Path
import html
import json
import re
import hashlib
import fitz
from PIL import Image
from lxml import html as lhtml


def build_fallback(work, out, cfg, slots, page_config, inline, original, reason):
    warnings = [f"Chromium 조판 불가: PyMuPDF 대체 조판 사용 ({reason}).",
                "내부 링크·북마크, 표 셀 폭, 세부 타이포그래피와 수식 기준선은 별도 확인 필요."]
    work = Path(work)
    archive = fitz.Archive(str(work))
    font_size = float(cfg["font_size"])
    font_family = "sans-serif" if cfg["body_font"] == "sans" else "serif"   # PyMuPDF는 언어에 맞는 내장 글꼴로 대체한다
    css = f"""body{{margin:0;padding:0;font-family:{font_family};font-size:{font_size}pt;line-height:1.48;color:#111}}
    div,p{{margin:0;padding:0}}.p,.c{{margin-bottom:4pt}}.title{{font-size:21pt;text-align:center;font-weight:bold;margin-bottom:8pt}}
    .author,.affil{{text-align:center;margin-bottom:4pt}}.h1,.h2,.h3{{font-weight:bold;margin-top:4pt;margin-bottom:3pt}}
    .h1{{font-size:1.2em}}.h2,.h3{{font-size:1.05em}}.li{{margin-left:15pt}}.figcap,.cap{{text-align:center;font-size:.9em}}
    .foot,.ref{{font-size:.85em}}.eq{{text-align:center}}.eqn{{font-size:.85em}}.figbox{{text-align:center}}
    table{{border-collapse:collapse;margin:4pt 0}}td,th{{border:.5pt solid #888;padding:3pt;font-size:.9em}}th{{font-weight:bold}}
    pre,code{{font-family:monospace;font-size:.86em}} a{{color:#1a4f9c}}"""
    doc = fitz.open()
    images = {}
    math_images = {}

    def make_figure(name):
        if name in images:
            return images[name]
        if not re.fullmatch(r"[\w.-]+", name) or name not in cfg["figures"]:
            raise ValueError(f"잘못된 그림 이름: {name}")
        f = cfg["figures"][name]
        x0,y0,x1,y1 = f["box"]
        w,h = x1-x0,y1-y0
        if not (w>0 and h>0):
            raise ValueError(f"그림 크기 오류 {name}")
        base = work / f"_{name}.png"
        if not base.is_file():
            with fitz.open(original) as source:
                pix = source[f["page"]-1].get_pixmap(matrix=fitz.Matrix(4,4),clip=fitz.Rect(*f["box"]),alpha=False)
                pix.save(str(base))
        if not f.get("labels"):
            images[name] = (base.name,w,h)
            return images[name]
        # Keep source pixels and replace only the designated label rectangle on a PDF page.
        with fitz.open() as temp:
            p = temp.new_page(width=w,height=h)
            p.insert_image(p.rect,filename=str(base))
            for label in f["labels"]:
                a,b,c,d = label["box"]
                box = fitz.Rect(a-x0,b-y0,c-x0,d-y0)
                if not p.rect.contains(box):
                    raise ValueError(f"그림 {name}: 라벨 영역이 그림 밖입니다")
                if label.get("bg"):
                    bg = label["bg"]
                else:
                    pix = p.get_pixmap(clip=box, matrix=fitz.Matrix(2,2), alpha=False)
                    im = Image.frombytes("RGB",(pix.width,pix.height),pix.samples)
                    colors = im.getcolors(im.width*im.height)
                    v = max(colors)[1] if colors else (255,255,255)
                    bg = "#%02x%02x%02x" % v
                if re.fullmatch(r"#[0-9a-fA-F]{6}",bg):
                    color = tuple(int(bg[i:i+2],16)/255 for i in (1,3,5))
                elif m := re.fullmatch(r"rgb\(\s*(\d+),\s*(\d+),\s*(\d+)\s*\)",bg):
                    color = tuple(int(i)/255 for i in m.groups())
                else:
                    try: color = fitz.utils.getColor(bg)
                    except Exception: raise ValueError(f"지원하지 않는 배경색 {bg}")
                p.draw_rect(box, color=None, fill=color)
                if not label["text"]:
                    continue
                sz = label.get("size",8)
                style = label.get("style","")
                align = "left" if "left" in style else "right" if "right" in style else "center"
                t = html.escape(label["text"]).replace("\n","<br>")
                label_css=f"body{{margin:0;font-family:sans-serif;font-size:{sz}pt;line-height:1.05;color:{label.get('color','#000')};text-align:{align};font-weight:{'bold' if 'bold' in style else 'normal'}}}"
                spare,scale=p.insert_htmlbox(box,t,css=label_css,scale_low=.85,rotate=90 if "vertical" in style else 0)
                if spare<0:
                    raise ValueError(f"그림 {name}: 라벨 {label['text']!r} 영역 부족")
            path=work/f"_fallback_{name}.png"
            p.get_pixmap(matrix=fitz.Matrix(4,4),alpha=False).save(str(path))
        images[name]=(path.name,w,h)
        return images[name]

    def math_image(tex,width):
        tex=html.unescape(tex).strip()
        if tex not in math_images:
            # Mathtext is an offline limited LaTeX renderer, not a replacement for full KaTeX.
            from matplotlib.mathtext import math_to_image
            from matplotlib.font_manager import FontProperties
            filename="_math_"+hashlib.sha256(tex.encode()).hexdigest()[:16]+".png"
            path=work/filename
            try:
                math_to_image("$"+tex+"$",str(path),prop=FontProperties(size=font_size),dpi=240,format="png")
            except Exception as e:
                raise ValueError(f"대체 수식 엔진 미지원: {tex!r}. 원본 수식 이미지를 보존하거나 지원 조판기를 사용하세요.") from e
            with Image.open(path) as im:
                math_images[tex]=(filename,im.width*72/240,im.height*72/240)
        name,w,h=math_images[tex]
        scale=min(1,width/max(1,w))
        if scale<.75:
            raise ValueError("수식이 단보다 너무 넓음. 넓은 영역에 배치하세요.")
        return f'<img src="{name}" width="{w*scale:.2f}" height="{h*scale:.2f}">'

    def transform(s,width):
        # Each block is placed alone, and PyMuPDF stops on a link whose target is in another block.
        s=re.sub(r'<a href="#[^"]*">(.*?)</a>',r'\1',s,flags=re.S)
        # The only SVGs generated by build.py are source figure crops.
        def image(m):
            ref=re.search(r'href="_([^"]+)\.png"',m[0])
            if not ref:
                raise ValueError("대체 조판기의 SVG는 원본 그림 크롭만 지원합니다")
            name,w,h=make_figure(ref[1]); scale=min(1,width/max(1,w))
            return f'<img src="{html.escape(name)}" width="{w*scale:.2f}" height="{h*scale:.2f}">'
        s=re.sub(r"<svg\b.*?</svg>",image,s,flags=re.S)
        s=re.sub(r'<span\s+class=(?:"tex(?: big)?"|\'tex(?: big)?\'|tex)>(.*?)</span>',lambda m: math_image(m[1],width),s,flags=re.S)
        return s

    def length(value, base):
        # Support the physical widths that the original layout uses most often.
        if not value: return None
        m=re.fullmatch(r"\s*(\d+(?:\.\d+)?)(pt|px|%)?\s*",value)
        if not m: return None
        n=float(m[1]); return n*base/100 if m[2]=="%" else n*.75 if m[2]=="px" else n

    def style(el):
        return dict((x.split(":",1)[0].strip(),x.split(":",1)[1].strip()) for x in el.get("style","").split(";") if ":" in x)

    def simple_table(p,rect,text,local_css):
        # Preserve ordinary rectangular table geometry, including declared column widths.
        root=lhtml.fragment_fromstring(text,create_parent="div")
        tables=root.xpath("./table")
        if len(tables)!=1 or len(root)!=1 or (root.text or "").strip() or (tables[0].tail or "").strip():
            return None
        table=tables[0]; rows=table.xpath("./tr|./thead/tr|./tbody/tr|./tfoot/tr")
        cells=[row.xpath("./td|./th") for row in rows]
        if not cells or not cells[0] or any(len(row)!=len(cells[0]) or any(c.get("colspan","1")!="1" or c.get("rowspan","1")!="1" or c.xpath(".//table") for c in row) for row in cells):
            return None
        count=len(cells[0])
        tw=min(rect.width,length(style(table).get("width") or table.get("width"),rect.width) or rect.width)
        columns=table.xpath("./colgroup/col|./col")
        widths=[length(style(c).get("width") or c.get("width"),tw) for c in columns]
        if len(widths)!=count or not all(widths):
            widths=[length(style(c).get("width") or c.get("width"),tw) for c in cells[0]]
        if len(widths)!=count or not all(widths):
            widths=[tw/count]*count
        else:
            widths=[v*tw/sum(widths) for v in widths]
        if min(widths)<10: return None
        pad=4; heights=[]; texts=[]
        for row in cells:
            rh=0; ts=[]
            for i,cell in enumerate(row):
                raw=(html.escape(cell.text or "")+"".join(lhtml.tostring(child,encoding="unicode",method="html") for child in cell))
                if cell.tag=="th": raw="<b>"+raw+"</b>"
                raw=transform(raw,widths[i]-2*pad)
                halign=style(cell).get("text-align","left")
                cell_css=local_css+f"body{{text-align:{halign};font-size:{font_size*.92}pt}}"
                with fitz.open() as temp:
                    tp=temp.new_page(width=widths[i]-2*pad,height=max(1,rect.height))
                    spare,_=tp.insert_htmlbox(tp.rect,raw,css=cell_css,archive=archive,scale_low=1)
                    if spare<0: return -1
                rh=max(rh,rect.height-spare+2*pad,length(style(cell).get("height"),rect.height) or 0)
                ts.append((raw,cell_css))
            heights.append(rh); texts.append(ts)
        gap=4
        if sum(heights)+gap*2>rect.height: return -1
        y=rect.y0+gap
        for row,rs in zip(texts,heights):
            x=rect.x0
            for (raw,cell_css),cw in zip(row,widths):
                cell=fitz.Rect(x,y,x+cw,y+rs)
                p.draw_rect(cell,color=(.45,.45,.45),width=.5)
                spare,_=p.insert_htmlbox(fitz.Rect(x+pad,y+pad,x+cw-pad,y+rs-pad+.1),raw,css=cell_css,archive=archive,scale_low=1)
                if spare<0: raise ValueError("표 셀 재조판 실패")
                x+=cw
            y+=rs
        return rect.height-sum(heights)-2*gap

    def place(p,rect,text,local_css=css):
        if not text:
            return rect.height
        if rect.width<=0 or rect.height<=0:
            return -1
        if "<table" in text.lower():
            measured=simple_table(p,rect,text,local_css)
            if measured is not None:
                return measured
        text=transform(text,rect.width)
        spare,scale=p.insert_htmlbox(rect,text,css=local_css,archive=archive,scale_low=1)
        return spare

    def fixed(p,rect,text,label,local_css=css):
        spare=place(p,rect,text,local_css)
        if spare<0:
            raise ValueError(f"{label}: 고정 영역 넘침. 배치를 조정하세요.")
        return rect.height-spare

    def foot_height(text,rect):
        if not text:
            return 0
        with fitz.open() as temp:
            p=temp.new_page(width=max(1,rect.width),height=max(1,rect.height))
            return fixed(p,p.rect,text,"각주")

    for idx,pdata in enumerate(slots,1):
        c,w,h,t,r,b,l=page_config(idx)
        nc=c["columns"]; cw=(w-l-r-(nc-1)*c["gutter"])/nc
        remaining=list(pdata.get("body",[]))
        first=True
        while first or remaining:
            p=doc.new_page(width=w,height=h)
            pn=cfg["first_page_number"]+len(doc)-1
            y=t
            headfoot="body{font-family:sans-serif;font-size:8pt;margin:0;text-align:center}"
            if c["header"]:
                fixed(p,fitz.Rect(l,4,w-r,max(5,t-4)),inline(c["header"]),"머리글",headfoot)
            if c["footer"]:
                fixed(p,fitz.Rect(l,h-b+3,w-r,h-12),inline(c["footer"]),"바닥글",headfoot)
            if c["page_number"]!="none":
                align="right" if c["page_number"]=="right" else "center"
                fixed(p,fitz.Rect(l,h-13,w-r,h-1),str(pn),"쪽번호",f"body{{font-size:8pt;margin:0;text-align:{align}}}")
            if first:
                for repeat in cfg["repeat"]:
                    name,_,only=repeat.partition("@")
                    if only and str(cfg["first_page_number"]+idx-1) not in only.split(","):
                        continue
                    fname,fw,fh=make_figure(name); x0,y0=cfg["figures"][name]["box"][:2]
                    p.insert_image(fitz.Rect(x0,y0,x0+fw,y0+fh),filename=str(work/fname))
                if pdata.get("side"):
                    sd=c["side"]; x=sd.get("x",28); sy=sd.get("y",t); sw=sd.get("width",l-40)
                    fixed(p,fitz.Rect(x,sy,x+sw,h-b),"".join(pdata["side"]),"옆단")
                if cfg.get("stamp") and idx==1:
                    warnings.append("대체 조판기: 세로 스탬프 수동 복원 필요")
                y+=fixed(p,fitz.Rect(l,y,w-r,h-b),"".join(pdata.get("top",[])),"상단")
            before=len(remaining)
            for col in range(nc):
                x=l+col*(cw+c["gutter"])
                top=y; bottom=h-b
                if first:
                    slot,foot=[("left","footL"),("right","footR")][col]
                    ftext="".join(pdata.get(foot,[]))
                    fh=foot_height(ftext,fitz.Rect(x,top,x+cw,bottom))
                    if fh:
                        fixed(p,fitz.Rect(x,bottom-fh-.1,x+cw,bottom),ftext,"각주")
                        bottom-=fh+3
                    top+=fixed(p,fitz.Rect(x,top,x+cw,bottom),"".join(pdata.get(slot,[])),"단 고정 영역")
                while remaining:
                    rect=fitz.Rect(x,top,x+cw,bottom)
                    spare=place(p,rect,remaining[0])
                    if spare<0:
                        break
                    remaining.pop(0)
                    top=bottom-spare
            if not first and len(remaining)==before:
                raise ValueError(f"{idx}쪽: 한 단/쪽에 들어가지 않는 블록. 원문 ID를 유지하고 문단/표를 나누거나 배치를 수정하세요.")
            first=False
    if not len(doc):
        raise ValueError("출력할 쪽이 없음")
    out=Path(out); tmp=out.with_name(out.stem+".tmp.pdf")
    doc.save(str(tmp),garbage=4,deflate=True); result_pages=len(doc);doc.close();tmp.replace(out)
    report={"engine":"pymupdf","source_pages":len(slots),"output_pages":result_pages,"overflow":False,"warnings":warnings}
    (work/"build-report.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
    for warning in warnings: print("주의:",warning)
    print(f"대체 조판 완료: {result_pages}쪽")
