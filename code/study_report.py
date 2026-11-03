"""Coverage-first study reports: missing jobs, paired seed effects, costs and fixed-round curves."""
import argparse
from collections import defaultdict
import csv
import json
from pathlib import Path
import statistics
from filtering import TASKS, read_jsonl, write_new
from study import load_lock, verify_evaluation

OUTCOMES=('macro_accuracy','worst_task_accuracy','rare_task_accuracy','weighted_accuracy')


def stats(values):
    values=[x for x in values if x is not None]
    return {'n':len(values),'mean':statistics.mean(values) if values else None,
            'sample_sd':statistics.stdev(values) if len(values)>1 else None}


def rows_for(root,lock,suite):
    rows=[];coverage=[]
    for job in lock['payload']['jobs']:
        entries=suite['jobs'].get(job['id'],[])
        completed=[e for e in entries if e['status']=='complete']
        entry=completed[-1] if completed else None
        state=evaluation=None
        if entry:
            directory=root/entry['directory'];state=json.loads((directory/'run.json').read_text())
            p=root/entry['evaluation'];verify_evaluation(p,read_jsonl(directory/'questions.jsonl'),job,lock)
            evaluation=json.loads((p/'evaluation.json').read_text())
        coverage.append({**job,'status':'complete' if entry else (entries[-1]['status'] if entries else 'not_run'),
                         'attempts':len(entries),'infeasible_arms':[a for a,rs in state['trajectories'].items() if rs[-1]['status']=='infeasible'] if state else []})
        for arm in job['arms']:
            for r in lock['payload']['plan']['evaluation_rounds']:
                key='frozen-r0' if r==0 else f'{arm}-r{r}'
                row={'job':job['id'],'tier':job['tier'],'seed':job['seed'],'frequency':':'.join(map(str,job['weights'])),
                     'retention':job['retention'],'arm':arm,'round':r,'status':'not_run',
                     **{k:None for k in OUTCOMES},**{t:None for t in TASKS}}
                if evaluation and key in evaluation['metrics']:
                    m=evaluation['metrics'][key];frozen=evaluation['metrics']['frozen-r0']
                    row.update(status='complete',**{k:m[k] for k in OUTCOMES},**m['task_accuracy'])
                    for k in OUTCOMES: row['delta_'+k]=m[k]-frozen[k] if m[k] is not None else None
                    if r:
                        report=state['trajectories'][arm][r-1];training=report['training'];cells=report['audit']['groups'][0]['cells']
                        row.update(accepted_task_tv=report['audit']['groups'][0]['tv_tasks_accepted_vs_proposed'],
                                   accepted_count=sum(c['accepted'] for c in cells),training_sequences=sum(training['sample_exposure'].values()),
                                   loss_tokens=sum(training['loss_token_exposure'].values()),
                                   repeat_fraction=training['repeat_fraction'],unique_prompts=training['unique_training_prompts'],
                                   train_seconds=training['seconds'],peak_allocated_bytes=report['peak_allocated_bytes'])
                        cost_path=directory/'shared-initial-candidates.cost.json' if r==1 else directory/arm/f'round-{r}'/'candidates.cost.json'
                        cost=json.loads(cost_path.read_text())
                        row.update(candidate_input_tokens=cost['input_tokens'],candidate_generated_tokens=cost['generated_tokens'],
                                   candidate_seconds=cost['seconds'],candidate_generation_shared=(r==1))
                        for t in TASKS:
                            row['accepted_'+t]=sum(c['accepted'] for c in cells if c['task']==t)
                            row['sampled_'+t]=training['sample_exposure'].get(t,0)
                            row['tokens_'+t]=training['loss_token_exposure'].get(t,0)
                elif evaluation: row['status']='missing_after_infeasible'
                elif entries: row['status']='failed_or_incomplete'
                rows.append(row)
    return rows,coverage


def aggregate(rows,expected_seeds):
    groups=defaultdict(list)
    for row in rows: groups[(row['frequency'],row['retention'],row['arm'],row['round'])].append(row)
    output=[]
    for (frequency,retention,arm,r),rs in sorted(groups.items()):
        completed=[x for x in rs if x['status']=='complete']
        output.append({'frequency':frequency,'retention':retention,'arm':arm,'round':r,
            'seeds_observed':[x['seed'] for x in completed],'seeds_missing':sorted(set(expected_seeds)-{x['seed'] for x in completed}),
            'outcomes':{k:stats([x[k] for x in completed]) for k in OUTCOMES}})
    return output


