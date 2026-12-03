"""Ausgabe in den Linux-Framebuffer (``/dev/fb0``) – ohne Desktop, ohne Browser.

Raspberry Pi OS (KMS) stellt das HDMI-Bild auch als Framebuffer bereit; die
Text-Konsole schreibt dort ebenfalls hinein. Unterstützt 16 Bit (RGB565) und
32 Bit (XRGB8888). Der Nutzer der Box braucht die Gruppe ``video`` (Standard).
"""
from __future__ import annotations

from pathlib import Path


class FramebufferError(RuntimeError):
    """Framebuffer nicht nutzbar (Klartext fürs Log)."""


def _read(path: Path) -> str:
    try:
        return path.read_text(encoding="ascii").strip()
    except OSError:
        return ""


def hdmi_connected(drm_root: Path = Path("/sys/class/drm")) -> bool:
    """True, wenn an einem HDMI-Ausgang ein Bildschirm erkannt ist."""
    try:
        entries = sorted(drm_root.glob("card*-HDMI-A-*"))
    except OSError:
        return False
    return any(_read(entry / "status") == "connected" for entry in entries)


class Framebuffer:
    def __init__(self, device: Path = Path("/dev/fb0"),
                 sysfs: Path = Path("/sys/class/graphics/fb0")) -> None:
        self.device = Path(device)
        sysfs = Path(sysfs)
        size = _read(sysfs / "virtual_size")
        bpp = _read(sysfs / "bits_per_pixel")
        stride = _read(sysfs / "stride")
        try:
            width, height = (int(v) for v in size.split(","))
            self.bits_per_pixel = int(bpp)
        except ValueError as error:
            raise FramebufferError(f"Framebuffer-Angaben unlesbar ({sysfs})") from error
        if self.bits_per_pixel not in (16, 32):
            raise FramebufferError(f"{self.bits_per_pixel} Bit je Pixel wird nicht unterstützt")
        # Sichtbarer Bereich: „modes“ (z. B. „U:1024x600p-0“), sonst virtual_size.
        mode = _read(sysfs / "modes").splitlines()
        if mode and ":" in mode[0]:
            try:
                dims = mode[0].split(":", 1)[1].split("p")[0].split("x")
                width, height = min(width, int(dims[0])), min(height, int(dims[1]))
            except (ValueError, IndexError):
                pass
        self.width, self.height = width, height
        bytes_pp = self.bits_per_pixel // 8
        self.stride = int(stride) if stride.isdigit() else width * bytes_pp
        if not self.device.exists():
            raise FramebufferError(f"{self.device} fehlt")

    def encode(self, image) -> bytes:
        """Pillow-Bild (RGB) in das Pixelformat des Framebuffers umrechnen."""
        import numpy as np

        if image.size != (self.width, self.height):
            image = image.resize((self.width, self.height))
        rgb = np.asarray(image.convert("RGB"), dtype=np.uint8)
        if self.bits_per_pixel == 16:
            r = (rgb[..., 0].astype(np.uint16) >> 3) << 11
            g = (rgb[..., 1].astype(np.uint16) >> 2) << 5
            b = rgb[..., 2].astype(np.uint16) >> 3
            pixels = (r | g | b).astype("<u2").view(np.uint8).reshape(self.height, -1)
        else:
            alpha = np.full(rgb.shape[:2] + (1,), 255, dtype=np.uint8)
            pixels = np.concatenate([rgb[..., ::-1], alpha], axis=2).reshape(self.height, -1)
        row = pixels.shape[1]
        if self.stride > row:
            pad = np.zeros((self.height, self.stride - row), dtype=np.uint8)
            pixels = np.concatenate([pixels, pad], axis=1)
        return pixels.tobytes()

    def show(self, image) -> None:
        data = self.encode(image)
        with open(self.device, "r+b", buffering=0) as handle:
            handle.write(data)
