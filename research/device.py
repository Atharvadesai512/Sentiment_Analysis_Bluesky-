"""CUDA is required for neural study stages. Never auto-select a CPU backend."""


def require_cuda():
    import torch
    if torch.version.cuda is None or not torch.cuda.is_available():
        raise RuntimeError(
            f"CUDA required, found PyTorch {torch.__version__} at {torch.__file__}. "
            "Use research/launch.ps1 with the project GPU installation or the CUDA lock."
        )
    device=torch.device("cuda:0")
    print(f"GPU: {torch.cuda.get_device_name(device)} | PyTorch {torch.__version__} | CUDA {torch.version.cuda}",flush=True)
    return device


def check_residency(model,device):
    """Require every model parameter to be resident on the requested GPU."""
    devices={parameter.device for parameter in model.parameters()}
    if devices!={device}:
        raise RuntimeError(f"Expected all weights on {device}, got {devices}")
