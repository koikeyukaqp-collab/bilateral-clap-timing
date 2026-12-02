"""Reviewed bilateral extraction. Exactly two output CSVs; no synthetic times.
Requires numpy. Reads the immutable previous first-pass MATLAB detection results.
"""
from pathlib import Path
import csv,json,hashlib,sys
from apply_single_hand import adopt_measured_time
import numpy as np
SRC = Path(sys.argv[1])
ROOT = Path(sys.argv[2])
CFG = json.loads(Path(sys.argv[3]).read_text(encoding='utf-8-sig'))
WAVE = ROOT / 'waveforms'
WAVE.mkdir(parents=True, exist_ok=True)
overrides = {(r['trial'], r['sensor'], r['clap_no']): r['adopted_hand'] for r in CFG['single_hand_overrides']}
assert len(overrides) == len(CFG['single_hand_overrides'])
override_log = []
records=json.loads((SRC/'detections.json').read_text(encoding='utf-8-sig'))
D={(r['trial_id'],r['sensor'],r['hand']):r for r in records}
raw_cache={}
def raw(r):
    key=r['source']
    if key not in raw_cache:
        a=np.loadtxt(key,delimiter=',',usecols=(1,2,3,4));t=a[:,0];y=np.linalg.norm(a[:,1:],axis=1)
        order=np.argsort(t,kind='stable');t=t[order];y=y[order]
        ut,ix=np.unique(t,return_index=True);y=np.maximum.reduceat(y,ix)
        raw_cache[key]=(ut,y)
    return raw_cache[key]
def align(l,r):
    n,m=len(l),len(r);cost=np.full((n+1,m+1),np.inf);cost[:,0]=np.arange(n+1);cost[0,:]=np.arange(m+1)
    st=np.zeros((n+1,m+1),dtype=np.int8);st[1:,0]=1;st[0,1:]=2;tol=CFG['alignment_tolerance_ms']
    for i in range(1,n+1):
        for j in range(1,m+1):
            delta=abs(l[i-1]-r[j-1]);v=(cost[i-1,j-1]+delta/tol if delta<=tol else np.inf,cost[i-1,j]+1,cost[i,j-1]+1)
            z=0 if v[0]<=v[1] and v[0]<=v[2] else 1 if v[1]<=v[2] else 2;cost[i,j]=v[z];st[i,j]=z
    out=[];i=n;j=m
    while i or j:
        z=st[i,j]
        if z==0:out.append((i-1,j-1));i-=1;j-=1
        elif z==1:out.append((i-1,None));i-=1
        else:out.append((None,j-1));j-=1
    return list(reversed(out))
def excluded(r):return r['trial_id']==CFG['exclude_trial'] and r['sensor'] in CFG['exclude_sensors']
for r in records:
    r['peaks']=[dict(time=float(t),height=float(y),old_no=k+1,method='initial_threshold') for k,(t,y) in enumerate(zip(r['times_ms'],r['heights']))]
removed=[]
for rule in CFG['boundary_exclusions']:
    r=D[rule['trial'],rule['sensor'],rule['hand']];peak=r['peaks'][rule['old_detection_no']-1]
    assert peak['time']==rule['time_ms']
    for bound in ('task_start_ms','task_end_ms'):
        if bound in rule:r[bound]=rule[bound]
    outside=[p for p in r['peaks'] if not r.get('task_start_ms',-np.inf)<=p['time']<=r.get('task_end_ms',np.inf)]
    assert peak in outside
    for p in outside:r['peaks'].remove(p);removed.append((r,p,rule['reason']))
    assert all(r.get('task_start_ms',-np.inf)<=p['time']<=r.get('task_end_ms',np.inf) for p in r['peaks'])
for rule in CFG['artifact_replacements']:
    r=D[rule['trial'],rule['sensor'],rule['hand']]
    peak=next(p for p in r['peaks'] if p['old_no']==rule['old_detection_no'])
    assert peak['time']==rule['time_ms'] and peak['height']>20*np.median([p['height'] for p in r['peaks']])
    r['peaks'].remove(peak);removed.append((r,peak,'extreme_artifact'))
