"""Hardware inventory and independently initialized PyTorch training backends.

Inventory is best effort. A device is ready only after a real optimizer step.
Importing this module never imports torch or initializes a GPU.
"""
from contextlib import nullcontext
from dataclasses import dataclass
import importlib
import platform
import re
import sys

BACKENDS = ("auto", "cuda", "rocm", "directml", "mps", "xpu", "cpu")
GIB = 1024 ** 3
VENDOR = {"cuda": "NVIDIA", "rocm": "AMD", "xpu": "Intel"}
READINESS = ("Ready", "Missing dependency", "Driver incompatibility", "Unsupported GPU",
             "Insufficient memory", "Initialization failure", "Unavailable")


class BackendError(RuntimeError):
    """A backend failure with a reason the interface can show. kind is one of READINESS."""

    def __init__(self, message, kind="Initialization failure"):
        super().__init__(message)
        self.kind = kind


def estimate_weight_bytes(base, bytes_per_param):
    """Rough weight size from a parameter count in the model name, or None if unknown."""
    match = re.search(r"(?<![\d.])(\d+(?:\.\d+)?)[bB](?![a-zA-Z])", str(base))
    return int(float(match[1]) * 1e9 * bytes_per_param) if match else None


def check_fit(weight_bytes, free_bytes):
    """Return a problem description when weights cannot fit, otherwise None."""
    if weight_bytes is None or free_bytes is None or weight_bytes <= free_bytes:
        return None
    return (f"Estimated base weights ({weight_bytes / GIB:.1f} GiB) exceed reported free memory "
            f"({free_bytes / GIB:.1f} GiB). Choose a smaller base model or train on CPU.")


def adapters():
    """Read Windows display adapter metadata. Reported memory may be shared."""
    if sys.platform != "win32":
        return []
    try:
        import winreg
        root = r"SYSTEM\CurrentControlSet\Control\Class\{4d36e968-e325-11ce-bfc1-08002be10318}"
        result = []
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, root) as key:
            for i in range(winreg.QueryInfoKey(key)[0]):
                name = winreg.EnumKey(key, i)
                if not name.isdigit():
                    continue
                try:
                    with winreg.OpenKey(key, name) as sub:
                        def value(label):
                            try:
                                return winreg.QueryValueEx(sub, label)[0]
                            except OSError:
                                return None
                        model = value("DriverDesc")
                        if not model:
                            continue
                        pci = str(value("MatchingDeviceId") or "")
                        vendor = ("AMD" if "VEN_1002" in pci.upper() else
                                  "NVIDIA" if "VEN_10DE" in pci.upper() else
                                  "Intel" if "VEN_8086" in pci.upper() else "Unknown")
                        memory = value("HardwareInformation.qwMemorySize")
                        result.append(dict(vendor=vendor, model=model, driver=value("DriverVersion"), pci_id=pci,
                                           reported_bytes=memory if isinstance(memory, int) else None,
                                           architecture=None))
                except OSError:
                    continue
        return result
    except OSError:
        return []


@dataclass
class Backend:
    name: str
    device: object
    dtype: object
    precision: str
    total_bytes: int | None = None
    free_bytes: int | None = None
    model: str | None = None
    architecture: str | None = None

    def autocast(self, torch):
        # Keep adapters in float32. Only the CUDA/HIP path uses AMP.
        if self.name in ("cuda", "rocm") and self.precision in ("float16", "bfloat16"):
            return torch.autocast(device_type="cuda", dtype=self.dtype)
        return nullcontext()

    def scaler(self, torch):
        if self.name in ("cuda", "rocm") and self.precision == "float16":
            return torch.amp.GradScaler("cuda")
        return None

    def memory(self, torch):
        if self.name in ("cuda", "rocm"):
            try:
                free, total = torch.cuda.mem_get_info(self.device)
                return {"free_bytes": free, "total_bytes": total}
            except Exception:
                pass
        return {"free_bytes": self.free_bytes, "total_bytes": self.total_bytes}

    def release(self, torch):
        if self.name in ("cuda", "rocm"):
            torch.cuda.empty_cache()
        elif self.name == "mps" and hasattr(torch, "mps"):
            torch.mps.empty_cache()
        elif self.name == "xpu" and hasattr(torch, "xpu"):
            torch.xpu.empty_cache()


