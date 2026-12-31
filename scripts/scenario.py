#!/usr/bin/env python3
"""Create, lint, and check Terraform scenarios. See AGENTS.md for the conventions."""

from __future__ import annotations

import argparse
import concurrent.futures
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCENARIOS = Path("infra/scenarios")
MODULES = Path("infra/modules")
CI_CONFIG = SCENARIOS / "ci.json"
WORKFLOW = Path(".github/workflows/test.yml")
TEMPLATES = Path("scripts/scenario_templates")
LOCK_FILE = ".terraform.lock.hcl"
TODO = "TODO(new-scenario)"
MISC = "misc"
LOCK_PLATFORMS = ("darwin_arm64", "linux_amd64")
README_SECTIONS = {
    "azure": ("Azure", "Azure"),
    "aws": ("AWS", "AWS"),
    "google": ("Google Cloud", "Google Cloud"),
    "databricks": ("Databricks", "Databricks"),
    "cloudflare": ("Cloudflare", "Cloudflare"),
    "github": ("GitHub", "GitHub"),
    MISC: ("Other", "その他"),
}
CREDENTIAL_ENV = re.compile(
    r"^(ARM|AWS|AZURE|CLOUDFLARE|DATABRICKS|GOOGLE|TF)_|^(GITHUB|GH)_TOKEN$"
)


class UsageError(Exception):
    pass


# --- Repository model ---------------------------------------------------------


def repo_files() -> list[Path]:
    """Return tracked and new files, leaving out ignored state, backends, and tfvars."""
    output = subprocess.run(
        ["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard"],
        cwd=ROOT,
        check=True,
        capture_output=True,
        text=True,
    ).stdout
    return sorted(Path(name) for name in set(output.split("\0")) if name and (ROOT / name).is_file())


def read(path: Path) -> str:
    return (ROOT / path).read_text(encoding="utf-8")


def scenario_names(files: list[Path]) -> list[str]:
    return sorted({f.parts[2] for f in files if len(f.parts) > 3 and f.parent.is_relative_to(SCENARIOS)})


def module_dirs(files: list[Path]) -> list[Path]:
    return sorted({Path(*f.parts[:4]) for f in files if len(f.parts) > 4 and f.is_relative_to(MODULES)})


def group_of_scenario(name: str, modules: list[Path]) -> str:
    provider = name.split("_")[0]
    return provider if provider in {m.parts[2] for m in modules} - {"common"} else MISC


def group_of_module(module: Path) -> str:
    return MISC if module.parts[2] == "common" else module.parts[2]


def load_ci() -> dict:
    return json.loads(read(CI_CONFIG))


# --- HCL helpers (the files are terraform fmt-formatted, so line anchors suffice) ---


def blocks(text: str, kind: str) -> list[tuple[str, str]]:
    pattern = rf'^{kind}((?: "[^"]+")*) \{{(?:\}}$|\n(.*?)^\}})'
    return [(m[1].strip().strip('"'), m[2] or "") for m in re.finditer(pattern, text, re.M | re.S)]


def required_providers(text: str) -> dict[str, str]:
    """Map lower-case provider sources to their version constraints."""
    entries = re.findall(r'^    \w+ = \{\n(.*?)^    \}', text, re.M | re.S)
    result = {}
    for entry in entries:
        source = re.search(r'source\s*=\s*"([^"]+)"', entry)
        version = re.search(r'version\s*=\s*"([^"]+)"', entry)
        if source:
            result[source[1].lower()] = version[1] if version else ""
    return result


def lock_blocks(text: str) -> dict[str, tuple[str, str]]:
    """Map provider sources to (version, raw lock block)."""
    result = {}
    for match in re.finditer(r'^provider "registry\.terraform\.io/([^"]+)" \{\n.*?^\}\n', text, re.M | re.S):
        version = re.search(r'^  version\s*=\s*"([^"]+)"', match[0], re.M)
        result[match[1]] = (version[1], match[0])
    return result


