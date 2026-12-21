import struct
import unittest
import zlib

from perception.vision.Vision import PNG_SIGNATURE, VisionError, _encode_bgra_png


class VisionPngTests(unittest.TestCase):
    def test_encodes_bgra_pixels_as_png_rgb(self) -> None:
        image = _encode_bgra_png(1, 1, bytes((3, 2, 1, 255)))

        self.assertTrue(image.startswith(PNG_SIGNATURE))
        chunk_length = struct.unpack(">I", image[8:12])[0]
        self.assertEqual(image[12:16], b"IHDR")
        width, height = struct.unpack(">II", image[16:24])
        self.assertEqual((width, height), (1, 1))

        data_offset = 8 + 12 + chunk_length
        data_length = struct.unpack(">I", image[data_offset : data_offset + 4])[0]
        compressed = image[data_offset + 8 : data_offset + 8 + data_length]
        self.assertEqual(zlib.decompress(compressed), bytes((0, 1, 2, 3)))

    def test_rejects_invalid_pixel_buffer(self) -> None:
        with self.assertRaises(VisionError):
            _encode_bgra_png(2, 1, b"\x00\x00\x00\x00")


if __name__ == "__main__":
    unittest.main()
