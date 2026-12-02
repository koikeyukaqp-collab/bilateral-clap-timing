from pathlib import Path
import zipfile, io, csv, json, sys
import numpy as np

ZIP_DIRECTORY = Path(sys.argv[1])
OUT = Path(sys.argv[2])
OUT.mkdir(parents=True, exist_ok=True)
conditions = {'20250708':'onbeat','20250709':'onbeat','20250715':'offbeat','20250731':'offbeat','20250806':'subdivision','20250807':'subdivision'}
rows=[]
others=[]
for day, condition in conditions.items():
    for hand in ('l','r'):
        archive=ZIP_DIRECTORY/f'{day}_{hand}.zip'
        with zipfile.ZipFile(archive) as z:
            for entry in z.infolist():
                if entry.is_dir(): continue
                if not entry.filename.lower().endswith('.csv'):
                    others.append({'archive':archive.name,'member':entry.filename,'bytes':entry.file_size})
                    continue
                raw=z.read(entry)
                a=np.loadtxt(io.BytesIO(raw),delimiter=',',usecols=(1,2,3,4))
                t=a[:,0]; dt=np.diff(t)
                p=Path(entry.filename)
                rows.append(dict(date=day,condition=condition,hand=hand,archive=archive.name,member=entry.filename,trial=p.parent.name,sensor=p.name.split('_')[0],n=len(t),start_ms=t[0],end_ms=t[-1],duration_s=(t[-1]-t[0])/1000,median_dt_ms=np.median(dt),nonpositive_dt=int(sum(dt<=0)),large_gaps=int(sum(dt>20)),nonfinite=int(np.sum(~np.isfinite(a))),max_accel=float(np.max(np.linalg.norm(a[:,1:],axis=1)))))
        print(archive.name, 'read',flush=True)
with (OUT/'sensor_inventory.csv').open('w',encoding='utf-8-sig',newline='') as f:
    w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
(OUT/'other_zip_members.json').write_text(json.dumps(others,ensure_ascii=False,indent=2),encoding='utf-8')
groups={}
for r in rows: groups.setdefault((r['date'],r['hand'],r['trial']),[]).append(r)
trials=[]
for (day,hand,trial),rr in sorted(groups.items()):
    trials.append(dict(date=day,condition=conditions[day],hand=hand,trial=trial,sensors=' '.join(sorted(r['sensor'] for r in rr)),n_sensors=len(rr),min_duration_s=min(r['duration_s'] for r in rr),max_duration_s=max(r['duration_s'] for r in rr),first_timestamp_ms=min(r['start_ms'] for r in rr)))
with (OUT/'recording_inventory.csv').open('w',encoding='utf-8-sig',newline='') as f:
    w=csv.DictWriter(f,fieldnames=list(trials[0]));w.writeheader();w.writerows(trials)
for r in trials: print(r['date'],r['hand'],r['trial'],r['sensors'],round(r['min_duration_s'],1))
print('TOTAL',len(rows),'CSVs;',len(trials),'hand-recordings')