def version_key(version: str) -> tuple[int, ...]:
    return tuple(int(part) for part in re.findall(r"\d+", version))


def lock_pool(files: list[Path]) -> dict[str, tuple[str, str]]:
    """Return the newest locked version per provider, preferring scenario locks to module locks."""
    pool: dict[str, tuple[str, str]] = {}
    for base in (SCENARIOS, MODULES):
        found: dict[str, tuple[str, str]] = {}
        for path in files:
            if path.name == LOCK_FILE and path.is_relative_to(base):
                for source, block in lock_blocks(read(path)).items():
                    if source not in found or version_key(block[0]) > version_key(found[source][0]):
                        found[source] = block
        pool = {**found, **pool}
    return pool


def render_lock(entries: list[str]) -> str:
    header = '# This file is maintained automatically by "terraform init".\n# Manual edits may be lost in future updates.\n\n'
    return header + "\n".join(entries)


# --- lint ---------------------------------------------------------------------


def lint_versions(path: Path, text: str, is_module: bool) -> list[str]:
    errors = []
    if not re.search(r'^  required_version = ">= \d+\.\d+\.\d+"$', text, re.M):
        errors.append(f'{path}: required_version must look like ">= 1.6.0"')
    for source, constraint in required_providers(text).items():
        if is_module:
            match = re.fullmatch(r">= (\d+)\.\d+\.\d+, < (\d+)\.0\.0", constraint)
            if not match or int(match[2]) != int(match[1]) + 1:
                errors.append(f'{path}: {source} must use ">= X.Y.Z, < X+1.0.0", not "{constraint}"')
        elif not re.fullmatch(r"~> \d+\.\d+\.\d+", constraint):
            errors.append(f'{path}: {source} must use "~> X.Y.Z", not "{constraint}"')
    return errors


def lint_terraform_files(files: list[Path], base: Path, is_module: bool) -> list[str]:
    errors = []
    for path in (f for f in files if f.suffix == ".tf" and f.is_relative_to(base)):
        text = read(path)
        if path.name != "versions.tf" and re.search(r"^  required_providers \{", text, re.M):
            errors.append(f"{path}: declare required_providers in versions.tf")
        if re.search(r'^  (backend "|cloud \{)', text, re.M):
            errors.append(f"{path}: keep backends in the untracked backend.tf")
        has_provider = re.search(r'^provider "', text, re.M)
        if is_module and has_provider:
            errors.append(f"{path}: modules must not configure providers")
        elif has_provider and path.name != "providers.tf":
            errors.append(f"{path}: configure providers in providers.tf")
        if is_module and any('source = "../' in re.sub(r" +", " ", body) for _, body in blocks(text, "module")):
            errors.append(f"{path}: modules must not call other modules; compose them in the scenario")
        for _, body in blocks(text, 'provider "azurerm"'):
            if 'resource_provider_registrations = "none"' not in body:
                errors.append(f'{path}: azurerm must set resource_provider_registrations = "none"')
    versions = base / "versions.tf"
    if versions in files:
        errors += lint_versions(versions, read(versions), is_module)
    else:
        errors.append(f"{versions}: missing")
    return errors


def lint_tests(files: list[Path], base: Path) -> list[str]:
    errors = []
    for path in (f for f in files if f.name.endswith(".tftest.hcl") and f.is_relative_to(base)):
        text = read(path)
        for name, body in blocks(text, "run"):
            if not re.search(r"^  command\s*= plan$", body, re.M):
                errors.append(f'{path}: run "{name}" must set command = plan')
        # Tests in nested directories run only through their own script against a local fixture.
        if path.parent in (base, base / "tests") and "mock_provider" not in text:
            errors.append(f"{path}: use mock_provider so the test needs no credentials")
    return errors


