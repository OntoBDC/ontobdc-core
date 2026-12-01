import re
from pathlib import Path

from PIL import Image, ImageOps

from ontobdc.context.adapter.alternative_files import Conversion
from ontobdc.shared.domain.vocabulary import OBDC

# The longest side of a thumbnail, in pixels.
THUMBNAIL_SIDE: int = 256
THUMBNAIL_QUALITY: int = 80


def _decoded(source: Path) -> Image.Image:
    """The photo of the HEIC, turned the way it was taken.

    Raises:
        ImportError: the HEIC decoder, `pillow-heif`, is not installed.
    """
    try:
        import pillow_heif
    except ImportError as error:
        raise ImportError("HEIC files are converted with pillow-heif, which is not installed.") from error

    pillow_heif.register_heif_opener()
    return ImageOps.exif_transpose(Image.open(source))


def _to_png(source: Path, target: Path) -> None:
    _decoded(source).save(target, format="PNG", optimize=True)


def _to_thumbnail(source: Path, target: Path) -> None:
    photo: Image.Image = _decoded(source).convert("RGB")
    photo.thumbnail((THUMBNAIL_SIDE, THUMBNAIL_SIDE), Image.Resampling.LANCZOS)
    photo.save(target, format="JPEG", quality=THUMBNAIL_QUALITY)


#: A HEIC, as a PNG to open in its place: ``<sha256>.png``, in the mode view.
HEIC_TO_PNG: Conversion = Conversion(
    source_extension="heic",
    name_of=lambda sha256: f"{sha256}.png",
    name_pattern=re.compile(r"^[0-9a-f]{64}\.png$"),
    mode=OBDC.View,
    triple_file="alternative_view.ttl",
    convert=_to_png,
)

#: A HEIC, as a small JPEG that stands for it in the lists: ``<sha256>.thumb.jpg``, in the mode thumbnail.
HEIC_TO_THUMBNAIL: Conversion = Conversion(
    source_extension="heic",
    name_of=lambda sha256: f"{sha256}.thumb.jpg",
    name_pattern=re.compile(r"^[0-9a-f]{64}\.thumb\.jpg$"),
    mode=OBDC.Thumbnail,
    triple_file="alternative_thumbnail.ttl",
    convert=_to_thumbnail,
)
