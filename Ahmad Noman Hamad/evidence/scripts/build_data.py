import json, glob, os, csv, sys, statistics as st
M = sys.argv[1]; OUT = sys.argv[2]
rows = []
for d in sorted(glob.glob(os.path.join(M, 'results/failover/2026*'))):
    run = os.path.basename(d); mode = run.rsplit('-',1)[1]
    f = os.path.join(d, 'summary.json')
    if not os.path.exists(f): print('NO ANALYSIS', run); continue
    j = json.load(open(f))
    ow = j.get('outage_windows') or []
    trb = open(os.path.join(d,'before-traceroute-pc1-pc2.txt')).read().split('\n')
    trd = open(os.path.join(d,'during-traceroute-pc1-pc2.txt')).read().split('\n') if os.path.exists(os.path.join(d,'during-traceroute-pc1-pc2.txt')) else []
    hops = lambda t: ' > '.join(l.split()[1] for l in t[1:] if l.strip() and len(l.split())>1)
    rows.append(dict(run=run, mode=mode, probe_ms=j['probe_interval_ms'], sent=j['packets_sent'], lost=j['packets_lost'],
        loss_pct=j['loss_percent_total'], outage_windows=len(ow),
        outage_ms=round(sum(w['duration_ms_estimate'] for w in ow),1) if ow else 0.0,
        rtt_before=j['phases']['before']['avg_rtt_ms'], rtt_during=j['phases']['during']['avg_rtt_ms'], rtt_after=j['phases']['after']['avg_rtt_ms'],
        nbr_loss_ms=j.get('ospf_neighbor_loss_detected_ms_after_link_down'),
        route_switch_poll_ms=j.get('route_switch_to_alternate_ms_after_link_down'),
        fib_fail_ipmon_ms=j.get('fib_switch_to_alternate_ms_after_link_down_ipmonitor'),
        adj_restored_ms=j.get('ospf_adjacency_restored_ms_after_link_up'),
        fib_restore_ipmon_ms=j.get('fib_restored_to_direct_ms_after_link_up_ipmonitor'),
        nh_normal=j.get('normal_nexthop_r2_to_pc2_lan'), nh_failover=j.get('failover_nexthop_r2_to_pc2_lan'),
        path_before=hops(trb), path_during=hops(trd)))
keys = list(rows[0].keys())
with open(os.path.join(OUT,'failover-runs-all.csv'),'w',newline='') as fh:
    w = csv.DictWriter(fh, keys); w.writeheader(); w.writerows(rows)
json.dump(rows, open(os.path.join(OUT,'failover-runs-all.json'),'w'), indent=1)
for r in rows: print(r['run'], r['sent'], r['lost'], r['outage_windows'], r['outage_ms'], r['fib_fail_ipmon_ms'], r['fib_restore_ipmon_ms'], r['nbr_loss_ms'], r['adj_restored_ms'], r['rtt_before'], '|', r['path_before'], '|', r['path_during'])
stats = {}
for mode in ('link','silent'):
    R = [r for r in rows if r['mode']==mode]
    for k in ('lost','outage_ms','fib_fail_ipmon_ms','fib_restore_ipmon_ms','nbr_loss_ms','adj_restored_ms','rtt_before','rtt_during'):
        v = [r[k] for r in R if r[k] is not None]
        stats[f'{mode}.{k}'] = dict(n=len(v), min=min(v), median=round(st.median(v),3), max=max(v), mean=round(st.mean(v),3))
json.dump(stats, open(os.path.join(OUT,'failover-stats.json'),'w'), indent=1)
for k,v in stats.items(): print(k, v)
