import base64,glob,json,os,re,subprocess,sys
# Подключает к сканеру компании из таблицы, которых в нём ещё нет (утренний подбор, шаг 3; с 24.12.2026).
# До этого новые компании попадали только в таблицу: сканер их не знал, и утренний запуск каждый день открывал их ленты
# через WebFetch — получал старые копии или отказ («сохранённая копия», client_error).
#   python3 addco.py          — показать, кого не хватает и что будет добавлено (ничего не меняет)
#   python3 addco.py --push   — дописать их в config.json репозитория одним коммитом [skip ci] (сканер не запускается)
# Скрипт только добавляет строки в списки компаний; правила отбора и чужие строки не трогает и перед записью это проверяет.
# Компании без открытого списка (своя страница) не добавляет: им нужен шаблон в config.json → page — их перечисляет manual.
W=os.environ.get('SCAN_BASE','/tmp/scan');REPO='masheiko197575-cyber/jobscan';PATH='config.json'
H=r'https?://(?:www\.)?'
KINDS=[('personio',H+r'([a-z0-9-]+)\.jobs\.personio\.(de|com)\b',lambda m:{'feed':f'https://{m[1]}.jobs.personio.{m[2]}/xml'}),
       ('join',H+r'join\.com/companies/([A-Za-z0-9-]+)',lambda m:{'slug':m[1]}),
       ('recruitee',H+r'([a-z0-9-]+)\.recruitee\.com',lambda m:{'api':f'https://{m[1]}.recruitee.com/api/offers/'}),
       ('smartrecruiters',H+r'(?:api|jobs|careers)\.smartrecruiters\.com/(?:v1/companies/)?([A-Za-z0-9]+)',lambda m:{'company':m[1],'country':'de'}),
       ('ashby',H+r'jobs\.ashbyhq\.com/([^/?#]+)',lambda m:{'board':m[1]}),
       ('rippling',H+r'ats\.rippling\.com/(?:[a-z]{2}-[A-Z]{2}/)?([a-z0-9-]+)',lambda m:{'board':m[1]}),
       ('teamtailor',H+r'([a-z0-9-]+\.teamtailor\.com)',lambda m:{'host':m[1]})]
def load(p):
  try:return json.load(open(p,encoding='utf-8'))
  except Exception:return None
def lists(cfg):return {k:v for k,v in cfg.items() if isinstance(v,list) and v and all(isinstance(e,dict) and e.get('id') for e in v)}
def entry(i,c):
  """(список config.json, запись) для компании таблицы — или (None, причина)."""
  name=re.sub(r'\s+',' ',str(c.get('name') or i)).strip()
  if c.get('method')=='jobboerse' or (c.get('query') and not c.get('feedUrl')):
    q=str(c.get('query') or name).strip()
    return ('employers',{'id':i,'name':name,'query':q,'match':str(c.get('employerMatch') or q).strip().lower()})
  for u in (c.get('feedUrl'),c.get('careersUrl')):
    for kind,rx,fn in KINDS:
      m=re.match(rx,str(u or ''))
      if m:return kind,dict({'id':i,'name':name},**fn(m))
  return None,'своя страница: '+str(c.get('careersUrl') or c.get('feedUrl') or 'адреса нет')
def missing(cfg):
  known={e['id'] for v in lists(cfg).values() for e in v};add=[];manual=[]
  for p in sorted(glob.glob(W+'/co/*.json')):
    c=load(p)
    if not isinstance(c,dict):continue
    i=str(c.get('id') or os.path.basename(p)[:-5])
    if i in known or c.get('active') is False or c.get('pending') or c.get('method')=='alerts':continue
    if not re.fullmatch(r'[a-z0-9][a-z0-9-]{1,60}',i):manual.append({'id':i,'why':'необычный id'});continue
    kind,e=entry(i,c)
    if kind is None or kind not in cfg:manual.append({'id':i,'why':e if kind is None else 'в config.json нет списка '+kind})
    else:add.append((kind,e))
  return add,manual
def insert(src,cfg,add):
  """Новые строки — в конец своих списков; остальной текст файла остаётся байт в байт."""
  for kind,e in add:
    a=src.index(f'\n  "{kind}": [\n');b=src.index('\n  ]',a)
    src=src[:b]+',\n    '+json.dumps(e,ensure_ascii=False)+src[b:]
  new=json.loads(src);want=json.loads(json.dumps(cfg))
  for kind,e in add:want[kind].append(e)
  if new!=want:raise ValueError('проверка не прошла: изменилось бы не только то, что добавляется')
  return src
def gh(*a,body=None):
  r=subprocess.run(['gh','api',*a],input=body,capture_output=True,text=True,timeout=60)
  if r.returncode:raise RuntimeError((r.stderr or r.stdout).strip()[:200])
  return json.loads(r.stdout)
def main():
  push='--push' in sys.argv;out={'pushed':False}
  try:
    if push or '--gh' in sys.argv:
      f=gh(f'repos/{REPO}/contents/{PATH}?ref=main');src=base64.b64decode(f['content']).decode('utf-8')
    else:
      f=None;p=next((a for a in sys.argv[1:] if a.endswith('.json')),None)
      src=open(p,encoding='utf-8').read() if p else subprocess.run(['curl','-fsSL',f'https://raw.githubusercontent.com/{REPO}/main/{PATH}'],capture_output=True,text=True,timeout=60,check=True).stdout
    cfg=json.loads(src);add,manual=missing(cfg)
    out.update({'add':[dict(e,list=k) for k,e in add],'manual':manual})
    if add:
      new=insert(src,cfg,add)
      if push:
        msg='config: '+', '.join(e['name'] for _,e in add)[:120]+' beobachten (aus der Tabelle) [skip ci]'
        gh('-X','PUT',f'repos/{REPO}/contents/{PATH}','--input','-',body=json.dumps({'message':msg,'branch':'main','sha':f['sha'],'content':base64.b64encode(new.encode('utf-8')).decode('ascii')}))
        out['pushed']=True
  except Exception as ex:out['error']=str(ex)[:200]
  print(json.dumps(out,ensure_ascii=False))
if __name__=='__main__':main()
