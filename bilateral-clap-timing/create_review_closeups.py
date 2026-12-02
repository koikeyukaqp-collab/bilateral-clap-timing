from pathlib import Path
import json,numpy as np
import sys
ROOT = Path(sys.argv[1])
OUT = Path(sys.argv[2])
OUT.mkdir(parents=True, exist_ok=True)
recs=json.loads((ROOT/'detections.json').read_text(encoding='utf-8-sig'))
d={(r['trial_id'],r['sensor'],r['hand']):r for r in recs}
targets=[('20250708-133944','C','l',[38,39]),('20250708-144758','C','r',[113]),('20250709-140338','C','r',[140]),('20250709-143054','C','r',[115]),('20250806-144742','E','r',[149]),('20250807-144802','D','r',[41]),('20250807-152849','E','r',[164]),('20250807-153312','F','l',[26])]
import sys
additional='--additional' in sys.argv
if additional: targets=[('20250709-141316','B','r',[177]),('20250807-142908','E','r',[8])]
results=[];svg=['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1800 2700"><rect width="100%" height="100%" fill="white"/>']
row=0
for trial,sensor,hand,nos in targets:
    r=d[trial,sensor,hand];other=d[trial,sensor,'r' if hand=='l' else 'l']
    rt=np.array(r['times_ms']);ot=np.array(other['times_ms']);offset=rt[0]-ot[0]
    deltas=[rt[np.argmin(abs(rt-(v+offset)))]-v for v in ot if min(abs(rt-(v+offset)))<250]
    offset=float(np.median(deltas))
    a=np.loadtxt(r['source'],delimiter=',',usecols=(1,2,3,4));t=a[:,0];y=np.linalg.norm(a[:,1:],axis=1)
    b=np.loadtxt(other['source'],delimiter=',',usecols=(1,2,3,4));bt=b[:,0]+offset;by=np.linalg.norm(b[:,1:],axis=1)
    for no in nos:
        center=ot[no-1]+offset;use=(t>=center-150)&(t<=center+150);idx=np.where(use)[0];p=idx[np.argmax(y[idx])]
        flank=(abs(t-center)>=200)&(abs(t-center)<=400);base=np.median(y[flank]);noise=1.4826*np.median(abs(y[flank]-base))
        res=dict(trial=trial,sensor=sensor,hand=hand,clap_no=no,expected_ms=center,peak_ms=t[p],peak_value=y[p],threshold=r['threshold'],baseline=r['baseline'],local_baseline=base,local_noise=noise,excess=y[p]-base,offset=offset,dt_from_expected=t[p]-center)
        results.append(res);print(res)
        xmin=center-1600;xmax=center+1600;sel=(t>=xmin)&(t<=xmax);bs=(bt>=xmin)&(bt<=xmax);ymax=max(max(y[sel]),max(by[bs]),r['threshold'])*1.2
        top=300*row;row+=1
        X=lambda z:100+(z-xmin)/(xmax-xmin)*1600
        Y=lambda z:top+270-z/ymax*210
        svg.append(f'<text x="30" y="{top+25}" font-size="22">{trial} / {sensor} / missing {hand} #{no}; blue=missing hand, orange=other; threshold={r["threshold"]:.0f}</text>')
        for tx,yy,col in ((t[sel],y[sel],'#1264b0'),(bt[bs],by[bs],'#d95c19')):
            pts=' '.join(f'{X(x):.1f},{Y(v):.1f}' for x,v in zip(tx,yy));svg.append(f'<polyline points="{pts}" fill="none" stroke="{col}" stroke-width="2"/>')
        svg.append(f'<path d="M100,{Y(r["threshold"]):.1f} H1700" stroke="blue" stroke-dasharray="5 5"/><circle cx="{X(t[p]):.1f}" cy="{Y(y[p]):.1f}" r="7" fill="none" stroke="red"/><path d="M{X(center):.1f},{top+40} V{top+270}" stroke="gray" stroke-dasharray="3 3"/>')
svg.append('</svg>');
if additional: svg[0]=svg[0].replace('1800 2700','1800 600')
(OUT/('additional_mismatch_windows.svg' if additional else 'missing_windows.svg')).write_text('\n'.join(svg),encoding='utf-8')
(OUT/('additional_mismatch_inspection.json' if additional else 'missing_inspection.json')).write_text(json.dumps(results,ensure_ascii=False,indent=2),encoding='utf-8')
for trial,sensor in [('20250806-135900','E'),('20250807-141712','E'),('20250731-130452','A')]:
    for hand in ('l','r'):
        r=d[trial,sensor,hand];print('EDGE',trial,sensor,hand,list(zip(r['times_ms'][:4],r['heights'][:4])),list(zip(r['times_ms'][-4:],r['heights'][-4:])))
