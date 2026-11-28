#!/usr/bin/env python3
"""Python-side tests for the `python` feature (src/python.rs).

Builds the crate as a Python extension for the interpreter running this script
(`cargo rustc --lib --crate-type cdylib --features pyo3`, PYO3_PYTHON = this
interpreter), imports it as `alice_rtos`, checks that every class is exported, the ring
buffer's FIFO order and capacity, the software timer's units, and the
scheduler's utilization and Liu-Layland schedulability (sum C/T against
n (2**(1/n) - 1), written below).

The extension is built in the debug profile on purpose: debug assertions make
pyo3 abort on a misaligned pyclass (contents aligned above CPython's 16 bytes),
which a release build would run as silent undefined behaviour (src/python.rs
also asserts the alignment of every pyclass at compile time).

Usage: python3 scripts/test_python_bindings.py
Exit 1 when the build fails, when a test fails or when no test ran.
"""

from __future__ import annotations

import importlib.util
import math
import os
import pathlib
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
MODULE = None  # set by load_module()


def build_extension() -> pathlib.Path:
    env = dict(os.environ)
    env["PYO3_PYTHON"] = sys.executable
    target_dir = pathlib.Path(env.get("CARGO_TARGET_DIR", ROOT / "target"))
    cmd = ["cargo", "rustc", "--lib", "--crate-type", "cdylib", "--features", "python"]
    profile = "debug"
    if sys.platform == "darwin":
        # the interpreter provides the Python symbols at import time; maturin passes the same
        # two arguments (a dependency's build script cannot add link arguments to this cdylib)
        cmd += ["--", "-C", "link-arg=-undefined", "-C", "link-arg=dynamic_lookup"]
    print("+", " ".join(cmd), f"(PYO3_PYTHON={sys.executable})", flush=True)
    subprocess.run(cmd, cwd=ROOT, env=env, check=True)
    out = target_dir / profile
    for name in ("libalice_rtos.so", "libalice_rtos.dylib", "alice_rtos.dll"):
        if (out / name).is_file():
            return out / name
    raise SystemExit(f"no extension library found in {out}")


def load_module(lib: pathlib.Path, workdir: pathlib.Path):
    suffix = ".pyd" if sys.platform == "win32" else ".so"
    dest = workdir / f"alice_rtos{suffix}"
    shutil.copyfile(lib, dest)
    spec = importlib.util.spec_from_file_location("alice_rtos", dest)
    if spec is None or spec.loader is None:
        raise SystemExit(f"cannot load {dest}")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


EXPORTED = ["Kernel", "KernelStats", "Scheduler", "SysTimer", "SpscRing"]


def liu_layland(n: int) -> float:
    return n * (2.0 ** (1.0 / n) - 1.0)


class ExportTests(unittest.TestCase):
    def test_every_class_is_exported(self):
        self.assertEqual([n for n in EXPORTED if not hasattr(MODULE, n)], [])


class RingTests(unittest.TestCase):
    def test_fifo_and_capacity(self):
        r = MODULE.SpscRing()
        self.assertEqual(r.capacity, 255)  # 256 slots, one kept free to tell full from empty
        self.assertTrue(r.is_empty)
        self.assertIsNone(r.pop())
        for i in range(255):
            self.assertTrue(r.push(i * 7))
        self.assertTrue(r.is_full)
        self.assertFalse(r.push(1))
        self.assertEqual(r.len, 255)
        self.assertEqual([r.pop() for _ in range(255)], [i * 7 for i in range(255)])
        self.assertTrue(r.is_empty)


class TimerTests(unittest.TestCase):
    def test_software_timer_units(self):
        t = MODULE.SysTimer.software()
        t.advance(1500)
        t.advance(2500)
        self.assertEqual(t.now_us, 4000)
        self.assertEqual(t.now_ms, 4)
        self.assertAlmostEqual(t.now_secs, 0.004, places=6)
        t.reset()
        self.assertEqual(t.now_us, 0)


class SchedulerTests(unittest.TestCase):
    TASKS = [("a", 1, 1000, 250), ("b", 2, 2000, 500), ("c", 3, 4000, 400)]

    def test_utilization_is_sum_of_c_over_t(self):
        s = MODULE.Scheduler()
        for t in self.TASKS:
            self.assertIsNotNone(s.register(*t))
        self.assertEqual(s.active_task_count, 3)
        want = sum(c / p for _, _, p, c in self.TASKS)
        self.assertAlmostEqual(s.total_utilization, want, places=5)
        self.assertEqual(s.is_schedulable, want <= liu_layland(3))

    def test_over_the_bound_is_not_schedulable(self):
        s = MODULE.Scheduler()
        s.register("a", 1, 1000, 450)
        s.register("b", 2, 1000, 450)  # 0.9 > 2 (sqrt 2 - 1) = 0.828
        self.assertAlmostEqual(s.total_utilization, 0.9, places=5)
        self.assertFalse(s.is_schedulable)
        one = MODULE.Scheduler()
        one.register("a", 1, 1000, 450)  # 0.45 <= 1 (2 - 1) = 1.0
        self.assertTrue(one.is_schedulable)

    def test_kernel_run_for_counts_ticks(self):
        k = MODULE.Kernel.testing()
        for t in self.TASKS:
            k.add_task(*t)
        stats = k.run_for(10_000, 100)
        self.assertEqual(stats.total_us, 10_000)
        self.assertEqual(stats.total_ticks, 100)
        self.assertAlmostEqual(k.utilization, sum(c / p for _, _, p, c in self.TASKS), places=5)


def main() -> int:
    global MODULE
    print(f"python {sys.version.split()[0]} ({sys.executable})", flush=True)
    lib = build_extension()
    with tempfile.TemporaryDirectory() as tmp:
        MODULE = load_module(lib, pathlib.Path(tmp))
        suite = unittest.defaultTestLoader.loadTestsFromModule(sys.modules[__name__])
        result = unittest.TextTestRunner(verbosity=2).run(suite)
    if result.testsRun == 0:
        print("no test ran", file=sys.stderr)
        return 1
    print(f"python bindings: {result.testsRun} tests, {len(result.failures)} failures, {len(result.errors)} errors")
    return 0 if result.wasSuccessful() else 1


if __name__ == "__main__":
    sys.exit(main())