recoveries=[]
for item in CFG['recovery_targets']:
    r=D[item['trial'],item['sensor'],item['hand']];other=D[item['trial'],item['sensor'],'r' if item['hand']=='l' else 'l']
    pt=np.array([p['time'] for p in r['peaks']]);ot=np.array([p['time'] for p in other['peaks']]);initial=pt[0]-ot[0]
    matched=align(pt,ot+initial);offset=float(np.median([pt[i]-ot[j] for i,j in matched if i is not None and j is not None]))
    t,y=raw(r)
    for no in item['claps']:
        expected=ot[no-1]+offset;idx=np.flatnonzero(abs(t-expected)<=CFG['search_half_window_ms']);p=int(idx[np.argmax(y[idx])])
        flank=(abs(t-expected)>=200)&(abs(t-expected)<=400);base=float(np.median(y[flank]));noise=float(1.4826*np.median(abs(y[flank]-base)))
        prominence=float(y[p]-max(min(y[max(0,p-10):p+1]),min(y[p:p+11])))
        secondary=max(r['baseline']+6*r['baseline_noise'],base+CFG['local_noise_multiplier']*noise)
        deviation=float(t[p]-expected)
        accepted=bool(abs(deviation)<=CFG['max_recovery_deviation_ms'] and y[p]>secondary and prominence>CFG['local_noise_multiplier']*noise and min(abs(pt-t[p]))>=CFG['minimum_peak_distance_ms'] and y[p]>y[p-1] and y[p]>=y[p+1])
        ev=dict(trial=item['trial'],sensor=item['sensor'],hand=item['hand'],clap_no=no,expected_ms=expected,candidate_ms=float(t[p]),height=float(y[p]),original_threshold=r['threshold'],secondary_threshold=float(secondary),deviation_ms=deviation,prominence=prominence,local_noise=noise,accepted=accepted,offset_for_search_ms=offset)
        recoveries.append(ev)
        if accepted:r['peaks'].append(dict(time=float(t[p]),height=float(y[p]),old_no=None,method='paired_local_recovery'))
    r['peaks'].sort(key=lambda p:p['time'])
    assert all(np.diff([p['time'] for p in r['peaks']])>0)
R={(r['trial'],r['sensor'],r['hand'],r['clap_no']):r for r in recoveries}
columns=['condition','group','trial_id','individual_id','sensor','clap_no','record_status','left_time_original_ms','right_time_original_ms','left_time_corrected_ms','right_time_corrected_ms','mean_time_ms','right_clock_shift_ms','trial_origin_left_ms','left_old_detection_no','right_old_detection_no','left_method','right_method','left_magnitude','right_magnitude','left_initial_threshold','right_initial_threshold','recovery_hand','recovery_candidate_ms','recovery_deviation_ms','recovery_accepted','imputed','review_note','left_source','right_source']
details=[];simple=[];clocks=[];summaries=[]
def rowbase(r):
    x={k:'' for k in columns};x.update(condition=r['condition'],group=r['group'],trial_id=r['trial_id'],individual_id=r['trial_id']+'_'+r['sensor'],sensor=r['sensor'],imputed=False);return x
def excludedrow(r,p,status):
    x=rowbase(r);hand='left' if r['hand']=='l' else 'right';x.update(record_status=status,review_note=CFG['exclusion_scope_note'] if status=='excluded_trial_sensor_failure' else '解析対象外。元の検出記録を保持。');x[hand+'_time_original_ms']=p['time'];x[hand+'_old_detection_no']=p['old_no'];x[hand+'_magnitude']=p['height'];x[hand+'_method']=p['method'];x[hand+'_source']=r['archive']+'/'+r['member'];details.append(x)
for r in records:
    if excluded(r):
        for p in r['peaks']:excludedrow(r,p,'excluded_trial_sensor_failure')
