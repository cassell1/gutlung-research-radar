"""Export a privacy-conscious READ-ONLY website snapshot from the local workbook.
Do not copy internal laboratory notes into a publicly deployable dashboard.
Requires the artifact_tool spreadsheet skill when run inside ChatGPT.
"""
from pathlib import Path
from datetime import datetime
import json, re, sys
from artifact_tool import Blob, SpreadsheetFile

ROOT=Path(__file__).resolve().parents[1]
DEFAULT_INPUT=Path('/mnt/data/肠肺轴医学文献历史去重索引（自动监测）.xlsx')
INPUT=Path(sys.argv[1]) if len(sys.argv)>1 else DEFAULT_INPUT
wb=SpreadsheetFile.import_xlsx(Blob.load(str(INPUT)))
sh=wb.worksheets.get_item('文献去重索引')
# Upper bound intentionally includes a buffer for future local snapshots.
raw=sh.get_range('A1:S500').values
if not raw or raw[0][0] != '标准化标题':
    raise ValueError('Unexpected source header. Aborting rather than publishing incorrect data.')

def safe(row,n):
    val=row[n] if n<len(row) else None
    if val is None or str(val).strip() in ('#NAME?','#N/A','#REF!'):
        return ''
    return str(val).strip()

def map_module(track):
    tr=track.strip().upper().replace('（','(')
    if tr.startswith(('A1','ADJACENT_A1')): return 'A'
    if tr.startswith(('A2','ADJACENT_A2')) or '/A2' in tr: return 'B'
    if tr.startswith('B') or 'B/' in tr: return 'C'
    if tr.startswith('C'): return 'D'
    if tr.startswith('D'): return 'E'
    if 'COPD' in tr: return 'E'
    return 'C'

articles=[]
for i,r in enumerate(raw[1:],start=2):
    if not r or not safe(r,0): continue
    title=safe(r,0);doi=safe(r,1);date=safe(r,4);seen=safe(r,5)
    if doi and not re.match(r'^10\.\d{4,9}/',doi,re.I): doi=''
    jif=safe(r,12)
    if jif and not re.match(r'^\d+(\.\d+)?$',jif): jif=''
    articles.append({
       'sheet_row':i, 'title':title,'doi':doi,'pmid':safe(r,2),
       'published':safe(r,3),'online':date,'first_seen':seen,
       'track':safe(r,6),'module':map_module(safe(r,6)),
       'status':safe(r,7),'journal':safe(r,8),
       'jif':jif,'jif_year':safe(r,13),'jcr':safe(r,14),
       'jcr_category':safe(r,15),'cas':safe(r,16),
       'cas_version':safe(r,17), 'metric_source':safe(r,18)
    })

