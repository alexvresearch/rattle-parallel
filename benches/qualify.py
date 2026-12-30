"""Collect and compare native and translated runs of the same checkout."""
import argparse
from datetime import datetime, timezone
import hashlib
import itertools
import json
import os
import platform
import re
import subprocess
import sys
from pathlib import Path

import balance

MODES = ("native", "translated")
ARM = ("arm64", "aarch64")
COMPILER = "f33002fbf311d44a0c1d4df229dbcbed5bdb06e401a992fb12f615fdc35747e0"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def check_machine(mode, info):
    host = info["host"]
    system, arch, _version = info["engine"].split()
    require(system == "linux" and info["guest"] == "Linux x86_64", "expected Linux amd64 guest")
    require(type(info["guest_avx2"]) is bool and host["cpu"] and host["kernel"], "missing CPU information")
    require(info["compiler_sha256"] == COMPILER and info["compiler_path"].startswith("/"),
            "compiler differs from the pinned image")
    require(re.fullmatch("sha256:[0-9a-f]{64}", info["image_id"]), "invalid compiler image ID")
    if mode == "native":
        require(host["system"] == "Linux" and host["arch"] == "x86_64"
                and arch in ("x86_64", "amd64") and host["host_avx2"] is True
                and info["guest_avx2"], "native requires x86-64 Linux and AVX2 on host and guest")
    else:
        require(mode == "translated" and host["system"] in ("Darwin", "Linux")
                and host["arch"] in ARM and arch in ARM and host["host_avx2"] is None,
                "translated requires an arm64 host and Docker engine")


def has_avx2(info):
    cpus = re.split(r"^processor\s*:", info, flags=re.M)[1:]
    return bool(cpus) and all(any("avx2" in flags.split() for flags in re.findall(
        r"^flags\s*:(.*)$", cpu, re.M)) for cpu in cpus)


def read(*command):
    return subprocess.check_output(command, text=True, timeout=60).strip()


def host_info():
    system, arch = platform.system(), platform.machine()
    avx2 = None
    if system == "Darwin":
        cpu = read("sysctl", "-n", "machdep.cpu.brand_string")
    else:
        info = Path("/proc/cpuinfo").read_text()
        cpu = next((line.split(":", 1)[1].strip() for line in info.splitlines()
                    if line.startswith(("model name", "Hardware", "Model"))), "")
        if arch == "x86_64":
            avx2 = has_avx2(info)
    return dict(system=system, arch=arch, kernel=platform.release(), cpu=cpu, host_avx2=avx2)


def pin(file, variable):
    values = re.findall(rf"^{variable}=(\S+@sha256:[0-9a-f]{{64}})$", Path(file).read_text(), re.M)
    require(len(values) == 1, f"expected a single pinned {variable} in {file}")
    return values[0]


def source():
    dirty = bool(read("git", "--no-optional-locks", "status", "--porcelain", "-uall"))
    revision = read("git", "rev-parse", "HEAD")
    files = read("git", "ls-files", "-z").split("\0")[:-1]
    manifest = hashlib.sha256()
    if not dirty:
        for name in files:
            manifest.update(name.encode() + b"\0" + hashlib.sha256(Path(name).read_bytes()).digest())
    revisions = set(re.findall(r"anthropics/rattle/tree/([0-9a-f]{40})", Path("docs/install.md").read_text()))
    require(len(revisions) == 1, "missing or conflicting upstream pins in docs/install.md")
    upstream = revisions.pop()
    return dict(revision=revision, documented_upstream=upstream, dirty=dirty,
                manifest_sha256=None if dirty else manifest.hexdigest(),
                image=pin("toolchain.sh", "image"), python_image=pin("benches/profile.sh", "python"))


def image_id(image):
    item, = json.loads(read("docker", "image", "inspect", "--platform", "linux/amd64", image))
    digest = image.split("@")[1]
    require(item["Os"] == "linux" and item["Architecture"] == "amd64"
            and any(d.endswith("@" + digest) for d in item["RepoDigests"])
            and re.fullmatch(r"sha256:[0-9a-f]{64}", item["Id"]), f"wrong cached image for {image}")
    return item["Id"]


