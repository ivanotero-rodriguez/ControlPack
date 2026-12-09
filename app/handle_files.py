import warnings
from pathlib import Path
from uuid import uuid4

from flask import current_app
from PIL import Image, UnidentifiedImageError

ALLOWED_EXTS = {".png", ".jpg", ".jpeg", ".gif", ".webp"}
MAX_SIZE_BYTES = 5 * 1024 * 1024
ALLOWED_FORMATS = {"PNG", "JPEG", "GIF", "WEBP"}


def asset_dirs():
    root = Path(current_app.config["UPLOAD_ROOT"])
    return root / "images", root / "thumbnails"


def save_file(file_storage):
    if not file_storage or not file_storage.filename:
        return None, None
    ext = Path(file_storage.filename).suffix.lower()
    if ext not in ALLOWED_EXTS:
        return None, "La imagen no tiene una extensión permitida."
    file_storage.stream.seek(0, 2)
    size = file_storage.stream.tell()
    file_storage.stream.seek(0)
    if size > MAX_SIZE_BYTES:
        return None, "La imagen supera los 5 MB."

    images, thumbs = asset_dirs()
    images.mkdir(parents=True, exist_ok=True)
    thumbs.mkdir(parents=True, exist_ok=True)
    filename = f"{uuid4()}{ext}"
    image_path, thumb_path = images / filename, thumbs / filename
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            with Image.open(file_storage.stream) as image:
                if image.format not in ALLOWED_FORMATS:
                    return None, "El archivo no contiene una imagen compatible."
                image.verify()
            file_storage.stream.seek(0)
            file_storage.save(image_path)
            with Image.open(image_path) as image:
                image.thumbnail((150, 150))
                if ext in {".jpg", ".jpeg"}:
                    image = image.convert("RGB")
                image.save(thumb_path)
    except (OSError, ValueError, UnidentifiedImageError, Image.DecompressionBombError, Image.DecompressionBombWarning):
        delete_file(filename)
        return None, "No se pudo procesar la imagen. Comprueba que sea un archivo válido."
    return filename, None


def delete_file(filename):
    if not filename:
        return
    # Solo se aceptan nombres simples; nunca rutas proporcionadas por un cliente.
    if Path(filename).name != filename or "/" in filename or "\\" in filename or filename in {".", ".."}:
        return
    for folder in asset_dirs():
        path = folder / filename
        try:
            path.unlink(missing_ok=True)
        except OSError:
            current_app.logger.warning("No se pudo eliminar una imagen de un envío.")
