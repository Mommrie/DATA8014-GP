"""Build a self-contained expanded-bank Colab launcher from current source."""
import json
from pathlib import Path
from build_notebook import build

ROOT=Path(__file__).resolve().parents[1]


def build_multi():
    old=build()
    setup='''import datetime, subprocess, uuid
RUN_DIR = ROOT / 'outputs' / (datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%SZ') + '-' + uuid.uuid4().hex[:6])
RUN_DIR.mkdir(parents=True, exist_ok=False)
def command(*args):
    cmd=[sys.executable,'-u',*map(str,args)]
    with (RUN_DIR/'console.log').open('a',encoding='utf-8') as log:
        p=subprocess.Popen(cmd,cwd=ROOT,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,bufsize=1)
        for line in p.stdout:
            print(line,end='',flush=True);log.write(line);log.flush()
        if p.wait(): raise RuntimeError('Subprocess failed: '+str(cmd))
command('-m','pip','install','-r','requirements-pilot.txt')
command('-m','unittest','discover','-s','code','-p','test_*.py')
ARCHIVE=Path('/content/DATA8014-strength-and-low-lr-A100-20261030.zip')
assert hashlib.sha256(ARCHIVE.read_bytes()).hexdigest()=='41df17a85199b67b08d29498c900a9ea898f5a81ec64b60f98ce0fff35dbb6e3'
def restore(data,dest):
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        assert z.testzip() is None
        manifest=json.loads(z.read('manifest.json'))
        assert hashlib.sha256(z.read('source.zip')).hexdigest()==manifest['source_sha256']
        for name,h in manifest['result_sha256'].items():
            content=z.read('results/'+name)
            assert hashlib.sha256(content).hexdigest()==h
            path=PurePosixPath(name)
            assert not path.is_absolute() and '..' not in path.parts and ':' not in name
            destination=dest/name;destination.parent.mkdir(parents=True,exist_ok=True)
            with destination.open('xb') as f:f.write(content)
restore(ARCHIVE.read_bytes(),RUN_DIR/'restored-low')
restore((RUN_DIR/'restored-low/prior-oracle-diagnostic.zip').read_bytes(),RUN_DIR/'restored-oracle')
CALIBRATION=RUN_DIR/'restored-oracle/calibration-source'
print('Restored seed adapter; original archive SHA verified. Run:',RUN_DIR)
'''
    run='''RUN_MULTIRound = False
if RUN_MULTIRound:
    command('code/multiround.py','--calibration',CALIBRATION,'--config','configs/multiround.json',
            '--output',RUN_DIR/'multiround','--seed',15,'--rounds',2,'--retention','current')
else:
    print('Ready. Set RUN_MULTIRound=True for seed15, uniform, two-round selection feasibility.')
'''
    cells=[]
    def add(kind,text):
        cell={'cell_type':kind,'metadata':{},'source':text.splitlines(True)}
        if kind=='code':cell.update(execution_count=None,outputs=[])
        cells.append(cell)
    add('markdown','# DATA8014 4.6c：扩展题库多轮框架\n\n2026-11-02。A100；上传已校验的10-30合并ZIP。默认不训练。新selection/test各512题；test只保留，不解码。seed15两轮为工程可行性，不是正式三seed结论。')
    add('code',''.join(old['cells'][1]['source']))
    add('markdown','## 依赖、离线检查与初始checkpoint恢复\n先在文件栏上传 `DATA8014-strength-and-low-lr-A100-20261030.zip`。检查数量以实际输出为准。')
    add('code',setup)
    add('markdown','## 两轮验证\n每轮512个候选；四arm独立轨迹；每arm每轮40updates，LR5e-5。可在命令行显式选择四轮、其他训练seed、频率与retention。')
    add('code',run)
    add('markdown','## 导出源码、全部输出和权重\n下载后核对SHA；系统下载目录为用户自定义位置。')
    add('code',''.join(old['cells'][9]['source']))
    return {'cells':cells,'metadata':old['metadata'],'nbformat':4,'nbformat_minor':5}


if __name__=='__main__':
    out=ROOT/'notebooks/multiround.zh-CN.ipynb'
    out.write_text(json.dumps(build_multi(),ensure_ascii=False,indent=1)+'\n',encoding='utf-8')
    print(out)