def probe(mode):
    for key in ("RATTLE_SOURCE", "DOCKER_HOST"):
        require(not os.getenv(key), f"unset {key} before probing")
    endpoint = read("docker", "context", "inspect", "--format", "{{.Endpoints.docker.Host}}")
    require(endpoint.startswith("unix:///"), "expected a local Docker socket")
    engine = read("docker", "info", "--format", "{{.OSType}} {{.Architecture}} {{.ServerVersion}}")
    info = source()
    image = info["image"]
    info.update(image_id=image_id(image), engine=engine, host=host_info(), requested_mode=mode)
    guest, compiler, checksum, cpus = read(
        "docker", "run", "--rm", "--pull=never", "--network=none", "--read-only",
        "--cap-drop=ALL", "--platform=linux/amd64", image, "sh", "-ec",
        '''uname -sm
command -v rattle
sha256sum "$(command -v rattle)"
grep -E "^(processor|flags)[[:space:]]*:" /proc/cpuinfo''').split("\n", 3)
    digest, path = checksum.split()
    require(path == compiler and compiler.startswith("/") and re.fullmatch("[0-9a-f]{64}", digest),
            "missing compiler identity")
    info.update(guest=guest, guest_avx2=has_avx2(cpus),
                compiler_path=compiler, compiler_sha256=digest)
    check_machine(mode, info)
    return info


HEADER = ("round,layout,workers,steps,first,stride,block_rows,max_heavy,sum,reserve_ns,fill_ns,"
          "direct_ns,dispatch_ns,map_ns,into_ns,reduce_ns,tiny_map_ns,tiny_into_ns,tiny_reduce_ns")


