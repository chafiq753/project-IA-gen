import pytesseract
from PIL import Image, ImageOps

LANGUAGES = "ara+fra+eng"
MIN_CONFIDENCE = 40  # sur 100 ; écarte le bruit lu dans les zones sans texte
MIN_WIDTH = 1000


def read_text(image: Image.Image) -> str:
    """Lit le texte (arabe, français, anglais) d'une image, ligne par ligne."""
    gray = ImageOps.exif_transpose(image).convert("L")
    if gray.width < MIN_WIDTH:
        gray = ImageOps.scale(gray, MIN_WIDTH / gray.width)

    data = pytesseract.image_to_data(
        gray, lang=LANGUAGES, output_type=pytesseract.Output.DICT
    )
    lines: dict[tuple, list[str]] = {}
    for i, word in enumerate(data["text"]):
        if word.strip() and float(data["conf"][i]) >= MIN_CONFIDENCE:
            key = (data["block_num"][i], data["par_num"][i], data["line_num"][i])
            lines.setdefault(key, []).append(word.strip())
    return "\n".join(" ".join(words) for words in lines.values())