for r,p,reason in removed:excludedrow(r,p,'excluded_'+reason)
index=[]
for trial in sorted(set(r['trial_id'] for r in records)):
    rr=[r for r in records if r['trial_id']==trial and not excluded(r)]
    if not rr:continue
    sensors=sorted(set(r['sensor'] for r in rr));meta=rr[0]
    offsets=[D[trial,s,'l']['peaks'][0]['time']-D[trial,s,'r']['peaks'][0]['time'] for s in sensors]
    shift=float(np.median(offsets));origin=min(D[trial,s,'l']['peaks'][0]['time'] for s in sensors);spread=float(np.ptp(offsets))
    clocks.append(dict(trial=trial,shift_ms=shift,origin_ms=origin,first_offset_range_ms=spread,clock_review=spread>100))
    panels=[];trial_summary=[]
    for s in sensors:
        l=D[trial,s,'l'];r=D[trial,s,'r'];lt=np.array([p['time'] for p in l['peaks']]);rt=np.array([p['time']+shift for p in r['peaks']]);pairs=align(lt,rt)
        missing=0;map_l={};map_r={}
        adopted_single = []
        for no,(i,j) in enumerate(pairs,1):
            x=rowbase(l);x.update(clap_no=no,right_clock_shift_ms=shift,trial_origin_left_ms=origin,left_initial_threshold=l['threshold'],right_initial_threshold=r['threshold'])
            for name,k,rec,delta,labels in [('left',i,l,0,map_l),('right',j,r,shift,map_r)]:
                x[name+'_source']=rec['archive']+'/'+rec['member']
                if k is None:x[name+'_method']='missing_unresolved';continue
                p=rec['peaks'][k];labels[k]=no
                x[name+'_time_original_ms']=p['time'];x[name+'_time_corrected_ms']=p['time']+delta-origin;x[name+'_old_detection_no']=p['old_no'] or '';x[name+'_magnitude']=p['height'];x[name+'_method']=p['method']
            if i is not None and j is not None:
                x['mean_time_ms']=(x['left_time_corrected_ms']+x['right_time_corrected_ms'])/2
                x['record_status']='paired_recovered' if 'paired_local_recovery' in (x['left_method'],x['right_method']) else 'paired_observed'
            else:x['record_status']='unresolved_one_hand';x['review_note']='片手の時刻が未確定。'
            for hand in ('l','r'):
                if (trial,s,hand,no) in R:
                    ev=R[trial,s,hand,no];x.update(recovery_hand=hand,recovery_candidate_ms=ev['candidate_ms'],recovery_deviation_ms=ev['deviation_ms'],recovery_accepted=ev['accepted'])
                    if not ev['accepted']:x['review_note']='局所最大が対応予測時刻から30〜60ms遅く、衝撃後の揺れの可能性があるため未採用。'
                    else:x['review_note']='反対の手を手掛かりに実測ピークを再検出。補完ではありません。'
            hand = overrides.get((trial, s, no))
            if hand is not None:
                override_log.append(adopt_measured_time(x, hand))
                adopted_single.append((no, hand))
            missing += x['mean_time_ms'] == ''
            details.append(x)
            simple.append({k:x[k] for k in ('condition','group','trial_id','individual_id','sensor','clap_no','mean_time_ms')})
        summ=dict(trial=trial,condition=l['condition'],group=l['group'],sensor=s,left_count=len(lt),right_count=len(rt),clap_slots=len(pairs),missing_means=missing,recovered=sum(p['method']=='paired_local_recovery' for rec in (l,r) for p in rec['peaks']))
        summ['single_hand_adoptions'] = adopted_single
        summaries.append(summ);trial_summary.append(summ);panels.append((s,l,r,map_l,map_r))
    # Full trial overlays. Numbers now denote matched clap slots, not per-hand detection order.
    width=4000;height=350*len(sensors)+80
    svg=[f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}"><rect width="100%" height="100%" fill="white"/>',f'<text x="60" y="30" font-size="24">{trial} / {meta["condition"]}: blue=L, orange=R, green=recovered, red=candidate not used, gray=excluded</text>']
    tmin=min(r['start_ms']+(shift if r['hand']=='r' else 0)-origin for r in rr)/1000;tmax=max(r['end_ms']+(shift if r['hand']=='r' else 0)-origin for r in rr)/1000
    X=lambda t:90+(np.asarray(t)-tmin)/(tmax-tmin)*(width-140)
    for si,(s,l,r,ml,mr) in enumerate(panels):
        top=70+si*350;data=[raw(l),raw(r)];ymax=max(p['height'] for rec in (l,r) for p in rec['peaks'])*1.2;Y=lambda y:top+270-np.minimum(np.asarray(y),ymax)/ymax*230
        summ=trial_summary[si];svg.append(f'<text x="60" y="{top}" font-size="22">{s}: L={summ["left_count"]}, R={summ["right_count"]}, mean missing={summ["missing_means"]}, recovered={summ["recovered"]}</text>')
        for sec in np.arange(np.ceil(tmin/5)*5,tmax,5):
            x=X(sec);svg.append(f'<path d="M{x:.1f},{top+20} V{top+270}" stroke="#ddd"/><text x="{x:.1f}" y="{top+295}" font-size="14">{sec:.0f}s</text>')
        for rec,(t,y),col,labels in zip((l,r),data,('#1264b0','#da6416'),(ml,mr)):
            delta=shift if rec['hand']=='r' else 0;inds=[]
            for st in range(0,len(y),5):
                b=y[st:st+5];inds.extend(sorted(set((st+int(np.argmin(b)),st+int(np.argmax(b))))))
            ix=np.array(inds);pts=' '.join(f'{x:.1f},{v:.1f}' for x,v in zip(X((t[ix]+delta-origin)/1000),Y(y[ix])))
            svg.append(f'<polyline points="{pts}" fill="none" stroke="{col}" opacity="0.65"/><path d="M90,{Y(rec["threshold"]):.1f} H{width-50}" stroke="{col}" stroke-dasharray="5 5" opacity="0.5"/>')
            for k,p in enumerate(rec['peaks']):
                x=X((p['time']+delta-origin)/1000);yp=Y(p['height']);c='#08843d' if p['method']=='paired_local_recovery' else col;labely=yp-10 if rec['hand']=='l' else yp+18
                svg.append(f'<circle cx="{x:.1f}" cy="{yp:.1f}" r="4" fill="white" stroke="{c}" stroke-width="2"/><text x="{x:.1f}" y="{labely:.1f}" fill="{c}" font-size="13" text-anchor="middle">{labels[k]}</text>')
            for ev in recoveries:
                if ev['trial']==trial and ev['sensor']==s and ev['hand']==rec['hand'] and not ev['accepted']:
                    x=X((ev['candidate_ms']+delta-origin)/1000);yp=Y(ev['height']);svg.append(f'<circle cx="{x:.1f}" cy="{yp:.1f}" r="7" fill="none" stroke="red" stroke-width="2"/><text x="{x:.1f}" y="{yp-14:.1f}" fill="red" font-size="16">?{ev["clap_no"]}</text>')
            for rem,p,reason in removed:
                if rem is rec:
                    x=X((p['time']+delta-origin)/1000);yp=Y(p['height']);svg.append(f'<path d="M{x-6:.1f},{yp-6:.1f} l12,12 m-12,0 l12,-12" stroke="gray" stroke-width="3"/><text x="{x:.1f}" y="{yp-12:.1f}" fill="gray" font-size="15">excluded</text>')
    svg.append('</svg>');(WAVE/(trial+'.svg')).write_text('\n'.join(svg),encoding='utf-8')
    label=' / '.join(f'{r["sensor"]}: 左{r["left_count"]}・右{r["right_count"]}・平均欠損{r["missing_means"]}' for r in trial_summary)
    single_label = ' / '.join(f'{r["sensor"]} #{no} ({hand})' for r in trial_summary for no, hand in r['single_hand_adoptions'])
    page=f'''<!doctype html><meta charset="utf-8"><style>body{{font-family:Meiryo,sans-serif;margin:25px;line-height:1.7}}.scroll{{overflow-x:auto}}</style><a href="../00_修正結果.html">一覧へ</a><h1>{trial} / {meta['condition']} / {meta['group']}</h1><p>{label}</p><p>片手採用：{single_label or "なし"}。緑は波形上の再検出候補を示す。</p><p>青＝左、橙＝右、緑＝実測ピークの再検出、赤＝未採用候補、灰色×＝除外ノイズ。番号は左右で共通の拍手番号です。破線は一次検出閾値です。大きな異常値は図の上端で表示を打ち切っています（元の値は詳細CSVに保存）。</p><p>右時計への加算：{shift:.1f} ms。先頭左右差の参加者間範囲：{spread:.1f} ms。{'時計対応を要確認。' if spread>100 else ''} 横軸0は試行内の最初の採用左ピークです。</p><p>表示幅 <input type="range" min="100" max="800" value="100" oninput="document.getElementById('wave').style.width=this.value+'%'"></p><div class="scroll"><img id="wave" style="width:100%;max-width:none" src="{trial}.svg"></div>'''
    (WAVE/(trial+'.html')).write_text(page,encoding='utf-8')
    index.append(f'<tr><td>{meta["condition"]}</td><td>{meta["group"]}</td><td><a href="waveforms/{trial}.html">{trial}</a></td><td>{label}</td></tr>')
    raw_cache.clear();print('BUILT',trial,flush=True)
