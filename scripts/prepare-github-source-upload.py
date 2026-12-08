"""Prepare a source-only GitHub tree delta; never uploads credentials or live data."""
import hashlib,json,re
from pathlib import Path
root=Path(__file__).resolve().parents[1]
remote=json.loads((root/'output/github-remote-tree-20261208.json').read_text(encoding='utf-8'))
assert remote['truncated'] is False
old={x['path']:x for x in remote['tree'] if x['type']=='blob'}
allowed={'.py','.pyw','.ts','.tsx','.css','.html','.json','.sql','.ini','.toml','.yaml','.yml','.txt','.md','.ps1','.cmd','.iss','.mjs','.svg'}
skip_parts={'node_modules','dist','data','runtime-data','__pycache__','.venv','.pytest_cache','evidence','superpowers','test-results','playwright-report'}
paths=set()
for directory in ('backend/app','backend/tests','backend/migrations','backend/alembic','backend/seed','frontend/src','frontend/public','scripts','docx','docs/curriculum','docs/deployment','docs/diagrams'):
    base=root/directory
    if base.exists():
        for path in base.rglob('*'):
            if path.is_file() and not path.is_symlink() and path.suffix in allowed and not set(path.relative_to(root).parts)&skip_parts:
                if directory=='scripts' and any(x in path.name for x in ('formal','browser','prepare_batch','prepare_stage','prepare_structure','rag-pilot','rename-rag')):continue
                paths.add(path)
for folder in (root,root/'backend',root/'frontend'):
    for path in folder.iterdir():
        if path.is_file() and path.suffix in allowed and not path.name.endswith('.log'):
            if path.name.startswith('stage3-') or path.suffix=='.mjs' or path.name in ('同步到本地.ps1',):continue
            paths.add(path)
paths.update(root/p for p in ('.gitignore','.env.example') if (root/p).exists())
for path in (root/'output').glob('*-complete-teaching-drafts-20261208.json'):paths.add(path)
for path in (root/'output').glob('*-revision-plan-20261208.json'):paths.add(path)
entries=[];findings=[];excluded=[];total=0;selected=[]
for path in sorted(paths):
    relative=path.relative_to(root).as_posix()
    if path.name.startswith('.env') and path.name!='.env.example':continue
    raw=path.read_bytes()
    try:content=raw.decode('utf-8')
    except UnicodeDecodeError:
        excluded.append({'path':relative,'reason':'non-UTF8 source requires separate encoding review'});continue
    hits=[]
    for number,line in enumerate(content.splitlines(),1):
        if re.search(r'(?:sk-[A-Za-z0-9_-]{24,}|gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{30,}|-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----)',line):hits.append(number)
        if '0123456789' in line and not relative.startswith('backend/tests/') and not re.search(r'(?:digits|0123456789abcdef|ABCDEFGHIJKLMNOPQRSTUVWXYZ|range\(|string\.)',line):hits.append(number)
    if hits:
        findings.append({'path':relative,'lines':sorted(set(hits))});continue
    if relative=='.gitignore':
        content=content.replace('/backend/tests/\n','')
        content+='\n# Local-only runtime state, browser fixtures and generated evidence\n/output/*\n/runtime-data/\n/frontend/*.mjs\n/frontend/*.cjs\n/stage3-browser-config.json\n*密钥*\n*.sqlite\n*.sqlite3\n*.db-journal\n'
        for p in sorted(paths):
            if p.parent==root/'output':content+='!/'+p.relative_to(root).as_posix()+'\n'
        raw=content.encode('utf-8')
    digest=hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()
    selected.append(relative);total+=len(raw)
    if old.get(relative,{}).get('sha')!=digest:entries.append({'path':relative,'mode':'100644','type':'blob','content':content})
report={'selected_files':len(selected),'selected_bytes':total,'changed_files':len(entries),'changes':[e['path'] for e in entries],'findings':findings,'excluded':excluded,'delete_operations':0,'source_only':True,'base_commit':remote.get('base_commit','4b6b9ea082240d6835a044ddc3fafe46866b3741'),'base_tree':remote['sha']}
(root/'output/github-source-upload-review-20261208.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
(root/'output/github-source-upload-entries-20261208.json').write_text(json.dumps(entries,ensure_ascii=False),encoding='utf-8')
print(json.dumps({'selected_files':len(selected),'changed_files':len(entries),'bytes':total,'findings':findings,'excluded':excluded},ensure_ascii=True))
