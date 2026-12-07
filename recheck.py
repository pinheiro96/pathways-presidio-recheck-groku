#!/usr/bin/env python3
"""Re-run of Presidio's '90% of BTC value in ~4 days' estimate on a full UTXO dump (Bitcoin Core dumptxoutset).
usage: recheck.py tip.bin TIP_HEIGHT [old.bin OLD_HEIGHT] [exposure_sample.json]  -> results.json + stdout
tip.bin is produced by parse_utxo.c (24-byte records). Everything below is deterministic given the .bin files."""
import sys, json, math, numpy as np
tip_bin, T = sys.argv[1], int(sys.argv[2])
old_bin = sys.argv[3] if len(sys.argv) > 4 else None; OLD = int(sys.argv[4]) if len(sys.argv) > 4 else None
expo_file = sys.argv[5] if len(sys.argv) > 5 else None
dt = np.dtype([('v','<u8'),('h','<u4'),('c','u1'),('f','u1'),('p','<u2'),('s','<u8')])
CLS = ['p2pkh','p2sh','p2pk','p2wpkh','p2wsh','p2tr','p2mr','p2a','bare-multisig','op_return','witness-other','other']
# ---- Presidio's inputs (Table 1 / Table 3 of the report) ----
PRES_W = {'p2pkh':592,'p2wpkh':272,'p2sh':560,'p2pk':460,'p2wsh':420}
PRES_SH = {'p2pkh':32.87,'p2wpkh':31.02,'p2sh':21.25,'p2pk':8.70,'p2wsh':5.64}
FIXED = 214               # 212 (+2 segwit marker/flag): version16+incount4+outcount4+locktime16+ one 43-byte output 172 (+2)
CAP = 3_999_100; BPD = 144
# input weights for classes Presidio does not list (assumptions, WU): P2TR key-path 41*4+66=230; bare multisig 2-of-3 ~752; others as P2WSH
W = {0:592,1:560,2:460,3:272,4:420,5:230,6:230,7:165,8:752,9:0,10:420,11:420}
out = {}
def P(*a):
    print(*a, flush=True)
P("== 0. Reproduce Presidio's arithmetic ==")
blend = sum(PRES_SH[k]*PRES_W[k] for k in PRES_W)/sum(PRES_SH.values())
tx = blend + FIXED
P(f"value-weighted input = {blend:.1f} WU (their ~464); + {FIXED} fixed = {tx:.1f} WU (their ~678); tx/block = {CAP/678:.1f} (their ~5,898)")
for n_, lab in ((956830,'90%'),(5267653,'97.75%')):
    P(f"  {n_:>9,} outputs ({lab}): {n_*678/CAP/BPD:.2f} d at 100%, {n_*678/CAP/BPD*4:.2f} d at 25%")