assert len(override_log) == len(overrides), 'A configured single-hand event was not found'
def writecsv(name,rows,cols):
    with (ROOT/name).open('w',encoding='utf-8-sig',newline='') as f:w=csv.DictWriter(f,fieldnames=cols);w.writeheader();w.writerows(rows)
writecsv('01_拍手時刻_詳細.csv',details,columns);writecsv('02_拍手時刻_左右平均.csv',simple,list(simple[0]))
audit=dict(settings=CFG,single_hand_overrides=override_log,recoveries=recoveries,clocks=clocks,counts=summaries,source_detections_sha256=hashlib.sha256((SRC/'detections.json').read_bytes()).hexdigest())
(ROOT/'review_audit.json').write_text(json.dumps(audit,ensure_ascii=False,indent=2),encoding='utf-8')
# Cross-check measured times, mean definition, no implicit imputation, and CSV export.
for x in details:
    for hand,h in (('left','l'),('right','r')):
        if x[hand+'_time_original_ms']!='':
            rec=D[x['trial_id'],x['sensor'],h]
            assert x[hand+'_time_original_ms'] in [p['time'] for p in rec['peaks']]+[p['time'] for rr,p,reason in removed if rr is rec]
    if x['record_status'].startswith('single_hand_observed_'):
        hand = x['record_status'].rsplit('_', 1)[1]
        assert x['mean_time_ms'] == x[hand + '_time_corrected_ms']
    elif x['mean_time_ms'] != '':
        assert x['mean_time_ms'] == (x['left_time_corrected_ms'] + x['right_time_corrected_ms']) / 2
    if x['record_status']=='unresolved_one_hand':assert x['mean_time_ms']==''
