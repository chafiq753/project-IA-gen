from pathlib import Path

import av
from PIL import Image, UnidentifiedImageError

MAX_FRAMES = 12
MIN_INTERVAL = 1.0  # secondes


def detect_kind(path: str) -> str:
    """Retourne "image", "video" ou "audio" d'après le contenu du fichier."""
    try:
        with Image.open(path) as image:
            image.verify()
        return "image"
    except (UnidentifiedImageError, OSError, SyntaxError):
        pass
    try:
        with av.open(path) as container:
            if any(not _is_cover(s) for s in container.streams.video):
                return "video"
            if container.streams.audio:
                return "audio"
    except (av.FFmpegError, OSError):
        pass
    raise ValueError("Format non reconnu : image, vidéo ou audio attendu.")


def _is_cover(stream) -> bool:
    """Pochette d'album intégrée à un fichier audio, et non une vraie vidéo."""
    return bool(stream.disposition & av.stream.Disposition.attached_pic)


def has_audio(path: str) -> bool:
    with av.open(path) as container:
        return bool(container.streams.audio)


def extract_frames(path: str, out_dir: Path) -> list[dict]:
    """Enregistre au plus MAX_FRAMES images réparties sur la durée de la vidéo."""
    out_dir.mkdir(parents=True, exist_ok=True)
    frames: list[dict] = []
    with av.open(path) as container:
        stream = next(s for s in container.streams.video if not _is_cover(s))
        stream.thread_type = "AUTO"
        duration = container.duration / av.time_base if container.duration else 0
        interval = max(MIN_INTERVAL, duration / MAX_FRAMES)
        start = None
        for frame in container.decode(stream):
            if frame.time is None:
                continue
            if start is None:
                start = frame.time
            time = frame.time - start
            if time < len(frames) * interval:
                continue
            name = f"frame_{len(frames):02d}.jpg"
            frame.to_image().save(out_dir / name, quality=95)
            frames.append({"time": round(time, 2), "file": name})
            if len(frames) == MAX_FRAMES:
                break
    return frames
