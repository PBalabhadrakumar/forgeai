import argparse
import subprocess
import sys
import time


def step(name, cmd):
    print(f"\n{'=' * 8} {name} {'=' * 8}", flush=True)
    t = time.time()
    r = subprocess.run([sys.executable] + cmd)
    if r.returncode != 0:
        sys.exit(f"\nSTOP: step '{name}' failed (exit code {r.returncode}).")
    print(f"--- {name} finished in {time.time() - t:.0f}s", flush=True)


def main():
    ap = argparse.ArgumentParser(description="ForgeAI: brief + documents -> tested agent + honest report")
    ap.add_argument("docs", help="folder with the documents")
    ap.add_argument("run_dir", help="output folder, e.g. runs/hr_demo")
    ap.add_argument("--brief-file")
    ap.add_argument("--brief")
    ap.add_argument("--auto", action="store_true", help="unattended: skip the clarifying questions")
    a = ap.parse_args()

    start = time.time()
    intake = ["intake.py", a.docs, a.run_dir]
    if a.brief_file:
        intake += ["--brief-file", a.brief_file]
    if a.brief:
        intake += ["--brief", a.brief]
    if a.auto:
        intake += ["--auto"]

    step("1 Intake interview", intake)
    step("2 Groundability guard", ["groundability.py", a.docs, a.run_dir])
    step("3 Agent generation", ["generate.py", a.docs, a.run_dir])
    step("4 Eval generation", ["evalgen.py", a.docs, a.run_dir])
    step("5-6 Judge + critic-optimizer loop", ["optimize.py", a.run_dir])
    step("7 Report", ["report.py", a.run_dir])
    print(f"\nDONE in {(time.time() - start) / 60:.1f} min. Open {a.run_dir}/report.md")
    print(f"Chat with the agent: python runner.py {a.run_dir}/agent_final.json")


if __name__ == "__main__":
    main()