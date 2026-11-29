"""Publish a verified Google Sheets bibliographic snapshot to a static web site.

This script DOES NOT search for new research papers or fabricate daily report content.
It exposes only selected PUBLIC bibliography fields and journal metadata;
internal '备注'/notes in the source workbook are NOT exported.

Preconditions:
- Enable Google Sheets API in your Google Cloud project.
- Create a read-only service account; share the private spreadsheet VIEWER access with it.
- Store the full service account JSON as GitHub secret GOOGLE_SERVICE_ACCOUNT_JSON.
"""
from __future__ import annotations
import json, os, re, sys
from pathlib import Path
from datetime import datetime
from zoneinfo import ZoneInfo
from google.oauth2.service_account import Credentials
from google.auth.transport.requests import AuthorizedSession

ROOT=Path(__file__).resolve().parents[1]
SID='1944pMv3qR-sel8DKFbLN9Tkkit-ddvUA0s7BFGzmD4U'
BASE='https://sheets.googleapis.com/v4/spreadsheets/'
SCOPE=['https://www.googleapis.com/auth/spreadsheets.readonly']

secret=os.getenv('GOOGLE_SERVICE_ACCOUNT_JSON','')
if not secret:
  sys.exit('GOOGLE_SERVICE_ACCOUNT_JSON is missing. Refusing to publish a misleading updated snapshot.')
try:
  info=json.loads(secret)
  creds=Credentials.from_service_account_info(info,scopes=SCOPE)
  session=AuthorizedSession(creds)
  url=f'{BASE}{SID}/values/%27%E6%96%87%E7%8C%AE%E5%8E%BB%E9%87%8D%E7%B4%A2%E5%BC%95%27%21A1%3AS1000'
  rsp=session.get(url,timeout=35);rsp.raise_for_status()
  values=rsp.json().get('values',[])
except Exception as e:
  sys.exit(f'Google Sheets fetch failed, refusing to mark data as refreshed: {e}')
if not values or values[0][:3]!=['标准化标题','DOI','PMID']:
  sys.exit('Unexpected headers. No publication performed.')

def x(row,i):return str(row[i]).strip() if len(row)>i and row[i] not in (None,'') else ''
def map_module(tr):
  s=tr.upper().replace('（','(')
  if s.startswith(('A1','ADJACENT_A1')):return 'A'
  if s.startswith(('A2','ADJACENT_A2')) or '/A2' in s:return 'B'
  if s.startswith('B') or 'B/' in s:return 'C'
  if s.startswith('C'):return 'D'
  if s.startswith('D'):return 'E'
  return 'C'

articles=[]
for nr,row in enumerate(values[1:],start=2):
  if not x(row,0):continue
  jif=x(row,12)
  if not re.fullmatch(r'\d+(?:\.\d+)?',jif):jif=''
  articles.append({
   'sheet_row':nr,'title':x(row,0),'doi':x(row,1),'pmid':x(row,2),
   'published':x(row,3),'online':x(row,4),'first_seen':x(row,5),
   'track':x(row,6),'module':map_module(x(row,6)),'status':x(row,7),
   'journal':x(row,8),'jif':jif,'jif_year':x(row,13),
   'jcr':x(row,14),'jcr_category':x(row,15),'cas':x(row,16),
   'cas_version':x(row,17),'metric_source':x(row,18)
  })

snap=ROOT/'data'/'snapshot.json'
site=json.loads(snap.read_text(encoding='utf-8'))
if len(articles)<10:
  sys.exit('Unexpectedly few records; refusing to replace published historical index.')
site['articles']=articles
site['meta']['article_count']=len(articles)
site['meta']['index_last_seen']=max((x['first_seen'] for x in articles),default='')
site['meta']['snapshot_date']=datetime.now(ZoneInfo('Asia/Shanghai')).strftime('%Y-%m-%d')
site['meta']['sync_info']={'source':'Google Sheets API','last_successful_fetch':datetime.now(ZoneInfo('Asia/Shanghai')).isoformat()}
# Published reports live in a dedicated, user-reviewed Google Sheets tab.
# Fetching a bibliography index does NOT imply that today's research was completed.
report_url=f'{BASE}{SID}/values/%27%E6%97%A5%E6%8A%A5%E5%8F%91%E5%B8%83%27%21A1%3AI500'
try:
  report_rsp=session.get(report_url,timeout=35)
  report_rsp.raise_for_status()
  report_rows=report_rsp.json().get('values',[])
