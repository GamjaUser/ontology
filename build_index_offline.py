"""Offline-only, trusted-data index builder. Not used during Render deploy.

Copy original data/hira.ttl, data/hira_skos.ttl and data/source_units.json
from the supplied local archive into ./data/, then run:
    python build_index_offline.py
Recommit data/hira_index.pkl.gz after rebuilding.
"""
import gzip
import pickle
from array import array
from pathlib import Path
from rdflib import Graph
from vector_graph import GraphVector
ROOT = Path(__file__).resolve().parent
if not (ROOT/'data/hira.ttl').is_file():
    raise SystemExit('Missing original data/hira.ttl; copy it from the local archive')
g = Graph()
g.parse(ROOT/'data/hira.ttl',format='turtle')
if (ROOT/'data/hira_skos.ttl').exists():
    g.parse(ROOT/'data/hira_skos.ttl',format='turtle')
e = GraphVector(g)
for term in list(e.post):
    old = e.post.pop(term)
    e.post[term] = (array('I',(i for i,_ in old)),array('d',(w for _,w in old)))
out=ROOT/'data/hira_index.pkl.gz'
with gzip.open(out,'wb',compresslevel=6) as f:
    pickle.dump(e,f,protocol=5)
print('HIRA index ready:',len(e.rows),'rows',out.stat().st_size,'bytes')