def initialize(torch, name, smoke=True):
    """Initialize one explicitly named backend. Fail rather than mislabel hardware."""
    if name not in BACKENDS[1:]:
        raise ValueError("Unknown backend: " + name)
    hip = bool(getattr(torch.version, "hip", None))
    if name in ("cuda", "rocm"):
        has_gpu_build = hip or getattr(torch.version, "cuda", None)
        if not has_gpu_build:
            raise BackendError("This PyTorch build has no CUDA or ROCm support (CPU-only build).",
                               "Missing dependency")
        if hip != (name == "rocm"):
            built = "ROCm" if hip else "CUDA"
            raise BackendError(f"Installed PyTorch runtime does not match {name}: this build targets {built}.",
                               "Missing dependency")
        if not torch.cuda.is_available():
            raise BackendError("PyTorch cannot initialize its GPU runtime. Check the matching driver and PyTorch build.",
                               "Driver incompatibility")
        props = torch.cuda.get_device_properties(0)
        bf16 = bool(torch.cuda.is_bf16_supported())
        dtype = torch.bfloat16 if bf16 else torch.float16
        b = Backend(name, torch.device("cuda:0"), dtype, "bfloat16" if bf16 else "float16",
                    getattr(props, "total_memory", None), model=props.name,
                    architecture=getattr(props, "gcnArchName", None))
    elif name == "directml":
        try:
            dml = importlib.import_module("torch_directml")
        except ImportError as exc:
            raise BackendError("Missing torch-directml in this Python environment.", "Missing dependency") from exc
        model = None
        if hasattr(dml, "device_name"):
            try:
                model = dml.device_name(0)
            except Exception:
                pass
        b = Backend(name, dml.device(), torch.float32, "float32", model=model)
    elif name == "mps":
        if not getattr(torch.backends, "mps", None) or not torch.backends.mps.is_available():
            raise BackendError("MPS is unavailable.", "Unavailable")
        b = Backend(name, torch.device("mps"), torch.float32, "float32")
    elif name == "xpu":
        if not hasattr(torch, "xpu") or not torch.xpu.is_available():
            raise BackendError("Intel XPU is unavailable.", "Unavailable")
        b = Backend(name, torch.device("xpu"), torch.float32, "float32")
    else:
        b = Backend(name, torch.device("cpu"), torch.float32, "float32")
    if smoke:
        try:
            smoke_test(torch, b)
        except BackendError:
            raise
        except Exception as exc:
            kind = "Insufficient memory" if "out of memory" in str(exc).lower() else "Initialization failure"
            raise BackendError(name + " self-test failed: " + str(exc)[:300], kind) from exc
    memory = b.memory(torch)
    b.total_bytes, b.free_bytes = memory["total_bytes"], memory["free_bytes"]
    return b


def smoke_test(torch, backend):
    """Exercise allocation, autograd and the same optimizer used by the trainer."""
    x = torch.nn.Parameter(torch.tensor([1., 2.], device=backend.device))
    optimizer = torch.optim.AdamW([x], lr=.01, foreach=False)
    optimizer.zero_grad()
    loss = (x * x).sum()
    loss.backward()
    torch.nn.utils.clip_grad_norm_([x], 1.0, foreach=False)
    optimizer.step()
    if not bool(torch.isfinite(x.detach()).all().item()):
        raise RuntimeError("Non-finite result during optimizer smoke test.")


def resolve(torch, requested="auto", smoke=True):
    if requested not in BACKENDS:
        raise ValueError("Unknown backend: " + requested)
    if requested != "auto":
        return initialize(torch, requested, smoke)
    hip = bool(getattr(torch.version, "hip", None))
    choices = ["rocm" if hip else "cuda", "mps", "xpu", "directml", "cpu"]
    errors = []
    for name in choices:
        try:
            return initialize(torch, name, smoke)
        except Exception as exc:
            errors.append(f"{name}: {exc}")
    raise RuntimeError("No backend initialized. " + "; ".join(errors))


def recommendations(backend):
    free = backend.free_bytes
    # Conservative suggestions. Model size is a choice, never changed automatically.
    low = free is None or free < 8 * GIB
    return dict(batch=1 if low else 2, accum=8 if low else 4,
                max_len=512 if low else 768, grad_ckpt=low, workers=0,
                checkpoint_steps=25 if low else 100,
                base_hint="0.5B or smaller" if low else "Check model memory requirements")


def model_dtype_kwargs(dtype):
    """Transformers 4.56+ renamed torch_dtype to dtype. The DirectML pins use the older name."""
    try:
        from importlib.metadata import version
        parts = [int(x) for x in re.findall(r"\d+", version("transformers"))[:2]]
        return {"dtype": dtype} if parts >= [4, 56] else {"torch_dtype": dtype}
    except Exception:
        return {"torch_dtype": dtype}