def lint_scenario(files: list[Path], name: str) -> list[str]:
    base = SCENARIOS / name
    errors = lint_terraform_files(files, base, is_module=False) + lint_tests(files, base)
    if not re.fullmatch(r"[a-z][a-z0-9]*(_[a-z0-9]+)+", name):
        errors.append(f"{base}: name must be <provider>_<purpose> in snake_case")
    for required in ("README.md", "README.ja.md", LOCK_FILE):
        if base / required not in files:
            errors.append(f"{base / required}: missing")
    if not any(f.parent == base and f.name.endswith(".tftest.hcl") for f in files):
        errors.append(f"{base}: add {name}.tftest.hcl with at least one mock plan test")
    for suffix in ("md", "ja.md"):
        if f"(./{base}/README.{suffix})" not in read(Path(f"README.{suffix}")):
            errors.append(f"README.{suffix}: add {name} to the scenario catalog")
    if {base / "README.md", base / "README.ja.md"} <= set(files):
        headings = [len(re.findall(r"^#+ ", read(base / f), re.M)) for f in ("README.md", "README.ja.md")]
        if headings[0] != headings[1]:
            errors.append(f"{base}: README.md and README.ja.md have different sections")
    return errors


def lint_ci(names: list[str], modules: list[Path]) -> list[str]:
    config = load_ci()
    jobs = set(re.findall(r"^  live-([a-z0-9]+):$", read(WORKFLOW), re.M))
    errors = [f"{CI_CONFIG}: declare {name}" for name in names if name not in config]
    errors += [f"{CI_CONFIG}: {name} has no scenario directory" for name in config if name not in names]
    for name, entry in config.items():
        live, reason = entry.get("live"), entry.get("reason")
        if not isinstance(live, bool):
            errors.append(f"{CI_CONFIG}: {name}.live must be true or false")
        elif live and name in names and group_of_scenario(name, modules) not in jobs:
            errors.append(f"{CI_CONFIG}: {name} is live but {WORKFLOW} has no live-{group_of_scenario(name, modules)} job")
        elif not live and not reason:
            errors.append(f"{CI_CONFIG}: {name} needs a reason for skipping the live plan")
    return errors


def lint(_: argparse.Namespace) -> int:
    files = repo_files()
    names, modules = scenario_names(files), module_dirs(files)
    errors = lint_ci(names, modules)
    for name in names:
        errors += lint_scenario(files, name)
    for module in modules:
        errors += lint_terraform_files(files, module, is_module=True) + lint_tests(files, module)
    for path in files:
        if path.suffix == ".sh" and not path.name.startswith("_") and not os.access(ROOT / path, os.X_OK):
            errors.append(f"{path}: run chmod +x")
        if path in (CI_CONFIG, Path("README.md"), Path("README.ja.md")) or path.is_relative_to(SCENARIOS):
            if TODO.encode() in (ROOT / path).read_bytes():
                errors.append(f"{path}: resolve {TODO}")
    for error in errors:
        print(error, file=sys.stderr)
    print(f"{len(names)} scenarios, {len(modules)} modules, {len(errors)} convention errors")
    return 1 if errors else 0


# --- matrix -------------------------------------------------------------------


def matrix(_: argparse.Namespace) -> int:
    """Print GitHub Actions outputs: offline groups and live scenarios per group."""
    files = repo_files()
    modules = module_dirs(files)
    groups = {group_of_module(m) for m in modules}
    live: dict[str, list[str]] = {}
    config = load_ci()
    for name in scenario_names(files):
        group = group_of_scenario(name, modules)
        groups.add(group)
        live.setdefault(group, [])
        if config.get(name, {}).get("live"):
            live[group].append(name)
    print(f"offline={json.dumps(sorted(groups))}")
    print(f"live={json.dumps(live, sort_keys=True)}")
    return 0


# --- check --------------------------------------------------------------------


def clean_env(**extra: str) -> dict[str, str]:
    env = {key: value for key, value in os.environ.items() if not CREDENTIAL_ENV.match(key)}
    return {**env, "TF_IN_AUTOMATION": "1", "TF_INPUT": "0", "CHECKPOINT_DISABLE": "1", **extra}