def paired(rows,expected_seeds):
    lookup={(x['frequency'],x['retention'],x['arm'],x['round'],x['seed']):x for x in rows if x['status']=='complete'}
    comparisons=[]
    settings=sorted({(x['frequency'],x['retention'],x['round']) for x in rows})
    for freq,ret,r in settings:
        contrasts=[('balanced_correct','pooled_correct',ret,ret)]
        if ret=='current': contrasts.append(('pooled_correct','unfiltered',ret,ret))
        if ret in ('cumulative','replay'):
            contrasts +=[(a,a,ret,'current') for a in ('pooled_correct','balanced_correct')]
        for a,b,ret_a,ret_b in contrasts:
            pairs=[(s,lookup.get((freq,ret_a,a,r,s)),lookup.get((freq,ret_b,b,r,s))) for s in expected_seeds]
            valid=[(s,x,y) for s,x,y in pairs if x and y]
            comparisons.append({'frequency':freq,'retention':ret,'round':r,'contrast':f'{a}/{ret_a} - {b}/{ret_b}',
                'paired_seeds':[s for s,_,_ in valid],'missing_seeds':[s for s,x,y in pairs if not x or not y],
                'outcomes':{k:stats([x[k]-y[k] for _,x,y in valid if x[k] is not None and y[k] is not None]) for k in OUTCOMES}})
    return comparisons


def report(root,output,plots=False):
    root=Path(root);out=Path(output);lock=load_lock(root,check_code=False)
    suite=json.loads((root/'suite.json').read_text())
    if suite['lock_sha256']!=lock['sha256']: raise ValueError('Suite and lock differ')
    rows,coverage=rows_for(root,lock,suite);expected=lock['payload']['plan']['training_seeds']
    summary=aggregate(rows,expected);contrasts=paired(rows,expected)
    completed=[c for c in coverage if c['status']=='complete']
    cooccurrences=[{'job':r['job'],'arm':r['arm'],'round':r['round'],'weighted_change':r['delta_weighted_accuracy'],'rare_change':r['delta_rare_task_accuracy']} for r in rows if r['status']=='complete' and r['round'] and r['delta_rare_task_accuracy'] is not None and r['delta_weighted_accuracy']>0 and r['delta_rare_task_accuracy']<0]
    result={'lock_sha256':lock['sha256'],'test_viewed':suite['test_viewed'],'planned_jobs':len(coverage),'completed_jobs':len(completed),
            'core_complete':all(c['status']=='complete' and not c['infeasible_arms'] for c in coverage if c['tier']=='core'),
            'coverage':coverage,'aggregates':summary,'paired_contrasts':contrasts,'weighted_up_rare_down_cases':cooccurrences,
            'interpretation':'Descriptive fixed-round results. Missing seeds are not zeros; n<3 is incomplete. Seed SD is not a significance test.'}
    physical_costs=[]
    for p in sorted((root/'jobs').rglob('*.cost.json')):
        c=json.loads(p.read_text());physical_costs.append({'file':p.relative_to(root).as_posix(),**c})
    result['physical_generation_cost']={'executed_calls':len(physical_costs),
        'seconds':sum(c['seconds'] for c in physical_costs),'input_tokens':sum(c['input_tokens'] for c in physical_costs),
        'generated_tokens':sum(c['generated_tokens'] for c in physical_costs),
        'note':'Each actual cost file counted once, including any failed attempts; excludes shared candidate reuse. Training costs remain separate.',
        'calls':physical_costs}
    out.mkdir(parents=True,exist_ok=False);write_new(out/'summary.json',result)
    keys=sorted(set().union(*(r.keys() for r in rows)))
    with (out/'per-seed-round.csv').open('x',newline='',encoding='utf-8') as f:
        writer=csv.DictWriter(f,fieldnames=keys);writer.writeheader();writer.writerows(rows)
    def fmt(x): return '—' if x is None else f'{100*x:.2f}'
    lines=['# DATA8014 locked study report','',f"Protocol: `{lock['sha256']}`",'',f"Completed {len(completed)}/{len(coverage)} planned jobs; core complete: {result['core_complete']}.",
           '','Missing cells are retained. Mean/sample SD describe training seeds on one fixed question bank; no significance claim.',
           '','## Job coverage','','| Job | Tier | Status | Infeasible arms |','|---|---|---|---|']
    lines += [f"| {c['id']} | {c['tier']} | {c['status']} | {', '.join(c['infeasible_arms']) or '—'} |" for c in coverage]
    lines+=['','## Final-round test outcomes','','Percentages; n is observed seeds. Blank SD for n=1.','','| Frequency | Retention | Arm | n | Macro mean ± sample SD | Worst mean ± sample SD | Rare mean ± sample SD |','|---|---|---|---:|---|---|---|']
    for s in summary:
        if s['round']!=lock['payload']['training_config']['rounds']: continue
        outcomes=s['outcomes']
        text=[f"{fmt(outcomes[k]['mean'])} ± {fmt(outcomes[k]['sample_sd'])}" for k in OUTCOMES[:3]]
        lines.append(f"| {s['frequency']} | {s['retention']} | {s['arm']} | {outcomes['macro_accuracy']['n']} | {' | '.join(text)} |")
    lines+=['','## Attribution limits','','Filtering shares, sampled sequence exposure, and loss-token counts are separate. Oracle adds supervision. Replay uses initial truths. Later-round pools are arm-specific. Rare is undefined under uniform proposals. All prescribed rounds are retained; no best-round selection.','',f'Weighted-up/rare-down cases: {len(cooccurrences)} seed/arm/round observations; inspect the JSON rather than treating these repeated measurements as independent experiments.','']
    (out/'REPORT.md').write_text('\n'.join(lines),encoding='utf-8')
    (out/'README.md').write_text('# Generated study analysis\n\nREPORT.md summarizes coverage and final-round results; summary.json contains all rounds, paired effects and missing seeds; per-seed-round.csv contains raw outcome/exposure rows. Figures use fixed-round curves, without checkpoint selection.\n')
    if plots: draw(summary,out)
    return result


