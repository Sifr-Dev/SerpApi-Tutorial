#!/usr/bin/env python3
"""Mutation gate: every deliberately broken client must fail the case it breaks.

Usage:
  python3 verify/mutation.py --runner "go run ./runners/go" [--server URL]
"""
import argparse, json, pathlib, subprocess, sys

root = pathlib.Path(__file__).resolve().parent.parent
mutants = json.loads((root / "mutations" / "mutants.json").read_text())["mutants"]


def run(cmd, server, mutant=None):
    argv = cmd + ["-server", server, "-spec", str(root / "spec" / "cases.json")]
    if mutant:
        argv += ["-mutant", mutant]
    p = subprocess.run(argv, capture_output=True, text=True, cwd=root)
    report = None
    if p.stdout.strip():
        try:
            report = json.loads(p.stdout)
        except json.JSONDecodeError:
            pass
    return p.returncode, report, p.stderr


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--runner", required=True, help="command that runs a runner, e.g. 'go run ./runners/go'")
    ap.add_argument("--server", default="http://127.0.0.1:8099")
    args = ap.parse_args()
    cmd = args.runner.split()

    code, report, err = run(cmd, args.server)
    if code != 0 or not report or report["failed"]:
        print(f"FAIL baseline: exit {code}, report {report}")
        if err:
            print(err[-800:])
        return 1
    print(f"baseline: {report['passed']}/{report['total']} pass")

    bad = 0
    for m in mutants:
        code, report, err = run(cmd, args.server, m["name"])
        failed_cases = {f["case"] for f in (report or {}).get("failures", [])}
        if code == 0:
            print(f"MISSED {m['name']}: the suite still passed")
            bad += 1
            continue
        missing = [c for c in m["expect_fail"] if c not in failed_cases]
        if missing:
            print(f"WEAK {m['name']}: failed, but not on {missing} (failed on {sorted(failed_cases)})")
            bad += 1
        else:
            print(f"caught {m['name']}: {sorted(failed_cases)}")
    if bad:
        print(f"mutation gate: {bad} of {len(mutants)} mutants not caught as expected")
        return 1
    print(f"mutation gate: {len(mutants)} of {len(mutants)} mutants caught")
    return 0


if __name__ == "__main__":
    sys.exit(main())
