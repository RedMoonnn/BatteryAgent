# run_jobs.py
import argparse
import sys
import yaml
import os
from concurrent.futures import ProcessPoolExecutor, as_completed
import subprocess

def load_yaml(path: str) -> dict:
    with open(path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f) or {}

def run_one(key: str, worker: str, python_exec: str, yaml_path:str,  extra_args: list[str]) -> tuple[str, int, str, str]:
    """
    作为单独的进程为单个 key 运行 worker.py。
    返回 (key, returncode, stdout, stderr)
    """
    # print(extra_args)
    cmd = [python_exec, worker, "--test_id", str(key), "--yaml_path", yaml_path, *extra_args]
    # 捕获输出用于 logging/inspection
    proc = subprocess.run(cmd, capture_output=True, text=True)
    return key, proc.returncode, proc.stdout, proc.stderr

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", required=True, help="YAML 文件路径")
    parser.add_argument("--worker", default="worker.py", help="为每个 key 调用的 Python 文件")
    parser.add_argument("--max-proc", type=int, default=0, help="最大并行进程数 (0表示使用 CPU count)")
    # ' -- ' 之后的任何额外参数都将被转发给 worker
    parser.add_argument("remainder", nargs=argparse.REMAINDER, help="使用 '--' 然后接 worker 的额外参数")
    args = parser.parse_args()

    cfg = load_yaml(args.config)
    if not isinstance(cfg, dict):
        print("YAML root must be a mapping (dict).", file=sys.stderr)
        sys.exit(2)

    keys = list(cfg.keys())
    if not keys:
        print("No top-level keys found in YAML.", file=sys.stderr)
        sys.exit(0)
    
    print(keys)
    # keys = keys[80:]
    # print(keys)
    # 确定 Python executable (比硬编码 'python' 更具可移植性)
    python_exec = sys.executable or "python"
    max_workers = args.max_proc or (os.cpu_count() or 1)

    print(f"Discovered {len(keys)} keys. Running up to {max_workers} in parallel...\n")

    # 将开头的 '--' 之后的所有内容转发给 worker (可选)
    extra_args = []
    if args.remainder and args.remainder[0] == "--":
        extra_args = args.remainder[1:]
    # extra_args = f"yaml_path={args.config}"

    results = []
    with ProcessPoolExecutor(max_workers=max_workers) as pool:
        futures = {
            pool.submit(run_one, key, args.worker, python_exec, args.config,  extra_args): key
            for key in keys
        }
        for fut in as_completed(futures):
            key, code, out, err = fut.result()
            results.append((key, code, out, err))
            status = "OK" if code == 0 else f"FAIL({code})"
            print(f"[{status}] key={key}")
            if out.strip():
                print(f"  stdout:\n{indent(out)}")
            if err.strip():
                print(f"  stderr:\n{indent(err)}")

    # 可选: 如果任何 worker 失败，则使整体 exit code 失败
    any_fail = any(code != 0 for _, code, _, _ in results)
    sys.exit(1 if any_fail else 0)

def indent(s: str, prefix: str = "    ") -> str:
    return "".join(prefix + line for line in s.splitlines(True))

if __name__ == "__main__":
    main()

# python run_exp.py --config ./generate_simulated_data/output/simulated_data_setting_single_new.yaml --worker ./battery_agent/pipeline.py --max-proc 4
# python run_exp.py --config ./generate_simulated_data/output/simulated_data_setting_single_new_filtered.yaml --worker ./battery_agent/pipeline.py --max-proc 4
# python run_exp.py --config ./generate_simulated_data/output/simulated_data_setting_multi_new_filtered.yaml --worker ./battery_agent/pipeline.py --max-proc 4