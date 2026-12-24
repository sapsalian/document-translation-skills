"""Compare EPUB structure/resources without changing either book. Standard library only."""
import argparse, collections, json, posixpath, urllib.parse, zipfile
import xml.etree.ElementTree as ET
from pathlib import Path

BLOCKS={'p','h1','h2','h3','h4','h5','h6','li','td','th','figcaption','caption','dt','dd'}
LOCALIZABLE_ATTRIBUTES={'alt','title','aria-label','aria-description'}
XML_EXT=('.xhtml','.html','.htm','.opf','.ncx','.xml','.svg')
def local(s):return s.rsplit('}',1)[-1]
def resolve(base, value):
    u=urllib.parse.urlsplit(value)
    if u.scheme or u.netloc:return None,u.fragment
    p=posixpath.normpath(posixpath.join(posixpath.dirname(base),urllib.parse.unquote(u.path))) if u.path else base
    return p,urllib.parse.unquote(u.fragment)
def load(z):
    names=z.namelist()
    if len(names)!=len(set(names)):raise ValueError('Duplicate archive entries')
    if z.testzip() is not None:raise ValueError('ZIP CRC failure')
    if not names or names[0]!='mimetype' or z.infolist()[0].compress_type!=zipfile.ZIP_STORED or z.read('mimetype')!=b'application/epub+zip':raise ValueError('Invalid EPUB mimetype entry')
    roots={n:ET.fromstring(z.read(n)) for n in names if n.lower().endswith(XML_EXT)}
    container=roots['META-INF/container.xml']
    package_path=next(e.get('full-path') for e in container.iter() if local(e.tag)=='rootfile')
    package=roots[package_path]
    manifest=next(e for e in package if local(e.tag)=='manifest')
    ids=[e.get('id') for e in manifest]
    if len(ids)!=len(set(ids)):raise ValueError('Duplicate manifest IDs')
    for item in manifest:
        target,_=resolve(package_path,item.get('href',''))
        if target not in names:raise ValueError('Missing manifest resource: '+str(target))
        media=item.get('media-type','');data=z.read(target)
        magic={'image/png':b'\x89PNG\r\n\x1a\n','image/jpeg':b'\xff\xd8\xff','image/gif':b'GIF'}
        if media in magic and not data.startswith(magic[media]):raise ValueError('Image MIME/signature mismatch: '+target)
        if media=='image/svg+xml' and (target not in roots or local(roots[target].tag)!='svg'):raise ValueError('Invalid SVG image: '+target)
    for e in package.iter():
        if local(e.tag)=='itemref' and e.get('idref') not in ids:raise ValueError('Unknown spine idref')
    return roots,package_path
def broken(names,roots):
    result=set()
    all_ids={p:{e.get('id') for e in r.iter()} for p,r in roots.items()}
    for p,r in roots.items():
        for e in r.iter():
            for k,v in e.attrib.items():
                if local(k) not in {'href','src','poster'}:continue
                target,anchor=resolve(p,v)
                if target is None:continue
                if target not in names:result.add((p,v,'missing file'))
                elif anchor and target in all_ids and anchor not in all_ids[target]:result.add((p,v,'missing anchor'))
    return result
def graph(e,doc,reverse,inline=False):
    attrs=[]
    for k,v in e.attrib.items():
        if local(k) in ('lang','dir','direction','page-progression-direction'):continue   # 번역 언어에 맞춰 바뀌는 표시
        if local(k) in LOCALIZABLE_ATTRIBUTES:v='[localized text value]'
        if local(k) in {'href','src','poster'}:
            target,anchor=resolve(doc,v)
            if target is not None:v=(reverse.get(target,target),anchor)
        attrs.append((k,v))
    leaf=local(e.tag) in BLOCKS and not any(local(c.tag) in BLOCKS for c in e.iter() if c is not e)
    children=[graph(c,doc,reverse,inline or leaf) for c in e]
    if inline or leaf:children.sort(key=repr)
    return (e.tag,tuple(sorted(attrs,key=repr)),tuple(children))
