import math,re,unicodedata,json
from pathlib import Path
from collections import Counter,defaultdict
from functools import lru_cache
from rdflib import Namespace,RDF
OE=Namespace("http://www.sejong.ac.kr/ontology/OC#")
RAW=Namespace("https://example.org/hira/ontology#")
DC=Namespace("http://purl.org/dc/terms/")
SKOS=Namespace("http://www.w3.org/2004/02/skos/core#")
def norm(s):
 return ' '.join(unicodedata.normalize('NFKC',str(s or '')).casefold().split())
def compact(s):
 return ''.join(c for c in norm(s) if c.isalnum())
def features(s):
 s=' '+norm(s)+' '
 return Counter(s[i:i+n] for n in (2,3,4) for i in range(len(s)-n+1))
def number(s):
 try:return float(str(s).replace(',',''))
 except:return None
def specnorm(s):
 s=norm(s).replace('×','x')
 s=re.sub(r'(?<!\d)(\d+)[-/]0(?!\d)',r'\1/0',s)
 return re.sub(r'\s+','',s)
def parse_suture_spec(s,allow_bare=False):
 t=norm(s)
 if not t:return None
 needle='non' if re.search(r'non[\s\-]*needle|무침',t) else 'double' if re.search(r'double[\s\-]*nee?d+le|양침',t) else 'single'
 rng=re.search(r'(?<!\d)(\d+)[/.-]0\s*[-~]\s*(\d+)[/.-]0(?!\d)',t)
 if rng:return (int(rng[1]),int(rng[2]),needle)
 single=re.search(r'(?<!\d)(\d+)[/.-]0(?!\d)',t)
 if single:
  n=int(single[1]);return (n,n,needle)
 if allow_bare:
  br=re.match(r'^\s*(\d+)\s*[-~]\s*(\d+)\b',t)
  if br:return (-int(br[2]),-int(br[1]),needle)
  bs=re.match(r'^\s*(\d+)\b',t)
  if bs:
   n=int(bs[1]);return (-n,-n,needle)
 return None
