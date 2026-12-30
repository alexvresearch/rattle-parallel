"""Offline checks for the two-machine qualification commands."""
import itertools
import json
import os
import unittest
from contextlib import ExitStack
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import qualify


class MachineChecks(unittest.TestCase):
    def test_guest_x86_and_avx2_do_not_establish_native_execution(self):
        machine = dict(host=dict(system="Darwin", arch="arm64", cpu="Apple", host_avx2=None, kernel="27"),
                       compiler_sha256=qualify.COMPILER, compiler_path="/bin/rattle", image_id="sha256:" + "a" * 64,
                       engine="linux aarch64 29", guest="Linux x86_64", guest_avx2=True)
        qualify.check_machine("translated", machine)
        with self.assertRaisesRegex(ValueError, "native"):
            qualify.check_machine("native", machine)
        machine["engine"] = "linux x86_64 29"
        with self.assertRaisesRegex(ValueError, "translated"):
            qualify.check_machine("translated", machine)

    def test_every_native_cpu_needs_avx2(self):
        good = "processor : 0\nflags : avx avx2\n"
        self.assertTrue(qualify.has_avx2(good))
        for bad in ("", good + "processor : 1\n", good + "processor : 1\nflags : avx2x\n"):
            self.assertFalse(qualify.has_avx2(bad))

    def test_probe_refuses_overrides(self):
        with patch.dict(os.environ, {"RATTLE_SOURCE": "/src"}):
            with self.assertRaisesRegex(ValueError, "RATTLE_SOURCE"):
                qualify.probe("native")
        with patch.dict(os.environ, {"RATTLE_SOURCE": "", "DOCKER_HOST": "tcp://example"}):
            with self.assertRaisesRegex(ValueError, "DOCKER_HOST"):
                qualify.probe("translated")

    def test_multi_platform_index_needs_the_amd64_image(self):
        image = "python:slim@sha256:" + "a" * 64
        child = dict(Os="linux", Architecture="amd64", Id="sha256:" + "b" * 64, RepoDigests=[image])
        index = dict(child, Os="", Architecture="", Id=image.split("@")[1])

        def inspect(*args):
            return json.dumps([child if args[3:-1] == ("--platform", "linux/amd64") else index])

        with patch("qualify.read", side_effect=inspect):
            self.assertEqual(qualify.image_id(image), child["Id"])
            for change in (dict(Architecture="arm64"), dict(Os=""), dict(RepoDigests=[]), dict(Id="")):
                with patch.dict(child, change), self.assertRaises(ValueError):
                    qualify.image_id(image)

    def test_probe_uses_the_real_checkout_pins(self):
        self.addCleanup(os.chdir, Path.cwd())
        os.chdir(Path(__file__).resolve().parents[1])
        read = qualify.read
        image_id = "sha256:" + "d" * 64

        def command(*args):
            if args[0] != "docker":
                return read(*args)
            if args[1] == "context":
                return "unix:///local"
            if args[1] == "info":
                return "linux x86_64 29"
            if args[1] == "image":
                return json.dumps([dict(Architecture="amd64", Os="linux", RepoDigests=[args[-1]], Id=image_id)])
            self.assertIn("--pull=never", args)
            return f"Linux x86_64\n/bin/rattle\n{qualify.COMPILER}  /bin/rattle\nprocessor: 0\nflags: avx2"

        host = dict(system="Linux", arch="x86_64", cpu="CPU", kernel="6", host_avx2=True)
        with patch.dict(os.environ, {"RATTLE_SOURCE": "", "DOCKER_HOST": ""}), \
                patch("qualify.read", side_effect=command), patch("qualify.host_info", return_value=host):
            result = qualify.probe("native")
            self.assertEqual(result["image_id"], image_id)
            self.assertEqual(len(result["documented_upstream"]), 40)
            self.assertIn("@sha256:", result["python_image"])
            host["host_avx2"] = None
            with self.assertRaisesRegex(ValueError, "native"):
                qualify.probe("native")


