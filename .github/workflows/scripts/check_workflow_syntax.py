#!/usr/bin/env python3
"""校验 workflow 里每个 run: 块的 bash 语法。
背景: 2026-12-26 phase2 的 run 块里多了一个 else/fi, bash 解析到那行才报
"syntax error near unexpected token else", 把"剔除失败包->增量重试"整段逻辑
悄悄废掉了(run 51843109982 / 51832098946)。
用法: python3 check_workflow_syntax.py [workflow.yml ...]
"""
import subprocess
import sys
import tempfile

try:
    import yaml
except ImportError:
    print("需要 pyyaml: pip install pyyaml")
    sys.exit(2)


def check(path):
    doc = yaml.safe_load(open(path, encoding="utf-8"))
    bad = 0
    for job_name, job in (doc.get("jobs") or {}).items():
        for idx, step in enumerate(job.get("steps") or []):
            run = step.get("run")
            if not run:
                continue
            name = step.get("name") or f"step{idx}"
            with tempfile.NamedTemporaryFile("w", suffix=".sh", delete=False, encoding="utf-8") as f:
                f.write(run)
                path_tmp = f.name
            p = subprocess.run(["bash", "-n", path_tmp], capture_output=True, text=True)
            if p.returncode != 0:
                bad += 1
                print(f"[语法错误] {path} :: job={job_name} :: step={name}")
                print(p.stderr.strip())
    if bad:
        print(f"{path}: {bad} 个 step 有 bash 语法错误")
        return 1
    print(f"{path}: 所有 run 块语法 OK")
    return 0


def main():
    files = sys.argv[1:] or [".github/workflows/weekly_build.yml"]
    rc = 0
    for f in files:
        rc |= check(f)
    sys.exit(rc)


if __name__ == "__main__":
    main()