class GraphVector:
 def __init__(self,g):
  unit_file=Path(__file__).parent/"data"/"source_units.json"
  units=json.loads(unit_file.read_text(encoding="utf-8")) if unit_file.exists() else {}
  self.rows=[];self.post=defaultdict(list);df=Counter();self.labels=defaultdict(set);self.area_categories=[]
  self.gauges=defaultdict(list);self.maker_concepts={};self.family_terms={};self.family_children=defaultdict(list);self.family_labels={}
  org_scheme=OE.OrganizationScheme
  for c in g.subjects(RDF.type,SKOS.Concept):
   if (c,SKOS.inScheme,org_scheme) in g:
    for label in list(g.objects(c,SKOS.prefLabel))+list(g.objects(c,SKOS.altLabel)):
     key=compact(label)
     if key:self.maker_concepts[key]=str(c)
    continue
   code=g.value(c,SKOS.notation)
   if not code:continue
   code_s=str(code)
   pref=str(g.value(c,SKOS.prefLabel) or '')
   children=list(g.subjects(SKOS.broader,c))
   if children and any(g.value(ch,SKOS.notation) for ch in children):
    self.family_labels[code_s]=pref or code_s
    for label in list(g.objects(c,SKOS.prefLabel))+list(g.objects(c,SKOS.altLabel)):
     p=norm(str(label))
     if len(p)>=3:self.family_terms[p]=code_s
    for ch in children:
     ch_code=g.value(ch,SKOS.notation);ch_pref=unicodedata.normalize("NFKC",str(g.value(ch,SKOS.prefLabel) or ''))
     if not ch_code:continue
     nd='non' if 'NON NEEDLE' in ch_pref.upper() else 'double' if 'DOUBLE NEEDLE' in ch_pref.upper() else 'single'
     iv=re.search(r'\((\d+)/0\s*[-~]\s*(\d+)/0',ch_pref)
     bi=re.search(r'\((\d+)\s*[-~]\s*(\d+)\s*[,)]',ch_pref)
     if iv:self.family_children[code_s].append((nd,int(iv[1]),int(iv[2]),str(ch_code)))
     elif bi:self.family_children[code_s].append((nd,-int(bi[2]),-int(bi[1]),str(ch_code)))
     elif nd=='non':self.family_children[code_s].append((nd,0,99,str(ch_code)))
   for label in list(g.objects(c,SKOS.prefLabel))+list(g.objects(c,SKOS.altLabel)):
    full=unicodedata.normalize("NFKC",str(label))
    if "필름 드레싱류" in full and "항균성분" not in full:
     lower=re.search(r"(\d+)cm2\s*초과",full)
     upper=re.search(r"(\d+)cm2\s*이하",full)
     if lower or upper:self.area_categories.append((code_s,float(lower[1]) if lower else 0,float(upper[1]) if upper else float("inf")))
    phrase=norm(re.split(r"[(\[]",str(label))[0]).strip()
    interval=re.search(r'\((\d+)/0\s*[-~]\s*(\d+)/0\)',full)
    if interval and len(phrase)>=4:
     self.gauges[phrase].append((int(interval[1]),int(interval[2]),code_s))
    if len(phrase)>=4:self.labels[phrase].add(code_s)
  for v in g.subjects(RDF.type,OE.HIRAEntryVersion):
   e=g.value(v,OE.versionOf); code=g.value(e,OE.hiraCode) if e else None
   name=g.value(v,OE.listingName)
   if not code or not name:continue
   r=g.value(v,OE.derivedFromRecord); c=g.value(v,OE.hasHIRACategory)
   cat=set();path=[]
   if c:
    for a in g.transitive_objects(c,SKOS.broader):
     x=g.value(a,SKOS.notation)
     if x:
      cat.add(str(x));path.append({"code":str(x),"label":str(g.value(a,SKOS.prefLabel) or "")})
   rec_json={}
   if r:
    raw_val=g.value(r,RDF.value)
    if raw_val:
     try:rec_json=json.loads(str(raw_val))
     except Exception:rec_json={}
   maker=str((g.value(r,RAW.manufacturerRaw) if r else None) or rec_json.get("제조회사") or rec_json.get("제조·수입업소") or '')
   material=str((g.value(r,RAW.materialRaw) if r else None) or rec_json.get("재질") or '')
   spec=str(g.value(v,OE.rawSpecification) or (g.value(r,OE.rawSpecification) if r else None) or g.value(v,OE.normalizedSpecification) or rec_json.get("규격") or '')
   price=number(g.value(v,OE.ceilingAmountKRW))
   doc=g.value(r,DC.source) if r else None
   source=dict(file=str(g.value(doc,DC.title) or doc or '') if doc else '',sheet=str(g.value(r,OE.sourceSheet) or '') if r else '',row=str(g.value(r,OE.sourceRowNumber) or '') if r else '')
   unit_record=units.get(source["row"],{});unit=unit_record.get("unit","") if unit_record.get("code")==str(code) else ""
   if not unit:unit=str(rec_json.get("단위") or "")
   row=dict(unit=unit,path=path,source=source,code=str(code),name=str(name),spec=spec,maker=maker,material=material,price=price,categories=cat,version=str(v))
   self.rows.append(row);df.update(features(name).keys())
  self.bycat=defaultdict(set)
  for i,r in enumerate(self.rows):
   for c in r['categories']: self.bycat[c].add(i)
  self.idf={k:math.log((len(self.rows)+1)/(v+1))+1 for k,v in df.items()}
  for i,r in enumerate(self.rows):
   for k,w in self.vector(r['name']).items():self.post[k].append((i,w))
 def vector(self,text):
  v={k:(1+math.log(c))*self.idf[k] for k,c in features(text).items() if k in self.idf}
  n=math.sqrt(sum(x*x for x in v.values()))
  return {k:x/n for k,x in v.items()} if n else {}
 def retrieve(self,item,k=100):
  scores=defaultdict(float)
  for term,w in self.vector(item['name']).items():
   postings=self.post.get(term,())
   # A deploy snapshot stores each posting list as arrays (indices, weights),
   # while a newly generated local index uses the original list-of-tuples.
   hits=zip(*postings) if isinstance(postings,tuple) else postings
   for i,d in hits: scores[i]+=w*d
  return sorted(scores.items(),key=lambda p:(-p[1],self.rows[p[0]]['code']))[:k]
 def infer(self,item):
  cat=norm(item.get('category',''))
  if cat in self.bycat:return {cat},'HIRA '+cat
  text=norm(item['name']+' '+cat)
  if re.search(r'\b(tegaderm|film dressing|film plaster)\b|상처보호용\s*필름\s*플라스터|필름\s*드레싱류',text) and not re.search(r'antimicrobial|chlorhexidine|\bchg\b|항균',text):
   d=dimensions(item['name']) or dimensions(item.get('spec',''))
   if d:
    area=round(d[0]*d[1],5)
    codes={c for c,lo,hi in self.area_categories if lo<area<=hi}
    if codes:return codes,f'필름 드레싱류 · {d[0]:g} × {d[1]:g} cm = {area:g} cm² → '+', '.join(sorted(codes))
  if cat in self.labels:return self.labels[cat],'SKOS · '+cat
  fam_hits=[p for p in self.family_terms if p in text and re.search(r'(?<!\w)'+re.escape(p)+r'(?!\w)',text)]
  if fam_hits:
   ft=max(fam_hits,key=lambda v:(len(v),v))
   fam_code=self.family_terms[ft]
   ss=parse_suture_spec(item.get('spec',''),allow_bare=True) or parse_suture_spec(item['name'])
   if ss and fam_code in self.family_children:
    lo,hi,nd=ss
    codes={c for c_nd,c_lo,c_hi,c in self.family_children[fam_code] if c_nd==nd and max(lo,c_lo)<=min(hi,c_hi)}
    if codes:
     gl=f'{lo}/0' if lo>0 else str(-lo)
     return codes,f'SKOS · {self.family_labels.get(fam_code,ft)} {gl} ({nd}) → '+', '.join(sorted(codes))
  terms=[p for p in self.labels if p in text and re.search(r'(?<!\w)'+re.escape(p)+r'(?!\w)',text)]
  if terms:
   t=max(terms,key=lambda v:(len(v),v))
   gauge=re.search(r'(?<![\d.])(\d+)[/-]0(?!\d)',norm(item.get('spec',''))+' '+text)
   if gauge and t in self.gauges and re.search(r'\bsingle needle\b|단침',text):
    n=int(gauge[1])
    codes={c for a,b,c in self.gauges[t] if a<=n<=b}
    if codes:return codes,f'SKOS · {t} {n}/0 → '+', '.join(sorted(codes))
   if gauge and t in self.gauges:return set(),'SKOS · '+t+' · 바늘 유형 미확인'
   if len(self.labels[t])==1:return self.labels[t],'SKOS · '+t
  return set(),''
 def match(self,item,mode,k=100):
  hits=dict(self.retrieve(item,k))
  cats,reason=self.infer(item) if mode=='ontology' else (set(),'')
  if cats:
   q=self.vector(item['name'])
   for c in cats:
    for i in self.bycat.get(c,()):
     if i not in hits:
      hits[i]=sum(q.get(t,0)*w for t,w in self.vector(self.rows[i]['name']).items())
  spec=item.get('spec','')
  d=dimensions(item['name']) or dimensions(spec)
  if d:spec='%gCM × %gCM'%d
  in_suture=(parse_suture_spec(spec,allow_bare=True) or parse_suture_spec(item['name'])) if (mode=='ontology' and not d) else None
  def assess(i):
   r=self.rows[i]; vals={}
   for key in ['maker','spec','material','unit','price']:
    a=spec if key=='spec' else item.get(key,'')
    b=r[key]
    fn=specnorm if key=='spec' else number if key=='price' else compact
    x,y=fn(a),fn(b)
    known=x not in ('',None) and y not in ('',None)
    ok=known and (x==y or (key in ('maker','material') and min(len(x),len(y))>=2 and (x in y or y in x)))
    if mode=='ontology' and key=='maker' and known and not ok:
     ma,mb=self.maker_concepts.get(x),self.maker_concepts.get(y)
     if ma and ma==mb:ok=True
    if key=='spec' and d:
     other=dimensions(b)
     ok=other==d
     known=bool(other)
    elif mode=='ontology' and key=='spec' and in_suture:
     ref_suture=parse_suture_spec(b,allow_bare=True)
     if ref_suture:
      known=True
      ok=(in_suture[2]==ref_suture[2] and max(in_suture[0],ref_suture[0])<=min(in_suture[1],ref_suture[1]))
    vals[key]=dict(input=a,reference=b,status='unknown' if not known else 'match' if ok else 'different')
   vals['category']=dict(input=reason,reference=', '.join(sorted(r['categories'])),status='unknown' if not cats or not r['categories'] else 'match' if cats & r['categories'] else 'different')
   weights={} if mode=='semantic' else dict(spec=25,maker=15,material=10)
   if mode=='ontology':weights['category']=20
   active={k:v for k,v in weights.items() if vals[k]['input'] and (k!='category' or cats)}
   score=(50*hits[i]+sum(v*{'match':1,'unknown':0,'different':-0.35}[vals[k]['status']] for k,v in active.items()))/(50+sum(active.values()))
   return score,vals,active
  ranked=[]
  for i in hits:
   score,vals,active=assess(i)
   ranked.append((-score,self.rows[i]['code'],self.rows[i]['version'],i,vals,active))
  result=[];seen=set()
  for neg,code,_,i,vals,active in sorted(ranked):
   if code in seen:continue
   seen.add(code);r=self.rows[i]
   evidence='품명 '+format(hits[i],'.3f')+' · 순위 점수 '+format(-neg,'.3f')
   if reason:evidence+=' · '+reason
   result.append(dict(code=code,name=r['name'],score=round(-neg,5),evidence=evidence,comparison=vals,category_path=r['path'],source=r['source']))
   if len(result)==3:break
  return result

@lru_cache(maxsize=50000)
def dimensions(s):
 m=re.search(r'(?<![\d.])(\d+(?:\.\d+)?)\s*(cm|mm)?\s*[x×*]\s*(\d+(?:\.\d+)?)\s*(cm|mm)\b',norm(s))
 if not m:return None
 a,u,b,v=m.groups()
 return tuple(sorted([float(a)/(10 if (u or v)=='mm' else 1),float(b)/(10 if v=='mm' else 1)]))
