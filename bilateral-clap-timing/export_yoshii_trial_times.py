"""Export the reviewed bilateral mean table as one wide CSV per trial.
Usage: python export_yoshii_trial_times.py input_csv output_directory
"""
from pathlib import Path
from collections import defaultdict,Counter
import csv,json,hashlib,sys,shutil

SOURCE = Path(sys.argv[1])
OUT = Path(sys.argv[2])
CONDITIONS={'onbeat':'オンビート','offbeat':'オフビート','subdivision':'サブディビジョン'}
with SOURCE.open(encoding='utf-8-sig',newline='') as f: source=list(csv.DictReader(f))
trials=defaultdict(list)
for r in source:trials[r['condition'],r['trial_id']].append(r)
assert len(trials)==119 and not any(t=='20250731-130452' for c,t in trials)
planned=[];used=set();metadata=[];missing=0;cells=0
time_counts=Counter((c,t.split('-')[1]) for c,t in trials)
for (condition,trial),rr in sorted(trials.items()):
    sensors=sorted({r['sensor'] for r in rr});groups={r['group'] for r in rr}
    assert len(groups)==1 and len(sensors)==({'pair':2,'trio':3}[next(iter(groups))])
    names=list('ABC')[:len(sensors)]
    lookup={(int(r['clap_no']),r['sensor']):r['mean_time_ms'] for r in rr}
    assert len(lookup)==len(rr)
    numbers=sorted({k for k,s in lookup});assert numbers==list(range(1,max(numbers)+1))
    assert all((n,s) in lookup for n in numbers for s in sensors)
    date,time=trial.split('-');filename=time+('_'+date if time_counts[condition,time]>1 else '')+'.csv'
    relative=Path(CONDITIONS[condition])/filename
    assert relative not in used, f'Duplicate time filename: {relative}'
    used.add(relative)
    table=[['拍手番号']+names]+[[str(n)]+[lookup[n,s] for s in sensors] for n in numbers]
    missing+=sum(value=='' for row in table[1:] for value in row[1:]);cells+=len(rr)
    planned.append((relative,table))
    metadata.append(dict(file=str(relative),trial_id=trial,condition=condition,group=next(iter(groups)),columns_to_original_sensors=dict(zip(names,sensors)),n_claps=len(numbers)))
# Check collisions before writing any file; do not silently replace earlier exports.
for relative,table in planned:
    if (OUT/relative).exists():raise FileExistsError(OUT/relative)
OUT.mkdir(parents=True,exist_ok=True)
for relative,table in planned:
    p=OUT/relative;p.parent.mkdir(exist_ok=True)
    with p.open('w',encoding='utf-8-sig',newline='') as f:csv.writer(f).writerows(table)
    with p.open(encoding='utf-8-sig',newline='') as f:assert list(csv.reader(f))==table
assert cells==len(source)==53938 and missing==0
counts=Counter(CONDITIONS[c] for c,t in trials)
audit=dict(source=str(SOURCE),source_sha256=hashlib.sha256(SOURCE.read_bytes()).hexdigest(),unit='ms',time_origin='試行内の最初の採用左ピークを0とする補正後時刻。左右の算術平均。',trial_count=len(trials),counts_by_condition=dict(counts),data_cells=cells,blank_cells=missing,trials=metadata,all_checks_passed=True)
(OUT/'列の対応と検証.json').write_text(json.dumps(audit,ensure_ascii=False,indent=2),encoding='utf-8')
(OUT/'説明.txt').write_text('''試行別の拍手時刻（左右平均）

オンビート・オフビート・サブディビジョンの3フォルダに、各試行の時刻を名前にしたCSVを保存しています。
例：131210.csv は13時12分10秒に記録を開始した試行です。
同じ条件内で別の日に同時刻の試行がある場合のみ、133917_20250715.csv のように日付を付けています。
日付を含む元の試行IDは「列の対応と検証.json」で確認できます。

1行目：拍手番号,A,B （3人条件はCも追加）
2行目以降：拍手番号と、各個人の補正後の左右平均時刻。
単位はmsです。元の左右平均CSVから並べ替えたもので、値の再計算・丸めはしていません。
横軸0は試行内の最初の採用左ピークです。左右平均なので、ごく小さい負の値になる場合があります。
ユーザー指定の5セルは正常側の片手実測時刻を採用しています。その他は左右平均です。詳細CSVのrecord_statusで区別できます。

A・B・Cは各試行内の列名です。元のセンサA・B・Cはそのまま、D・E・Fは順にA・B・Cへ表記を変更しています。
日付・試行をまたぐ同じ人物を表す名前ではありません。対応はJSONに記録しています。
20250731-130452は試行全体を除外しており、ここには含まれません。

元の詳細CSV・左右平均CSVは「確認修正_20261104」に残しています。
再作成コード：export_yoshii_trial_times.py。入力CSVと新しい出力フォルダを引数で指定してください。
''',encoding='utf-8-sig')
print(json.dumps({k:v for k,v in audit.items() if k!='trials'},ensure_ascii=False,indent=2))
