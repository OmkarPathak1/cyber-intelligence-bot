import os,json,re,hashlib,calendar,time,logging,ipaddress,socket
from datetime import datetime,timezone,timedelta
from zoneinfo import ZoneInfo
from pathlib import Path
from urllib.parse import urlsplit,urlencode,urlunsplit,parse_qsl
from concurrent.futures import ThreadPoolExecutor
import requests,feedparser
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry
logging.basicConfig(level=logging.INFO,format='%(levelname)s %(message)s')
IST=ZoneInfo('Asia/Kolkata'); UTC=timezone.utc
P=Path('state/state.json'); NOW=datetime.now(UTC)
C=json.loads(Path('config.json').read_text())
S=json.loads(P.read_text()) if P.exists() else {'seen':{},'history':[],'health':{},'offset':0,'kev':[],'kev_initialized':False,'paused':False,'digest':'','custom':{}}
C.update(S['custom'])
TOKEN=os.environ.get('BOT_TOKEN',''); CHANNEL=os.environ.get('CHANNEL_ID',''); OWNER=os.environ.get('OWNER_ID','')
def save():
    P.parent.mkdir(exist_ok=True); tmp=P.with_suffix('.tmp'); tmp.write_text(json.dumps(S,ensure_ascii=False,indent=2)); tmp.replace(P)
def api(method,data):
    # Never log request URLs or exceptions containing the bot token.
    for attempt in range(3):
        try:
            r=requests.post(f'https://api.telegram.org/bot{TOKEN}/{method}',json=data,timeout=25)
            if r.status_code==429:
                time.sleep(min(60,r.json().get('parameters',{}).get('retry_after',5))); continue
            if r.status_code>=500: time.sleep(2**attempt); continue
            result=r.json()
            if result.get('ok'): return result['result']
            raise RuntimeError('Telegram rejected request: '+str(r.status_code))
        except (requests.RequestException,ValueError): time.sleep(2**attempt)
    raise RuntimeError('Telegram request failed')
def send(chat,text):
    return api('sendMessage',{'chat_id':chat,'text':text[:3900],'link_preview_options':{'is_disabled':True}})
def public_url(url):
    u=urlsplit(url)
    if u.scheme!='https' or not u.hostname or u.username or u.password or u.port not in (None,443): raise ValueError('HTTPS public URL required')
    if any(not ipaddress.ip_address(x[4][0]).is_global for x in socket.getaddrinfo(u.hostname,443,type=socket.SOCK_STREAM)): raise ValueError('Nonpublic address')
    return url
def fetch(url):
    with requests.Session() as session:
        session.mount('https://',HTTPAdapter(max_retries=Retry(total=2,backoff_factor=1,status_forcelist=[429,500,502,503,504],allowed_methods=['GET'],respect_retry_after_header=False)))
        for _ in range(4):
            public_url(url)
            with session.get(url,timeout=(8,15),stream=True,allow_redirects=False,headers={'User-Agent':'PersonalCyberRSS/1.0'}) as r:
                if r.is_redirect:
                    from urllib.parse import urljoin
                    url=urljoin(url,r.headers['Location']); continue
                r.raise_for_status(); data=bytearray()
                for chunk in r.iter_content(65536):
                    data.extend(chunk)
                    if len(data)>12_000_000: raise ValueError('Response too large')
                return bytes(data)
        raise ValueError('Too many redirects')
def match(text,word): return bool(re.search(r'(?<!\w)'+re.escape(word)+r'(?!\w)',text,re.I))
def clean(text): return re.sub(r'\s+',' ',re.sub(r'<[^>]+>',' ',text or '')).strip()
def key(url):
    u=urlsplit(url); q=urlencode(sorted((k,v) for k,v in parse_qsl(u.query) if not k.lower().startswith('utm_') and k.lower() not in ('fbclid','gclid')))
    return hashlib.sha256(urlunsplit((u.scheme,u.netloc.lower(),u.path.rstrip('/'),q,'')).encode()).hexdigest()
def collect(feed):
    name,url,priority=feed
    try:
        parsed=feedparser.parse(fetch(url)); rows=[]
        if parsed.bozo and not parsed.entries: raise ValueError('Invalid feed')
        for e in parsed.entries[:100]:
            link=e.get('link',''); title=clean(e.get('title',''))
            if not title or urlsplit(link).scheme not in ('http','https'): continue
            dt=e.get('published_parsed'); stamp=datetime.fromtimestamp(calendar.timegm(dt),UTC) if dt else None
            if stamp and (stamp<NOW-timedelta(hours=48) or stamp>NOW+timedelta(hours=2)): continue
            text=title+' '+clean(e.get('summary',''))
            if any(match(text,w) for w in C['exclude']): continue
            tags=[cat for cat,words in C['keywords'].items() if any(match(text,w) for w in words)]
            if not priority and not tags: continue
            rows.append({'id':key(link),'title':title[:500],'url':link,'source':name,'published':stamp.isoformat() if stamp else None,'tags':tags or ['CyberNews']})
        return name,rows,None
    except Exception as e: return name,[],type(e).__name__
