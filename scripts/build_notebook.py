"""Build/check the embedded-source Colab launcher using only the standard library."""
import argparse
import base64
import hashlib
import io
import json
from pathlib import Path
import zipfile


ROOT = Path(__file__).resolve().parents[1]


def source_package():
    files = sorted([p for folder in ("code", "configs") for p in (ROOT / folder).iterdir()
                    if p.suffix in (".py", ".json")]) + [ROOT / "requirements-model.txt"]
    files.append(ROOT / "requirements-pilot.txt")
    output = io.BytesIO()
    manifest = {}
    with zipfile.ZipFile(output, "w", compression=zipfile.ZIP_STORED) as archive:
        for file in sorted(files):
            name = file.relative_to(ROOT).as_posix()
            content = file.read_bytes().replace(b"\r\n", b"\n")
            manifest[name] = hashlib.sha256(content).hexdigest()
            info = zipfile.ZipInfo(name, (1980, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_STORED
            info.external_attr = 0o100644 << 16
            archive.writestr(info, content)
    return output.getvalue(), manifest


def build():
    payload, manifest = source_package()
    digest = hashlib.sha256(payload).hexdigest()
    bootstrap = '''import base64, hashlib, io, json, sys, zipfile
from pathlib import Path, PurePosixPath
PAYLOAD = __PAYLOAD__
SOURCE_SHA256 = __DIGEST__
SOURCE_MANIFEST = __MANIFEST__
source_zip = base64.b64decode(PAYLOAD)
assert hashlib.sha256(source_zip).hexdigest() == SOURCE_SHA256
base = Path('/content') if Path('/content').is_dir() else Path.cwd() / '.runtime'
ROOT = base / ('data8014-46c-' + SOURCE_SHA256[:12])
ROOT.mkdir(parents=True, exist_ok=True)
with zipfile.ZipFile(io.BytesIO(source_zip)) as archive:
    assert set(archive.namelist()) == set(SOURCE_MANIFEST)
    for name, expected in SOURCE_MANIFEST.items():
        parts = PurePosixPath(name)
        assert not parts.is_absolute() and '..' not in parts.parts
        destination = ROOT / name
        destination.resolve().relative_to(ROOT.resolve())
        content = archive.read(name)
        assert hashlib.sha256(content).hexdigest() == expected
        if destination.exists():
            assert hashlib.sha256(destination.read_bytes()).hexdigest() == expected, name
        else:
            destination.parent.mkdir(parents=True, exist_ok=True)
            with destination.open('xb') as handle:
                handle.write(content)
print('Source snapshot verified:', SOURCE_SHA256)
'''.replace("__PAYLOAD__", repr(base64.b64encode(payload).decode())).replace(
        "__DIGEST__", repr(digest)).replace("__MANIFEST__", repr(manifest))
    offline = '''import datetime, platform, subprocess, uuid
RUN_DIR = ROOT / 'outputs' / (datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%SZ') + '-' + uuid.uuid4().hex[:6])
RUN_DIR.mkdir(parents=True, exist_ok=False)
def command(*args):
    cmd = [sys.executable, '-u', *map(str, args)]
    with (RUN_DIR / 'console.log').open('a', encoding='utf-8') as log:
        process = subprocess.Popen(cmd, cwd=ROOT, stdout=subprocess.PIPE,
                                   stderr=subprocess.STDOUT, text=True, bufsize=1)
        for line in process.stdout:
            print(line, end='', flush=True)
            log.write(line)
            log.flush()
        returncode = process.wait()
    if returncode:
        raise subprocess.CalledProcessError(returncode, cmd)
command('-m', 'unittest', 'discover', '-s', 'code', '-p', 'test_*.py')
command('code/filtering.py', 'generate', '--output', RUN_DIR / 'questions.jsonl', '--per-cell', 64)
command('code/filtering.py', 'illustrate', '--output', RUN_DIR / 'mechanism.json')
(RUN_DIR / 'runtime.json').write_text(json.dumps({'python': platform.python_version(), 'source_sha256': SOURCE_SHA256, 'evidence_type': 'offline_engineering_only'}, indent=2), encoding='utf-8')
print('Run directory:', RUN_DIR)
'''
    probe = '''RUN_MODEL_PROBE = False
if RUN_MODEL_PROBE:
    command('-m', 'pip', 'install', '-r', 'requirements-model.txt')
    command('code/lm_probe.py', '--questions', RUN_DIR / 'questions.jsonl', '--config', 'configs/probe.json', '--output', RUN_DIR / 'probe')
else:
    print('Offline checks only. No model download or GPU probe started.')
'''
    pilot = '''RUN_PILOT = False
if RUN_PILOT:
    command('-m', 'pip', 'install', '-r', 'requirements-pilot.txt')
    import importlib.metadata
    for package, expected in [('transformers', '4.57.6'), ('peft', '0.17.1')]:
        assert importlib.metadata.version(package) == expected
    command('code/pilot.py', '--questions', RUN_DIR / 'questions.jsonl', '--config', 'configs/pilot.json', '--output', RUN_DIR / 'pilot')
else:
    print('Pilot not started. Select GPU and set RUN_PILOT=True to train.')
'''
    export = '''files = sorted(p for p in RUN_DIR.rglob('*') if p.is_file())
result_hashes = {}
for file in files:
    file.resolve().relative_to(RUN_DIR.resolve())
    result_hashes[file.relative_to(RUN_DIR).as_posix()] = hashlib.sha256(file.read_bytes()).hexdigest()
EXPORT = RUN_DIR.parent / (RUN_DIR.name + '.zip')
with zipfile.ZipFile(EXPORT, 'x', compression=zipfile.ZIP_DEFLATED) as archive:
    for file in files:
        archive.write(file, 'results/' + file.relative_to(RUN_DIR).as_posix())
    archive.writestr('source.zip', source_zip)
    archive.writestr('source-manifest.json', json.dumps(SOURCE_MANIFEST, indent=2))
    archive.writestr('manifest.json', json.dumps({'source_sha256': SOURCE_SHA256, 'result_sha256': result_hashes}, indent=2))
print('Export:', EXPORT)
try:
    from google.colab import files as colab_files
except ImportError:
    pass
else:
    colab_files.download(str(EXPORT))
'''
    sections = [
        ("markdown", "# DATA8014 Group 15：4.6c 中文 Colab 入口\n\n默认只做离线数据/工程检查，不训练模型。打开 private notebook 需本人仓库权限；代码内嵌，runtime 不需 GitHub token 或 MCP。各自账号的 GPU、VM 与 Drive 权限独立。"),
        ("code", bootstrap),
        ("markdown", "## 1. 检查与新建运行\n\n执行标准库测试并生成程序题。解析示例没有真实模型，不代表自训练结果。每次产生新目录；不要覆盖其他人的输出。"),
        ("code", offline),
        ("markdown", "## 2. 可选冻结模型 probe\n\n先在 Colab 选择 GPU，再将 RUN_MODEL_PROBE 改为 True。会安装可选依赖并下载固定版本 Qwen2.5-0.5B，只生成 64 个 train 候选，不更新参数。当前尚未做实际 Colab GPU 验证；这不是 seed SFT 或多轮训练。"),
        ("code", probe),
        ("markdown", "## 3. 一轮 GPU pilot\n\n选择 T4 或更高 GPU，将 RUN_PILOT=True 后运行本节。冷启动评估 → 平衡 seed LoRA SFT（120 updates）→ 初始评估与128个候选 → 四个单轮训练对照（各40 updates）。全部只评估 selection，test 不查看。任务零接受时 balanced arm 会标记不可满足。记录样本/answer token曝光；更新数相同不代表token成本完全相同。预计耗时需首次GPU实测，无预先承诺。运行过程中定期打印进度；中断后也执行导出单元保存已有文件。不要同时开启冻结 probe，除非确实需要额外cold-start诊断。"),
        ("code", pilot),
        ("markdown", "## 4. 导出\n\nZIP 包含本次结果、LoRA adapter、源码快照与 SHA 清单。确认下载或另存 Drive 后再结束 runtime。失败 run.json 会标记 failed；不要当作完整研究结果。Colab 断连不会自动恢复训练，重新运行须从第1节建立新运行目录。"),
        ("code", export),
    ]
    cells = []
    for kind, source in sections:
        cell = {"cell_type": kind, "id": hashlib.sha256(source.encode()).hexdigest()[:12],
                "metadata": {}, "source": source.splitlines(keepends=True)}
        if kind == "code":
            cell.update({"execution_count": None, "outputs": []})
        cells.append(cell)
    return {"nbformat": 4, "nbformat_minor": 5, "cells": cells,
            "metadata": {"kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
                         "source_snapshot_sha256": digest, "source_files": manifest}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    path = ROOT / "notebooks/quickstart.zh-CN.ipynb"
    expected = build()
    if args.check:
        if not path.exists() or json.loads(path.read_text(encoding="utf-8")) != expected:
            raise SystemExit("Notebook source snapshot is stale")
        print("NOTEBOOK_CURRENT")
    else:
        path.write_bytes((json.dumps(expected, ensure_ascii=False, indent=1) + "\n").encode("utf-8"))
        print("WROTE", path.relative_to(ROOT).as_posix())


if __name__ == "__main__":
    main()
