import ctypes
import hashlib
import platform
import shutil
import struct
import subprocess
import unittest
from unittest.mock import patch
from pathlib import Path

from carendmr.vocoder import (
    NativeMbeReceiveVocoder,
    VocoderDecodeError,
    VocoderUnavailableError,
)


from carendmr.vocoder.native import _default_library_path


ROOT = Path(__file__).resolve().parents[1]
NATIVE = ROOT / "native"
SILENCE = bytes.fromhex("b9e881526173002a6b")
# Seit 0.2.1.293 nutzt jeder Decoder einen eigenen Rauschgenerator statt des
# prozessweiten libc-rand(). Der macOS-Hash muss danach neu auf dem Mac
# erfasst werden (siehe docs/offene-punkte.md).
SILENCE_PCM_SHA256 = {
    "Linux": "f06baa7fc3a4df2cbe63c2e57d33b5dc7b36f5251ace31aa78a17a3c09640bbf",
}


def _silence_pcm(decoder, count=3):
    return b"".join(
        struct.pack("<160h", *decoder.decode(SILENCE).samples)
        for _ in range(count)
    )


class NativeLibraryPathTests(unittest.TestCase):
    def test_windows_uses_local_dll(self):
        with patch("carendmr.vocoder.native.platform.system", return_value="Windows"):
            self.assertEqual(_default_library_path().name, "carendmr_mbe.dll")

    def test_macos_uses_dylib(self):
        with patch("carendmr.vocoder.native.platform.system", return_value="Darwin"):
            self.assertEqual(_default_library_path().name, "libcarendmr_mbe.dylib")

    def test_linux_uses_so(self):
        with patch("carendmr.vocoder.native.platform.system", return_value="Linux"):
            self.assertEqual(_default_library_path().name, "libcarendmr_mbe.so")


class NativeMbeReceiveVocoderTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if shutil.which("make") is None or shutil.which("cc") is None:
            raise unittest.SkipTest(
                "Ein C-Compiler und make werden für den nativen Test benötigt."
            )
        subprocess.run(
            ["make", "clean"],
            cwd=NATIVE,
            check=True,
            capture_output=True,
            text=True,
        )
        subprocess.run(
            ["make", "check"],
            cwd=NATIVE,
            check=True,
            capture_output=True,
            text=True,
        )

    def test_three_upstream_silence_vectors_have_deterministic_pcm(self):
        with NativeMbeReceiveVocoder() as decoder:
            frames = [decoder.decode(SILENCE) for _ in range(3)]

        pcm = b"".join(
            struct.pack("<160h", *frame.samples)
            for frame in frames
        )
        self.assertEqual(
            [frame.corrected_errors for frame in frames],
            [0, 0, 0],
        )
        actual_hash = hashlib.sha256(pcm).hexdigest()
        expected_hash = SILENCE_PCM_SHA256.get(platform.system())
        if expected_hash is None:
            self.skipTest(
                "Für diese Plattform ist noch kein PCM-Referenzhash hinterlegt "
                f"(gemessen: {actual_hash})."
            )
        self.assertEqual(actual_hash, expected_hash)

    def test_fresh_decoders_produce_identical_pcm(self):
        with NativeMbeReceiveVocoder() as first:
            first_pcm = _silence_pcm(first)
        with NativeMbeReceiveVocoder() as second:
            second_pcm = _silence_pcm(second)
        self.assertEqual(first_pcm, second_pcm)

    def test_other_decoder_does_not_change_noise_sequence(self):
        with NativeMbeReceiveVocoder() as reference:
            expected = _silence_pcm(reference)
        with NativeMbeReceiveVocoder() as decoder, NativeMbeReceiveVocoder() as other:
            parts = []
            for _ in range(3):
                parts.append(struct.pack("<160h", *decoder.decode(SILENCE).samples))
                other.decode(SILENCE)
        self.assertEqual(b"".join(parts), expected)

    def test_process_wide_libc_rand_does_not_change_pcm(self):
        if platform.system() == "Windows":
            self.skipTest("libc-rand() wird nur unter POSIX direkt verstellt.")
        libc = ctypes.CDLL(None)
        with NativeMbeReceiveVocoder() as reference:
            expected = _silence_pcm(reference)
        libc.srand(12345)
        for _ in range(17):
            libc.rand()
        with NativeMbeReceiveVocoder() as decoder:
            self.assertEqual(_silence_pcm(decoder), expected)

    def test_rejects_invalid_codeword_without_calling_native_decoder(self):
        with NativeMbeReceiveVocoder() as decoder:
            with self.assertRaisesRegex(TypeError, "bytes"):
                decoder.decode(bytearray(9))  # type: ignore[arg-type]
            with self.assertRaisesRegex(ValueError, "9 Bytes"):
                decoder.decode(bytes(8))

    def test_closed_decoder_fails_clearly(self):
        decoder = NativeMbeReceiveVocoder()
        decoder.close()
        decoder.close()
        with self.assertRaisesRegex(VocoderDecodeError, "geschlossen"):
            decoder.decode(SILENCE)

    def test_missing_library_fails_without_exposing_loader_detail(self):
        with self.assertRaisesRegex(VocoderUnavailableError, "nicht verfügbar"):
            NativeMbeReceiveVocoder(NATIVE / "missing.dylib")


if __name__ == "__main__":
    unittest.main()
