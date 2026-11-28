# Changelog

All notable changes to ALICE-RTOS will be documented in this file.

## [Unreleased]

### Changed
- `pyo3` を 0.22 から 0.30 に上げた (Python 3.9〜3.15、0.22 は 3.13 まで) binding の code は変えていない
- CI: `python` job (runner の python3 で `python` feature の clippy と、拡張を debug で build して import する試験)
- Licence: `AGPL-3.0` → `LicenseRef-Proprietary`

### Added
- 試験 `scripts/test_python_bindings.py`: 登録した class の export、ring buffer の FIFO と容量 (256 slot のうち 255)、software timer の単位、scheduler の利用率 (C/T の和) と Liu-Layland の上限 n (2^(1/n) - 1) による判定、kernel の run_for の tick 数を確かめる 6 本 (試験 0 本は失敗) `src/python.rs` の pyclass 5 型に `align_of <= 16` の compile 時 assert

## [0.1.0] - 2026-02-23

### Added
- `task` — static no-alloc task descriptors with `TaskPriority` (CRITICAL/HIGH/NORMAL/LOW/IDLE) and WCET
- `scheduler` — Rate-Monotonic scheduler with deadline tracking (max 16 tasks)
- `timer` — hardware-abstracted system timer (tick / µs / ms conversion)
- `spsc` — lock-free single-producer single-consumer ring buffer (power-of-two capacity)
- `kernel` — top-level RTOS manager (scheduler + timer + 1 KB scratch, < 2 KB total)
- `edge_tasks` (feature `edge`): ALICE-Edge task templates (1 kHz inference, configurable)
- `synth_tasks` (feature `synth`): ALICE-Synth task templates (44.1/48 kHz audio, voice budget calc)
- `motion_tasks` (feature `motion`): ALICE-Motion task templates (10 kHz NURBS, servo/stepper)
- C-ABI FFI bindings: 66 `extern "C"` functions (feature `ffi`)
- Unity C# bindings: 66 `[DllImport]` wrappers + RAII handles (`bindings/unity/AliceRtos.cs`)
- UE5 C++ bindings: 66 `extern "C"` declarations + 5 RAII handles (`bindings/ue5/AliceRtos.h`)
- PyO3 Python bindings: 5 classes — Kernel, KernelStats, Scheduler, SysTimer, SpscRing (feature `python`)
- `#![no_std]` — zero heap, zero external dependencies (core), `std` available via `ffi`/`python` feature
- Feature flags: `cortex-m`, `riscv`, `esp32`, `edge`, `synth`, `motion`, `ffi`, `python`, `std`
- 58 tests (33 core + 11 FFI + 13 task templates + 1 doc-test)
