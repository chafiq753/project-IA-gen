import gc
import threading
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from typing import TypeVar

import torch

T = TypeVar("T")

_gpu_lock = threading.Lock()


@contextmanager
def exclusive_model(load: Callable[[], T], unload: Callable[[T], None]) -> Iterator[T]:
    """Charge un modèle seul sur le GPU, puis libère sa VRAM (6 Go au total).

    L'appelant ne doit pas conserver de référence au modèle après le bloc.
    """
    with _gpu_lock:
        model = load()
        try:
            yield model
        finally:
            unload(model)
            del model
            gc.collect()
            if torch.cuda.is_available():
                torch.cuda.empty_cache()