def run(command: list, cwd: Path, env: dict[str, str]) -> str:
    result = subprocess.run(
        [str(part) for part in command], cwd=cwd, env=env, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT
    )
    if result.returncode:
        raise RuntimeError(f"$ {' '.join(map(str, command))}\n{result.stdout}")
    return result.stdout


def copy_repo(files: list[Path], target: Path) -> None:
    for path in files:
        if path.is_relative_to("infra"):
            (target / path).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(ROOT / path, target / path)


def select_roots(args: argparse.Namespace, files: list[Path]) -> list[Path]:
    names, modules = scenario_names(files), module_dirs(files)
    if args.scenario:
        if args.scenario not in names:
            raise UsageError(f"Unknown scenario: {args.scenario}")
        base = SCENARIOS / args.scenario
        text = "".join(read(f) for f in files if f.suffix == ".tf" and f.parent == base)
        used = set(re.findall(r'source\s*=\s*"\.\./\.\./modules/([^"]+)"', text))
        return [base] + [m for m in modules if str(m.relative_to(MODULES)) in used]
    roots = [SCENARIOS / n for n in names if args.group in (None, group_of_scenario(n, modules))]
    roots += [m for m in modules if args.group in (None, group_of_module(m))]
    if not roots:
        raise UsageError(f"Unknown group: {args.group}")
    return roots


def plugin_cache_dir() -> Path:
    default = Path.home() / ".terraform.d" / "plugin-cache"
    path = Path(os.environ.get("TF_PLUGIN_CACHE_DIR") or default)
    path.mkdir(parents=True, exist_ok=True)
    return path.resolve()


def prepare_providers(work: Path, roots: list[Path], pool: dict, cache: Path) -> None:
    """Give modules the scenario provider versions, then download every provider once."""
    wanted: dict[str, dict[str, str]] = {}
    for root in roots:
        lock = work / root / LOCK_FILE
        if root.is_relative_to(MODULES):
            sources = required_providers((work / root / "versions.tf").read_text(encoding="utf-8"))
            missing = sorted(set(sources) - set(pool))
            if missing:
                raise UsageError(f"{root}: no tracked lock file selects {', '.join(missing)}; add it to a scenario")
            lock.write_text(render_lock([pool[s][1] for s in sorted(sources)]), encoding="utf-8")
        if not lock.exists():
            raise UsageError(f"{root / LOCK_FILE} is missing; run make lock SCENARIO={root.name}")
        for source, (version, block) in lock_blocks(lock.read_text(encoding="utf-8")).items():
            wanted.setdefault(source, {})[version] = block

    machine = {"x86_64": "amd64", "aarch64": "arm64"}.get(platform.machine(), platform.machine())
    target = f"{platform.system().lower()}_{machine}"
    wave = 0
    while True:
        batch = {}
        for source, versions in wanted.items():
            remaining = [v for v in versions if not (cache / "registry.terraform.io" / source / v / target).exists()]
            if remaining:
                batch[source] = (remaining[0], versions[remaining[0]])
        if not batch:
            return
        wave_dir = work / f"providers-{wave}"
        wave_dir.mkdir()
        entries = "".join(
            f'    p{i} = {{\n      source  = "{source}"\n      version = "{version}"\n    }}\n'
            for i, (source, (version, _)) in enumerate(batch.items())
        )
        (wave_dir / "main.tf").write_text(f"terraform {{\n  required_providers {{\n{entries}  }}\n}}\n", encoding="utf-8")
        (wave_dir / LOCK_FILE).write_text(render_lock([b for _, b in batch.values()]), encoding="utf-8")
        print(f"Downloading {len(batch)} providers", flush=True)
        run(["terraform", "init", "-no-color"], wave_dir, clean_env(TF_PLUGIN_CACHE_DIR=str(cache)))
        wave += 1
        if wave > 20:
            raise UsageError(f"Providers are not available for {target}")


def timed(function, *arguments) -> str:
    started = time.monotonic()
    detail = function(*arguments)
    return f"{detail}, {time.monotonic() - started:.0f}s"


