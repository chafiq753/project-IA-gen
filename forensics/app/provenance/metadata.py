import re

from PIL import ExifTags, Image

GENERATORS = re.compile(
    r"stable diffusion|midjourney|dall[-·. ]?e|comfyui|automatic1111|novelai|"
    r"adobe firefly|leonardo\.ai|invokeai",
    re.IGNORECASE,
)
# Champs texte PNG écrits par les interfaces Stable Diffusion courantes.
PNG_GENERATION_KEYS = {"parameters", "prompt", "workflow", "invokeai_metadata"}
XMP_SOURCE_TYPE = re.compile(
    r"digitalsourcetype/(trainedAlgorithmicMedia|compositeWithTrainedAlgorithmicMedia)\b"
)


def _text(value) -> str:
    if isinstance(value, bytes):
        value = value.decode("utf-8", "replace")
    return str(value).strip("\x00 ")[:300]


def read_metadata(path: str) -> dict:
    """Lit EXIF, XMP et champs PNG d'une image, et relève les indices d'IA."""
    with Image.open(path) as image:
        exif = image.getexif()
        details = exif.get_ifd(ExifTags.IFD.Exif)
        fields = {
            "camera_make": exif.get(ExifTags.Base.Make),
            "camera_model": exif.get(ExifTags.Base.Model),
            "software": exif.get(ExifTags.Base.Software),
            "modified_at": exif.get(ExifTags.Base.DateTime),
            "taken_at": details.get(ExifTags.Base.DateTimeOriginal),
        }
        # Présence seulement : la position exacte est une donnée personnelle.
        has_gps = bool(exif.get_ifd(ExifTags.IFD.GPSInfo))
        info = dict(image.info)

    fields = {key: _text(value) for key, value in fields.items() if value}
    signals = []
    if match := GENERATORS.search(fields.get("software", "")):
        signals.append(f"EXIF Software : {match.group()}")
    signals += [
        f"Champ PNG « {key} » : paramètres de génération"
        for key in sorted(PNG_GENERATION_KEYS & info.keys())
        if isinstance(info[key], str)
    ]
    xmp = info.get("xmp") or info.get("XML:com.adobe.xmp") or ""
    xmp = xmp.decode("utf-8", "replace") if isinstance(xmp, bytes) else str(xmp)
    if match := XMP_SOURCE_TYPE.search(xmp):
        signals.append(f"XMP DigitalSourceType : {match.group(1)}")
    return {"fields": fields, "has_gps": has_gps, "ai_signals": signals}