def draw(summary,out):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    settings=sorted({(s['frequency'],s['retention']) for s in summary if s['outcomes']['macro_accuracy']['n']})
    for freq,ret in settings:
        fig,axes=plt.subplots(1,2,figsize=(10,3.6),sharex=True)
        for arm in sorted({s['arm'] for s in summary}):
            rows=sorted((s for s in summary if s['frequency']==freq and s['retention']==ret and s['arm']==arm and s['outcomes']['macro_accuracy']['n']),key=lambda s:s['round'])
            for ax,key,title in zip(axes,OUTCOMES[:2],('Macro accuracy','Worst-task accuracy')):
                if not rows: continue
                xs=[r['round'] for r in rows];ys=[r['outcomes'][key]['mean']*100 for r in rows]
                ax.plot(xs,ys,marker='o',label=arm)
                if all(r['outcomes'][key]['n']>1 for r in rows):
                    sd=[r['outcomes'][key]['sample_sd']*100 for r in rows];ax.fill_between(xs,[v-s for v,s in zip(ys,sd)],[v+s for v,s in zip(ys,sd)],alpha=.12)
                ax.set(title=title,xlabel='Round',ylabel='Test accuracy (%)',xticks=xs,ylim=(0,100));ax.grid(alpha=.2)
        n=sorted({s['outcomes']['macro_accuracy']['n'] for s in summary if s['frequency']==freq and s['retention']==ret and s['outcomes']['macro_accuracy']['n']})
        fig.suptitle(f'Proposal {freq} | {ret} | observed seeds {n} (planned 3)')
        axes[-1].legend(fontsize=7);fig.tight_layout()
        stem=f"curves-q{freq.replace(':','')}-{ret}"
        fig.savefig(out/(stem+'.png'),dpi=180);fig.savefig(out/(stem+'.pdf'));plt.close(fig)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--study',required=True);p.add_argument('--output',required=True);p.add_argument('--plots',action='store_true')
    a=p.parse_args();r=report(a.study,a.output,a.plots);print(json.dumps({'completed_jobs':r['completed_jobs'],'planned_jobs':r['planned_jobs'],'core_complete':r['core_complete']}))