def check_format(work: Path, roots: list[Path]) -> str:
    run(["terraform", "fmt", "-check", "-recursive", *roots], work, clean_env())
    return f"{len(roots)} roots"


def check_root(work: Path, root: Path, cache: Path) -> str:
    env = clean_env()
    init = ["terraform", "init", "-backend=false", "-no-color", f"-plugin-dir={cache}"]
    if root.is_relative_to(SCENARIOS):
        init.append("-lockfile=readonly")
    run(init, work / root, env)
    run(["terraform", "validate", "-no-color"], work / root, env)
    output = run(["terraform", "test", "-no-color"], work / root, env)
    passed = re.search(r"(\d+) passed", output)
    return f"{passed[1] if passed else 0} tests"


def check_shell(work: Path, script: Path, cache: Path) -> str:
    run([work / script], work, clean_env(TF_PLUGIN_CACHE_DIR=str(cache)))
    return "script"


def check_python(work: Path, root: Path) -> str:
    venv = work / "venvs" / root.name
    python = venv / "bin" / "python"
    run([sys.executable, "-m", "venv", venv], work, clean_env())
    requirements = work / root / "src" / "requirements.txt"
    if requirements.exists():
        run([python, "-m", "pip", "install", "--quiet", "--disable-pip-version-check", "-r", requirements], work, clean_env())
    run([python, "-m", "unittest", "discover", "-s", work / root / "tests"], work, clean_env())
    return "python"


def check(args: argparse.Namespace) -> int:
    started = time.monotonic()
    files = repo_files()
    roots = select_roots(args, files)
    cache = plugin_cache_dir()
    failures = 0
    with tempfile.TemporaryDirectory(prefix="scenario-check-") as directory:
        work = Path(directory).resolve()
        copy_repo(files, work)
        prepare_providers(work, roots, lock_pool(files), cache)
        with concurrent.futures.ThreadPoolExecutor(args.jobs) as pool:

            def submit(label: str, function, *arguments) -> None:
                tasks[pool.submit(timed, function, *arguments)] = label

            tasks: dict[concurrent.futures.Future, str] = {}
            submit("terraform fmt", check_format, work, roots)
            for root in roots:
                submit(str(root), check_root, work, root, cache)
                tests = [f for f in files if f.is_relative_to(root) and f.parent.name == "tests"]
                for script in (f for f in tests if f.match("test_*.sh")):
                    submit(str(script), check_shell, work, script, cache)
                if any(f.match("test_*.py") for f in tests):
                    submit(f"{root}/tests", check_python, work, root)
            for future in concurrent.futures.as_completed(tasks):
                label = tasks[future]
                try:
                    print(f"ok    {label} ({future.result()})", flush=True)
                except (RuntimeError, OSError) as error:
                    failures += 1
                    print(f"FAIL  {label}\n{error}", flush=True)
    print(f"{len(roots)} roots, {failures} failures, {time.monotonic() - started:.0f}s")
    return 1 if failures else 0


# --- lock ---------------------------------------------------------------------


def lock(args: argparse.Namespace) -> int:
    """Refresh a scenario lock file without touching its backend or .terraform directory."""
    files = repo_files()
    if args.scenario not in scenario_names(files):
        raise UsageError(f"Unknown scenario: {args.scenario}")
    base = SCENARIOS / args.scenario
    with tempfile.TemporaryDirectory(prefix="scenario-lock-") as directory:
        work = Path(directory).resolve()
        copy_repo(files, work)
        env = clean_env(TF_PLUGIN_CACHE_DIR=str(plugin_cache_dir()))
        run(["terraform", "init", "-backend=false", "-no-color"], work / base, env)
        run(["terraform", "providers", "lock", *(f"-platform={p}" for p in LOCK_PLATFORMS)], work / base, env)
        shutil.copyfile(work / base / LOCK_FILE, ROOT / base / LOCK_FILE)
    print(f"Updated {base / LOCK_FILE}")
    return 0


# --- new ----------------------------------------------------------------------


