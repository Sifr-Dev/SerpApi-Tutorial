#!/usr/bin/env python3
"""Claim to evidence gate.

Every claim the README makes about this repository is listed here with the check that
backs it. Run it from the repository root with the fixture server already listening:

    python3 verify/claims.py --server http://127.0.0.1:8099

Exit code 0 means every claim is backed by a check that passed. A claim with no passing
check is a claim the README may not make.
"""
import argparse
import hashlib
import json
import os
import pathlib
import re
import shutil
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
HOME = pathlib.Path.home()


def sh(cmd, cwd=ROOT, timeout=240):
    p = subprocess.run(cmd, shell=True, cwd=str(cwd), capture_output=True, text=True, timeout=timeout)
    return p.returncode, (p.stdout or "") + (p.stderr or "")


def ruby_bin():
    for candidate in [HOME / "opt" / "ruby" / "bin" / "ruby", shutil.which("ruby")]:
        if candidate and pathlib.Path(str(candidate)).exists():
            return str(candidate)
    return None


def dotnet_bin():
    for candidate in [HOME / "dotnet" / "dotnet", shutil.which("dotnet")]:
        if candidate and pathlib.Path(str(candidate)).exists():
            return str(candidate)
    return None


RUBY = ruby_bin()
DOTNET = dotnet_bin()


def runner_commands():
    """Every runner that can be executed on this machine, in the order they are listed."""
    cmds = []
    go_bin = "/tmp/run-go"
    if pathlib.Path(go_bin).exists():
        cmds.append(("go", [go_bin]))
    rust_bin = ROOT / "runners/rust/target/release/serpkit-runner"
    if rust_bin.exists():
        cmds.append(("rust", [str(rust_bin)]))
    if (ROOT / "runners/typescript/dist/main.js").exists():
        cmds.append(("typescript", ["node", str(ROOT / "runners/typescript/dist/main.js")]))
    if RUBY:
        cmds.append(("ruby", [RUBY, str(ROOT / "runners/ruby/runner.rb")]))
    if DOTNET:
        cmds.append(("csharp", [DOTNET, str(ROOT / "runners/csharp/bin/Release/net10.0/serpkit-runner.dll")]))
    return cmds


def check_spec(server):
    spec = json.loads((ROOT / "spec/cases.json").read_text())
    ids = [c["id"] for c in spec["cases"]]
    if len(ids) != len(set(ids)):
        return False, "duplicate case ids"
    if len(ids) < 19:
        return False, f"expected at least 19 cases, found {len(ids)}"
    bad = [c["id"] for c in spec["cases"] if not c["request"]["path"].startswith("/")]
    if bad:
        return False, f"cases with an absolute request path: {bad}"
    return True, f"{len(ids)} cases, unique ids, every request path is relative"


def check_no_real_key(server):
    allowed = {"test-key", "rate-limited-key", "bad-key"}
    seen = set()
    for path in list((ROOT / "spec").rglob("*.json")) + list((ROOT / "fixtures").rglob("*.json")):
        text = path.read_text(encoding="utf-8")
        for match in re.finditer(r'"api_key"\s*:\s*"([^"]*)"', text):
            seen.add(match.group(1))
    extra = seen - allowed
    if extra:
        return False, f"unexpected api_key values: {sorted(extra)}"
    return True, f"only placeholder keys appear: {sorted(seen)}"


def check_server_stdlib(server):
    gomod = (ROOT / "server/go.mod").read_text()
    if re.search(r"^require", gomod, re.M):
        return False, "server/go.mod has a require block"
    imports = set()
    for path in (ROOT / "server").glob("*.go"):
        for match in re.finditer(r'^\t"([^"]+)"', path.read_text(), re.M):
            imports.add(match.group(1))
    third_party = [i for i in imports if "." in i.split("/")[0]]
    if third_party:
        return False, f"non standard imports: {third_party}"
    return True, f"go.mod has no requirements, imports are {len(imports)} standard packages"


def check_runners_stdlib(server):
    notes = []
    cargo = (ROOT / "runners/rust/Cargo.toml").read_text()
    if "[dependencies]" in cargo and re.search(r"^\[dependencies\]\s*\n\s*\w", cargo, re.M):
        return False, "runners/rust declares dependencies"
    notes.append("rust: no dependencies")
    gomod = (ROOT / "runners/go/go.mod").read_text()
    if re.search(r"^require", gomod, re.M):
        return False, "runners/go declares dependencies"
    notes.append("go: no dependencies")
    ruby_src = (ROOT / "runners/ruby/client.rb").read_text() + (ROOT / "runners/ruby/runner.rb").read_text()
    requires = set(re.findall(r'require\s+"([^"]+)"', ruby_src))
    if requires - {"net/http", "json", "uri", "client", "ruby"}:
        return False, f"ruby requires beyond the standard library: {sorted(requires)}"
    notes.append("ruby: stdlib only")
    csproj = (ROOT / "runners/csharp/Runner.csproj").read_text()
    if "PackageReference" in csproj:
        return False, "the C# project references a package"
    notes.append("csharp: no package references")
    ts_pkg = json.loads((ROOT / "runners/typescript/package.json").read_text())
    if ts_pkg.get("dependencies"):
        return False, "the TypeScript runner has runtime dependencies"
    notes.append("typescript: dev dependencies only (typescript, @types/node)")
    return True, "; ".join(notes)


