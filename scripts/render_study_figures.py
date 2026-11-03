"""Publication figures from verified aggregates; label actual seed IDs and sample counts."""
import argparse
import hashlib
import json
from pathlib import Path


def render(source,output):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    source=Path(source);out=Path(output);out.mkdir(parents=True,exist_ok=False)
    data=json.loads(source.read_text());summary=data['aggregates']
    settings=sorted({(s['frequency'],s['retention']) for s in summary if s['outcomes']['macro_accuracy']['n']})
    labels={'balanced_correct':'Task-balanced correct','pooled_correct':'Pooled correct','oracle':'Oracle continuation','unfiltered':'Unfiltered'}
    colors={'balanced_correct':'#0072B2','pooled_correct':'#009E73','oracle':'#E69F00','unfiltered':'#D55E00'}
    for freq,ret in settings:
        selected=[s for s in summary if s['frequency']==freq and s['retention']==ret and s['outcomes']['macro_accuracy']['n']]
        seeds=sorted(set().union(*(set(s['seeds_observed']) for s in selected)))
        fig,axes=plt.subplots(1,2,figsize=(10,3.8),sharex=True)
        for arm in labels:
            rows=sorted((s for s in selected if s['arm']==arm),key=lambda s:s['round'])
            if not rows:continue
            for ax,key,title in zip(axes,['macro_accuracy','worst_task_accuracy'],['Macro accuracy','Worst-task accuracy']):
                xs=[s['round'] for s in rows];ys=[s['outcomes'][key]['mean']*100 for s in rows]
                ax.plot(xs,ys,marker='o',color=colors[arm],label=labels[arm])
                if all(s['outcomes'][key]['n']>1 for s in rows):
                    sd=[s['outcomes'][key]['sample_sd']*100 for s in rows]
                    ax.fill_between(xs,[y-d for y,d in zip(ys,sd)],[y+d for y,d in zip(ys,sd)],color=colors[arm],alpha=.12)
                ax.set(title=title,xlabel='Round',ylabel='Test accuracy (%)',xticks=xs,ylim=(0,100));ax.grid(alpha=.2)
        fig.suptitle(f'Proposal {freq} | {ret} | observed seed IDs {seeds}; planned n=3',fontsize=12)
        fig.text(.5,.015,'Only completed seed/condition cells shown. No SD band for n=1; all prescribed rounds retained.',ha='center',fontsize=8)
        axes[1].legend(fontsize=8,loc='upper left');fig.tight_layout(rect=(0,.04,1,.97))
        stem=f"q{freq.replace(':','')}-{ret}"
        fig.savefig(out/(stem+'.png'),dpi=180);fig.savefig(out/(stem+'.pdf'));plt.close(fig)
    (out/'provenance.json').write_text(json.dumps({'source_summary_sha256':hashlib.sha256(source.read_bytes()).hexdigest(),'lock_sha256':data['lock_sha256'],'presentation_only':True},indent=2)+'\n')
    (out/'README.md').write_text('# Study figures\n\nRendered from independently verified aggregates; titles show actual seed IDs. Only completed cells shown. Frozen training/evaluation source and original archived report remain unchanged.\n')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--summary',required=True);p.add_argument('--output',required=True)
    a=p.parse_args();render(a.summary,a.output)