# Reports below are editorial summaries of completed ChatGPT task runs, not scraper outputs.
# Their coverage status is explicitly reported and is not rewritten as a successful audit.
reports=[
 {
  'date':'2026-11-29','state':'partial','type':'自动运行 · 部分完成','count':1,
  'index_updated':False,'query_count':41,
  'intro':'今日自动任务检出了1篇肺癌CT—病理多模态AI研究，并回顾2篇高相关历史研究；A1a/A1b短式检索已执行，但RSS与原始期刊逐篇交叉核验不完整。',
  'highlights':[{'doi':'10.1038/s41746-026-03467-8','title':'Multimodal CT-pathology imaging deep learning model for risk stratification in resected stage I lung adenocarcinoma','journal':'npj Digital Medicine','online':'2026-11-23','module':'D','score':74,'note':'1,078例多中心队列；双模态CT与术后WSI用于DFS风险分层；外部验证及校准指标尚待核实。'}],
  'historical':['Streptococcus salivarius Ss-08 EV与JAG1-NOTCH1（PMID 42737499）：历史高相关，非本周首发','工程化AKK-EV焦亡与训练免疫（DOI 10.1016/j.xcrm.2025.102524）：历史高相关，非本周首发'],
  'audit':{'A':{'status':'partial','note':'AKK短式检索已执行；PubMed字段检索与CRM RSS复核不完整'},'B':{'status':'partial','note':'其他细菌EV发现历史相关研究；JEV目录核查不完整'},'C':{'status':'partial','note':'肠肺轴与气道微生物组已做网页检索，数据库交叉不足'},'D':{'status':'partial','note':'发现肺癌多模态AI新研究，外部验证细节未核实'},'E':{'status':'partial','note':'共病/网络机制已定向检索，未确认符合窗口的研究'}},
  'quality_note':'自动任务报告标记为“部分完成”；Google Sheets主索引未写入本期新论文。'
 },
 {
  'date':'2026-11-25','state':'partial','type':'手动补跑 · 实质检索完成','count':5,
  'index_updated':True,'query_count':None,
  'intro':'针对08:00自动任务未完成的问题进行了手动补跑：核实HXS论文DOI和PMID，新增5篇研究并成功回读Google Sheets，仍有重点期刊逐篇目录及所有模块穷尽核查不足。',
  'highlights':[
   {'doi':'10.1158/2326-6066.CIR-26-0438','title':'Antibiotic Aerosol Resets Microbial Dysregulation in Metastatic Lungs, Potentiating Anti-PD-1-Driven T Memory Stem Cell-Associated Tumor Regressions','journal':'Cancer Immunology Research','online':'2026-11-24','module':'C','score':92,'note':'肺部菌群—代谢物—Treg/记忆T细胞—PD-1治疗，动物机制与人组织关联须区分。'},
   {'doi':'10.1111/omi.70044','title':'Streptococcus salivarius K12 and Its Bacterial Extracellular Vesicles Alleviate 5-Fluorouracil-Associated Oral Mucosal Injury and Remodel Oral and Gut Microbiota','journal':'Molecular Oral Microbiology','online':'2026-11-24','module':'B','score':85,'note':'整菌与EV分组比较；剂量并不等效，不能直接比较单位效应。'},
   {'doi':'10.1016/j.chest.2026.11.021','title':'Pulmonary Function Estimation from Opportunistic Chest CT Using a Hybrid Image-plus-Quantitative-Feature Deep Learning Model','journal':'CHEST','online':'2026-11-23','module':'D','score':86,'note':'3D CT与20项定量特征融合；独立队列AUROC 0.898和0.913，需关注亚组性能。'},
   {'doi':'10.7326/ANNALS-25-05646','title':'Less Versus More Intensive Strategies for Follow-up of Small Pulmonary Nodules: A Cluster Randomized Pragmatic Clinical Trial','journal':'Annals of Internal Medicine','online':'2026-11-24','module':'D','score':83,'note':'24集群、34,686人；较低强度随访的非劣效未得到证明。'},
   {'doi':'10.1038/s41416-026-03660-2','title':'PD-L1 glycoforms regulate therapeutic antibody binding and response to anti-PD-L1 therapy','journal':'British Journal of Cancer','online':'2026-11-24','module':'C','score':81,'note':'PD-L1糖型可能影响抗体结合与疗效相关性；非细菌EV直接机制。'}
  ],
  'historical':['AKK-EV/HXS→IGF2BP3铁死亡论文，DOI 10.1016/j.xcrm.2026.103049，已于11月24日按题名收录、25日补齐DOI与PMID。'],
  'audit':{'A':{'status':'partial','note':'HXS DOI/PMID完成核验；更多候选的系统召回仍可加强'},'B':{'status':'done','note':'K12细菌EV机制新研究已核对'},'C':{'status':'done','note':'肺转移微生物与PD-1相关研究已核对'},'D':{'status':'done','note':'CT肺功能与结节临床研究已核对'},'E':{'status':'partial','note':'共病独立细分内容尚未做全面检索'}},
  'quality_note':'5篇正式追加和HXS书目补全已回读确认；此状态不代表全部信源穷尽。'
 },
 {
  'date':'2026-11-24','state':'partial','type':'手动重新检索 · 部分完成','count':4,
  'index_updated':True,'query_count':None,
  'intro':'修复检索后发现HXS重要机制论文；另确认4篇符合近期条件的文章并收录，HXS随后按题名暂存并在11月25日补全书目。',
  'highlights':[
   {'doi':'10.1016/j.xcrm.2026.103049','title':'Akkermansia muciniphila extracellular vesicles enhance immunotherapy and suppress liver cancer by delivering a ferroptosis-inducing protein','journal':'Cell Reports Medicine','online':'2026-11-23','module':'A','score':None,'note':'AKK-EV天然HXS货物促进IGF2BP3降解、铁死亡和免疫治疗增敏；建议细读机制及救援验证。'},
   {'doi':'10.1016/j.ymthe.2026.11.033','title':'Engineered Outer Membrane Vesicle Nanoengagers Potentiate NK Cell Immunotherapy through Immune Bridging and Mitochondrial Apoptosis Priming','journal':'Molecular Therapy','online':'2026-11-20','module':'B','score':87,'note':'工程化大肠杆菌OMV增强NK细胞杀伤，需区分工程化效果与天然EV效果。'},
   {'doi':'10.1186/s12943-026-02842-z','title':'Tumor-derived EVs orchestrate pro-inflammatory fibroblast reprogramming through TLR4 in KRAS/LKB1-mutated non-small cell lung cancer','journal':'Molecular Cancer','online':'2026-11-23','module':'C','score':83,'note':'宿主肿瘤EV→FN-EDA/TLR4→炎症型CAF；并非细菌EV。'},
   {'doi':'10.1038/s41598-026-80914-2','title':'Distinct gut and lung microbiota profiles in a naturally occurring equine model of asthma','journal':'Scientific Reports','online':'2026-11-22','module':'C','score':80,'note':'12匹马的哮喘配对粪便/BALF菌群研究；横断面不能确认因果。'}
  ],
  'historical':['2026-11-20首次发表的MitoQ/PM2.5 COPD相邻机制研究已登记；评分较低。'],
  'audit':{'A':{'status':'partial','note':'找回HXS但首次报道时DOI未核，后续已补齐'},'B':{'status':'done','note':'确认1篇工程化OMV新机制研究'},'C':{'status':'done','note':'确认肠肺轴及肺癌EV相邻研究'},'D':{'status':'partial','note':'AI多轨检索覆盖仍不充分'},'E':{'status':'partial','note':'共病机制检索覆盖不充分'}},
  'quality_note':'4篇新增已写入并回读；本期非全部模块完整验收。'
 }
]