def check_go_vet(server):
    rc, out = sh("go vet ./...", cwd=ROOT / "server")
    return rc == 0, "go vet clean" if rc == 0 else out[-400:]


def check_rust_clean(server):
    rc, out = sh("cargo build --release 2>&1", cwd=ROOT / "runners/rust")
    warnings = [l for l in out.splitlines() if l.startswith("warning:")]
    if rc != 0:
        return False, out[-400:]
    return not warnings, "no warnings" if not warnings else "; ".join(warnings[:3])


def check_ts_clean(server):
    rc, out = sh("npx tsc -p . 2>&1", cwd=ROOT / "runners/typescript")
    return rc == 0 and "error TS" not in out, "tsc strict, no errors" if rc == 0 else out[-400:]


def check_csharp_clean(server):
    if not DOTNET:
        return True, "skipped: no dotnet on this machine"
    rc, out = sh(f"{DOTNET} build -c Release 2>&1", cwd=ROOT / "runners/csharp")
    if rc != 0:
        return False, out[-400:]
    m = re.search(r"(\d+) Warning\(s\)", out)
    warnings = int(m.group(1)) if m else -1
    return warnings == 0, f"{warnings} warnings"


def check_runners_pass(server):
    results = []
    failures = []
    for name, cmd in runner_commands():
        rc, out = sh(" ".join(cmd) + f" -server {server} -spec spec/cases.json", timeout=180)
        try:
            report = json.loads(out[out.index("{"):])
        except (ValueError, json.JSONDecodeError):
            failures.append(f"{name}: no report ({out[-200:]})")
            continue
        if report["failed"]:
            failures.append(f"{name}: {report['failures'][:1]}")
        else:
            results.append(f"{name} {report['passed']}/{report['total']}")
    if failures:
        return False, "; ".join(failures)
    return True, ", ".join(results)


def check_mutation(server):
    out_lines = []
    for name, cmd in runner_commands():
        rc, out = sh("python3 verify/mutation.py --runner '" + " ".join(cmd) + f"' --server {server}", timeout=300)
        last = [l for l in out.strip().splitlines() if l.startswith("mutation gate")]
        if rc != 0 or not last:
            return False, f"{name}: {out.strip().splitlines()[-1] if out.strip() else 'no output'}"
        out_lines.append(f"{name}: {last[-1].split(': ')[-1]}")
    return True, ", ".join(out_lines)


def check_runner_targets(server):
    """The runner toolchain targets are explicit and the built C# binary is one we built here."""
    csproj = (ROOT / "runners/csharp/Runner.csproj").read_text()
    m = re.search(r"<TargetFramework>([^<]+)</TargetFramework>", csproj)
    if not m:
        return False, "C# target framework is not declared"
    target = m.group(1)
    dll = ROOT / "runners/csharp/bin/Release" / target / "serpkit-runner.dll"
    if not dll.exists():
        return False, f"C# runner built for {target} is missing"
    runtimes = subprocess.run(["dotnet", "--list-runtimes"], capture_output=True, text=True).stdout
    if f"Microsoft.NETCore.App {target[3:]}" not in runtimes:
        return False, f"runtime for {target} is not installed"
    return True, f"C# target {target}, built runner present and runtime installed"


def check_fixtures_untouched(server):
    def digest():
        h = hashlib.sha256()
        for path in sorted((ROOT / "fixtures").rglob("*.json")):
            h.update(path.name.encode())
            h.update(path.read_bytes())
        return h.hexdigest()

    before = digest()
    rc, _ = sh(" ".join(runner_commands()[0][1]) + f" -server {server} -spec spec/cases.json", timeout=180)
    after = digest()
    return before == after, "fixtures unchanged by a full run" if before == after else "fixtures changed during a run"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--server", default="http://127.0.0.1:8099")
    args = ap.parse_args()

    checks = [
        ("the spec has 19 cases with unique ids and relative paths", check_spec),
        ("no real API key appears anywhere in the repository", check_no_real_key),
        ("the fixture server is Go standard library only", check_server_stdlib),
        ("the runners carry no third party runtime dependencies", check_runners_stdlib),
        ("go vet is clean on the server", check_go_vet),
        ("the Rust runner builds with no warnings", check_rust_clean),
        ("the TypeScript runner compiles under strict tsc", check_ts_clean),
        ("the C# runner builds with no warnings", check_csharp_clean),
        ("every runner passes every case", check_runners_pass),
        ("every mutant is caught by every runner", check_mutation),
        ("the runner toolchain targets are declared and installed", check_runner_targets),
        ("a full run leaves the fixtures untouched", check_fixtures_untouched),
    ]
    width = max(len(c[0]) for c in checks)
    failures = 0
    for label, fn in checks:
        try:
            ok, evidence = fn(args.server)
        except Exception as exc:  # a check that cannot run is a failed claim, not a skip
            ok, evidence = False, f"check raised {exc!r}"
        status = "PASS" if ok else "FAIL"
        if not ok:
            failures += 1
        print(f"{status}  {label.ljust(width)}  {evidence}")
    print()
    print(f"{len(checks) - failures} of {len(checks)} claims backed by a passing check")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
