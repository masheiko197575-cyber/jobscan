import json,os,re,sys,glob,io,zlib,zipfile,urllib.parse,datetime as DT
# Таблица вакансий для утреннего подбора — без чтения в контекст модели (с 08.12.2026).
# С декабря 2026 облачная сессия не может читать базу артефакта в файлы: её инструменты (db_get, db_list, db_query)
# отдают каждый документ прямо в контекст, а записать могут только текст, набранный моделью. Поэтому:
#   * таблицу в файл пишет сама страница «Вакансии» (в браузере Андрея, без токенов) — вложение артефакта в конверте PDF,
#     его id лежит в meta/export.asset; сессия скачивает файл (read_asset) и разбирает его этим скриптом;
#   * большие служебные списки (просмотренные ссылки ATS, разобранные письма, отложенное, журнал волн) и то, что запуск
#     сам записал в таблицу, живут в файле состояния — вложении zip, которое запуск кладёт в конце (upload_asset) и
#     следующий запуск скачивает (id — meta/lastRun.state). Так следующий запуск знает о вчерашних записях, даже если
#     Андрей не открывал таблицу и страница не обновила свой файл.
# Команды:
#   python3 tbl.py unpack --export <файл> [--state <файл>] [--last <ISO>]
#       → /tmp/scan/db/<id>.json (вакансии, кроме архива), /tmp/scan/co/<id>.json, /tmp/scan/meta/<имя>.json,
#         /tmp/scan/dedupe.py, /tmp/scan/index.json, /tmp/scan/index_keys.txt; печатает одну строку JSON со счётчиками
#   python3 tbl.py wrote            — stdin: по строке JSON на записанный в таблицу документ:
#         {"id": "<doc_id>", "set": {…}}   новая вакансия (поля для сверки: title, company, location, url, refnr,
#                                           otherUrls, publishedAt, status; можно и весь документ)
#         {"id": "<doc_id>", "patch": {…}} изменённые поля существующей; у компании — ещё "c": "companies"
#         {"id": "<doc_id>", "drop": true} новая строка удалена из базы (оказалась повтором)
#         печатает duplicates, если новая строка повторяет существующую (сверку check пропустили)
#   python3 tbl.py check            — stdin: по строке JSON на вакансию ПЕРЕД записью {"id","title","company","location","url",
#         "refnr","publishedAt","km","workplace"} → одна строка JSON: new — можно писать; same — уже в таблице; repost —
#         опубликована заново: по записи на строку таблицы (row; ids — вакансии пачки, patch — общие поля для merge);
#         other_city — та же в другом городе (так же по строкам; write — какие из ids писать новыми); check — похожие,
#         решает агент; twins — одна и та же дважды в пачке;
#         id_taken — такой doc_id уже есть. До 24.12.2026 эту сверку агент программировал сам, и повторы проскакивали.
#   python3 tbl.py seen [url …]     — ссылки шага 8 (и /tmp/scan/ats_urls.json) → meta/atsSeen.json, последние 1500
#   python3 tbl.py mail id [id …]   — разобранные письма → meta/mail.json, последние 300
#   python3 tbl.py backlog [--clear] — stdin: строки JSON отложенных вакансий → meta/backlog.json
#   python3 tbl.py wave start <суток> | wave '<JSON волны>' | wave finish — журнал волн meta/runLog.json
#   python3 tbl.py pack [--at <ISO>] [--out <файл.zip>] — файл состояния для следующего запуска; печатает его путь
#         и, если сканер дал полные тексты (/tmp/scan/texts.json), путь файла текстов для страницы (texts)
#   python3 tbl.py texts [--file <texts.json>] [--out <файл.json>] [--all] — только файл текстов: полные тексты вакансий
#         для новых строк этого запуска и для открытых строк без текста. Страница «Вакансии» сама разносит его по
#         карточкам (поле postingText и метка textState: full / cut / none) — без токенов. --all — для всех открытых строк.
#         Ссылку, которую запуск записал обрезанной (начало ссылки сканера, тот же заголовок), файл несёт целой (url):
#         страница исправляет её в карточке, а текст находится по целой ссылке
W=os.environ.get('SCAN_BASE','/tmp/scan')
FOCUS=('pv','bess','pv+bess')
LIVE=('to_apply','applying','applied','interview','offer','rejected','rejected_interview','noreply')
STATE_META=('atsSeen','mail','backlog','runLog')
OPEN=('new','study','shortlist','to_apply')
RANK={'full':3,'cut':2,'unsure':1}
INDEX=('refnr','url','otherUrls','company','title','location','otherLocations','status','skipReason','relocation','publishedAt','appliedAt')
def now():return DT.datetime.now(DT.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
def ts(s):
  if not isinstance(s,str) or len(s)<10:return None
  try:
    d=DT.datetime.fromisoformat(s.strip().replace('Z','+00:00'))
    return d if d.tzinfo else d.replace(tzinfo=DT.timezone.utc)
  except Exception:return None
def load(p,default=None):
  try:return json.load(open(p,encoding='utf-8'))
  except Exception:return default
def save(p,d):
  os.makedirs(os.path.dirname(p),exist_ok=True)
  json.dump(d,open(p,'w',encoding='utf-8'),ensure_ascii=False)
def fname(i):
  """Имя файла документа: id как есть, только без знаков, которых не бывает в именах файлов."""
  return re.sub(r'[^A-Za-z0-9._~:@+-]','_',str(i))
def read_export(p):
  """Файл страницы: JSON в конверте PDF (между «stream» и «endstream», сжатый — /FlateDecode), zip с export.json или сам JSON."""
  b=open(p,'rb').read()
  if b[:4]==b'%PDF':
    i=b.find(b'stream\n')
    if i<0:raise ValueError('в конверте PDF нет данных')
    head=b[:i].decode('latin-1');m=re.search(r'/Length (\d+)',head)
    body=b[i+7:i+7+int(m.group(1))] if m else b[i+7:b.rfind(b'\nendstream')]
    if '/FlateDecode' in head:body=zlib.decompress(body)
    return json.loads(body.decode('utf-8'))
  if b[:2]==b'PK':
    z=zipfile.ZipFile(io.BytesIO(b));n=next((x for x in z.namelist() if x.endswith('.json')),None)
    return json.loads(z.read(n).decode('utf-8'))
  return json.loads(b.decode('utf-8'))
def read_state(p):
  """Файл состояния прошлого запуска: {'info':…, 'delta':[…], 'meta':{имя: документ}}; файла нет или он не читается — пусто."""
  st={'info':{},'delta':[],'meta':{}}
  if not p or not os.path.exists(p):return st
  z=zipfile.ZipFile(p)
  for n in z.namelist():
    try:t=z.read(n).decode('utf-8')
    except Exception:continue
    if n=='info.json':st['info']=json.loads(t)
    elif n=='delta.jsonl':
      for l in t.splitlines():
        try:st['delta'].append(json.loads(l))
        except Exception:pass
    elif n.startswith('meta/') and n.endswith('.json'):
      try:st['meta'][n[5:-5]]=json.loads(t)
      except Exception:pass
  return st
def keep(r):
  """Строки для сверки — все, кроме архива прежнего широкого поиска (как три запроса шага 1 до декабря 2026)."""
  return r.get('sector') in FOCUS or r.get('source')=='Вручную' or r.get('pending') is True or (r.get('status') or 'new') in LIVE
def index_row(r):
  o={'id':r.get('id')}
  for k in INDEX:
    if r.get(k) not in (None,'',[]):o[k]=r[k]
  return o
def dedupe():
  sys.path.insert(0,W)
  try:
    import importlib,dedupe as D
    return importlib.reload(D)
  except Exception:return None
def row_keys(D,r):
  if D is not None:
    try:return {str(k) for k in D.keys(r) if k}
    except Exception:pass
  ks={str(r.get(k)) for k in('id','refnr','url') if r.get(k)}
  ks|={u for u in (r.get('otherUrls') or []) if isinstance(u,str)}
  return ks
def build_index():
  D=dedupe();rows=[]
  for p in sorted(glob.glob(W+'/db/*.json')):
    r=load(p)
    if isinstance(r,dict) and r.get('id'):rows.append(r)
  save(W+'/index.json',[index_row(r) for r in rows])
  K=set()
  for r in rows:K|=row_keys(D,r)
  open(W+'/index_keys.txt','w',encoding='utf-8').write('\n'.join(sorted(K))+'\n')
  return len(rows),len(K),D is not None
def arg(name,default=None):
  a=sys.argv
  return a[a.index(name)+1] if name in a and a.index(name)+1<len(a) else default
def unpack():
  warn=[];exp={};out={}
  ep=arg('--export')
  if ep:
    try:exp=read_export(ep)
    except Exception as e:warn.append('файл таблицы не читается: '+str(e)[:120])
  else:warn.append('файла таблицы нет')
  try:st=read_state(arg('--state'))
  except Exception as e:
    st={'info':{},'delta':[],'meta':{}};warn.append('файл состояния не читается: '+str(e)[:120])
  eat=ts(exp.get('at'));jobs={};cos={}
  for x in exp.get('jobs') or []:
    if isinstance(x,dict) and x.get('id') and isinstance(x.get('data'),dict):jobs[str(x['id'])]=dict(x['data'],id=str(x['id']))
  for x in exp.get('companies') or []:
    if isinstance(x,dict) and x.get('id') and isinstance(x.get('data'),dict):cos[str(x['id'])]=dict(x['data'],id=str(x['id']))
  # то, что прошлые запуски записали после того, как страница обновила свой файл
  applied=old=0;carry=[]
  for e in st['delta']:
    t=ts(e.get('at'))
    if eat and t and t<=eat:old+=1;continue
    carry.append(e)
    tgt=cos if e.get('c')=='companies' else jobs;i=str(e.get('id') or '')
    if not i:continue
    if isinstance(e.get('set'),dict):tgt[i]=dict(e['set'],id=i);applied+=1
    elif isinstance(e.get('patch'),dict):
      if i in tgt:tgt[i]=dict(tgt[i],**e['patch']);applied+=1
      else:tgt[i]=dict(e['patch'],id=i);applied+=1
    elif e.get('drop') is True:tgt.pop(i,None);applied+=1
  for d in('db','co','meta','state','out'):os.makedirs(f'{W}/{d}',exist_ok=True)
  for p in glob.glob(W+'/db/*.json')+glob.glob(W+'/co/*.json'):os.remove(p)
  n=0
  for i,r in jobs.items():
    if keep(r):save(f'{W}/db/{fname(i)}.json',r);n+=1
  for i,c in cos.items():save(f'{W}/co/{fname(i)}.json',c)
  meta=dict(exp.get('meta') or {})
  for k in STATE_META:
    if isinstance(st['meta'].get(k),dict):meta[k]=st['meta'][k]
  # время прошлого запуска: самое позднее из файла страницы, файла состояния и --last (из meta/lastRun в базе)
  cand=[x for x in [(meta.get('lastRun') or {}).get('at'),st['info'].get('at'),arg('--last')] if ts(x)]
  if cand:
    last=max(cand,key=ts);lr=dict(meta.get('lastRun') or {})
    if lr.get('at')!=last:lr={'at':last}
    meta['lastRun']=lr
  for k,v in meta.items():
    if isinstance(v,dict):save(f'{W}/meta/{k}.json',v)
  code=(meta.get('code') or {}).get('dedupe')
  if isinstance(code,str) and code.strip():open(W+'/dedupe.py','w',encoding='utf-8').write(code)
  else:warn.append('нет модуля сверки (meta/code.dedupe)')
  with open(W+'/state/delta.jsonl','w',encoding='utf-8') as f:
    for e in carry:f.write(json.dumps(e,ensure_ascii=False)+'\n')
  save(W+'/state/base.json',{'export_at':exp.get('at'),'state_at':st['info'].get('at')})
  rows,keys,ok=build_index()
  if not ok:warn.append('модуль сверки не загрузился — ключи только по id, refnr и ссылкам')
  age=round((DT.datetime.now(DT.timezone.utc)-eat).total_seconds()/3600,1) if eat else None
  if age is not None and age>72:warn.append(f'файл таблицы старше 3 суток ({round(age/24)} дн.) — статусы Андрея в нём могли устареть')
  out={'export_at':exp.get('at'),'export_age_h':age,'jobs_in_export':len(exp.get('jobs') or []),'db_rows':n,'companies':len(cos),
       'state_at':st['info'].get('at'),'delta_applied':applied,'delta_older_than_export':old,'last_run_at':(meta.get('lastRun') or {}).get('at'),
       'index_rows':rows,'keys':keys,'meta':sorted(meta.keys()),'warnings':warn}
  print(json.dumps(out,ensure_ascii=False))
def jb(u):
  return isinstance(u,str) and '/jobdetail/' in u and 'arbeitsagentur.de' in u
def plus(old,new,n=10):
  """Список без повторов: прежнее целиком и новое, пока их вместе не больше n."""
  o=[]
  for x in list(old or [])+list(new or []):
    if x and x not in o:o.append(x)
  return o[:max(n,len(old or []))]
def repost_patch(c,r):
  """Поля существующей строки, если вакансию опубликовали заново (правила шага 10 утреннего подбора)."""
  p={};d0,d1=str(r.get('publishedAt') or '')[:10],str(c.get('publishedAt') or '')[:10];first=str(r.get('firstPublishedAt') or d0)[:10]
  if d1 and d1>d0:
    p['publishedAt']=d1
    if d0:
      p['firstPublishedAt']=first
      if (ts(d1)-ts(d0)).days>=7:p['reposts']=int(r.get('reposts') or 0)+1
  elif d1 and first and d1<first:p['firstPublishedAt']=d1
  u,o=c.get('url'),r.get('url');others=list(r.get('otherUrls') or [])
  if u and u!=o:
    if jb(u) and jb(o) and d1>d0:
      p['url']=u;others=[x for x in others if x!=u]+[o]
      if c.get('refnr'):p['refnr']=c['refnr']
    elif u not in others:others.append(u)
    others=plus(others,c.get('otherUrls'))
    if others!=list(r.get('otherUrls') or []):p['otherUrls']=others
  return p
CITY={'munich':'München','cologne':'Köln','nuremberg':'Nürnberg','hanover':'Hannover','brunswick':'Braunschweig','constance':'Konstanz'}
def de(r):
  """Копия строки с немецкими названиями городов: LinkedIn пишет «Munich», и та же вакансия выходила «в другом городе»."""
  f=lambda v:re.sub(r'\b('+'|'.join(CITY)+r')\b',lambda m:CITY[m[1].lower()],v,flags=re.I) if isinstance(v,str) else v
  return dict(r,location=f(r.get('location')),otherLocations=[f(x) for x in (r.get('otherLocations') or [])])
def verdict(D,c,rows):
  """Самое сильное совпадение вакансии со строками таблицы: (приговор, строки)."""
  c=de(c)
  hit={};ty=set().union(*[typed(u) for u in [c.get('url')]+list(c.get('otherUrls') or []) if isinstance(u,str)] or [set()])
  for r in rows:
    if r.get('id')==c.get('id'):continue
    v='same' if ty and any(ty&typed(u) for u in [r.get('url')]+list(r.get('otherUrls') or []) if isinstance(u,str)) else D.compare(c,de(r))
    if v:hit.setdefault(v,[]).append(r)
  for v in('same','repost','other-city','check'):
    if hit.get(v):
      # несколько строк — та, с которой Андрей работает, иначе самая свежая
      return v,sorted(hit[v],key=lambda r:((r.get('status') or 'new') in LIVE+('shortlist','study'),str(r.get('publishedAt') or r.get('foundAt') or '')),reverse=True)
  return None,[]
def short(r):
  return {k:r[k] for k in('id','title','location','publishedAt','status','skipReason') if r.get(k)}
def check():
  D=dedupe();out={k:[] for k in('new','same','repost','other_city','check','twins','id_taken')}
  if D is None:print(json.dumps({'error':'нет модуля сверки /tmp/scan/dedupe.py'},ensure_ascii=False));return
  rows=[r for r in (load(p) for p in glob.glob(W+'/db/*.json')) if isinstance(r,dict) and r.get('id')];batch=[]
  def group(kind,r,i,p):
    """Одна запись на строку таблицы: изменения от нескольких вакансий пачки складываются в общий patch."""
    e=next((x for x in out[kind] if x['row']==r['id']),None)
    if e is None:e={'row':r['id'],'status':r.get('status'),'ids':[],'patch':{}};out[kind].append(e)
    e['ids'].append(i);e['patch'].update(p);r.update(p)
    return e
  for l in sys.stdin.read().splitlines():
    if not l.strip():continue
    try:c=json.loads(l)
    except Exception:out.setdefault('bad',[]).append(l.strip()[:80]);continue
    c.setdefault('id',c.get('refnr') or c.get('url'));i=c['id']
    own=next((r for r in rows if r['id']==i),None)
    if own and D.compare(de(c),de(own)) in('same','repost'):out['same'].append([i,i]);continue  # уже записана (запуск продолжен)
    v,hit=verdict(D,c,rows)
    if v in(None,'check'):
      tv,th=verdict(D,c,batch)
      if tv in('same','repost','other-city'):out['twins'].append([i,th[0]['id']]);continue
    batch.append(c)
    if v is None:
      out['new'].append(i)
      if own:out['id_taken'].append(i)
      continue
    r=hit[0]
    if v=='same':out['same'].append([i,r['id']])
    elif v=='repost':
      later=str(c.get('publishedAt') or '')>str(r.get('appliedAt') or '9')
      e=group('repost',r,i,repost_patch(c,r))
      if r.get('status') in('applied','interview') and later:e['tell']=True
    elif v=='other-city':
      km=c.get('distanceKm') if c.get('distanceKm') is not None else c.get('km')
      near=c.get('workplace')=='remote' or (isinstance(km,(int,float)) and km<=50)
      ok=bool(near and r.get('relocation') is True and not (r.get('status')=='skipped' and r.get('skipReason') not in(None,'','location')))
      pt={'otherLocations':plus(r.get('otherLocations'),[c.get('location')]),'otherUrls':plus(r.get('otherUrls'),[c.get('url')])}
      e=group('other_city',r,i,{k:x for k,x in pt.items() if x!=list(r.get(k) or [])})
      if ok:e.setdefault('write',[]).append(i)
    else:out['check'].append({'id':i,'title':c.get('title'),'location':c.get('location'),'rows':[short(x) for x in hit[:4]]})
  print(json.dumps({k:v for k,v in out.items() if v or k=='new'},ensure_ascii=False))
def wrote():
  at=now();n=0;D=None;added=[]
  with open(W+'/state/delta.jsonl','a',encoding='utf-8') as f:
    for l in sys.stdin.read().splitlines():
      l=l.strip()
      if not l:continue
      try:e=json.loads(l)
      except Exception:print('не JSON: '+l[:80],file=sys.stderr);continue
      i=str(e.get('id') or '')
      if not i or not (isinstance(e.get('set'),dict) or isinstance(e.get('patch'),dict) or e.get('drop') is True):print('нет id, set, patch или drop: '+l[:80],file=sys.stderr);continue
      e['at']=at;f.write(json.dumps(e,ensure_ascii=False)+'\n');n+=1
      d='co' if e.get('c')=='companies' else 'db';p=f'{W}/{d}/{fname(i)}.json';cur=load(p) or {}
      if e.get('drop') is True:
        for q in(p,f'{W}/out/{fname(i)}.json'):
          if os.path.exists(q):os.remove(q)
        continue
      r=dict(e['set'],id=i) if isinstance(e.get('set'),dict) else dict(cur,**e['patch'],id=i)
      save(p,r)
      if d=='db' and isinstance(e.get('set'),dict):save(f'{W}/out/{fname(i)}.json',r);added.append(r)
  rows,keys,_=build_index();res={'wrote':n,'index_rows':rows,'keys':keys}
  # страховка: новая строка повторяет уже записанную (сверку перед записью пропустили) — агент удаляет её и обновляет прежнюю
  D=dedupe() if added else None
  if D is not None:
    allr=[r for r in (load(p) for p in glob.glob(W+'/db/*.json')) if isinstance(r,dict) and r.get('id')]
    for r in added:
      v,hit=verdict(D,r,allr)
      if v in('same','repost'):res.setdefault('duplicates',[]).append({'id':r['id'],'row':hit[0]['id'],'status':hit[0].get('status'),'patch':repost_patch(r,hit[0])})
  print(json.dumps(res,ensure_ascii=False))
def meta_doc(name,default):
  d=load(f'{W}/meta/{name}.json')
  return d if isinstance(d,dict) else dict(default)
def seen():
  d=meta_doc('atsSeen',{'urls':[]});new=[u for u in (load(W+'/ats_urls.json') or []) if isinstance(u,str)]+[u for u in sys.argv[2:] if u.startswith('http')]
  urls=[u for u in d.get('urls') or [] if isinstance(u,str)];have=set(urls)
  for u in new:
    if u not in have:urls.append(u);have.add(u)
  d['urls']=urls[-1500:];d['at']=now();save(W+'/meta/atsSeen.json',d)
  print(json.dumps({'atsSeen':len(d['urls']),'added':len([u for u in set(new)])},ensure_ascii=False))
def mail():
  d=meta_doc('mail',{'processed':[]});ids=[x for x in sys.argv[2:] if x]
  old=[x for x in d.get('processed') or [] if isinstance(x,str) and x not in ids]
  d['processed']=(ids+old)[:300];d['at']=now();save(W+'/meta/mail.json',d)
  print(json.dumps({'processed':len(d['processed']),'added':len(ids)},ensure_ascii=False))
def backlog():
  items=[]
  if '--clear' not in sys.argv:
    for l in sys.stdin.read().splitlines():
      try:
        x=json.loads(l)
        if isinstance(x,dict):items.append(x)
      except Exception:pass
  save(W+'/meta/backlog.json',{'items':items,'at':now()});print(json.dumps({'backlog':len(items)},ensure_ascii=False))
def wave():
  a=sys.argv[2:];d=meta_doc('runLog',{})
  if a[:1]==['start']:d={'startedAt':now(),'days':int(a[1]) if len(a)>1 and a[1].isdigit() else None,'waves':[]}
  elif a[:1]==['finish']:d['finishedAt']=now()
  elif a:
    try:w=json.loads(a[0])
    except Exception:w={'note':a[0]}
    w.setdefault('at',now());d.setdefault('waves',[]).append(w)
  save(W+'/meta/runLog.json',d);print(json.dumps({'waves':len(d.get('waves') or [])},ensure_ascii=False))
def home():
  return next((p for p in('/home/claude',os.getcwd()) if os.path.isdir(p) and os.access(p,os.W_OK) and not p.startswith('/tmp')),os.getcwd())
def typed(u):
  """Номер вакансии в адресе LinkedIn, XING и JOIN — так сканер подписывает тексты в texts.json."""
  u=u or '';o=set()
  if 'linkedin.' in u:
    m=re.search(r'/jobs/view/(?:[^/?#]*-)?(\d+)',u)
    if m:o.add('li:'+m.group(1))
  m=re.search(r'xing\.com/jobs/[^?#]*?-(\d+)(?:[/?#]|$)',u)
  if m:o.add('xing:'+m.group(1))
  m=re.search(r'join\.com/companies/[^/?#]+/(\d+)',u)
  if m:o.add('join:'+m.group(1))
  return o
def text_keys(D,r):
  """По чему строку таблицы находят в текстах сканера: refnr, id, ссылки (как при сверке) и номера LinkedIn/XING/JOIN."""
  ks=set(row_keys(D,r))
  for u in [r.get('url')]+[x for x in (r.get('otherUrls') or []) if isinstance(x,str)]:
    if u:ks|=typed(u);ks.add(u)
  return ks
def nt(s):
  return re.sub(r'\s+',' ',str(s or '')).strip().casefold()
def clean_url(u):
  """Ссылка без меток отслеживания (utm_*) — в карточку. Без таких меток возвращается как есть."""
  try:
    p=urllib.parse.urlsplit(u);q=urllib.parse.parse_qsl(p.query,keep_blank_values=True)
    keep=[(k,v) for k,v in q if not k.lower().startswith('utm_')]
    if len(keep)==len(q):return u
    return urllib.parse.urlunsplit((p.scheme,p.netloc,p.path,urllib.parse.urlencode(keep),p.fragment))
  except Exception:return u
def scan_urls():
  """Ссылки вакансий из файла сканера и их заголовки: {url: title}."""
  out={}
  def walk(x):
    if isinstance(x,dict):
      t=x.get('title');u=x.get('url')
      if isinstance(t,str) and isinstance(u,str) and u.startswith('http'):out.setdefault(u,t)
      for v in x.values():
        if isinstance(v,(dict,list)):walk(v)
    elif isinstance(x,list):
      for v in x:walk(v)
  walk(load(W+'/today.json'))
  return out
def whole_url(SU,r):
  """Целая ссылка сканера для строки, чья ссылка — её обрезанное начало. 09.12.2026 запуск записал вакансию с доски
  со ссылкой в 90 знаков из 223: ссылка в карточке никуда не вела, а полный текст не нашёлся. Берём, только когда
  сомнений нет: ссылка строки длинная, обрывается посреди слова, у сканера ей отвечает ровно одна вакансия, и заголовок
  у неё тот же. Иначе None."""
  u=r.get('url');t=nt(r.get('title'))
  if not isinstance(u,str) or len(u)<60 or not t or u in SU:return None
  c=[k for k in SU if len(k)>len(u) and k.startswith(u) and k[len(u)] not in '?#&/']
  if not c or len({clean_url(k) for k in c})!=1 or any(nt(SU[k])!=t for k in c) or len(c[0])>600:return None
  return c[0]
def texts(quiet=False):
  """Файл полных текстов для страницы. Правило Андрея (08.12.2026): в карточку идёт только полный текст вакансии;
  есть лишь обрезанный — метка «доступен лишь обрезанный текст вакансии» (cut), текста нет или он может быть неполным —
  «текст вакансии недоступен» (none; эту метку страница показывает и сама, когда текста нет). Текст, который в карточке
  уже полный, страница не трогает."""
  src=arg('--file') or W+'/texts.json';T=load(src)
  if not isinstance(T,dict) or not isinstance(T.get('items'),list):
    if not quiet:print(json.dumps({'texts':None,'note':'нет файла текстов сканера'},ensure_ascii=False))
    return None
  D=dedupe();norm=getattr(D,'norm_url',None) if D is not None else None
  best={}
  def put(k,it):
    c=best.get(k)
    if c is None or RANK.get(it.get('state'),0)>RANK.get(c.get('state'),0):best[k]=it
  for it in T['items']:
    if not isinstance(it,dict):continue
    for k in it.get('keys') or []:
      if not isinstance(k,str) or not k:continue
      put(k,it)
      if k.startswith('http') and norm:
        try:put(norm(k),it)
        except Exception:pass
  new={}
  for p in sorted(glob.glob(W+'/out/*.json')):
    r=load(p)
    if isinstance(r,dict) and r.get('id'):new[str(r['id'])]=r
  rows=dict(new);every='--all' in sys.argv
  for p in sorted(glob.glob(W+'/db/*.json')):
    r=load(p)
    if not isinstance(r,dict) or not r.get('id') or str(r['id']) in rows:continue
    if (r.get('status') or 'new') not in OPEN or r.get('pending') is True:continue
    if not every and (r.get('textLen') or r.get('textState')=='full'):continue
    rows[str(r['id'])]=r
  items=[];n={'full':0,'cut':0,'none':0};SU=scan_urls();fixed=0
  for i,r in rows.items():
    hit=None
    for k in text_keys(D,r):
      c=best.get(k)
      if c is not None and (hit is None or RANK.get(c.get('state'),0)>RANK.get(hit.get('state'),0)):hit=c
    whole=whole_url(SU,r);fix=clean_url(whole) if whole else None
    if whole:   # ссылка строки обрезана: текст ищем и по целой
      ks=[whole,fix]
      if norm:
        try:ks.append(norm(whole))
        except Exception:pass
      for k in ks:
        c=best.get(k)
        if c is not None and (hit is None or RANK.get(c.get('state'),0)>RANK.get(hit.get('state'),0)):hit=c
    st=(hit or {}).get('state')
    if st=='full' and isinstance(hit.get('text'),str) and hit['text'].strip():
      it={'id':i,'state':'full','text':hit['text'].strip(),'src':hit.get('source') or ''};n['full']+=1
    else:
      st='cut' if st=='cut' else 'none'
      if not fix and i not in new and not every and (r.get('textState') or 'none')==st:continue  # без отметки карточка и так показывает «недоступен»
      it={'id':i,'state':st};n[st]+=1
    if fix:it['url']=fix;fixed+=1
    items.append(it)
  # открытые строки, у которых текст уже есть, а ссылка обрезана: в файл идёт только целая ссылка
  for p in sorted(glob.glob(W+'/db/*.json')):
    r=load(p)
    if not isinstance(r,dict) or not r.get('id') or str(r['id']) in rows:continue
    if (r.get('status') or 'new') not in OPEN or r.get('pending') is True:continue
    whole=whole_url(SU,r)
    if whole:items.append({'id':str(r['id']),'url':clean_url(whole)});fixed+=1
  if not items:
    if not quiet:print(json.dumps({'texts':None,'rows':len(rows)},ensure_ascii=False))
    return None
  out=arg('--out') if (len(sys.argv)>1 and sys.argv[1]=='texts') else None
  out=out or os.path.join(home(),'scan-texts.json')
  json.dump({'v':1,'at':now(),'scan':T.get('generated'),'items':items},open(out,'w',encoding='utf-8'),ensure_ascii=False)
  res={'texts':os.path.abspath(out),'bytes':os.path.getsize(out),'rows':len(rows),'new_rows':len(new),**n,'urls':fixed}
  if not quiet:print(json.dumps(res,ensure_ascii=False))
  return res
def pack():
  out=arg('--out')
  if not out:out=os.path.join(home(),'scan-state.zip')
  base=load(W+'/state/base.json') or {}
  info={'v':1,'at':arg('--at') or now(),'export_at':base.get('export_at')}
  n=0
  with zipfile.ZipFile(out,'w',zipfile.ZIP_DEFLATED) as z:
    z.writestr('info.json',json.dumps(info,ensure_ascii=False))
    dp=W+'/state/delta.jsonl';t=open(dp,encoding='utf-8').read() if os.path.exists(dp) else ''
    n=len([l for l in t.splitlines() if l.strip()]);z.writestr('delta.jsonl',t)
    for k in STATE_META:
      d=load(f'{W}/meta/{k}.json')
      if isinstance(d,dict):z.writestr(f'meta/{k}.json',json.dumps(d,ensure_ascii=False))
  res={'state':os.path.abspath(out),'bytes':os.path.getsize(out),'delta':n,'at':info['at']}
  try:t=texts(quiet=True)
  except Exception as e:t=None;res['texts_error']=str(e)[:120]
  res['texts']=t['texts'] if t else None
  if t:res['texts_rows']={k:t[k] for k in('full','cut','none')}
  print(json.dumps(res,ensure_ascii=False))
if __name__=='__main__':
  c=sys.argv[1] if len(sys.argv)>1 else ''
  f={'unpack':unpack,'check':check,'wrote':wrote,'seen':seen,'mail':mail,'backlog':backlog,'wave':wave,'pack':pack,'texts':texts}.get(c)
  if not f:print('команды: unpack, check, wrote, seen, mail, backlog, wave, pack, texts',file=sys.stderr);sys.exit(2)
  f()
