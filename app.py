import csv
import io
import json
import os
import re
import unicodedata
from functools import lru_cache
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.request import Request, urlopen
from urllib.parse import urlencode

ROOT = Path(__file__).parent
FIELDS = {
    "unit": ["unit","단위","출고단위"],
    "hospitalCode": ["hospitalCode", "병원품목코드", "병원코드", "병원 품목코드"],
    "category": ["category","분류명","병원 분류명","HIRA 분류코드", "분류군", "분류"],
    "rawName": ["rawName", "name", "품목명", "제품명", "재료명"],
    "maker": ["maker", "제조사", "제조업체"],
    "importer": ["importer", "수입처", "수입업체"],
    "price": ["price", "상한가", "상한가(원)"],
    "gtCode": ["gtCode", "정답수가코드", "정답 수가코드", "HIRA Code", "보험수가코드"],
    "spec": ["spec", "규격"],
    "material": ["material", "재질"],
}

def normal(s):
    return re.sub(r"\s+", " ", unicodedata.normalize("NFKC", str(s or ""))).strip()

def clean_name(s):
    s = normal(s)
    # Only remove isolated administrative tokens; preserve model, gauge, size and punctuation.
    return normal(re.sub(r"(?<!\S)(?:급여|비급여|보험|수술실|EA)(?!\S)", " ", s, flags=re.I))

@lru_cache(maxsize=1)
def local_graph():
    from rdflib import Graph
    graph = Graph()
    combined = ROOT / "data" / "hira.ttl"
    if combined.exists():
        graph.parse(combined,format="turtle")
        skos_addon = ROOT / "data" / "hira_skos.ttl"
        if skos_addon.exists():
            graph.parse(skos_addon,format="turtle")
        return graph
    for filename in ("hira_abox_core_aligned.ttl","hira_abox_metadata_addon.ttl","hira_ranking_source_fields.ttl"):
        path = ROOT / "data" / filename
        if not path.exists():
            path = ROOT.parent / filename
        graph.parse(path,format="turtle")
    return graph

def upload(data):
    raw = bytes.fromhex(data["hex"])
    if len(raw) > 10_000_000:
        raise ValueError("File too large")
    if data["name"].lower().endswith(".xlsx"):
        from xlsx_input import read_rows
        table = iter(read_rows(raw))
        headers = next(table, ())
        first = next(table, ())
        if "PRODCODE" in first and "EDI_NO" in first:
            headers = first
        else:
            from itertools import chain
            table = chain([first],table)
        records = (dict(zip(headers, row)) for row in table)
    elif data["name"].lower().endswith(".csv"):
        try:
            content = raw.decode("utf-8-sig")
        except UnicodeDecodeError:
            content = raw.decode("cp949")
        records = csv.DictReader(io.StringIO(content))
    else:
        raise ValueError("Only CSV and XLSX are supported")
    rows = []
    for record in records:
        if not any(v is not None and str(v).strip() for v in record.values()):
            continue
        normalized = {normal(k).casefold(): v for k,v in record.items()}
        for key, source in {"hospitalCode":"PRODCODE","rawName":"PRODNAME","maker":"MAKER_NAME","importer":"SUPPLIERNAME","price":"PROD_MAXPRICE","gtCode":"EDI_NO","category":"ACCOUNT_NAME3","spec":"INS_CLAM_SPEC","unit":"ORDER_UNIT"}.items():
            if source.casefold() in normalized:
                normalized[key.casefold()] = normalized[source.casefold()]
        if not normalized.get("spec"): normalized["spec"]=normalized.get("prodstd") or normalized.get("규격") or normalized.get("specification","")
        row = {}
        for key, aliases in FIELDS.items():
            value = next((normalized[a.casefold()] for a in aliases if a.casefold() in normalized), "")
            row[key] = "" if value is None else str(value)
        if not row["rawName"].strip():
            raise ValueError(f"Row {len(rows)+2}: missing item name; check headers")
        row.update(idx=len(rows)+1, cleanedName="", preprocessed=False)
        rows.append(row)
        if len(rows) > 5000:
            raise ValueError("Maximum 5000 rows")
    if not rows:
        raise ValueError("No records")
    return {"rows": rows}

