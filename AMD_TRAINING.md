# Training backends

Nova's byte transformer remains CPU-only. The separate LoRA trainer uses PyTorch,
Transformers and PEFT. CUDA and ROCm share PyTorch's `torch.cuda` interface, so
Nova checks the runtime's HIP build before choosing the backend name.

## Diagnose first

From the Nova folder, run

    .venv\Scripts\python.exe hardware.py --probe

Or open Model lab and select **Detect and test backends**. A successful probe
allocates a tensor, differentiates a loss and performs an AdamW step. It does
not establish that every operation in a large model works. The Windows display
memory figure may include shared memory. Free VRAM is reported only when the
backend exposes it. GPU architecture and driver information may be unavailable.

## Reading the Model lab hardware tab

Each backend shows one readiness state. Ready means it passed the self-test.
Missing dependency means the matching PyTorch or torch-directml build is not
installed in that Python. Driver incompatibility means the PyTorch build is
right but the GPU runtime would not start. Unsupported GPU means Windows lists
no adapter from the vendor that backend needs. Insufficient memory means the
base model's estimated weights exceed reported free memory. Initialization
failure means the self-test itself failed. Each state comes with the next step.
The memory estimate reads the parameter count from the model name (for example
0.5B) and is skipped when the name has none or the backend reports no free
memory, as DirectML does.

## Windows AMD

AMD's ROCm 7.2.1 Windows matrix lists selected Radeon GPUs, Python 3.12 and
PyTorch 2.9. Its Windows installation guide specifies driver 26.2.2. The
corresponding limitations page states that ML training is unsupported.
Check the current matrices for your exact hardware and release before installing.

On the inspected PC, Windows reported AMD Radeon (TM) Graphics, PCI
1002:15E7, driver 31.0.21914.9003 and 2 GiB of reported adapter memory.
That PCI ID does not appear in AMD's listed 7.2.1 Radeon Windows matrix.
The Windows driver version is not directly comparable to AMD's Adrenalin
release number. No ROCm training support is established for this device.

- https://rocm.docs.amd.com/projects/radeon-ryzen/en/latest/docs/compatibility/compatibilityrad/windows/windows_compatibility.html
- https://rocm.docs.amd.com/projects/radeon-ryzen/en/docs-7.2.1/docs/install/installrad/windows/install-pytorch.html
- https://rocm.docs.amd.com/projects/radeon-ryzen/en/latest/docs/limitations/limitationsrad.html

DirectML is an experimental alternative for DirectX 12 hardware. Microsoft
documents PyTorch support in public preview. Operator coverage is incomplete,
and Nova's full LoRA workload has not been verified on your GPU. Use a separate
environment so the DirectML package's PyTorch version does not replace your
existing installation. Microsoft recommends Python 3.10 in its setup example.
For example, if Python 3.10 is installed, in PowerShell run

    py -3.10 -m venv .venv-directml
    .\.venv-directml\Scripts\python.exe -m pip install -r requirements-directml.txt
    .\.venv-directml\Scripts\python.exe hardware.py --probe
    .\.venv-directml\Scripts\python.exe finetune.py --device directml --base Qwen/Qwen2.5-Coder-0.5B --project "C:\path\to\game"

The dependency combination is a starting point and has not been validated on
physical AMD hardware. A model download is required on first use. If a required
operator fails, use CPU or an existing supported cloud GPU workflow. Do not
install ROCm wheels for an unsupported GPU. WSL support also depends on AMD's
GPU, driver and distribution matrix.

To launch website LoRA jobs in that environment, set `NOVA_TRAIN_PYTHON` to
the full Python executable path before starting `run.cmd`. Website inference
uses the website's Python environment, so install compatible inference
dependencies there or run the trainer's Python directly for generation.

## Other backends

Install the matching PyTorch build using the official selector, then install
`requirements-gpu.txt`. For CPU use the CPU wheel index. For supported ROCm
devices on Linux or WSL, follow AMD's matching installation matrix. For NVIDIA,
use the CUDA wheel matching the driver. Run the probe before training.

    python -m pip install -r requirements-gpu.txt
    python hardware.py --probe
    python finetune.py --device auto --project "C:\path\to\game"

Automatic settings choose conservative batch size, accumulation, context length,
gradient checkpointing and checkpoint interval. Explicit options override them.
Model and dataset selection remain explicit. `--device cpu` forces CPU.
The trainer uses single-process loading and reports the selected backend.
Memory estimates are incomplete and an out-of-memory error can still occur.

## Interrupt and resume

Use Stop in the website or create the file passed through `--stop-file`.
The trainer stops after an optimizer update and writes
`data/llm_training_state.pt`. Resume with `--resume-state` and the same
model, dataset, seed and training settings. Checkpoints are also written at
`--checkpoint-every` update intervals. A hard termination loses updates since
the last checkpoint. The active adapter is exported after completion.
The existing byte-model checkpoints and training history remain separate.

The existing Colab notebook and `colab_bundle.py` provide remote GPU training.
They require a user-initiated upload and an available cloud runtime.