except Exception as e:
  # Keep the last curated report archive; never claim the new daily report was published.
  print(f'WARNING: report publishing tab could not be read: {e}',file=sys.stderr)
  report_rows=[]
header=['日报日期','质量状态(done/partial/failed)','完整四章日报Markdown（公开版）']
if report_rows and report_rows[0][:3]!=header:
  print('WARNING: report publishing tab header mismatch; skipping daily reports.',file=sys.stderr)
  report_rows=[]

by_doi={a['doi'].strip().lower():a for a in articles if a['doi']}
by_date={r['date']:r for r in site.get('reports',[]) if r.get('date')}
valid_status={'done','partial','failed'}
published=0
for row_number,row in enumerate(report_rows[1:],start=2):
  date=x(row,0)
  stated=x(row,1).lower()
  markdown=x(row,2)
  if not re.fullmatch(r'\d{4}-\d{2}-\d{2}',date) or stated not in valid_status:
    continue
  # The public content must really contain four report sections, not a blank task receipt.
  heads=['# 一、今日速览','# 二、入选文献','# 三、综合总结','# 四、检索与质量审计']
  if not all(h in markdown for h in heads) or len(markdown)<180 or len(markdown)>48000:
    print(f'WARNING: publication row {row_number} failed 4-section completeness check.',file=sys.stderr)
    continue
  try:
    audit=json.loads(x(row,3))
    top_dois=json.loads(x(row,4) or '[]')
    if not isinstance(audit,dict) or not all(k in audit for k in 'ABCDE'):
      raise ValueError('five module status records missing')
    if not isinstance(top_dois,list):
      raise ValueError('top_dois must be an array')
    cleaned={}
    for key in 'ABCDE':
      value=audit.get(key,{})
      if not isinstance(value,dict) or value.get('status') not in valid_status:
        raise ValueError('bad module status for '+key)
      cleaned[key]={'status':value['status'],'note':str(value.get('note',''))[:600]}
  except Exception as e:
    print(f'WARNING: publication row {row_number} malformed audit/DOI list: {e}',file=sys.stderr)
    continue
  # Quality is never silently upgraded. A declared success needs all five modules done.
  state='partial' if stated=='done' and any(cleaned[k]['status']!='done' for k in 'ABCDE') else stated
  highlights=[]
  seen=set()
  for doi in top_dois[:10]:
    key=str(doi).strip().lower()
    if key in seen or not key:continue
    seen.add(key)
    a=by_doi.get(key)
    if a:
      highlights.append({'module':a['module'],'journal':a['journal'],
        'title':a['title'],'doi':a['doi'],'online':a['online'],
        'note':'来自已核验历史索引；请以完整日报正文为准。',
        'score':None})
  qnote=x(row,7)[:1200] or ('五模块已执行并验收。' if state=='done' else '存在未完整检索或核验的模块，请阅读审计。')
  by_date[date]={
    'date':date,'state':state,
    'type':'正式日报归档' if state=='done' else '带质量标记的日报归档',
    'count':int(x(row,5)) if x(row,5).isdigit() else len(highlights),
    'index_updated':any(a['first_seen']==date for a in articles),
    'query_count':None,
    'intro':qnote,
    'highlights':highlights,'historical':[],
    'audit':cleaned,'quality_note':qnote,
    'full_markdown':markdown,
    'publish_source':x(row,8),
    'published_at':x(row,6)
  }
  published+=1
site['reports']=sorted(by_date.values(),key=lambda r:r['date'],reverse=True)
site['meta']['report_sync']={
  'source':'Google Sheets 日报发布',
  'valid_rows':published,
  'last_publication_date':max((r['date'] for r in by_date.values() if r.get('full_markdown')),default=''),
  'status':'ready' if published else 'no_valid_publications'
}
# Reports remain explicitly curated; an index refresh is not evidence that daily research ran.
snap.write_text(json.dumps(site,ensure_ascii=False,indent=2),encoding='utf-8')
(ROOT/'assets'/'data.js').write_text('window.GUTLUNG_DATA = '+json.dumps(site,ensure_ascii=False,separators=(',',':')).replace('</','<\\/')+';\n',encoding='utf-8')
print(f'Published {len(articles)} real entries and {published} structured full reports from Google Sheets; no research was performed by GitHub Actions.')
