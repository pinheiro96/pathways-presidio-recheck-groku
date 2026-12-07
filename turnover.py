#!/usr/bin/env python3
"""Turnover and exposure of the outputs that held 90% / 98% of BTC value at block 965,000.
Step 1 (select): seeded uniform random sample of the 90% set and of the 90-98% band, from u965000.bin (same cut rule as recheck.py).
Step 2 (extract): ./extract_utxo utxo965000.dat ords.txt sample.tsv   (txid, vout, height, sats, script code, script)
Step 3 (query): mempool.space Esplora: /api/tx/<txid>/outspend/<vout> (spent since 965,000? at what height?) and, for hash-type scripts,
        /api/address/<addr> (has that address spent any output, i.e. is its key or script already public?).
Step 4 (analyze): proportions with Wilson 95% CIs, value-weighted ratios with bootstrap 95% CIs.
usage: turnover.py select | query | analyze"""
import sys, json, math, time, urllib.request, numpy as np
from concurrent.futures import ThreadPoolExecutor
from addr import script_to_addr
SEED=20261207; NA=1500; NB=1000; SNAP=965000
dt=np.dtype([('v','<u8'),('h','<u4'),('c','u1'),('f','u1'),('p','<u2'),('s','<u8')])
def select():
    r=np.fromfile('u965000.bin',dtype=dt); v=r['v']; tot=int(v.sum()); vs=np.sort(v)[::-1]; cs=np.cumsum(vs,dtype=np.uint64)
    def cut(f): k=int(np.searchsorted(cs,np.uint64(math.ceil(f*tot))))+1; return k,int(vs[k-1])
    (k90,v90),(k98,v98)=cut(.9),cut(.98); del cs,vs
    def mask(k,vmin):
        m=v>vmin; ties=np.flatnonzero(v==vmin)[:k-int(m.sum())]; m[ties]=True; return m
    m90=mask(k90,v90); m98=mask(k98,v98); rng=np.random.default_rng(SEED)
    A=np.sort(rng.choice(np.flatnonzero(m90),NA,replace=False)); B=np.sort(rng.choice(np.flatnonzero(m98&~m90),NB,replace=False))
    open('ords.txt','w').write('\n'.join(map(str,np.sort(np.concatenate([A,B]))))+'\n')
    json.dump({'A':A.tolist(),'B':B.tolist(),'k90':k90,'k98':k98,'v90':v90,'v98':v98,'btc90':int(v[m90].sum())/1e8,'btc98only':int(v[m98&~m90].sum())/1e8},open('turnover_sample.json','w'))
    print('selected',len(A),len(B),k90,k98)
def get(path):
    for i in range(8):
        try: return json.load(urllib.request.urlopen(urllib.request.Request('https://mempool.space/api/'+path,headers={'User-Agent':'groku-research/1.0'}),timeout=30))
        except Exception as e: time.sleep(2+3*i)
    return None
def query():
    S=json.load(open('turnover_sample.json')); sa=set(S['A'])
    try: res=json.load(open('turnover_raw.json'))
    except Exception: res={}
    rows=[l.rstrip('\n').split('\t') for l in open('sample.tsv')]
    tip=get('blocks/tip/height'); res['_tip']=tip; res['_queried_at']=time.strftime('%Y-%m-%dT%H:%M:%S%z')
    def one(x):
        o,txid,vout,h,sats,ns,sc=x
        if o in res: return
        os_=get(f'tx/{txid}/outspend/{vout}'); a=script_to_addr(None,int(ns),sc); ad=get('address/'+a) if a else None
        res[o]={'set':'A' if int(o) in sa else 'B','txid':txid,'vout':int(vout),'h':int(h),'v':int(sats),'ns':int(ns),'addr':a,'script':sc if a is None else None,
          'spent':None if os_ is None else bool(os_.get('spent')),'spend_h':(os_ or {}).get('status',{}).get('block_height') if os_ and os_.get('spent') else None,
          'addr_spent_txo':None if ad is None else ad['chain_stats']['spent_txo_count'],'addr_funded_txo':None if ad is None else ad['chain_stats']['funded_txo_count']}
    with ThreadPoolExecutor(4) as ex:
        for i,_ in enumerate(ex.map(one,rows)):
            if i%250==0: json.dump(res,open('turnover_raw.json','w')); print(i,len(rows),flush=True)
    json.dump(res,open('turnover_raw.json','w')); print('done tip',tip)
def wilson(k,n,z=1.96):
    p=k/n; d=1+z*z/n; c=(p+z*z/(2*n))/d; w=z*math.sqrt(p*(1-p)/n+z*z/(4*n*n))/d; return p,c-w,c+w
