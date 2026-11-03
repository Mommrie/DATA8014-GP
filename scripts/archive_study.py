"""Stream checksummed study chunks so completed jobs can be downloaded independently."""
import argparse
import hashlib
import json
from pathlib import Path
import sys
import zipfile
from build_notebook import ROOT, source_package
sys.path.insert(0,str(ROOT/'code'))
from study import load_lock


def file_sha(path):
    h=hashlib.sha256()
    with Path(path).open('rb') as f:
        for chunk in iter(lambda:f.read(1024*1024),b''):h.update(chunk)
    return h.hexdigest()


def pack(study,output,analysis=None):
    study=Path(study);output=Path(output)
    lock=load_lock(study)
    source,manifest=source_package()
    groups={'metadata':[(p,'study/'+p.relative_to(study).as_posix()) for p in study.iterdir() if p.is_file()]}
    if analysis:
        analysis=Path(analysis)
        groups['metadata'] +=[(p,'analysis/'+p.relative_to(analysis).as_posix()) for p in analysis.rglob('*') if p.is_file()]
    for p in sorted((study/'initial').glob('seed-*')):
        groups['initial-'+p.name]=[(f,'study/'+f.relative_to(study).as_posix()) for f in p.rglob('*') if f.is_file()]
    for p in sorted((study/'jobs').iterdir()) if (study/'jobs').exists() else []:
        groups['job-'+p.name]=[(f,'study/'+f.relative_to(study).as_posix()) for f in p.rglob('*') if f.is_file()]
    output.mkdir(parents=True,exist_ok=False)
    index={'lock_sha256':lock['sha256'],'source_sha256':hashlib.sha256(source).hexdigest(),'chunks':[]}
    for name,files in groups.items():
        path=output/(name+'.zip');hashes={n:file_sha(p) for p,n in files}
        with zipfile.ZipFile(path,'x',zipfile.ZIP_DEFLATED) as z:
            for p,n in files:z.write(p,'results/'+n)
            z.writestr('source.zip',source);z.writestr('source-manifest.json',json.dumps(manifest,indent=2))
            z.writestr('manifest.json',json.dumps({'source_sha256':index['source_sha256'],'result_sha256':hashes},indent=2))
        index['chunks'].append({'name':path.name,'bytes':path.stat().st_size,'sha256':file_sha(path),'result_files':len(files)})
    (output/'index.json').write_text(json.dumps(index,indent=2)+'\n')
    (output/'README.md').write_text('# Study chunks\n\nDownload index.json and metadata.zip, then required initial/job chunks. Each chunk contains a checksummed source snapshot and result manifest. Keep originals; verify before restoring.\n')
    return index


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--study',required=True);p.add_argument('--output',required=True);p.add_argument('--analysis')
    a=p.parse_args();print(json.dumps(pack(a.study,a.output,a.analysis),indent=2))