def check_costs(lines):
    require(len(lines) == 73 and lines[0] == HEADER, "expected 72 balance samples and header")
    totals = {steps: balance.reference(steps)[1] for steps in (0, 1024)}
    cases = list(itertools.product(("uniform", "clustered"), (1, 2, 4), totals))
    for i in range(6):
        cases_for_round = cases if i % 2 == 0 else reversed(cases)
        for j, (layout, workers, steps) in enumerate(cases_for_round):
            index = i * len(cases) + j + 1
            fields = lines[index].split(",")
            width = balance.ROWS if workers == 1 else balance.ROWS // (8 * workers)
            count = (balance.ROWS if layout == "clustered" else width) // 32 if steps else 0
            expected = (i + 1, layout, workers, steps, i % 3, 1 + i // 3, width, count, totals[steps])
            times = list(map(int, fields[9:]))
            require(fields[:9] == list(map(str, expected)) and len(times) == 10
                    and min(times) >= 0 and min(times[1:7]) > 0, f"bad balance sample {index}")


def check_proof(lines):
    require(any(re.fullmatch("INFO: Build completed successfully, [1-9][0-9]* total actions?", line)
                for line in lines)
            and not any("ERROR:" in line for line in lines), "missing successful proof build")
    artifacts = {line.strip() for line in lines}
    for path in ("intake/intake", "triage/triage", "external/rattle_parallel+/examples/total/total"):
        for ext in ("tests.theorem", "typing"):
            artifact = f"bazel-bin/{path}.{ext}"
            require(artifact in artifacts, f"missing proof output {artifact}")


def check_profile(log, info):
    def field(pattern):
        matches = [m.groups() for line in log if (m := re.fullmatch(pattern, line))]
        require(len(matches) == 1, f"expected one profile line matching {pattern}")
        return matches[0]

    host = info["host"]
    require(field(r"host (\S+) (\S+), revision (\S+)") ==
            (host["system"], host["arch"], info["revision"]), "profile host or revision changed")
    field(r"affinity \[0, 1, 2, 3\] load .+")
    field(r"72 checked samples, load .+")
    quota, period = field(r"guest x86_64 \S+ cpu\.max (max|[0-9]+) ([0-9]+)")
    require(int(period) and (quota == "max" or int(quota) >= 4 * int(period)), "need four CPUs")
    return field(r"binary sha256 ([0-9a-f]{64})")[0]


OUTPUT = {
    "tests/pooled.rt": "pooled operations ok\n",
    "tests/split_slices.rt": "split slices passed\n",
    "examples/price_sheet.rt": "8195 parcel prices checked\n" * 2,
    "examples/dispatch/load/src/main.rt": (
        "signed balances and first rejected rows match the serial account\n"
        "remaining cargo capacity and first failures match the serial ledger\n"
        "queue replacement and original error indices match serial loading\n"),
    "examples/dispatch/queue/src/main.rt": "513 tickets in priority and arrival order\n",
}
COMMANDS = {"proof": ["./run", "prove-callers"]}
for program in OUTPUT:
    name = Path(program).parents[1].name if program.endswith("/main.rt") else Path(program).stem
    COMMANDS[name] = ["./run", program]
COMMANDS["costs"] = ["sh", "benches/balance.sh", "--costs"]


def check_run(folder, name, args, info):
    out = (folder / f"{name}.out").read_bytes()
    err = (folder / f"{name}.err").read_bytes()
    log = err.decode().splitlines()
    if name == "proof":
        check_proof(log + out.decode().splitlines())
    elif name == "costs":
        check_costs(out.decode().splitlines())
        binary = check_profile(log, info)
    else:
        require(f"Compiling {args[1]}" in log and out == OUTPUT[args[1]].encode(),
                f"unexpected output for {args[1]}")
    return dict(command=args, status=0, stdout=hashlib.sha256(out).hexdigest(),
                stderr=hashlib.sha256(err).hexdigest(), binary=binary if name == "costs" else None)


def identity(mode):
    info = probe(mode)
    require(not info["dirty"], "use a clean checkout")
    info["python_image_id"] = image_id(info["python_image"])
    return info


def record(mode, folder):
    require(Path.cwd() not in folder.resolve().parents, "save results outside this checkout")
    require(not source()["dirty"], "use a clean checkout")
    folder.mkdir()
    info = identity(mode)
    evidence = {"identity": info, "started": datetime.now(timezone.utc).isoformat(), "runs": {}}
    pending = folder / "incomplete.json"
    for name, args in COMMANDS.items():
        print(" ".join(args), file=sys.stderr, flush=True)
        evidence["runs"][name] = dict(command=args)
        pending.write_text(json.dumps(evidence, indent=2))
        with (folder / f"{name}.out").open("wb") as out, (folder / f"{name}.err").open("wb") as err:
            status = subprocess.run(args, stdin=subprocess.DEVNULL, stdout=out, stderr=err).returncode
        evidence["runs"][name]["status"] = status
        pending.write_text(json.dumps(evidence, indent=2))
        require(type(status) is int and status == 0, f"{args} failed ({status}), see {folder}/{name}.err")
        evidence["runs"][name] = check_run(folder, name, args, info)
    require(identity(mode) == info, "machine, image or source changed during checks")
    evidence["finished"] = datetime.now(timezone.utc).isoformat()
    pending.write_text(json.dumps(evidence, indent=2) + "\n")
    pending.rename(folder / "run.json")
    return info


def compare(native, translated):
    current = source()
    require(not current["dirty"], "compare from a clean checkout at the recorded revision")
    identities = []
    for mode, folder in zip(MODES, (native, translated)):
        data = json.loads((folder / "run.json").read_text())
        times = []
        for field in ("started", "finished"):
            stamp = data.get(field)
            require(isinstance(stamp, str), f"missing {mode} {field} timestamp")
            instant = datetime.fromisoformat(stamp)
            require(instant.tzinfo == timezone.utc and instant.isoformat() == stamp,
                    f"expected {mode} {field} timestamp in UTC")
            times.append(instant)
        require(times[0] <= times[1], f"{mode} run finished before it started")
        info = data["identity"]
        require(info["requested_mode"] == mode, f"expected {mode} run")
        check_machine(mode, info)
        require(re.fullmatch("sha256:[0-9a-f]{64}", info["python_image_id"]), "invalid Python image ID")
        for key, value in current.items():
            require(type(info[key]) is type(value) and info[key] == value, f"{mode} {key} differs from checkout")
        checks = {name: check_run(folder, name, args, info) for name, args in COMMANDS.items()}
        require(checks == data["runs"] and all(type(run["status"]) is int for run in data["runs"].values()),
                f"{mode} commands, status or files changed")
        identities.append((info["image_id"], info["python_image_id"], info["compiler_path"],
                           info["compiler_sha256"], checks["costs"]["binary"]))
    require(identities[0] == identities[1], "different images, compilers or benchmark binaries")
    return dict(revision=current["revision"], matched=list(COMMANDS))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    actions = parser.add_subparsers(dest="action", required=True)
    actions.add_parser("probe", help="check machine and compiler only").add_argument("mode", choices=MODES)
    capture = actions.add_parser("record", help="save checks in a new directory")
    capture.add_argument("mode", choices=MODES)
    capture.add_argument("folder", type=Path)
    replay = actions.add_parser("compare", help="check both directories offline")
    replay.add_argument("native", type=Path)
    replay.add_argument("translated", type=Path)
    args = parser.parse_args()
    require(Path.cwd() == Path(__file__).resolve().parents[1], "run from the checkout root")
    if args.action == "compare":
        return compare(args.native, args.translated)
    if args.action == "record":
        return record(args.mode, args.folder)
    return probe(args.mode)


if __name__ == "__main__":
    try:
        print(json.dumps(main(), indent=2))
    except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError) as error:
        sys.exit(f"qualification failed: {error}")
