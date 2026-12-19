import csv,sys,pathlib,app
def evaluate(path):
 rows=app.preprocess(app.upload({'name':path.name,'hex':path.read_bytes().hex()})['rows'])['rows']
 modes=['semantic','attribute','ontology']
 stats={m:[] for m in modes}
 with open(pathlib.Path(__file__).resolve().parent/'results.tsv','w',encoding='utf-8-sig',newline='') as f:
  w=csv.writer(f,delimiter='\t');w.writerow(['row','gt']+modes)
  for row in rows:
   gt=row.pop('gtCode').strip()
   if not gt:continue
   out=[]
   for m in modes:
    codes=[r['code'] for r in app.match(dict(row,mode=m,backend='local'))['results']]
    stats[m].append(codes.index(gt)+1 if gt in codes else 0)
    out.append(','.join(codes))
   w.writerow([row['idx'],gt]+out)
 for m, v in stats.items():
  n = len(v)
  if not n:
   print(f'{m}: 평가할 정답 EDI_NO 없음')
   continue
  hit1 = v.count(1) / n
  hit3 = (n - v.count(0)) / n
  mrr3 = sum(1 / rank for rank in v if rank) / n
  print(f'{m}: N={n}, Hit@1={hit1:.2%}, Hit@3={hit3:.2%}, MRR@3={mrr3:.4f}')
if __name__=='__main__':
 base = pathlib.Path(__file__).resolve().parent
 path = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else base/'병원 테스트 데이터_260630_w.GT.xlsx'
 if not path.is_absolute() and not path.exists():
  path = base / path
 if not path.exists():
  raise SystemExit(f'평가 입력 파일을 찾을 수 없음: {path}')
 evaluate(path)
