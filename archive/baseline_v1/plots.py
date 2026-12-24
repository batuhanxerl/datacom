import pandas as pd, matplotlib.pyplot as plt, matplotlib.ticker as mt
A=pd.read_csv('A_perrun.csv'); B=pd.read_csv('B_perrun.csv')
C={"RR":"#2a78d6","PF":"#eb6834","Qos":"#1baf7a","Adaptive":"#8e44c9"}; M={"RR":"o","PF":"s","Qos":"^","Adaptive":"D"}; N={"RR":"RR","PF":"PF","Qos":"QoS","Adaptive":"Adaptive"}
ORDER=[k for k in ["RR","PF","Qos","Adaptive"] if k in set(A.scheduler)|set(B.scheduler)]
plt.rcParams.update({"font.size":12,"axes.spines.top":False,"axes.spines.right":False})
def plot(X,x,col,xl,yl,fn,logy=False,ideal=False,ticks=None):
    fig,ax=plt.subplots(figsize=(6.4,4.2))
    g=X.groupby(['scheduler',x])[col]
    s=pd.DataFrame({'med':g.median(),'lo':g.min(),'hi':g.max()}).reset_index()
    if ideal:
        xs=sorted(s[x].unique()); ax.plot(xs,xs,color="#8a8984",ls="--",lw=1.2,label="Offered load")
    for k in ORDER:
        d=s[s.scheduler==k]
        ax.fill_between(d[x],d.lo,d.hi,color=C[k],alpha=0.13,lw=0)
        ax.plot(d[x],d.med,color=C[k],marker=M[k],ms=8,lw=2,label=N[k])
    if logy:
        ax.set_yscale('log'); ax.yaxis.set_major_formatter(mt.FormatStrFormatter('%g')); ax.yaxis.set_minor_formatter(mt.NullFormatter())
        ax.set_yticks(ticks)
        ax.set_ylim(min(ticks)*0.9, max(ticks)*1.1)
    ax.set_xticks(sorted(s[x].unique()))
    ax.set_xlabel(xl); ax.set_ylabel(yl); ax.grid(True,color="#e4e3df",lw=0.8)
    ax.legend(frameon=False,fontsize=10,ncol=5,loc="lower left",bbox_to_anchor=(0,1.0),title="line = median, band = min–max of 5 seeds",title_fontsize=9,alignment="left")
    fig.tight_layout(); fig.savefig(fn,dpi=200); plt.close(fig)


# Usage: run inside a folder that holds A_perrun.csv and B_perrun.csv (see make_perrun.py)
plot(A,'embbLoad','embbThr','Offered eMBB load in the cell (Mbit/s)','Total eMBB throughput (Mbit/s)','A_thr.png',ideal=True)
plot(A,'embbLoad','p99','Offered eMBB load in the cell (Mbit/s)','URLLC p99 delay, worst user (ms)','A_p99.png',logy=True,ticks=[1,2,5,10,20,50,100,200])
plot(B,'urllcLoad','embbThr','Offered URLLC load in the cell (Mbit/s)','Total eMBB throughput (Mbit/s)','B_thr.png')
plot(B,'urllcLoad','p99','Offered URLLC load in the cell (Mbit/s)','URLLC p99 delay, worst user (ms)','B_p99.png',logy=True,ticks=[1,2,5,10,20,50,100,200])

# paired per-seed view at the stress point
S=B[B.urllcLoad==25.6]
fig,ax=plt.subplots(figsize=(6.4,4.2))
for k in ORDER:
    d=S[S.scheduler==k]; ax.scatter(d.p99,d.embbThr,s=70,color=C[k],marker=M[k],label=N[k],zorder=3)
for seed in sorted(S.seed.unique()):
    d=S[S.seed==seed].set_index('scheduler')
    path=[k for k in ["PF","Adaptive","Qos"] if k in d.index]
    ax.plot([d.loc[k,'p99'] for k in path],[d.loc[k,'embbThr'] for k in path],color="#b8b6b0",lw=1,zorder=1)
ax.set_xscale('log'); ax.xaxis.set_major_formatter(mt.FormatStrFormatter('%g')); ax.xaxis.set_minor_formatter(mt.NullFormatter()); ax.set_xticks([1,2,5,10,20,50,100,200])
ax.set_xlabel('URLLC p99 delay, worst user (ms, log)'); ax.set_ylabel('Total eMBB throughput (Mbit/s)'); ax.grid(True,color="#e4e3df",lw=0.8)
ax.legend(frameon=False,fontsize=10,ncol=3,loc="lower left",bbox_to_anchor=(0,1.0),title="one dot per seed; grey line joins PF, Adaptive and QoS of the same seed",title_fontsize=9,alignment="left")
fig.tight_layout(); fig.savefig('B_pairs.png',dpi=200); plt.close(fig)
