"""Vector result figures from the unchanged measurements.
usage (from the repository root):
  python paper/LaTeX-Source/Figures/src/make_result_figures.py evidence netlab-project/results paper/LaTeX-Source/Figures"""
import csv,sys,statistics as st
import matplotlib; matplotlib.use('Agg')
import matplotlib.pyplot as plt
E,R,O=sys.argv[1:4]
plt.rcParams.update({'font.family':'Arial','font.size':7.5,'pdf.fonttype':42,'axes.spines.top':False,'axes.spines.right':False,
 'axes.edgecolor':'#5B6873','axes.linewidth':.6,'text.color':'#22303C','axes.labelcolor':'#22303C','xtick.color':'#22303C','ytick.color':'#22303C','axes.titlesize':8,'axes.titleweight':'bold','axes.titlelocation':'left'})
P,S,F='#0E7C9E','#D9822B','#B3261E'
rows=list(csv.DictReader(open(E+'/data/failover-runs-all.csv')))
g=lambda m,k:[float(r[k]) for r in rows if r['mode']==m]
grid=lambda a,ax='y':(a.grid(True,axis=ax,color='#DDE2E6',lw=.5),a.set_axisbelow(True))
def strip(a,x,v,c,m):
    n=len(v);a.scatter([x+(i-(n-1)/2)*.42/max(n-1,1) for i in range(n)],v,s=20,c=c,marker=m,edgecolors='white',linewidths=.5,zorder=3)
    md=st.median(v);a.plot([x-.3,x+.3],[md,md],color='#22303C',lw=1.2,zorder=4);return md
f,(a,b,c)=plt.subplots(1,3,figsize=(7.1,2.55),width_ratios=[1,1.45,1.25])
for x,(m,col,mk) in enumerate((('link',P,'o'),('silent',S,'s'))):
    md=strip(a,x,g(m,'outage_ms'),col,mk); a.text(x,md*.55 if m=='link' else md*1.4,f'median {md:.1f} ms',ha='center',va='bottom',fontsize=7)
a.set_yscale('log');a.set_ylim(6,10000);a.set_xlim(-.6,1.6);a.set_yticks([10,100,1000,10000],['10','100','1000','10 000']);a.minorticks_off()
a.set_xticks([0,1],['Physical\n(n = 12)','Silent\n(n = 5)']);a.set_ylabel('Traffic outage (ms, log scale)');a.set_title('(a) Outage per run');grid(a)
s=[r for r in rows if r['mode']=='silent'];v=g('silent','outage_ms')
b.axhspan(3000,4000,color=S,alpha=.14,lw=0);b.scatter(range(5),v,s=26,c=S,marker='s',edgecolors='white',linewidths=.5,zorder=3)
for i,y in enumerate(v): b.text(i,y+45 if y<3850 else y-60,f'{y:.1f}',ha='center',va='bottom' if y<3850 else 'top',fontsize=7)
b.text(4.4,4030,'predicted window: 3–4 s',ha='right',va='bottom',fontsize=7)
b.set_ylim(2700,4300);b.set_xlim(-.5,4.5);b.set_xticks(range(5),[r['run'][4:8]+'\n'+r['run'][9:15] for r in s]);b.set_ylabel('Silent outage (ms)');b.set_xlabel('Run (MMDD / hhmmss)');b.set_title('(b) Silent outage against theory');grid(b)
for x,(k) in enumerate(('fib_fail_ipmon_ms','fib_restore_ipmon_ms')):
    for d,(m,col,mk) in zip((-.21,.21),(('link',P,'o'),('silent',S,'s'))):
        vv=g(m,k);n=len(vv);c.scatter([x+d+(i-(n-1)/2)*.26/(n-1) for i in range(n)],vv,s=16,c=col,marker=mk,edgecolors='white',linewidths=.4,zorder=3,label=('Physical' if m=='link' else 'Silent') if x==0 else None)
        md=st.median(vv);c.plot([x+d-.18,x+d+.18],[md,md],color='#22303C',lw=1.2,zorder=4)
c.set_yscale('log');c.set_ylim(40,20000);c.set_yticks([100,1000,10000],['100','1000','10 000']);c.minorticks_off();c.set_xlim(-.5,1.5)
c.set_xticks([0,1],['Failover\n(fault to backup)','Restore\n(repair to direct)']);c.set_ylabel('R2 FIB change (ms, log scale)');c.set_title('(c) Failover and recovery');grid(c)
c.legend(frameon=False,fontsize=7,loc='upper left',ncol=2,handletextpad=.1,columnspacing=.8,borderaxespad=0)
f.tight_layout(w_pad=1.2);f.savefig(O+'/fig-results-comparison.pdf');plt.close(f)
f,ax=plt.subplots(2,1,figsize=(7.1,2.9),sharex=True)
for a,(run,t,col) in zip(ax,(('20261201-121955-link','(a) Physical failure, run 20261201-121955',P),('20261127-222641-silent','(b) Silent failure, run 20261127-222641',S))):
    d=f'{R}/failover/{run}';ev={r['event']:float(r['epoch']) for r in csv.DictReader(open(d+'/events.csv'))};pr=list(csv.DictReader(open(d+'/probe.csv')));t0=ev['probe_start']
    ok=[(float(r['send_epoch'])-t0,float(r['rtt_ms'])) for r in pr if r['status']=='OK'];lo=[float(r['send_epoch'])-t0 for r in pr if r['status']!='OK']
    top=1.6;hid=sum(y>top for _,y in ok);print(run,len(pr),len(lo),'above axis',hid)
    a.scatter(*zip(*ok),s=1.6,c=col,lw=0,rasterized=False);a.axvspan(min(lo),max(lo)+.02,color=F,alpha=.25,lw=0)
    a.scatter(lo,[1.42]*len(lo),marker='v',s=9,c=F,lw=0);a.text(max(lo)+.35,1.42,f'{len(lo)} lost probes',va='center',fontsize=7.5)
    for e,n in (('link_down','fault injected'),('link_up','link restored')):
        x=ev[e]-t0;a.axvline(x,color='#5B6873',ls='--',lw=.8);a.text(x-.25,1.42,n,ha='right',va='center',fontsize=7.5)
    a.set_ylim(0,top);a.set_xlim(0,50.5);a.set_ylabel('RTT (ms)');a.set_title(t);grid(a)
ax[1].set_xlabel('Time since probe start (s)');f.tight_layout(h_pad=.6);f.savefig(O+'/fig-probe-timelines.pdf');plt.close(f)