def analyze():
    R=json.load(open('turnover_raw.json')); S=json.load(open('turnover_sample.json')); tip=R['_tip']
    if '_ts' not in R:   # block timestamps (mempool.space) for the elapsed time
        R['_ts']={str(hh):get('block/'+urllib.request.urlopen('https://mempool.space/api/block-height/%d'%hh).read().decode())['timestamp'] for hh in (SNAP,tip)}
        json.dump(R,open('turnover_raw.json','w'))
    days=(R['_ts'][str(tip)]-R['_ts'][str(SNAP)])/86400
    out={'tip':tip,'snap':SNAP,'days_elapsed':days,'block_ts':R['_ts'],'queried_at':R['_queried_at']}
    rng=np.random.default_rng(1)
    for st,K,lab in (('A',S['k90'],'90% set'),('B',S['k98']-S['k90'],'90-98% band')):
        xs=[x for k,x in R.items() if not k.startswith('_') and x['set']==st and x['spent'] is not None]
        n=len(xs); sp=np.array([x['spent'] for x in xs]); v=np.array([x['v'] for x in xs],float); h=np.array([x['h'] for x in xs])
        age=(SNAP-h)/52560; p,lo,hi=wilson(int(sp.sum()),n)
        bs=[ (v[i]*sp[i]).sum()/v[i].sum() for i in (rng.integers(0,n,n) for _ in range(2000))]
        pv=(v*sp).sum()/v.sum()
        d={'n':n,'spent':int(sp.sum()),'p':p,'ci':[lo,hi],'pop_est':p*K,'pop_ci':[lo*K,hi*K],'value_p':pv,'value_ci':list(np.percentile(bs,[2.5,97.5])),'per_day':p*K/days}
        # by age at snapshot
        d['by_age']={}
        for a0,a1 in ((0,1),(1,3),(3,5),(5,10),(10,99)):
            mm=(age>=a0)&(age<a1)
            if mm.sum(): d['by_age'][f'{a0}-{a1}y']={'n':int(mm.sum()),'spent_p':float(sp[mm].mean()),'value_share':float(v[mm].sum()/v.sum())}
        # exposure of still-unspent outputs: structural (P2PK ns 2-5, P2TR/multisig script) or address that has spent before
        st_=lambda x: (2<=x['ns']<=5) or (x['addr'] or '').startswith('bc1p') or (x['script'] is not None)
        uns=[x for x in xs if not x['spent']]
        ex=[x for x in uns if st_(x) or (x['addr_spent_txo'] or 0)>0]; un=len(uns)
        pe,le,he=wilson(len(ex),un) if un else (0,0,0)
        dorm=[x for x in ex if (SNAP-x['h'])/52560>=5]
        d['unspent']={'n':un,'exposed':len(ex),'exposed_p':pe,'exposed_ci':[le,he],'exposed_value_share_of_unspent':sum(x['v'] for x in ex)/max(1,sum(x['v'] for x in uns)),
            'structural':sum(1 for x in uns if st_(x)),'exposed_and_dormant5y':len(dorm),'exposed_dormant5y_value_share_of_set':sum(x['v'] for x in dorm)/v.sum()}
        sh=np.array([x['spend_h'] for x in xs if x['spent'] and x['spend_h']])
        d['spend_h_quartiles']=np.percentile(sh,[0,25,50,75,100]).tolist() if len(sh) else []
        out[lab]=d
        print(f"\n== {lab} at {SNAP} (sample {n} of {K:,}), checked against tip {tip} ({days:.2f} days by block timestamps) ==")
        print(f"spent since {SNAP}: {sp.sum()}/{n} = {p*100:.1f}% (95% CI {lo*100:.1f}-{hi*100:.1f}%) -> ~{p*K:,.0f} outputs ({lo*K:,.0f}-{hi*K:,.0f}), ~{p*K/days:,.0f}/day with no migration lane")
        print(f"value-weighted: {pv*100:.1f}% of the set's BTC moved (bootstrap 95% CI {d['value_ci'][0]*100:.1f}-{d['value_ci'][1]*100:.1f}%)")
        for k_,b in d['by_age'].items(): print(f"   created {k_} before {SNAP}: n={b['n']}, {b['spent_p']*100:.1f}% spent since, {b['value_share']*100:.1f}% of sample value")
        u_=d['unspent']; print(f"still unspent: {un}; keys already public (script type or address spent before): {len(ex)} = {pe*100:.1f}% (CI {le*100:.1f}-{he*100:.1f}%), {u_['exposed_value_share_of_unspent']*100:.1f}% of unspent value; structural {u_['structural']}")
        print(f"exposed AND untouched >=5 years at {SNAP}: {len(dorm)} sample outputs, {u_['exposed_dormant5y_value_share_of_set']*100:.1f}% of the set's sampled BTC")
        print("spend heights (min/q1/median/q3/max):",d['spend_h_quartiles'])
    json.dump(out,open('turnover_results.json','w'),indent=1,default=float)
if __name__=='__main__': {'select':select,'query':query,'analyze':analyze}[sys.argv[1]]()