def preprocess(rows):
    # Conservative normalization, preserve specifications and original text.
    return {"rows": [{**r, "cleanedName": clean_name(r["rawName"]), "preprocessed": True} for r in rows]}

@lru_cache(maxsize=1)
def vector_engine():
    """Load the trusted, pre-generated compact HIRA index for Render Free.

    Rebuilding the large RDF graph at runtime requires too much RAM for the
    Free instance. This file was generated offline from the provided RDF.
    Never load untrusted or user-uploaded pickle files.
    """
    from vector_graph import GraphVector
    index_path = ROOT / "data" / "hira_index.pkl.gz"
    if index_path.is_file():
        import gzip
        import pickle
        with gzip.open(index_path, "rb") as f:
            engine = pickle.load(f)
        if not isinstance(engine, GraphVector) or not engine.rows:
            raise RuntimeError("Invalid packaged HIRA index")
        return engine
    return GraphVector(local_graph())

def match(data):
    mode = data.get("mode", "ontology")
    if mode not in ("ontology", "semantic", "attribute"):
        raise ValueError("Invalid mode")
    item = {k: normal(data.get(k)) for k in FIELDS if k != "gtCode"}
    item["name"] = clean_name(data.get("cleanedName") or data.get("rawName"))
    if not item["name"]:
        raise ValueError("Item name is required")
    source = os.getenv("HIRA_SOURCE","local").lower()
    if source not in ("local","neo4j","fuseki"):raise ValueError("Invalid source")
    if source=="local": engine=vector_engine()
    else:
        from remote import load
        engine=load(source)
    used={"local":"Local RDF","neo4j":"Neo4j / Cypher","fuseki":"Fuseki / SPARQL"}[source]
    return {"results":engine.match(item,mode),"backend":used,"count":len(engine.rows)}

class Handler(BaseHTTPRequestHandler):
    def send(self, status, body, mime="application/json; charset=utf-8"):
        if not isinstance(body, bytes):
            body = json.dumps(body, ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header("Content-Type",mime)
        self.send_header("Content-Length",str(len(body)))
        self.end_headers()
        self.wfile.write(body)
    def do_GET(self):
        if self.path in ("/","/app.js"):
            name = "index.html" if self.path == "/" else "app.js"
            self.send(200,(ROOT/name).read_bytes(),"text/html; charset=utf-8" if name.endswith("html") else "application/javascript; charset=utf-8")
        elif self.path == "/health":
            self.send(200, {"status": "ok"})
        elif self.path == "/api/status":
            source = os.getenv("HIRA_SOURCE","local").lower()
            self.send(200, {"source":source, **dict.fromkeys(("semantic","attribute","ontology"), True)})
        else:
            self.send(404,{"error":"Not found"})
    def do_POST(self):
        try:
            length=int(self.headers.get("Content-Length",0))
            if not 0 < length <= 22_000_000:
                raise ValueError("Invalid request size")
            data=json.loads(self.rfile.read(length))
            actions={"/api/upload":upload,"/api/preprocess":lambda d: preprocess(d["rows"]),"/api/search":match}
            if self.path not in actions:
                self.send(404,{"error":"Not found"})
                return
            self.send(200,actions[self.path](data))
        except (ValueError, KeyError, TypeError) as exc:
            self.send(400,{"error":str(exc)})
        except Exception as exc:
            self.send(503,{"error":str(exc)})

if __name__ == "__main__":
    port = int(os.getenv("PORT", "8000"))
    # Render must listen on all interfaces and its assigned PORT.
    host = os.getenv("HOST") or ("0.0.0.0" if os.getenv("PORT") or os.getenv("RENDER") else "127.0.0.1")
    print(f"HIRA web server listening on {host}:{port}", flush=True)
    ThreadingHTTPServer((host, port), Handler).serve_forever()
