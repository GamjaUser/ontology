from functools import lru_cache
import os
from pathlib import Path
from urllib.request import Request,urlopen
from urllib.parse import urlencode
from rdflib import Graph,URIRef,Literal
from vector_graph import OE,SKOS,RDF,DC,RAW,GraphVector
ROOT=Path(__file__).parent

def add_record(g,row):
 def node(props,fields):
  if not props or not props.get("uri"):return None
  u=URIRef(props["uri"])
  for key,value in props.items():
   pred=fields.get(key.split("__")[-1])
   if pred:
    for v in value if isinstance(value,list) else [value]:g.add((u,pred,Literal(v)))
  return u
 v=node(row["version"],dict(listingName=OE.listingName,rawSpecification=OE.rawSpecification,normalizedSpecification=OE.normalizedSpecification,ceilingAmountKRW=OE.ceilingAmountKRW))
 e=node(row["entry"],dict(hiraCode=OE.hiraCode))
 if not v or not e:raise ValueError("Neo4j n10s uri 필드 확인")
 g.add((v,RDF.type,OE.HIRAEntryVersion));g.add((v,OE.versionOf,e))
 r=node(row["record"],dict(sourceSheet=OE.sourceSheet,sourceRowNumber=OE.sourceRowNumber,rawSpecification=OE.rawSpecification,manufacturerRaw=RAW.manufacturerRaw,materialRaw=RAW.materialRaw,value=RDF.value))
 doc=node(row["document"],dict(title=DC.title))
 if r:g.add((v,OE.derivedFromRecord,r))
 if r and doc:g.add((r,DC.source,doc))
 prev=v
 for props in row['categories'] or []:
  c=node(props,dict(notation=SKOS.notation,prefLabel=SKOS.prefLabel,altLabel=SKOS.altLabel))
  if not c:break
  g.add((c,RDF.type,SKOS.Concept));g.add((prev,OE.hasHIRACategory if prev==v else SKOS.broader,c));prev=c

@lru_cache(maxsize=1)
def load(source):
 g=Graph()
 if source=='neo4j':
  from neo4j import GraphDatabase
  if not os.getenv('NEO4J_URI') or not os.getenv('NEO4J_PASSWORD'):raise ValueError('Neo4j 설정 확인 · URI / PASSWORD')
  with GraphDatabase.driver(os.environ['NEO4J_URI'],auth=(os.getenv('NEO4J_USER','neo4j'),os.environ['NEO4J_PASSWORD'])) as driver:
   with driver.session(database=os.getenv('NEO4J_DATABASE') or None) as session:
    for row in session.run((ROOT/'ontology.cypher').read_text('utf-8-sig')):add_record(g,row)
 else:
  if not os.getenv('FUSEKI_QUERY_URL'):raise ValueError('Fuseki 설정 확인 · FUSEKI_QUERY_URL')
  q=(ROOT/'ontology.rq').read_text('utf-8-sig')
  req=Request(os.environ['FUSEKI_QUERY_URL'],urlencode({'query':q}).encode(),{'Accept':'application/n-triples'})
  with urlopen(req,timeout=180) as response:g.parse(data=response.read(),format='nt')
 skos_addon=ROOT/'data'/'hira_skos.ttl'
 if skos_addon.exists():g.parse(skos_addon,format='turtle')
 engine=GraphVector(g)
 if not engine.rows or not engine.bycat:raise ValueError('HIRA 품목 또는 분류 없음 · URI / 그래프 확인')
 return engine