meta={
 'project':'Gut–Lung Literature Radar',
 'snapshot_date':'2026-11-29',
 'index_last_seen':max((x['first_seen'] for x in articles),default=''),
 'source':'Google Sheets 主历史去重索引',
 'spreadsheet_url':'https://docs.google.com/spreadsheets/d/1944pMv3qR-sel8DKFbLN9Tkkit-ddvUA0s7BFGzmD4U/edit',
 'quality':'本网站为数据快照和已记录日报的展示界面，不执行实时文献检索，也不表示每日任务已经完成质量验收。',
 'article_count':len(articles),
 'modules':{
  'A':{'title':'AKK 肿瘤机制','subtitle':'天然/工程化EV、功能蛋白、整菌与ICI', 'queries':['Akkermansia extracellular vesicles','Akkermansia protein cancer','Akkermansia PD-1 macrophage']},
  'B':{'title':'其他细菌 EV','subtitle':'抗肿瘤、免疫、制备与跨器官机制', 'queries':['bacterial extracellular vesicles cancer immunotherapy','probiotic extracellular vesicles inflammation','bacterial OMV isolation production']},
  'C':{'title':'肠肺轴与微生物组','subtitle':'肺癌、COPD、哮喘、肺结节', 'queries':['gut lung axis microbiome lung cancer','airway microbiome immunotherapy','BALF metagenomics respiratory']},
  'D':{'title':'呼吸 AI 与 mNGS','subtitle':'多模态、外部验证、临床终点', 'queries':['COPD asthma AI machine learning','pulmonary nodules multimodal AI validation','BALF mNGS machine learning infection']},
  'E':{'title':'共病及网络机制','subtitle':'COPD—肺癌、代谢与炎症网络', 'queries':['COPD lung cancer shared mechanisms','asthma COPD cardiometabolic comorbidity']}
 },
 'scoring':[{'name':'研究匹配','max':35},{'name':'证据质量','max':25},{'name':'来源可靠性','max':15},{'name':'创新性','max':10},{'name':'可实践性','max':10},{'name':'作者/机构','max':5}]
}

public={'meta':meta,'articles':articles,'reports':reports}
( ROOT/'data'/'snapshot.json').write_text(json.dumps(public,ensure_ascii=False,indent=2),encoding='utf-8')
( ROOT/'assets'/'data.js').write_text('window.GUTLUNG_DATA = '+json.dumps(public,ensure_ascii=False,separators=(',',':')).replace('</','<\\/')+';\n',encoding='utf-8')
print(f'Created read-only snapshot: {len(articles)} articles, {len(reports)} archived report summaries')