for ev in recoveries:
    t,y=raw(D[ev['trial'],ev['sensor'],ev['hand']]);p=np.flatnonzero(t==ev['candidate_ms']);assert len(p)==1 and abs(y[p[0]]-ev['height'])<1e-8
by_person={}
for x in simple:by_person.setdefault(x['individual_id'],[]).append(x)
for rr in by_person.values():
    assert [x['clap_no'] for x in rr]==list(range(1,len(rr)+1));tt=[x['mean_time_ms'] for x in rr if x['mean_time_ms']!=''];assert all(np.diff(tt)>0)
assert len(list(ROOT.glob('*.csv')))==2
verification=dict(trials=len(clocks),person_trial_records=len(summaries),mean_rows=len(simple),mean_missing=sum(r['mean_time_ms']=='' for r in simple),single_hand_observed=len(override_log),recovered=sum(r['accepted'] for r in recoveries),unresolved=sum(not r['accepted'] for r in recoveries),excluded_motion_peaks=sum('motion' in reason for _,_,reason in removed),excluded_extreme_artifacts=sum(reason=='extreme_artifact' for _,_,reason in removed),excluded_sensor_records=sum(excluded(r) for r in records),csv_count=2,checks_passed=True)
(ROOT/'verification.json').write_text(json.dumps(verification,ensure_ascii=False,indent=2),encoding='utf-8')
reviewtable=''.join(f'<tr><td>{r["trial"]} / {r["sensor"]} / {r["hand"]}</td><td>{r["clap_no"]}</td><td>{r["deviation_ms"]:.0f} ms</td><td>{"実測ピークを再検出" if r["accepted"] else "再探索候補を採用せず"}</td></tr>' for r in recoveries)
doc=f'''<!doctype html><meta charset="utf-8"><title>吉井データ・確認修正版</title><style>body{{font-family:Meiryo,sans-serif;max-width:1400px;margin:30px auto;line-height:1.8}}td,th{{border:1px solid #ccc;padding:7px}}table{{border-collapse:collapse}}h1,h2{{color:#214864}}</style><h1>拍手時刻：波形確認を反映した修正版</h1><p>解析対象：{verification['trials']}試行・{verification['person_trial_records']}人分の試行内記録。同一参加者の繰り返し参加を含みます。最終時刻は{verification['mean_rows']}個。片手採用は{verification['single_hand_observed']}箇所、空欄は{verification['mean_missing']}箇所。回数合わせや人工的な時刻の補完はしていません。</p><h2>CSVは2種類</h2><ol><li><a href="01_拍手時刻_詳細.csv">詳細版</a>：左右の元時刻・補正後時刻・平均、旧検出番号、閾値、再検出候補、採否理由、元ファイル。除外センサと除外ノイズも record_status で区別して保持。</li><li><a href="02_拍手時刻_左右平均.csv">左右平均の簡潔版</a>：条件、人数条件、試行、試行内個人ID、センサ、拍手番号、平均時刻（ms）。採用対象の最終時刻を保存。指定5箇所は片手の実測時刻。</li></ol><p>mean_time_ms は通常（左の補正後時刻＋右の補正後時刻）÷2。指定5箇所は採用側の補正後時刻。単位ms、試行内の最初の採用左ピークを0とします。右の補正は、各参加者の最初の採用左右ピーク差の試行内中央値を共通加算。参加者間の時刻差を保持します。individual_idは試行×センサの識別子であり、実験全体を通じた人物IDではありません。</p><h2>修正内容</h2><p>①②：反対の手のピークと、対応済み左右ピークの時刻差中央値を使い、欠落箇所の±150msだけを再探索。前後200〜400msの合成加速度の中央値・MADから局所閾値を設定し、3倍ノイズを超える高さ・突出と、既存ピークから500ms以上の間隔を確認しました。候補の時刻差が±20ms以内の6箇所を実測として再検出。30〜60ms遅れた3箇所は衝撃後の揺れと区別しにくいため未採用です。20msは今回の保守的なレビュー設定で、一般に確立した判定基準ではありません。両手とも検出されない拍手はこの方法では回復できません。</p><p>③：{CFG['exclude_trial']}は試行全体（A・B）を除外。④：8/6 13:59のEの左右先頭ノイズ2点、8/7 14:17のEの左末尾ノイズ1点を除外。対象記録に明示的な開始・終了時刻を設定してから時計補正・番号付けを再計算。追加で、7/9 14:13のB・177拍目と8/7 14:29のE・8拍目（どちらも右）で、通常ピーク中央値の約37倍・88倍の異常値を除外し、反対の手と一致する時刻にある実測ピークを再検出しました。この2箇所では候補は旧閾値を超えており、最短ピーク間隔によって大きい異常値が優先された状態でした。他の正常記録は元のピークを保持しています。20250731-130452はユーザー指定により試行全体（A・B）を除外しました。</p><table><tr><th>試行・センサ・手</th><th>拍手番号</th><th>対応予測からの差</th><th>処理</th></tr>{reviewtable}</table><p><a href="missing_windows.svg">9箇所の拡大図（赤丸は候補。未採用も含む）</a>：この拡大図だけは青＝検出漏れ側、橙＝反対の手。時刻比較のため各個人の通常の左右差を補正しています。破線は旧閾値です。</p><p>時計差の速度成分は補正していません。最初の左右差が参加者間で異なる試行は各ページに注意表示を残しています。結果の整合性検証は完了していますが、再検出の6箇所も拡大図で確認できます。</p><p><a href="additional_mismatch_windows.svg">追加2箇所の異常値の波形</a>（大きい異常値のため通常の拍手ピークが小さく表示されています）。</p><h2>全試行の波形</h2><p>番号は左右で共通の拍手番号へ変更。表示幅スライダーで拡大できます。</p><table><tr><th>条件</th><th>人数</th><th>試行</th><th>結果</th></tr>{''.join(index)}</table>'''
(ROOT/'00_修正結果.html').write_text(doc,encoding='utf-8')
print(json.dumps(verification,ensure_ascii=False),flush=True)


