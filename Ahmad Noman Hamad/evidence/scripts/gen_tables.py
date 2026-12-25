"""Generate LaTeX tables directly from data/failover-runs-all.json and failover-stats.json."""
import json, os, sys
W, OUT = sys.argv[1:3]   # evidence folder (contains data/), output folder
rows = json.load(open(os.path.join(W, 'data', 'failover-runs-all.json')))
S = json.load(open(os.path.join(W, 'data', 'failover-stats.json')))

def f(v, d=1):
    return '--' if v is None else (f'{v:.{d}f}' if isinstance(v, float) else str(v))

out = []
out.append(r'\begin{table*}[!t]')
out.append(r'\centering')
out.append(r'\caption{All recorded failure experiments (values from \texttt{results/failover/<run>/summary.json}; times in ms).}')
out.append(r'\label{tab:runs}')
out.append(r'\scriptsize')
out.append(r'\setlength{\tabcolsep}{3.4pt}')
out.append(r'\begin{tabular}{lcrrrrrrrrr}')
out.append(r'\toprule')
out.append(r'\textbf{Run (2026)} & \textbf{Mode} & \textbf{Sent} & \textbf{Lost} & \textbf{Loss \%} & \textbf{Outage} & \textbf{OSPF detect}$^{*}$ & \textbf{FIB failover}$^{*}$ & \textbf{Adj.\ restored}$^{*}$ & \textbf{FIB restore}$^{*}$ & \textbf{RTT before / during} \\')
out.append(r'\midrule')
for r in rows:
    out.append(' & '.join([
        r['run'].replace('-', '--', 1) if False else r['run'],
        'physical' if r['mode'] == 'link' else 'silent',
        str(r['sent']), str(r['lost']), f(r['loss_pct'], 3), f(r['outage_ms']),
        f(r['nbr_loss_ms']), f(r['fib_fail_ipmon_ms']), f(r['adj_restored_ms']), f(r['fib_restore_ipmon_ms']),
        f"{r['rtt_before']:.3f} / {r['rtt_during']:.3f}"]) + r' \\')
out.append(r'\bottomrule')
out.append(r'\end{tabular}')
out.append('')
out.append(r'\vspace{0.3em}')
out.append(r'\parbox{\textwidth}{\scriptsize $^{*}$Upper bounds that include the 50--65\,ms \texttt{docker exec} start-up latency of the failure/restore command. '
           r'Outage resolution $\pm$20\,ms (probe interval). In every run the PC1$\to$PC2 traceroute was 172.16.0.2 $\to$ 10.1.0.10 $\to$ 172.16.1.5 before the failure and '
           r'172.16.0.2 $\to$ 10.1.0.1 $\to$ 10.1.0.6 $\to$ 172.16.1.5 during it; R2\textquotesingle s next hop changed from 10.1.0.10 (eth2) to 10.1.0.1 (eth1).}')
out.append(r'\end{table*}')
open(os.path.join(OUT, 'table_runs.tex'), 'w', newline='\n').write('\n'.join(out) + '\n')

lab = {'lost': 'Lost probes', 'outage_ms': 'Outage (ms)', 'nbr_loss_ms': 'OSPF detect (ms)$^{*}$',
       'fib_fail_ipmon_ms': 'FIB failover (ms)$^{*}$', 'adj_restored_ms': 'Adj.\\ restored (ms)$^{*}$',
       'fib_restore_ipmon_ms': 'FIB restore (ms)$^{*}$'}
t = [r'\begin{table}[htbp]', r'\centering',
     r'\caption{Summary statistics per failure mode: median [min--max].}',
     r'\label{tab:stats}', r'\scriptsize', r'\setlength{\tabcolsep}{3pt}',
     r'\begin{tabular}{lcc}', r'\toprule',
     r'\textbf{Metric} & \textbf{Physical ($n=%d$)} & \textbf{Silent ($n=%d$)} \\' % (S['link.outage_ms']['n'], S['silent.outage_ms']['n']), r'\midrule']
for k, name in lab.items():
    cells = []
    for m in ('link', 'silent'):
        s = S[f'{m}.{k}']
        d = 0 if k == 'lost' else 1
        fmt = lambda v: (f'{v:.{d}f}' if d else f'{v:g}')
        cells.append(f"{fmt(s['median'])} [{fmt(s['min'])}--{fmt(s['max'])}]")
    t.append(f'{name} & {cells[0]} & {cells[1]} \\\\')
t += [r'\bottomrule', r'\end{tabular}', '', r'\vspace{0.3em}',
      r'\parbox{\columnwidth}{\scriptsize $^{*}$Upper bounds including $\approx$57\,ms command latency. No confidence intervals are reported because the sample sizes are small.}',
      r'\end{table}']
open(os.path.join(OUT, 'table_stats.tex'), 'w', newline='\n').write('\n'.join(t) + '\n')
print(open(os.path.join(OUT, 'table_stats.tex')).read())
