"""Offline tests for gemini_image.py; the HTTP call is mocked."""

import base64
import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import mock

import gemini_image

PNG = b"\x89PNG\r\n\x1a\nfake"


def reply(*parts):
    return {"candidates": [{"content": {"parts": list(parts)}}]}


def image_part(data=PNG, mime="image/png"):
    return {"inlineData": {"mimeType": mime, "data": base64.b64encode(data).decode()}}


class FakeResponse:
    def __init__(self, payload):
        self.payload = payload

    def read(self):
        return json.dumps(self.payload).encode()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


class GeminiImageTests(unittest.TestCase):
    def test_request_body(self):
        body = gemini_image.build_request("a cat", "16:9")
        self.assertEqual(body["contents"][0]["parts"][0]["text"], "a cat")
        self.assertIn("IMAGE", body["generationConfig"]["responseModalities"])
        self.assertEqual(body["generationConfig"]["imageConfig"]["aspectRatio"], "16:9")

    def test_saves_image_and_sends_key_header(self):
        with TemporaryDirectory() as tmp, mock.patch(
            "urllib.request.urlopen", return_value=FakeResponse(reply({"text": "hi"}, image_part()))
        ) as urlopen:
            paths = gemini_image.generate("a cat", Path(tmp) / "cat", api_key="k123")
            self.assertEqual(paths, [Path(tmp) / "cat.png"])
            self.assertEqual(paths[0].read_bytes(), PNG)
            req = urlopen.call_args[0][0]
            self.assertEqual(req.get_header("X-goog-api-key"), "k123")
            self.assertIn("gemini-2.5-flash-image:generateContent", req.full_url)

    def test_several_images_get_numbered(self):
        with TemporaryDirectory() as tmp, mock.patch(
            "urllib.request.urlopen", return_value=FakeResponse(reply(image_part(), image_part()))
        ):
            paths = gemini_image.generate("x", Path(tmp) / "out.png", api_key="k")
            self.assertEqual([p.name for p in paths], ["out-1.png", "out-2.png"])

    def test_no_image_raises(self):
        resp = {"promptFeedback": {"blockReason": "SAFETY"}}
        with self.assertRaisesRegex(gemini_image.GeminiError, "SAFETY"):
            gemini_image.extract_images(resp)

    def test_extension_follows_returned_format(self):
        with TemporaryDirectory() as tmp, mock.patch(
            "urllib.request.urlopen", return_value=FakeResponse(reply(image_part(mime="image/jpeg")))
        ):
            paths = gemini_image.generate("x", Path(tmp) / "fox.png", api_key="k")
            self.assertEqual(paths[0].suffix, ".jpg")
            self.assertTrue(paths[0].exists())

    def test_bad_reply_and_write_failure_exit_cleanly(self):
        cases = [
            mock.patch("urllib.request.urlopen", return_value=FakeResponse(None)),
            mock.patch("urllib.request.urlopen", side_effect=ConnectionResetError("reset")),
        ]
        bad_json = FakeResponse(None)
        bad_json.read = lambda: b"<html>oops</html>"
        cases.append(mock.patch("urllib.request.urlopen", return_value=bad_json))
        cases.append(mock.patch("urllib.request.urlopen", return_value=FakeResponse(
            reply({"inlineData": {"mimeType": "image/png", "data": "not base64!!"}}))))
        for patch in cases:
            with self.subTest(patch=patch), TemporaryDirectory() as tmp, patch, \
                    mock.patch("sys.stderr"):
                self.assertEqual(gemini_image.main(["x", "-o", str(Path(tmp) / "o.png")]), 1)
        with TemporaryDirectory() as tmp, mock.patch(
            "urllib.request.urlopen", return_value=FakeResponse(reply(image_part()))
        ), mock.patch("pathlib.Path.write_bytes", side_effect=PermissionError(13, "denied")), \
                mock.patch("sys.stderr"):
            self.assertEqual(gemini_image.main(["x", "-o", str(Path(tmp) / "o.png")]), 1)


if __name__ == "__main__":
    unittest.main()
