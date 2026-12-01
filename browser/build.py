#!/usr/bin/env python3
"""Embed the release claim and GMW proof in a network-independent web page."""
import argparse
import base64
import json
import math
from pathlib import Path

HERE=Path(__file__).resolve().parent
ROOT=HERE.parent


def layout(graph):
    # A deterministic force layout of the complete *public* graph; the
    # positions never depend on the certificate or any private coloring.
    n=graph['n']; coords=[[math.cos(2*math.pi*i/n),math.sin(2*math.pi*i/n)] for i in range(n)]
    k=1.15/math.sqrt(n)
    for i in range(350):
        shifts=[[0.0,0.0] for _ in range(n)]
        def add(u,v,scale):
            for j in (0,1):
                diff=(coords[u][j]-coords[v][j])*scale
                shifts[u][j]+=diff;shifts[v][j]-=diff
        for u in range(n):
            for v in range(u):
                dist=max(math.dist(coords[u],coords[v]),1e-4)
                add(u,v,k*k/dist**2)
        for u,v in graph['edges']:
            add(u,v,-math.dist(coords[u],coords[v])/k)
        temp=0.08*(350-i)/350
        for xy, d in zip(coords,shifts):
            damp=min(1,temp/max(math.hypot(*d),1e-6))
            for j in (0,1):xy[j]+=d[j]*damp
    mins=list(map(min,zip(*coords)));maxes=list(map(max,zip(*coords)))
    return [[round(23+(coords[i][j]-mins[j])/(maxes[j]-mins[j])*size,1) for j,size in enumerate((434,284))] for i in range(n)]


def build(output,claim_file,proof_file,pin_file):
    claim=json.loads(claim_file.read_text());payload=base64.b64encode(proof_file.read_bytes()).decode('ascii')
    bundle={'claim':claim,'pin':pin_file.read_text().strip(),'proof':payload,'points':layout(claim['graph'])}
    safe=json.dumps(bundle,separators=(',',':')).replace('<','\\u003c')
    page=(HERE/'template.html').read_text().replace('@@DATA@@',safe).replace('@@VERIFIER@@',(HERE/'verify.js').read_text()).replace('@@APP@@',(HERE/'app.js').read_text())
    output.write_text(page);print(f'{len(page.encode()):,} bytes: {output}')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('output',nargs='?',type=Path,default=ROOT/'index.html')
    p.add_argument('--claim',type=Path,default=ROOT/'example'/'claim.json');p.add_argument('--proof',type=Path,default=ROOT/'example'/'rh.gmw');p.add_argument('--pin',type=Path,default=ROOT/'independent'/'release-statement.sha256')
    a=p.parse_args();build(a.output,a.claim,a.proof,a.pin)
