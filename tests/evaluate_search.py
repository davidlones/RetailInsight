"""Re-rank the 66 original Ask labels using only the research component."""
from unittest.mock import patch
import json,statistics,time,math
from pathlib import Path
from retail_insight.discovery import corpus
from sol_search.core import Engine

def measure(e):
 rows=[]
 for part in ['quality','holdout']:
    for x in json.loads(Path('evidence',part+'.json').read_bytes()):
        start=time.perf_counter()
        detail=e.search(x['question'],limit=5)
        hits=detail['items'];ids=[r['id'] for r in hits]
        rank=ids.index(x['expected'])+1 if x['expected'] in ids else 0
        rows.append((rank,(time.perf_counter()-start)*1000,len({r['domain'] for r in hits}),x['expected'],ids[:1]))
 n=len(rows)
 latencies=sorted(v[1] for v in rows)
 return dict(n=n,hits=sum(x[0]>0 for x in rows),first=sum(x[0]==1 for x in rows),mrr5=round(sum(1/x[0] for x in rows if x[0])/n,4),ndcg5=round(sum(1/math.log2(1+x[0]) for x in rows if x[0])/n,4),p50_ms=round(statistics.median(latencies),2),p95_ms=round(latencies[math.ceil(n*.95)-1],2),domains_mean=round(statistics.mean(x[2] for x in rows),2),misses=[(x[3],x[4]) for x in rows if not x[0]])
if __name__=='__main__':
 # Pin only the search clock so expiring citations stay reproducible.
 clock = patch("sol_search.core.now", return_value="2026-12-30T12:00:00+00:00")
 clock.start()
 with Engine() as e:
    e.index(corpus())
    print(json.dumps(measure(e)))
