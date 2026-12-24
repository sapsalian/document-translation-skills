"""Allocate complete document groups and single-owner images. Standard library only."""
import argparse,json,math
from pathlib import Path,PurePosixPath

def archive_path(value):
    if not isinstance(value,str) or not value or '\\' in value or ':' in value:
        raise ValueError('Expected a canonical archive path')
    p=PurePosixPath(value)
    if p.is_absolute() or '..' in p.parts:raise ValueError('Unsafe archive path')
    return value
def make_plan(inventory,workers):
    if isinstance(workers,bool) or not isinstance(workers,int) or workers<1:raise ValueError('workers must be positive')
    entries=inventory if isinstance(inventory,list) else inventory['entries']
    seen=set();groups={};normalized=[]
    for entry in entries:
        file=archive_path(entry['file'])
        if file in seen:raise ValueError('Duplicate document: '+file)
        seen.add(file)
        words=entry.get('words',0)
        if isinstance(words,bool) or not isinstance(words,(int,float)) or not math.isfinite(words) or words<0:raise ValueError('Invalid word count')
        group=entry.get('group',file)
        if not isinstance(group,str) or not group:raise ValueError('Invalid group')
        images=list(dict.fromkeys(archive_path(x) for x in entry.get('images',[])))
        row={'file':file,'words':words,'images':images,'group':group}
        normalized.append(row)
        groups.setdefault(group,[]).append(row)
    buckets=[{'worker':f'worker-{i+1:02d}','words':0,'documents':[],'groups':[],'images':[]} for i in range(min(workers,max(1,len(groups))))]
    document_owner={}
    for group,rows in sorted(groups.items(),key=lambda x:(-sum(r['words'] for r in x[1]),x[0])):
        bucket=min(buckets,key=lambda b:(b['words'],b['worker']))
        bucket['groups'].append(group)
        for row in rows:
            bucket['documents'].append(row['file']);bucket['words']+=row['words'];document_owner[row['file']]=bucket['worker']
    image_owner={};image_references={}
    by_name={b['worker']:b for b in buckets}
    for row in normalized:
        for image in row['images']:
            image_references.setdefault(image,[]).append(row['file'])
            if image not in image_owner:
                owner=document_owner[row['file']];image_owner[image]=owner;by_name[owner]['images'].append(image)
    assert len(document_owner)==len(entries)
    assert len({x for b in buckets for x in b['documents']})==sum(len(b['documents']) for b in buckets)
    return {'status':'planned','workers':buckets,'document_owner':document_owner,'image_owner':image_owner,'image_references':image_references,'coordinator_owns':['glossary','navigation','package_metadata','image_map','progress','final_build','durable_checkpoints'],'completion_contract':'Each worker saves its assigned files atomically, validates them, and returns paths, completion counts, term issues and image review evidence. Shared files belong to the coordinator.'}
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('inventory',type=Path);p.add_argument('--workers',required=True,type=int);p.add_argument('--output',type=Path)
    a=p.parse_args();plan=make_plan(json.loads(a.inventory.read_text('utf8')),a.workers)
    value=json.dumps(plan,ensure_ascii=False,indent=2)
    if a.output:a.output.write_text(value,encoding='utf8')
    else:print(value)
if __name__=='__main__':main()