def hint(name, kind, adapter_list=()):
    """Actionable next step for a backend that is not ready. Instructions, not claims of support."""
    windows = sys.platform == "win32"
    amd = any(a["vendor"] == "AMD" for a in adapter_list)
    if kind == "Ready":
        return None
    if name == "cuda":
        if kind == "Unsupported GPU":
            return "CUDA needs an NVIDIA GPU, and Windows reports none. Use the backend that matches your hardware."
        if kind == "Missing dependency":
            return "Install a CUDA build of PyTorch that matches your NVIDIA driver (pytorch.org selector)."
        return "Update the NVIDIA driver, then run the backend test again."
    if name == "rocm":
        if kind == "Unsupported GPU":
            return "ROCm needs a supported AMD GPU, and none was detected."
        if windows and amd:
            return ("AMD documents ROCm for selected Radeon GPUs on Windows with Python 3.12, and its limitations page "
                    "lists ML training as unsupported. Check your exact GPU in AMD's compatibility matrix. "
                    "Otherwise use DirectML (experimental), CPU, or Linux/WSL2 with a supported GPU.")
        return "Install the PyTorch build from AMD's ROCm matrix for your GPU. Do not install ROCm wheels on an unsupported GPU."
    if name == "directml":
        if kind == "Missing dependency":
            return ("Experimental. Create a separate Python 3.10 environment and run: "
                    "py -3.10 -m venv .venv-directml, then .venv-directml\\Scripts\\python.exe -m pip install -r "
                    "requirements-directml.txt. Set NOVA_TRAIN_PYTHON to that python.exe. See AMD_TRAINING.md.")
        return "DirectML needs a DirectX 12 GPU and an up-to-date graphics driver. Operator coverage is incomplete."
    if name == "xpu":
        return "Intel XPU needs a PyTorch build with XPU support and Intel's drivers."
    if name == "mps":
        return "MPS is available only on Apple silicon Macs."
    return "Check the error above and the setup notes in AMD_TRAINING.md."


def compatibility(name, kind):
    if kind == "Ready":
        return "Supported" if name in ("cuda", "cpu") else "Partially supported"
    if kind == "Unsupported GPU":
        return "Unsupported"
    return "Backend unavailable"


def diagnose(probe=False, base=None):
    found = adapters()
    result = dict(python=platform.python_version(), platform=sys.platform, adapters=found, backends={})
    try:
        import torch
    except Exception as exc:
        kind = "Missing dependency" if isinstance(exc, ImportError) else "Initialization failure"
        for name in BACKENDS[1:]:
            result["backends"][name] = dict(status=kind, readiness=kind, compatibility="Backend unavailable",
                detail="PyTorch could not be imported: " + str(exc)[:400],
                hint="Install PyTorch, then Transformers and PEFT (requirements-gpu.txt). See AMD_TRAINING.md.")
        result["selected"] = None
        return result
    result["torch"] = torch.__version__
    vendors = {a["vendor"] for a in found}
    for name in BACKENDS[1:]:
        try:
            b = initialize(torch, name, smoke=probe)
            memory = b.memory(torch)
            entry = dict(status="Ready" if probe else "Initialized, untested",
                readiness="Ready" if probe else "Not tested", compatibility=compatibility(name, "Ready"),
                model=b.model, architecture=b.architecture, precision=b.precision,
                recommended=recommendations(b), **memory)
            if probe and base:
                size = torch.finfo(b.dtype).bits // 8
                estimate = estimate_weight_bytes(base, size)
                entry["fit"] = dict(estimated_bytes=estimate, free_bytes=memory["free_bytes"],
                                    checked=estimate is not None and memory["free_bytes"] is not None)
                problem = check_fit(estimate, memory["free_bytes"])
                if problem:
                    entry.update(readiness="Insufficient memory", detail=problem, hint=hint(name, "Insufficient memory"))
        except Exception as exc:
            kind = getattr(exc, "kind", "Initialization failure")
            # Windows lists the installed adapters, so a missing vendor is a hardware mismatch.
            if name in VENDOR and found and VENDOR[name] not in vendors and kind != "Ready":
                kind = "Unsupported GPU"
                detail = f"Windows reports {', '.join(sorted(vendors))} graphics and no {VENDOR[name]} GPU."
            else:
                detail = str(exc)[:600]
            entry = dict(status="Missing dependency" if kind == "Missing dependency" else
                         "Unavailable" if kind in ("Unavailable", "Unsupported GPU") else kind,
                         readiness=kind, compatibility=compatibility(name, kind), detail=detail,
                         hint=hint(name, kind, found))
        result["backends"][name] = entry
    result["selected"] = next((n for n in ("rocm", "cuda", "mps", "xpu", "directml", "cpu")
                               if result["backends"][n]["status"] == "Ready"
                               and result["backends"][n]["readiness"] == "Ready"), None)
    return result


if __name__ == "__main__":
    import argparse
    import json
    p = argparse.ArgumentParser()
    p.add_argument("--probe", action="store_true", help="Run a tensor/backward/optimizer test on each available backend")
    p.add_argument("--base", help="Base model name, used to estimate whether its weights fit in memory")
    a = p.parse_args()
    print(json.dumps(diagnose(a.probe, a.base), indent=2))