def cost_rows():
    cells = list(itertools.product(("uniform", "clustered"), (1, 2, 4), (0, 1024)))
    rows = [qualify.HEADER]
    for i in range(6):
        for layout, workers, steps in cells[::(-1) ** i]:
            block = {1: 262144, 2: 16384, 4: 8192}[workers]
            count = (block // 32 if layout == "uniform" else 8192) if steps else 0
            total = 8895972835664 if steps else 103081443328
            rows.append(f"{i+1},{layout},{workers},{steps},{i%3},{1+i//3},{block},{count},{total}"
                        + ",0,1,2,3,4,5,6,0,0,0")
    return rows


class Results(unittest.TestCase):
    def test_all_rounds_orders_and_results_are_required(self):
        rows = cost_rows()
        qualify.check_costs(rows)
        for change in (rows[:-1], rows + rows[-1:], rows[:2] + rows[1:2] + rows[3:]):
            with self.assertRaises(ValueError):
                qualify.check_costs(change)
        for column in range(19):
            fields = rows[1].split(",")
            fields[column] = "-1"
            with self.assertRaises(ValueError, msg=column):
                qualify.check_costs(rows[:1] + [",".join(fields)] + rows[2:])


def proof_log():
    return [f"  bazel-bin/{target}.{ext}"
            for target in ("intake/intake", "triage/triage", "external/rattle_parallel+/examples/total/total")
            for ext in ("tests.theorem", "typing")] + ["INFO: Build completed successfully, 4 total actions"]


class Proofs(unittest.TestCase):
    def test_missing_artifact_failure_or_truncation_cannot_pass(self):
        proof = proof_log()
        qualify.check_proof(proof)
        for i in range(len(proof)):
            with self.assertRaises(ValueError):
                qualify.check_proof(proof[:i] + proof[i + 1:])
        with self.assertRaises(ValueError):
            qualify.check_proof(["ERROR: failed"] + proof)


class Runs(unittest.TestCase):
    def test_profile_needs_four_cpus_and_the_recorded_revision(self):
        info = {"host": {"system": "Linux", "arch": "x86_64"}, "revision": "a" * 40}
        log = ["host Linux x86_64, revision " + info["revision"], "binary sha256 " + "b" * 64,
               "affinity [0, 1, 2, 3] load (0, 0, 0)", "guest x86_64 6.8 cpu.max 400000 100000",
               "72 checked samples, load (0, 0, 0)"]
        self.assertEqual(qualify.check_profile(log, info), "b" * 64)
        for i, replacement in enumerate(("host Darwin arm64", "binary sha256 aa", "affinity [0, 1]",
                                         "guest x86_64 6.8 cpu.max 300000 100000", "72 checked")):
            with self.assertRaises(ValueError):
                qualify.check_profile(log[:i] + [replacement] + log[i+1:], info)


class Captures(unittest.TestCase):
    def setUp(self):
        scratch = TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.native, self.translated = (Path(scratch.name) / m for m in qualify.MODES)
        self.source = dict(revision="a" * 40, dirty=False, image="toolchain", python_image="python",
                           manifest_sha256="b" * 64)
        stack = ExitStack()
        self.addCleanup(stack.close)
        stack.enter_context(patch("qualify.sys.stderr"))
        stack.enter_context(patch("qualify.source", return_value=self.source))
        stack.enter_context(patch("qualify.probe", side_effect=self.probe))
        stack.enter_context(patch("qualify.image_id", return_value="sha256:" + "c" * 64))
        stack.enter_context(patch("qualify.subprocess.run", side_effect=self.run_command))

    def probe(self, mode):
        native = mode == "native"
        host = dict(system="Linux", arch="x86_64" if native else "aarch64", kernel="6.8",
                    cpu="Model", host_avx2=True if native else None)
        self.arch = host["arch"]
        return dict(self.source, host=host, requested_mode=mode, engine=f"linux {self.arch} 29",
                    guest="Linux x86_64", guest_avx2=True, image_id="sha256:" + "c" * 64,
                    compiler_sha256=qualify.COMPILER, compiler_path="/bin/rattle")

    def run_command(self, args, stdout, stderr, **options):
        from subprocess import CompletedProcess
        if args[1] == "prove-callers":
            stderr.write("\n".join(proof_log()).encode())
        elif args[0] == "sh":
            stdout.write("\n".join(cost_rows()).encode())
            stderr.write((f"host Linux {self.arch}, revision " + self.source["revision"]
                          + "\nbinary sha256 " + "b" * 64 + "\naffinity [0, 1, 2, 3] load (0, 0, 0)"
                          + "\nguest x86_64 6 cpu.max max 100000\n72 checked samples, load (0, 0, 0)").encode())
        else:
            stdout.write(qualify.OUTPUT[args[1]].encode())
            stderr.write(f"Compiling {args[1]}\n".encode())
        return CompletedProcess(args, 0)

    def test_replay_requires_both_platforms_and_original_output(self):
        qualify.record("native", self.native)
        qualify.record("translated", self.translated)
        qualify.compare(self.native, self.translated)
        with self.assertRaises(ValueError):
            qualify.compare(self.translated, self.translated)
        with self.assertRaises(FileExistsError):
            qualify.record("native", self.native)
        (self.native / "pooled.out").write_text("other output\n")
        with self.assertRaises(ValueError):
            qualify.compare(self.native, self.translated)

    def test_matching_bad_ids_do_not_count_as_a_pin(self):
        qualify.record("native", self.native)
        qualify.record("translated", self.translated)
        for folder in (self.native, self.translated):
            report = folder / "run.json"
            data = json.loads(report.read_text())
            data["identity"]["compiler_sha256"] = "e" * 64
            report.write_text(json.dumps(data))
        with self.assertRaises(ValueError):
            qualify.compare(self.native, self.translated)

    def test_missing_or_changed_evidence_cannot_pass(self):
        qualify.record("native", self.native)
        qualify.record("translated", self.translated)
        report = self.native / "run.json"
        original = report.read_text()
        for field, value in (("revision", "x"), ("manifest_sha256", None), ("dirty", True),
                             ("guest_avx2", False), ("engine", "linux arm64 29"),
                             ("image_id", "sha256:" + "a" * 64), ("python_image_id", "")):
            data = json.loads(original)
            data["identity"][field] = value
            report.write_text(json.dumps(data))
            with self.assertRaises(ValueError, msg=field):
                qualify.compare(self.native, self.translated)
        data = json.loads(original)
        data["runs"]["proof"]["status"] = 1
        report.write_text(json.dumps(data))
        with self.assertRaises(ValueError):
            qualify.compare(self.native, self.translated)

    def test_failed_command_leaves_partial_logs(self):
        from subprocess import CompletedProcess
        with patch("qualify.subprocess.run", return_value=CompletedProcess(["./run"], 1)):
            with self.assertRaisesRegex(ValueError, "failed"):
                qualify.record("native", self.native)
        self.assertTrue((self.native / "proof.err").is_file())
        self.assertFalse((self.native / "run.json").exists())
        pending = json.loads((self.native / "incomplete.json").read_text())
        self.assertEqual(pending["runs"]["proof"]["status"], 1)

    def test_complete_runs_need_ordered_utc_timestamps(self):
        qualify.record("native", self.native)
        qualify.record("translated", self.translated)
        report = self.translated / "run.json"
        original = report.read_text()
        for field, value in (("started", None), ("finished", None), ("started", "invalid"),
                             ("started", "2000-01-01T00:00:00"), ("finished", "2000-01-01T00:00:00+00:00")):
            with self.subTest(field=field, value=value):
                data = json.loads(original)
                if value is None:
                    del data[field]
                else:
                    data[field] = value
                report.write_text(json.dumps(data))
                with self.assertRaises(ValueError):
                    qualify.compare(self.native, self.translated)

    def test_success_requires_an_integer_exit_status(self):
        qualify.record("native", self.native)
        qualify.record("translated", self.translated)
        report = self.native / "run.json"
        data = json.loads(report.read_text())
        for status in (False, 0.0):
            with self.subTest(status=status):
                data["runs"]["costs"]["status"] = status
                report.write_text(json.dumps(data))
                with self.assertRaises(ValueError):
                    qualify.compare(self.native, self.translated)