def audit(source,translated,image_map=None,allow_css_change=()):
    image_map=image_map or {}
    reverse={v:k for k,v in image_map.items()}
    if len(reverse)!=len(image_map):raise ValueError('Image replacements must have distinct target paths')
    with zipfile.ZipFile(source) as a,zipfile.ZipFile(translated) as b:
        old,old_opf=load(a);new,new_opf=load(b)
        html_ext=('.xhtml','.html','.htm')
        if {p for p in old if p.lower().endswith(html_ext)}!={p for p in new if p.lower().endswith(html_ext)}:raise ValueError('Document set changed')
        old_spine=next(e for e in old[old_opf] if local(e.tag)=='spine')
        new_spine=next(e for e in new[new_opf] if local(e.tag)=='spine')
        if graph(old_spine,old_opf,{})!=graph(new_spine,new_opf,reverse):raise ValueError('Spine structure/order changed')
        old_ncx={p for p in old if p.lower().endswith('.ncx')}
        if old_ncx!={p for p in new if p.lower().endswith('.ncx')}:raise ValueError('NCX document set changed')
        for p in old_ncx:
            before=[graph(e,p,{}) for e in old[p] if local(e.tag) in {'navMap','pageList','navList'}]
            after=[graph(e,p,reverse) for e in new[p] if local(e.tag) in {'navMap','pageList','navList'}]
            if before!=after:raise ValueError('NCX navigation changed: '+p)
        compared=[];counts=collections.Counter()
        for p,r in old.items():
            if p.lower().endswith(('.xhtml','.html','.htm')):
                if p not in new or graph(r,p,{})!=graph(new[p],p,reverse):raise ValueError('Document structure changed: '+p)
                compared.append(p);counts.update(local(e.tag) for e in r.iter())
        introduced=broken(set(b.namelist()),new)-broken(set(a.namelist()),old)
        if introduced:raise ValueError('New broken links: '+repr(sorted(introduced)))
        unchanged=[]
        for p in a.namelist():
            if p.lower().endswith(html_ext) or p in {old_opf,*old_ncx} or p in image_map or p in allow_css_change:continue
            if p not in b.namelist() or a.read(p)!=b.read(p):raise ValueError('Unapproved resource change: '+p)
            unchanged.append(p)
        for source_path,target_path in image_map.items():
            if source_path not in a.namelist() or target_path not in b.namelist():raise ValueError('Invalid image substitution')
        return {'passed':True,'documents_compared':len(compared),'bold':counts['strong'],'italic':counts['em'],'anchors_and_links':counts['a'],'images':counts['img'],'new_broken_links':0,'unchanged_resources':len(unchanged),'authorized_image_substitutions':len(image_map),'authorized_css_changes':list(allow_css_change),'preserved_spine_and_ncx':True,'localizable_text_attributes':sorted(LOCALIZABLE_ATTRIBUTES),'limits':'Structural/resource verification only. Review CSS url()/@import separately after authorized stylesheet changes. No claim about translation accuracy, image lettering or every-reader rendering.'}
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('source',type=Path);p.add_argument('translated',type=Path)
    p.add_argument('--image-map',type=Path,help='JSON object: old archive path -> new archive path')
    p.add_argument('--allow-css-change',action='append',default=[],help='Exact authorized archive path')
    p.add_argument('--report',type=Path)
    args=p.parse_args()
    try:
        result=audit(args.source,args.translated,json.loads(args.image_map.read_text('utf8')) if args.image_map else {},args.allow_css_change)
    except (ValueError,KeyError,ET.ParseError,zipfile.BadZipFile) as e:
        result={'passed':False,'error':str(e)}
    if args.report:args.report.write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf8')
    print(json.dumps(result,ensure_ascii=False));return 0 if result['passed'] else 1
if __name__=='__main__':raise SystemExit(main())
