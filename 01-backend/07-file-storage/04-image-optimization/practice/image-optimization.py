"""Image optimization with Pillow: validate, strip EXIF/GPS, resize, thumbnails, WebP, offload to a worker.

Users upload 6 MB phone photos with GPS coordinates inside. Before storing/serving: verify it's really an image,
fix rotation, strip metadata, cap the dimensions, and make small WebP variants. This is CPU-heavy, so do it
off the request path (worker/queue, see 08-async-and-workers) and serve the results via CDN.

Needs: pip install pillow      Run:  python image-optimization.py
"""

import io

from PIL import Image, ImageOps

MAX_PIXELS = 40_000_000                                  # decompression-bomb guard (also set below)
Image.MAX_IMAGE_PIXELS = MAX_PIXELS
SIZES = {"thumb": 128, "medium": 640, "large": 1600}     # max edge in px


def make_sample_with_exif() -> bytes:
    img = Image.new("RGB", (4000, 3000), (30, 120, 200))
    exif = Image.Exif()
    exif[0x010F] = "PhoneCo"                            # Make
    exif[0x0112] = 6                                    # Orientation: rotate 90
    exif[0x8825] = {1: "N", 2: (12.0, 58.0, 0.0)}       # GPS block (privacy leak!)
    buf = io.BytesIO()
    img.save(buf, "JPEG", quality=95, exif=exif)
    return buf.getvalue()


def process(raw: bytes) -> dict[str, bytes]:
    try:
        Image.open(io.BytesIO(raw)).verify()             # cheap integrity check (file must then be re-opened)
        img = Image.open(io.BytesIO(raw))
    except Exception:
        raise ValueError("not a valid image")
    if img.format not in {"JPEG", "PNG", "WEBP"}:
        raise ValueError(f"format {img.format} not allowed")
    img = ImageOps.exif_transpose(img)                   # apply the rotation BEFORE dropping EXIF
    img = img.convert("RGB")                             # fresh pixel data = no EXIF/GPS carried over
    out = {}
    for name, edge in SIZES.items():
        v = img.copy()
        v.thumbnail((edge, edge))                        # keeps aspect ratio, never upscales
        buf = io.BytesIO()
        v.save(buf, "WEBP", quality=80, method=4)
        out[name] = buf.getvalue()
    return out


if __name__ == "__main__":
    raw = make_sample_with_exif()
    before = Image.open(io.BytesIO(raw))
    print("1. original:", before.size, f"{len(raw) / 1024:.0f} KB", "| EXIF tags:", len(before.getexif()),
          "| GPS present:", 0x8825 in before.getexif())

    variants = process(raw)
    print("\n2. processed variants (WebP, EXIF stripped, rotation applied):")
    for name, data in variants.items():
        im = Image.open(io.BytesIO(data))
        print(f"   {name:7} {im.size[0]:>5}x{im.size[1]:<5} {len(data) / 1024:6.1f} KB | EXIF tags: {len(im.getexif())}")
    print("   (original 4000x3000 rotated -> 3000x4000, so the long edge is now height)")

    print("\n3. rejecting bad input:")
    for label, data in [("random bytes", b"not an image at all"), ("text with .jpg name", b"<?php evil ?>")]:
        try:
            process(data)
        except ValueError as e:
            print(f"   {label:20} -> {e}")

    print("\nWhere it runs: upload -> store original in S3 (private) -> enqueue job -> worker writes variants")
    print("(images/<id>/thumb.webp ...) -> DB row status 'ready'. Serve through a CDN with long cache headers;")
    print("version the key (hash in name) so you never need invalidation. Use <picture>/srcset for responsive sizes.")
    print("Formats: WebP = good default | AVIF = smaller, slower to encode | keep JPEG fallback if you must.")
    print("Rules: strip EXIF/GPS | cap pixels (decompression bombs) | allow-list formats | never trust the extension")
    print("| exif_transpose first | process asynchronously | libvips/pyvips or a service (imgix, Cloudflare Images) at scale.")
