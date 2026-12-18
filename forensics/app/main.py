import torch
from fastapi import FastAPI

from app.preprocess.router import router as preprocess_router
from app.provenance.router import router as provenance_router

app = FastAPI(title="FactCheck Agent - Forensics")
app.include_router(preprocess_router)
app.include_router(provenance_router)

MIB = 1024**2


@app.get("/health")
def health() -> dict:
    """État du service et du GPU (VRAM en MiB)."""
    info = {
        "status": "ok",
        "service": "forensics",
        "torch": torch.__version__,
        "cuda": torch.cuda.is_available(),
        "gpu_name": None,
        "vram_total_mib": None,
        "vram_free_mib": None,
    }
    if info["cuda"]:
        free, total = torch.cuda.mem_get_info()
        info["gpu_name"] = torch.cuda.get_device_name()
        info["vram_total_mib"] = total // MIB
        info["vram_free_mib"] = free // MIB
    return info
