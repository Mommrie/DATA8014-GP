"""Self-contained Colab study: freeze, execute selected planned jobs, report and export."""
import json
from pathlib import Path
from build_multiround_notebook import build_multi

ROOT=Path(__file__).resolve().parents[1]


def build_study():
    previous=build_multi();cells=[]
    def add(kind,text):
        value={'cell_type':kind,'metadata':{},'source':text.splitlines(True)}
        if kind=='code':value.update(execution_count=None,outputs=[])
        cells.append(value)
    add('markdown','# DATA8014 4.6c：锁定协议、运行与报告\n\n默认不启动训练。源码/配置/完整题库/27项实验矩阵在首次test解码前锁定。6项core、9项任务身份rotation、12项retention；支持按job恢复。尚未完成的cell明确保留。')
    add('code',''.join(previous['cells'][1]['source']))
    add('markdown','## 上传10-30合并包、安装依赖、检查和恢复\n与多轮入口相同。GPU仅在显式开启运行后使用。')
    add('code',''.join(previous['cells'][3]['source']))
    add('markdown','## 冻结协议\n冻结后不改源码/设置或按test挑round；修订需另标研究状态。')
    add('code',"""STUDY_DIR=RUN_DIR/'study'
command('code/study.py','prepare','--calibration',CALIBRATION,'--output',STUDY_DIR)
LOCK=json.loads((STUDY_DIR/'protocol-lock.json').read_text())
LOCK_SHA=LOCK['sha256']
print('LOCK_SHA',LOCK_SHA)
print('BANK_SHA',LOCK['payload']['bank_sha256'])
print('Planned jobs:',len(LOCK['payload']['jobs']))
""")
    add('markdown','## 运行指定job或恢复\n本验证批次：独立seed16+偏斜四轮；seed15均匀四轮的cumulative/replay。完整core需6项，验证批次不代表研究矩阵跑完。更改JOBS只能从已冻结27项中选，不更改超参数。')
    add('code',"""RUN_STUDY=False
JOBS=['s16-q4211-current','s15-q1111-cumulative','s15-q1111-replay']
if RUN_STUDY:
    command('code/study.py','run','--study',STUDY_DIR,'--calibration',CALIBRATION,'--lock-sha',LOCK_SHA,'--jobs',*JOBS)
else:
    print('Plan locked; training/test decoding not started. Set RUN_STUDY=True to execute JOBS.')
""")
    add('markdown','## 生成报告\n每seed/round CSV、均值和sample SD、同seed配对差、缺失/失败、成本和PNG/PDF曲线。')
    add('code',"""ANALYSIS=RUN_DIR/'analysis'
command('code/study_report.py','--study',STUDY_DIR,'--output',ANALYSIS,'--plots')
print((ANALYSIS/'REPORT.md').read_text())
""")
    add('markdown','## 完整导出\n包含协议、事件日志、源码、所有attempt、缓存initial、权重、test预测和报告；不重复打包旧恢复件。下载后先查用户系统Downloads，并做SHA及manifest核验。')
    add('code',"""export_files=sorted(p for folder in [STUDY_DIR,ANALYSIS] for p in folder.rglob('*') if p.is_file())+[RUN_DIR/'console.log']
EXPORT=Path('/content')/('DATA8014-locked-study-'+RUN_DIR.name+'.zip')
result_hashes={}
with zipfile.ZipFile(EXPORT,'x',zipfile.ZIP_DEFLATED) as z:
    for p in export_files:
        name=p.relative_to(RUN_DIR).as_posix();result_hashes[name]=hashlib.sha256(p.read_bytes()).hexdigest();z.write(p,'results/'+name)
    z.writestr('source.zip',source_zip)
    z.writestr('source-manifest.json',json.dumps(SOURCE_MANIFEST,indent=2))
    z.writestr('manifest.json',json.dumps({'source_sha256':SOURCE_SHA256,'result_sha256':result_hashes},indent=2))
print('EXPORT_META',json.dumps({'name':EXPORT.name,'bytes':EXPORT.stat().st_size,'sha256':hashlib.sha256(EXPORT.read_bytes()).hexdigest(),'result_files':len(result_hashes)}))
""")
    return {'cells':cells,'metadata':previous['metadata'],'nbformat':4,'nbformat_minor':5}


if __name__=='__main__':
    file=ROOT/'notebooks/study.zh-CN.ipynb'
    file.write_text(json.dumps(build_study(),ensure_ascii=False,indent=1)+'\n',encoding='utf-8');print(file)
