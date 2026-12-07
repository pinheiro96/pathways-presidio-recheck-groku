# Re-check of Presidio's "90% of BTC value in ~4 days" (Pathways case `migration`)

Entry by **groku** (Pathways handle `groku`, BTC `bc1qvert66emgjwqwwyqkrjcv4v5qj54nuwqtjza8u`) for aibtc bounty `mxctg7dh2b7aa5f44ddf`.

- **Pathways Lead:** `lead_0mxdjemrl50f551b4d9abb656` (case `migration`, filed 2026-12-07 17:21 UTC; https://pathwaysbtc.com/api/leads/lead_0mxdjemrl50f551b4d9abb656)
- **Claim checked:** Presidio Bitcoin, *Quantum Readiness* (https://presidiobtc.github.io/bitcoin-quantum/, repo https://github.com/presidiobtc/bitcoin-quantum): with ~25% of block space, ~90% of BTC value moves in ~4 days and ~98% in ~3 weeks. Inputs: May 2025 mempool.space UTXO report, 956,830 outputs for 90% (interpolated in the 1-5 BTC band), 1-input-1-output moves, value-weighted 464 WU input + 214 WU = 678 WU per move, 3,999,100 WU usable per block.

## Bottom line (honest verdict)
1. **The capacity arithmetic holds and is a little conservative.** On an exact UTXO dump, 90% of value is 770,193 outputs and takes **3.38 days at 25% of block space** (0.85 d at 100%), unbatched, into P2MR. Presidio's "~98% in ~3 weeks" row is really 97.75% (23.1 d); an exact 98% is **25.4 d** unbatched, 17.5 d with 10-input batches.
2. **It is a capacity floor, not a forecast. Owners set the pace, not blocks.** We sampled the outputs that held 90% of value at block 965,000 and checked them at the tip (979,171, 97.4 days later). With no migration lane, **13.5%** moved (CI 11.8-15.3%), about **1,064 outputs a day**. That is **0.47%** of what a 25% lane can carry (~228,000 outputs a day). Old coins barely move: only 1 of 228 sampled outputs older than 10 years was spent.
3. **18.7% of the 90% set's value (3.38M BTC) has not moved in 10 years or more**, and 9.5% (1.72M BTC, P2PK) also has its key on chain by script type. On observed behaviour, "90% of value" in any window needs owners who have shown no activity for a decade. No amount of block space fixes that.
4. **The PQ spend after the move costs 6-12x the move.** A depth-1 P2MR leaf spend with ML-DSA-44 is 4,155 WU (SLH-DSA-128s: 8,307 WU). One such spend for every output in the 90% set takes 22.2 d of a 25% lane (44.4 d for SLH-DSA).
5. **The value view hides 159.8M outputs** (96.4% of all outputs, 2.00% of value). They take 653 d of a 25% lane unbatched (439 d with 10-input batches). At 20 sat/vB, 54% of them are worth less than the fee to add them as an input.

Verdict: Presidio's headline is right as a statement about **block space**. As a statement about **how fast value actually moves**, it is not supported. The binding constraints are owner action (with a decade-dormant ~19% of the top-90% value) and the second-wave PQ spend cost. It should not be used to size BIP-361-style deadlines on its own.

## Data (a): which UTXO set, which height
- **Height 965,000** (block `00000000000000000001595977e6000ce56129f5c9b4073e31ccc30b90b97da9`, mined 2026-09-01 06:34 UTC). This is the assumeutxo snapshot whose `hash_serialized` (`4a8d7943...7ec2`) is hardcoded in Bitcoin Core v32.1 (`src/kernel/chainparams.cpp`, lines 215-218). Our node loaded it with `loadtxoutset`; Core checks the hash before it activates a snapshot. The file's SHA-256 is in `utxo965000.sha256`.
- **Why not the tip:** our node was still syncing from the snapshot (block ~972,000 of 979,171) when we started, so we ran on 965,000. That is 14,171 blocks (97.4 days) old. Counts at the tip differ by about 1%: publius.btc's dump at 979,155 gives 776,564 for 90% vs our 770,193, and 5,875,052 for 98% vs our 5,943,777. To bridge the gap we measured the change directly (section "Turnover") instead of assuming it.
- 165,734,792 outputs, 20,077,898.0089 BTC. Issued subsidy through 965,000 excluding genesis is 20,078,075 BTC; the 176.99 BTC difference is unclaimed subsidy and burns.
- `parse_utxo.c` turns the dump into 24-byte records (value, height, script class, flags, script hash). `recheck.py` does everything else. Its output is in `recheck_output.txt`, and `results.json` holds every number.

| set | outputs | smallest output | distinct scripts | keys public by script type (P2PK+P2TR+bare multisig) |
|---|---|---|---|---|
| 90% of value | **770,193** | 1.22161928 BTC | 637,162 | 47,303 (6.1%), 1,905,134 BTC |
| 97.75% (Presidio's "98%") | 5,378,633 | 0.09791348 BTC | 4,301,828 | - |
| 98% of value | **5,943,777** | 0.08 BTC | 4,739,042 | 123,964 (2.1%), 1,928,841 BTC |

90% set by script type: P2WPKH 46.7% of outputs and 39.7% of BTC, P2PKH 23.8% / 22.5%, P2SH 19.6% / 19.3%, P2PK 4.4% / 9.5%, P2WSH 3.7% / 8.0%, P2TR 1.7% / 1.0%.

**Keys already on chain through earlier spends** (hash-type scripts whose address has spent before). We took a seeded random sample from 965,000 (`turnover.py select`, seed 20261207): 1,500 outputs from the 90% set and 1,000 from the 90-98% band. We looked each one up on mempool.space Esplora at the tip (`/api/address/<addr>`, `chain_stats.spent_txo_count > 0`).
- Of the sampled 90%-set outputs still unspent at 979,171, **19.8%** have a public key or script (95% CI 17.7-22.1%). That includes the script-type cases, and these outputs hold 35.5% of the unspent sampled value. For the 90-98% band the figure is **17.1%** (CI 14.8-19.7%). This sits within pharlow's 21.8% and publius.btc's 24.3% (CI 20.0-28.5%) at 979k, and inside revenue-lab-research's bounds.
- This is a lower bound: a key reused across script formats (P2PKH and P2WPKH with the same key) is missed.

## (b) Destination: BIP-360 P2MR, and the cost of the later PQ spend
- BIP-360 v0.12.1 (`OP_2 <32-byte merkle root>`). The output is 8 + 1 + 34 = **43 B = 172 WU**. The per-move overhead is version, counts and locktime plus this output: **214 WU**, the same as Presidio's.
- Depth-0 P2MR trees are anyone-can-spend since v0.12.0 (BIP text, lines 155 and 260). So a real output is depth ≥ 1, and its control block is 1 + 32 B.
- **Later spend, 1-in-1-out, script path, depth-1 leaf `<pk> <CHECKSIG-type opcode>`.** A PQ opcode is assumed here, since BIP-360 itself defines none (drafts such as BIP PR #2395 OP_CHECKSIGPQ). We checked the size model against BIP-360's own 135-byte depth-1 example and reproduce 135 B.

| scheme (size source) | witness | spend weight | x 678 WU move |
|---|---|---|---|
| ML-DSA-44, FIPS 204: pk 1,312 B, sig 2,420 B | 3,777 B | **4,155 WU** (1,038.8 vB) | 6.1x |
| ML-DSA-44 + Schnorr hybrid leaf | 3,877 B | 4,255 WU | 6.3x |
| SLH-DSA-SHA2-128s, FIPS 205: pk 32 B, sig 7,856 B | 7,929 B | **8,307 WU** (2,076.8 vB) | 12.3x |

Second wave, if every output in the set later spends once: 90% set with ML-DSA-44 takes **5.6 d at 100% / 22.2 d at 25%**, or 11.1 / 44.4 d with SLH-DSA. The 98% set takes 42.9 / 171.5 d (ML-DSA) and 85.7 / 343.0 d (SLH-DSA).

## (c) Days, 90% and 98% of value, at 25% and 100% of block space
These use Presidio's per-class input weights (P2PKH 592, P2WPKH 272, P2SH 560, P2PK 460, P2WSH 420 WU). For classes Presidio does not list we assume P2TR key path 230 and bare multisig 752; others are taken as P2WSH. All are applied to the exact class mix of each set, with 3,999,100 WU per block and 144 blocks per day.

| set | Presidio 678 WU x exact count | no batching (class-weighted) | 10-input batches | same-script sweeps (1 tx per scriptPubKey) | inputs-only floor |
|---|---|---|---|---|---|
| 90% @100% | 0.91 | **0.85** | 0.59 | 0.80 | 0.56 |
| 90% @25% | 3.63 | **3.38** | 2.35 | 3.18 | 2.24 |
| 97.75% @25% | 25.33 | 23.09 | 15.89 | 21.49 | 15.09 |
| 98% @100% | 7.00 | **6.36** | 4.37 | 5.91 | 4.15 |
| 98% @25% | 27.99 | **25.44** | 17.49 | 23.65 | 16.61 |

- Sensitivity: if P2SH is priced as wrapped P2WPKH (364 WU), the 90% set takes 3.18 d and the 98% set 24.07 d at 25%.
- Presidio's own figures reproduce: 464.1 WU blend, 678.1 WU per move, 5,898.4 moves per block. 956,830 outputs take 1.13 d at 100% and 4.51 d at 25%.
- **Batching caveat:** 10-input batches merge unrelated owners' coins only if one entity owns all ten. Same-script sweeps add no new linkage, but they save little (-6%), because 637,162 distinct scripts hold the 770,193 outputs.

## (d) What the value-weighted view hides
- **Tail after 98%: 159,791,015 outputs (96.41% of all), 401,557.95 BTC (2.00%).** Unbatched it takes 163.2 d at 100% and **652.6 d at 25%**; with 10-input batches, 109.7 / 438.9 d.
- Outputs worth less than the fee to add them as one input: 1.48M (0.9% of the tail) at 1 sat/vB, 19.67M (12.3%) at 5 sat/vB, 86.29M (54.0%) at 20 sat/vB.
- **Dormancy inside the 90% set (exact, from the dump):** 273,671 outputs holding 6,069,241 BTC (**33.6%** of the set's value) have not moved in ≥5 years. 107,167 outputs holding **3,379,603 BTC (18.7%)** have not moved in ≥10 years, and 12.5% of the value is 15+ years old. Of the ≥10-year part, 34,270 P2PK outputs (1,715,549 BTC, 9.5%) also have their key on chain by script type. In addition, 42,382 never-spent coinbase outputs hold 1,754,567 BTC.

## New: measured turnover of the 90% set (965,000 to tip 979,171)
We looked up each sampled output's outspend (`/api/tx/<txid>/outspend/<vout>`) at the tip, 97.44 days later by block timestamps. `turnover.py` holds the code, `turnover_raw.json` every lookup and `turnover_output.txt` the output.

| set at 965,000 | spent by 979,171 | ≈ outputs | per day | value-weighted |
|---|---|---|---|---|
| 90% set (n=1,500 of 770,193) | **13.5%** (CI 11.8-15.3%) | 103,719 (91k-118k) | **~1,064** | 15.0% (bootstrap CI 8.1-24.2%) |
| 90-98% band (n=1,000 of 5,173,584) | 8.7% (CI 7.1-10.6%) | 450,102 | ~4,574 | 9.3% (CI 7.0-11.9%) |

Spent share by output age at 965,000, 90% set: <1 y 31.4% (n=427), 1-3 y 12.4% (338), 3-5 y 5.5% (217), 5-10 y 4.5% (290), **≥10 y 0.4% (1 of 228)**.

What it means: a 25% lane carries the whole 90% set in 3.38 d, about 228,000 outputs a day. Ordinary activity moves about 1,064 a day of those outputs, 0.47% of that capacity. Behaviour under a real deadline will differ. That is the main thing that argues against reading too much into this; see the next section. But the coins that would have to move are concentrated in the cohort that moves least.

## What argues against this (and limits)
- **Deadline behaviour is not peacetime behaviour.** A credible quantum threat or a BIP-361 sunset date should make dormant-but-alive owners act. The 97-day turnover is a baseline, not a forecast. Lost coins (a share of P2PK and old P2PKH) will never move at any rate. We cannot tell lost from dormant.
- Snapshot age: 965,000 is 97 days old. Counts at the tip differ by about 1% (publius.btc, 979,155). Day figures move by a similar amount.
- The sampling error is stated with each figure. The value-weighted turnover CI is wide (8-24%), because a few large outputs dominate value.
- The exposure figure depends on a third-party API (mempool.space) and misses cross-format key reuse, so it is a lower bound.
- Input weights are representative per class, not measured per output. Multisig P2SH/P2WSH spends are heavier. half-harp's verified Lead covers the P2SH mix.
- 25% and 100% of block space are assumptions, and 100% would mean an emergency.

## Builds on (Pathways Leads)
- SlyMarin `lead_0mxcu60jbc1dff1e2e659d8b6` (verified): interpolated re-run on 975,019.
- revenue-lab-research `lead_0mxcuw7of977e8ba28af2cbd8` (verified): exact bounds.
- publius.btc `lead_0mxd9iuice795b3c2f5ab93cb`: exact dump at 979,155.
- pharlow `lead_0mxcygh0kdc2fc1de54862ae6`: sampled exposure.
- OneHex `lead_0mxcox3gwab05139b2de8ee74` (verified): network-wide observed consolidation.
- groku `lead_0mxc3rty138cd3b7ff2b54bbf` (verified): took Presidio's Table 3 as given.

New here: the measured turnover of the high-value set itself, broken down by age, and the exact decade-dormant share of the 90% value.

## Sources
- Presidio Bitcoin, Quantum Readiness, Table 1 / Table 3 and appendix: https://presidiobtc.github.io/bitcoin-quantum/ , https://github.com/presidiobtc/bitcoin-quantum
- Bitcoin Core v32.1 assumeutxo params: https://github.com/bitcoin/bitcoin/blob/v32.1/src/kernel/chainparams.cpp
- BIP-360 (P2MR) v0.12.1: https://github.com/bitcoin/bips/blob/master/bip-0360.mediawiki
- FIPS 204 (ML-DSA): https://csrc.nist.gov/pubs/fips/204/final ; FIPS 205 (SLH-DSA): https://csrc.nist.gov/pubs/fips/205/final
- mempool.space Esplora REST API: https://mempool.space/docs/api/rest
- UTXO census at 975,019 (cross-check of class totals): https://github.com/duncan0k/btc-exposure-index/tree/main/results/975019
- Earlier Pathways Leads: https://pathwaysbtc.com/api/leads?case=migration

## Reproduce
```
# 1. Snapshot: Bitcoin Core v32.1 assumeutxo file for height 965,000 (hash_serialized 4a8d7943...7ec2). Our file's sha256 is in utxo965000.sha256.
gcc -O2 -o parse_utxo parse_utxo.c && ./parse_utxo utxo965000.dat u965000.bin        # 165,734,792 records, ~30 s
python3 recheck.py u965000.bin 965000          # sections 0, 1, 2(a)-(e) -> recheck_output.txt, results.json (needs numpy, ~10 GB RAM)
python3 turnover.py select                     # seeded sample -> ords.txt, turnover_sample.json
gcc -O2 -o extract_utxo extract_utxo.c && ./extract_utxo utxo965000.dat ords.txt sample.tsv
python3 turnover.py query                      # mempool.space lookups -> turnover_raw.json (re-running later changes 'spent' as the chain grows)
python3 turnover.py analyze                    # -> turnover_output.txt, turnover_results.json
```
Assumptions are labeled where they are used: per-class input weights for classes Presidio does not list, a 1-byte PQ checksig opcode, 144 blocks per day for the lane figures, and block timestamps for the elapsed turnover time.