def catalog_with(text: str, heading: str, row: str) -> str:
    section = re.search(rf"^### {re.escape(heading)}\n.*?(?=^### |\Z)", text, re.M | re.S)
    rows = list(re.finditer(r"^\|.*\|\n", section[0], re.M)) if section else []
    if not rows:
        raise UsageError(f'The root README has no "{heading}" scenario table')
    position = section.start() + rows[-1].end()
    return text[:position] + row + text[position:]


def new(args: argparse.Namespace) -> int:
    name = args.scenario
    files = repo_files()
    base = SCENARIOS / name
    if not re.fullmatch(r"[a-z][a-z0-9]*(_[a-z0-9]+)+", name):
        raise UsageError("The name must be <provider>_<purpose> in snake_case")
    if (ROOT / base).exists():
        raise UsageError(f"{base} already exists")
    group = group_of_scenario(name, module_dirs(files))
    template = TEMPLATES / group
    if group not in README_SECTIONS or not (ROOT / template).is_dir():
        raise UsageError(f"No template for {group}; add {template} first")

    # Versions come from the newest scenario so the templates never go stale.
    newest = lock_pool(files)

    def constraint(match: re.Match) -> str:
        source = match[1].lower()
        if source not in newest:
            raise UsageError(f"No scenario uses {match[1]}")
        return "~> " + newest[source][0]

    values = {"@@NAME@@": name, "@@BASE_NAME@@": name.replace("_", ""), "@@TODO@@": TODO}
    rendered = {}
    for source in (TEMPLATES / "common", template):
        for path in sorted((ROOT / source).iterdir()):
            text = path.read_text(encoding="utf-8")
            for key, value in values.items():
                text = text.replace(key, value)
            text = re.sub(r"@@VERSION:([^@]+)@@", constraint, text)
            rendered[path.name.replace("scenario.tftest", f"{name}.tftest").removesuffix(".tmpl")] = text

    entries = []
    for provider, version in sorted(required_providers(rendered["versions.tf"]).items()):
        block = newest[provider][1]
        if group != "azure":
            block = re.sub(r'(constraints\s*=\s*)"[^"]*"', rf'\1"{version}"', block)
        entries.append(block)
    rendered[LOCK_FILE] = render_lock(entries)

    readmes = {}
    for suffix, heading in zip(("md", "ja.md"), README_SECTIONS[group]):
        row = f"| [{name}](./{base}/README.{suffix}) | {TODO} |\n"
        readmes[Path(f"README.{suffix}")] = catalog_with(read(Path(f"README.{suffix}")), heading, row)
    config = load_ci()
    config[name] = {"live": False, "reason": f"{TODO}: set live to true, or explain why CI cannot plan it"}

    (ROOT / base).mkdir()
    for filename, text in rendered.items():
        (ROOT / base / filename).write_text(text, encoding="utf-8")
    for path, text in readmes.items():
        (ROOT / path).write_text(text, encoding="utf-8")
    (ROOT / CI_CONFIG).write_text(json.dumps(dict(sorted(config.items())), indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Created {base}. Implement it, resolve every {TODO}, then run make check SCENARIO={name}")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(required=True)
    commands.add_parser("lint", help="check repository conventions").set_defaults(handler=lint)
    commands.add_parser("matrix", help="print GitHub Actions matrices").set_defaults(handler=matrix)
    command = commands.add_parser("check", help="run credential-free validation in a temporary copy")
    target = command.add_mutually_exclusive_group()
    target.add_argument("--scenario", help="check one scenario and the modules it uses")
    target.add_argument("--group", help="check one provider group, such as azure or misc")
    command.add_argument("--jobs", type=int, default=os.cpu_count() or 4)
    command.set_defaults(handler=check)
    for name, handler, text in (("new", new, "create a scenario"), ("lock", lock, "refresh a scenario lock file")):
        command = commands.add_parser(name, help=text)
        command.add_argument("scenario")
        command.set_defaults(handler=handler)
    args = parser.parse_args()
    try:
        return args.handler(args)
    except (UsageError, RuntimeError) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