def commands():
    updates=api('getUpdates',{'offset':S['offset'],'timeout':0,'limit':100,'allowed_updates':['message']})
    for u in updates:
        m=u.get('message',{}); chat=m.get('chat',{}); text=m.get('text',''); cmd,_,arg=text.partition(' '); cmd=cmd.split('@')[0].lower(); arg=arg.strip()
        if str(m.get('from',{}).get('id'))==OWNER and chat.get('type')=='private':
            reply='Unknown command. /help'
            if cmd in ('/start','/help'): reply='/keywords /addkeyword WORD /removekeyword WORD /feeds /addfeed HTTPS_URL /removefeed HTTPS_URL /exclude WORD /unexclude WORD /addquery QUERY /removequery QUERY /latest /search WORD /digest /pause /resume /status /stats'
            elif cmd=='/keywords': reply=json.dumps(C['keywords'],ensure_ascii=False)
            elif cmd in ('/addkeyword','/removekeyword') and arg:
                if cmd=='/addkeyword': C['keywords'].setdefault('Custom',[]).append(arg)
                else:
                    for k in C['keywords']: C['keywords'][k]=[w for w in C['keywords'][k] if w.casefold()!=arg.casefold()]
                S['custom']['keywords']=C['keywords']; reply='Keywords updated'
            elif cmd=='/feeds': reply='\n'.join(f'{n}: {url}' for n,url,_ in C['feeds'])
            elif cmd in ('/addfeed','/removefeed') and arg:
                try:
                    if cmd=='/addfeed': public_url(arg); C['feeds'].append([urlsplit(arg).hostname,arg,False])
                    else: C['feeds']=[f for f in C['feeds'] if f[1]!=arg]
                    S['custom']['feeds']=C['feeds']; reply='Feeds updated'
                except Exception: reply='Invalid public HTTPS URL'
            elif cmd in ('/exclude','/unexclude','/addquery','/removequery') and arg:
                field='exclude' if cmd in ('/exclude','/unexclude') else 'google_queries'
                if cmd in ('/exclude','/addquery'): C[field]=list(dict.fromkeys(C[field]+[arg]))
                else: C[field]=[w for w in C[field] if w.casefold()!=arg.casefold()]
                S['custom'][field]=C[field]; reply='Configuration updated'
            elif cmd in ('/pause','/resume'): S['paused']=cmd=='/pause'; reply='Paused' if S['paused'] else 'Resumed'
            elif cmd in ('/latest','/search','/digest'):
                rows=[a for a in S['history'] if cmd!='/search' or arg.casefold() in a['title'].casefold()]; reply=digest(rows[-10:])
            elif cmd in ('/status','/stats'): reply=f"Paused: {S['paused']}\nStored articles: {len(S['history'])}\n"+'\n'.join(f'{n}: {v}' for n,v in S['health'].items())
            send(chat['id'],reply)
        S['offset']=u['update_id']+1; save()
def digest(rows): return 'Cyber Intelligence Digest\n\n'+ ('\n\n'.join(a['title']+'\n'+a['url'] for a in rows) or 'No matching articles.')
def publish(a):
    stamp=datetime.fromisoformat(a['published']).astimezone(IST).strftime('%d %b %Y %H:%M IST') if a['published'] else 'Not available'
    send(CHANNEL,f"{a['title']}\n\nSource: {a['source']}\nPublished: {stamp}\n\n{a['url']}\n\n"+' '.join('#'+re.sub(r'\W','',t) for t in a['tags']))
    S['seen'][a['id']]=NOW.isoformat(); S['history'].append(dict(a,delivered=NOW.isoformat())); save()
def kev():
    try:
        data=json.loads(fetch('https://www.cisa.gov/sites/default/files/feeds/known_exploited_vulnerabilities.json')); items=data['vulnerabilities']; S['health']['CISA KEV']='OK'
        if not S['kev_initialized']:
            S['kev']=[v['cveID'] for v in items]; S['kev_initialized']=True; save(); return
        for v in items:
            if v['cveID'] in S['kev']: continue
            a={'id':'kev:'+v['cveID'],'title':v['cveID']+' — '+v['vulnerabilityName']+' (KEV added '+v['dateAdded']+')','url':'https://www.cisa.gov/known-exploited-vulnerabilities-catalog','source':'CISA KEV','published':None,'tags':['CISAKEV','ActiveExploitation']}
            if a['id'] not in S['seen']: publish(a)
            S['kev'].append(v['cveID']); save()
    except Exception as e: S['health']['CISA KEV']=type(e).__name__
def main():
    if not all((TOKEN,CHANNEL,OWNER)): raise RuntimeError('Missing required secrets')
    commands()
    if S['paused']: return
    kev()
    feeds=C['feeds']+[['Google News: '+q,'https://news.google.com/rss/search?'+urlencode({'q':q+' when:2d','hl':'en-IN','gl':'IN','ceid':'IN:en'}),False] for q in C['google_queries']]
    rows=[]
    with ThreadPoolExecutor(max_workers=8) as pool:
        for name,articles,error in pool.map(collect,feeds): S['health'][name]=error or 'OK'; rows.extend(articles)
    save()
    rows.sort(key=lambda a:a['published'] or '',reverse=True)
    count=0
    for a in rows:
        if a['id'] in S['seen']: continue
        if count>=C['max_posts']: break
        publish(a); count+=1
    local=NOW.astimezone(IST); day=local.date().isoformat()
    if local.hour>=8 and S['digest']!=day:
        recent=[a for a in S['history'] if datetime.fromisoformat(a['delivered'])>=NOW-timedelta(hours=24)]
        send(CHANNEL,digest(recent[-10:])); S['digest']=day; save()
    cutoff=NOW-timedelta(days=30); S['seen']={k:v for k,v in S['seen'].items() if datetime.fromisoformat(v)>=cutoff}; S['history']=S['history'][-1000:]; save()
if __name__=='__main__': main()
