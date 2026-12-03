import torch

GIB = 1024 ** 3


def select_profile(total_gib, free_gib, bf16_supported):
    if not bf16_supported:
        raise RuntimeError("BF16 compatible GPU required")

    if total_gib >= 23 and free_gib >= 20:
        return {
            "profile": "high",
            "model": "Qwen2.5-VL-7B-Instruct",
            "quantization": "none",
            "dtype": "bfloat16",
            "fps": 4.0,
            "max_frames": 32,
            "max_tokens": 256
        }

    if total_gib >= 11.5 and free_gib >= 10:
        return {
            "profile": "balanced",
            "model": "Qwen2.5-VL-7B-Instruct",
            "quantization": "nf4",
            "dtype": "bfloat16",
            "fps": 4.0,
            "max_frames": 32,
            "max_tokens": 256
        }

    if total_gib >= 5.5 and free_gib >= 4.5:
        return {
            "profile": "low_vram",
            "model": "Qwen2.5-VL-3B-Instruct",
            "quantization": "nf4",
            "dtype": "bfloat16",
            "fps": 2.0,
            "max_frames": 32,
            "max_tokens": 192
        }

    raise RuntimeError(
        f"Insufficient GPU memory: {free_gib:.2f} GiB free. "
        "At least 4.5 GiB free VRAM is required."
    )


def detect_gpu(device_index=0):
    if not torch.cuda.is_available():
        raise RuntimeError("CUDA GPU not available")

    with torch.cuda.device(device_index):
        free, total = torch.cuda.mem_get_info(device_index)
        bf16 = torch.cuda.is_bf16_supported()

    return {
        "device": f"cuda:{device_index}",
        "gpu_name": torch.cuda.get_device_name(device_index),
        "total_vram_gib": round(total / GIB, 3),
        "free_vram_gib": round(free / GIB, 3),
        "bf16_supported": bf16,
        **select_profile(total / GIB, free / GIB, bf16)
    }