out['presidio']={'blend':blend,'tx_wu':tx}
P("\n== 1. Load dump ==")
r = np.fromfile(tip_bin, dtype=dt); N = len(r)
v = r['v']; c = r['c']; h = r['h']
tot = int(v.sum())
P(f"dump tip.bin: {N:,} outputs, {tot/1e8:,.4f} BTC, height {T}")
def issued(height):  # sum of subsidies for blocks 1..height (genesis coinbase is unspendable and not in the UTXO set)
    s=0; sub=50*10**8; hh=0
    while hh<height:
        e=min(height,(hh//210000+1)*210000); s+=(e-hh)*(sub>>(hh//210000)); hh=e
    return s - 50*10**8
iss = issued(T)
P(f"issued subsidy through {T} (excl. genesis) = {iss/1e8:,.4f} BTC; dump holds {tot/1e8:,.4f} BTC -> {(iss-tot)/1e8:,.4f} BTC of provably-unclaimed/unspendable difference ({(iss-tot)/iss*100:.4f}% of issuance)")
out['height']=T; out['n_outputs']=N; out['total_btc']=tot/1e8; out['issued_btc']=iss/1e8
for k in range(12):
    m = c==k
    if m.any(): P(f"  class {CLS[k]:<14} {int(m.sum()):>12,} outputs {int(v[m].sum())/1e8:>14,.2f} BTC")
vs = np.sort(v)[::-1]
cs = np.cumsum(vs, dtype=np.uint64)
def cutoff(frac, denom):
    k = int(np.searchsorted(cs, np.uint64(math.ceil(frac*denom))))+1   # smallest k with cum >= frac*denom
    return k, int(vs[k-1])
sets = {}
for name, frac in (('90',0.90),('97.75',0.9775),('98',0.98)):
    k, vmin = cutoff(frac, tot)
    ngt = int((vs>vmin).sum()); neq = int((vs==vmin).sum())
    sets[name]=(k,vmin,ngt,neq)
    P(f"{name}% of value: {k:,} outputs; smallest = {vmin/1e8:.8f} BTC ({vmin:,} sats); ties at cut value: {neq:,}")
# secondary denominator: issued supply
for name, frac in (('90',0.90),('98',0.98)):
    k,_ = cutoff(frac, iss) if frac*iss <= tot else (None,None)
    P(f"  (denominator = issued supply instead: {name}% -> {k:,} outputs)")
    out['k_'+name+'_issued']=k
out['cuts']={k:{'n':a,'vmin_sats':b} for k,(a,b,_,_) in sets.items()}
del cs, vs
def member_mask(name):
    k,vmin,ngt,neq = sets[name]
    m = v>vmin
    ties = np.flatnonzero(v==vmin)[:k-ngt]     # deterministic: first (file order) tie records
    m[ties]=True
    return m
masks = {n: member_mask(n) for n in sets}
for n_ in masks: assert int(masks[n_].sum())==sets[n_][0]
masks['tail98'] = ~masks['98']; masks['tail90']=~masks['90']
def classtab(m, label):
    P(f"-- {label}: {int(m.sum()):,} outputs, {int(v[m].sum())/1e8:,.2f} BTC")
    d={}
    for k in range(12):
        mm = m & (c==k)
        if mm.any():
            n_=int(mm.sum()); b=int(v[mm].sum())/1e8; d[CLS[k]]={'n':n_,'btc':b}
            P(f"     {CLS[k]:<14} {n_:>11,} outputs ({n_/m.sum()*100:5.1f}%)  {b:>13,.2f} BTC ({b*1e8/v[m].sum()*100:5.1f}%)")
    return d
P("\n== 2(a). Concentration, composition, structural key exposure ==")
out['comp']={}
for n_ in ('90','98'): out['comp'][n_]=classtab(masks[n_], f"{n_}% set")
STRUCT = np.isin(c,[2,5,8])   # keys are in the scriptPubKey: P2PK, P2TR (x-only key), bare multisig
for n_ in ('90','98'):
    m = masks[n_]; s = int((m&STRUCT).sum())
    P(f"keys public by script type (P2PK + P2TR + bare multisig) in {n_}% set: {s:,} outputs ({s/m.sum()*100:.1f}%), {int(v[m&STRUCT].sum())/1e8:,.2f} BTC")
    out['comp'][n_]['structural_exposed']=s
P("\n== 2(c). Throughput ==")
def days(total_wu, share): return total_wu/(CAP*share)/BPD
def wu_inputs(m): return int(np.bincount(c[m], minlength=12) @ np.array([W[k] for k in range(12)]))
res = {}
for n_ in ('90','97.75','98','tail98'):
    m = masks[n_]; cnt = int(m.sum()); win = wu_inputs(m); avg_in = win/cnt
    r_ = {'n':cnt,'avg_input_wu':avg_in,'avg_tx_wu':avg_in+FIXED}
    unb = win + FIXED*cnt
    r_['unbatched_wu']=unb
    b10 = win + FIXED*math.ceil(cnt/10)
    r_['b10_wu']=b10
    r_['floor_wu']=win
    # Presidio-style: their blended 678 WU applied to our exact counts
    r_['pres678_wu']=678*cnt
    # same-script sweeps: one tx per scriptPubKey (all that script's outputs in the set as inputs; split at 400k WU standardness)
    if n_=='tail98':   # skip per-script sweep on the ~160M-output tail (memory); report class-weighted figures only
        for key, wu in (('pres678',r_['pres678_wu']),('unbatched',unb),('b10',b10),('floor',win)):
            r_['d100_'+key]=days(wu,1.0); r_['d25_'+key]=days(wu,0.25)
        res[n_]=r_
        P(f"[{n_:>6}] {cnt:>11,} outputs, avg input {avg_in:.1f} WU | days @100%/@25%: no batching {r_['d100_unbatched']:.2f}/{r_['d25_unbatched']:.2f} | 10-input batches {r_['d100_b10']:.2f}/{r_['d25_b10']:.2f} | floor {r_['d100_floor']:.2f}/{r_['d25_floor']:.2f}")
        continue
    s = r['s'][m]; ww = np.array([W[k] for k in range(12)])[c[m]]
    u, inv = np.unique(s, return_inverse=True)
    sw = np.bincount(inv, weights=ww).astype(np.float64)
    ntx = int(np.ceil((sw)/(400_000-FIXED)).clip(min=1).sum())
    r_['distinct_scripts']=int(len(u)); r_['sweep_txs']=ntx; r_['sweep_wu']=float(sw.sum()+FIXED*ntx)
    cntb = np.bincount(inv); r_['max_outputs_one_script']=int(cntb.max())
    for key, wu in (('pres678',r_['pres678_wu']),('unbatched',unb),('b10',b10),('sweep',r_['sweep_wu']),('floor',win)):
        r_['d100_'+key]=days(wu,1.0); r_['d25_'+key]=days(wu,0.25)
    res[n_]=r_
    P(f"[{n_:>6}] {cnt:>11,} outputs, {len(u):,} distinct scripts (max {cntb.max():,} outputs on one script), avg input {avg_in:.1f} WU, avg 1-in-1-out tx {avg_in+FIXED:.1f} WU")
    P(f"          days @100% / @25%:  Presidio 678WU x count {r_['d100_pres678']:.2f}/{r_['d25_pres678']:.2f} | class-weighted no batching {r_['d100_unbatched']:.2f}/{r_['d25_unbatched']:.2f} | 10-input batches {r_['d100_b10']:.2f}/{r_['d25_b10']:.2f} | same-script sweeps ({ntx:,} tx) {r_['d100_sweep']:.2f}/{r_['d25_sweep']:.2f} | inputs-only floor {r_['d100_floor']:.2f}/{r_['d25_floor']:.2f}")
out['throughput']=res
# sensitivity: P2SH as wrapped P2WPKH (364 WU), the dominant real-world P2SH spend
Wsave = dict(W); W[1]=364
for n_ in ('90','98'):
    m=masks[n_]; win=wu_inputs(m); cnt=int(m.sum())
    P(f"sensitivity P2SH=364 WU: {n_}% -> {days(win+FIXED*cnt,1.0):.2f} d @100%, {days(win+FIXED*cnt,0.25):.2f} d @25% (no batching)")
    out.setdefault('sens_p2sh364',{})[n_]=[days(win+FIXED*cnt,1.0),days(win+FIXED*cnt,0.25)]
W.update(Wsave)
P("\n== 2(b). PQ spend of the P2MR destination (BIP-360 v0.12.1; depth-0 trees are anyone-can-spend, so use depth>=1) ==")
def cs_len(n): return 1 if n<253 else 3 if n<=0xffff else 5
def pq_spend_wu(pk, sig, leaf_extra, depth=1, schnorr=False):
    """1-in-1-out spend of a P2MR output (input 41 B; output a 43-B P2MR) via script path; witness = sig, leaf script, control block."""
    push = lambda n: (1 if n<76 else 2 if n<256 else 3)+n
    leaf = push(pk) + leaf_extra + (push(33)+1 if schnorr else 0)  # pk push + opcode(s) (+ optional classical half: 32/33-B key push + CHECKSIG-type op)
    items = [push(sig)-0 if False else cs_len(sig)+sig]
    if schnorr: items.append(1+64)
    items.append(cs_len(leaf)+leaf); ctl=1+32*depth; items.append(cs_len(ctl)+ctl)
    wit = cs_len(len(items)) + sum(items)
    base = 4+cs_len(1)+41+cs_len(1)+43+4
    return base*4 + 2 + wit, wit
schemes = {'ML-DSA-44 (FIPS 204): pk 1,312 B, sig 2,420 B':(1312,2420),'SLH-DSA-SHA2-128s (FIPS 205): pk 32 B, sig 7,856 B':(32,7856)}
out['pq']={}
for nm,(pk,sg) in schemes.items():
    for hyb in (False, True):
        wu, wit = pq_spend_wu(pk, sg, 1, depth=1, schnorr=hyb)
        P(f"{nm}{' + Schnorr half' if hyb else ''}: witness {wit:,} B, 1-in-1-out spend {wu:,} WU ({wu/4:,.1f} vB) = {wu/678:.1f}x Presidio's 678 WU move")
        out['pq'][nm+(' hybrid' if hyb else '')]={'witness':wit,'wu':wu}
wu_cb,_=pq_spend_wu(32,64,1,depth=1)  # reference: 32-B key + 64-B Schnorr in a depth-1 P2MR leaf (BIP-360's own 135-byte example)
P(f"check vs BIP-360's own example: depth-1 leaf with 32-B key + 64-B Schnorr: witness = {pq_spend_wu(32,64,1,1)[1]} B (BIP text: 135)")
for nm,(pk,sg) in schemes.items():
    wu,_=pq_spend_wu(pk,sg,1,1); 
    for n_ in ('90','98'):
        cnt=int(masks[n_].sum()); P(f"   second wave: if every {n_}%-set output later spends once with {nm.split(' (')[0]}: {cnt*wu/CAP/BPD:.1f} d at 100%, {cnt*wu/CAP/BPD*4:.1f} d at 25% (1-in-1-out)")
        out['pq'][nm+'|'+n_]=[cnt*wu/CAP/BPD, cnt*wu/CAP/BPD*4]
P("\n== 2(d). Tail & age ==")
t = res['tail98']; P(f"tail after the 98% set: {t['n']:,} outputs ({t['n']/N*100:.2f}% of all outputs), {int(v[masks['tail98']].sum())/1e8:,.2f} BTC ({int(v[masks['tail98']].sum())/tot*100:.2f}% of value); unbatched {t['d100_unbatched']:.1f} d @100% / {t['d25_unbatched']:.1f} d @25%; 10-input batches {t['d100_b10']:.1f}/{t['d25_b10']:.1f}")
# economics of tail: input+output cost vs value at feerates
for fr in (1,5,20):
    inputonly = (np.array([W[k] for k in range(12)],dtype=np.float32)/4*fr)[c]   # marginal cost of adding the output as one more input (lower bound)
    neg = int((masks['tail98'] & (v < inputonly)).sum()); out.setdefault('tail_uneconomic',{})[fr]=neg
    P(f"  tail outputs whose value is below the cost of merely adding them as inputs at {fr} sat/vB: {neg:,} ({neg/t['n']*100:.1f}% of tail)")
# age
yr = 52560
age = (T - h.astype(np.int64))/yr
bins = [0,1,3,5,8,10,15,100]; names=['<1y','1-3y','3-5y','5-8y','8-10y','10-15y','15y+']
P("\nAge of outputs since creation (blocks/52,560 = years): share of count / share of BTC in each set")
out['age']={}
for n_ in ('90','98','tail98'):
    m=masks[n_]; row=[]
    for i in range(len(names)):
        mm = m&(age>=bins[i])&(age<bins[i+1]); row.append((int(mm.sum()), int(v[mm].sum())/1e8))
    out['age'][n_]=row
    P(f"  {n_:>6}: "+"  ".join(f"{names[i]}: {row[i][0]/m.sum()*100:4.1f}%/{row[i][1]*1e8/v[m].sum()*100:4.1f}%" for i in range(len(names))))
m=masks['90']; ge5 = m&(age>=5); ge10=m&(age>=10)
P(f"90% set: {int(ge5.sum()):,} outputs ({ge5.sum()/m.sum()*100:.1f}%) holding {int(v[ge5].sum())/1e8:,.0f} BTC ({v[ge5].sum()/v[m].sum()*100:.1f}% of the set's value) have not moved in >=5 years; >=10 years: {int(ge10.sum()):,} outputs, {int(v[ge10].sum())/1e8:,.0f} BTC ({v[ge10].sum()/v[m].sum()*100:.1f}%)")
out['dormant90']={'ge5_n':int(ge5.sum()),'ge5_btc':int(v[ge5].sum())/1e8,'ge10_n':int(ge10.sum()),'ge10_btc':int(v[ge10].sum())/1e8}
cb = m&((r['f']&1)==1)
P(f"90% set outputs that are still unspent coinbase outputs: {int(cb.sum()):,} ({int(v[cb].sum())/1e8:,.0f} BTC)")
# value of the part of the 90% that has moved recently (active): <3y
act = m&(age<3); P(f"value of the 90% set created in the last 3 years (recently active owners): {v[act].sum()/v[m].sum()*100:.1f}% of its BTC, {act.sum()/m.sum()*100:.1f}% of its outputs")

P("\n== 2(e). Keys public by script type AND untouched for years, 90% set (exact, from the dump) ==")
STR90 = masks['90'] & STRUCT; out['struct_dormant']={}
for yrs in (5,10):
    mm = STR90 & (age>=yrs); mp = masks['90'] & (c==2) & (age>=yrs)
    P(f"  >= {yrs}y: {int(mm.sum()):,} outputs, {int(v[mm].sum())/1e8:,.0f} BTC ({v[mm].sum()/v[masks['90']].sum()*100:.1f}% of the 90% set's value); of which P2PK {int(mp.sum()):,} outputs, {int(v[mp].sum())/1e8:,.0f} BTC")
    out['struct_dormant'][yrs]={'n':int(mm.sum()),'btc':int(v[mm].sum())/1e8,'p2pk_n':int(mp.sum()),'p2pk_btc':int(v[mp].sum())/1e8}
if old_bin:
    P(f"\n== 3. Persistence: the {OLD} 90% set, still unspent at {T}? ==")
    ro = np.fromfile(old_bin, dtype=dt); vo=ro['v']; totO=int(vo.sum()); vso=np.sort(vo)[::-1]; cso=np.cumsum(vso,dtype=np.uint64)
    ko=int(np.searchsorted(cso,np.uint64(math.ceil(0.9*totO))))+1; vcut=int(vso[ko-1]); del cso,vso
    mo = vo>=vcut; K1=np.uint64(0x9E3779B97F4A7C15); K2=np.uint64(0xC2B2AE3D27D4EB4F)
    def key(rr,mm=None):
        x = rr if mm is None else rr[mm]
        return x['s'] ^ (x['v']*K1) ^ (x['h'].astype(np.uint64)*K2)
    ko_keys = key(ro, mo); tip_keys = np.sort(key(r))
    idx = np.searchsorted(tip_keys, ko_keys); idx[idx>=len(tip_keys)]=len(tip_keys)-1
    still = tip_keys[idx]==ko_keys
    days_el = (T-OLD)/BPD
    P(f"{OLD}: 90% of {totO/1e8:,.0f} BTC = {int(mo.sum()):,} outputs (>= {vcut/1e8:.4f} BTC). {still.mean()*100:.1f}% ({int(still.sum()):,}) are still unspent unchanged at {T}; {(1-still.mean())*100:.1f}% ({int((~still).sum()):,}) were spent in ~{days_el:.0f} days = {int((~still).sum())/days_el:,.0f} outputs/day spent without any migration lane.")
    vv=ro['v'][mo]; hh=ro['h'][mo]; ageo=(OLD-hh.astype(np.int64))/yr
    for lo,hi in ((0,1),(1,3),(3,5),(5,10),(10,100)):
        sel=(ageo>=lo)&(ageo<hi); P(f"   age {lo}-{hi}y at {OLD}: {int(sel.sum()):,} outputs, {(1-still[sel].mean())*100:.1f}% spent since")
    sv = still.astype(np.float64)@ (vv/1e8)/ (vv/1e8).sum()
    P(f"   by value: {(1-sv)*100:.1f}% of that set's BTC was spent in the window")
    out['persist']={'n':int(mo.sum()),'still_frac':float(still.mean()),'spent':int((~still).sum()),'days':days_el,'value_spent_frac':float(1-sv)}
if expo_file:
    E=json.load(open(expo_file)); out['exposure']=E
    P("\n== 2(a'). Reused-address exposure from sampled Esplora lookups ==")
    for k_,x in E.items(): P(f"  {k_}: {x}")
json.dump(out, open('results.json','w'), indent=1, default=float)
