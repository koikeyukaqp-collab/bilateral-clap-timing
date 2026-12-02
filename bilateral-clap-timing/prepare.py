from pathlib import Path
import csv,json,zipfile,sys
ZIP_DIRECTORY = Path(sys.argv[1])
ROOT = Path(sys.argv[2])
rows=list(csv.DictReader((ROOT/'sensor_inventory.csv').open(encoding='utf-8-sig')))
excluded={'20250709-132907':'replaced_by_1452','20250715-130508':'aborted','20250715-130509':'aborted','20250715-132719':'aborted','20250715-132717':'aborted','20250731-141215':'aborted','20250731-141218':'aborted','20250806-145622':'aborted_left_only'}
def sec(trial):
    s=trial.split('-')[1]; return int(s[:2])*3600+int(s[2:4])*60+int(s[4:])
manifest=[]; exclusions=[]
for day in sorted(set(r['date'] for r in rows)):
    lr={h:sorted(set(r['trial'] for r in rows if r['date']==day and r['hand']==h and r['trial'] not in excluded)) for h in ('l','r')}
    used=set()
    for trial in lr['l']:
        other=min(lr['r'],key=lambda x:abs(sec(trial)-sec(x)))
        assert abs(sec(trial)-sec(other))<15 and other not in used
        used.add(other)
        selected=[r for r in rows if r['date']==day and ((r['hand']=='l' and r['trial']==trial) or (r['hand']=='r' and r['trial']==other))]
        sensors=sorted(set(r['sensor'] for r in selected)); assert len(selected)==2*len(sensors)
        for r in selected:
            target=ROOT/'raw'/r['archive'].replace('.zip','')/Path(r['member']).name
            target.parent.mkdir(parents=True,exist_ok=True)
            with zipfile.ZipFile(ZIP_DIRECTORY/r['archive']) as z: target.write_bytes(z.read(r['member']))
            manifest.append(dict(trial_id=trial,condition=r['condition'],date=day,group='pair' if len(sensors)==2 else 'trio',sensor=r['sensor'],hand=r['hand'],source=str(target),archive=r['archive'],member=r['member']))
    assert used==set(lr['r'])
for r in rows:
    if r['trial'] in excluded: exclusions.append(dict(archive=r['archive'],member=r['member'],reason=excluded[r['trial']]))
(ROOT/'manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding='utf-8')
(ROOT/'excluded_records.json').write_text(json.dumps(exclusions,ensure_ascii=False,indent=2),encoding='utf-8')
assert len(set(r['trial_id'] for r in manifest))==120 and len(manifest)==600
print('Prepared',len(manifest),'sensor recordings; excluded',len(exclusions))
