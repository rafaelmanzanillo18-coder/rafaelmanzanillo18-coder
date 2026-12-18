#!/usr/bin/env python3
"""Generate an image from a text prompt with the Gemini API and save it to disk.

Usage:
    export GEMINI_API_KEY=your-key
    python gemini_image.py "a watercolor fox reading a book" -o fox.png

Only the Python standard library is used, so there is nothing to install.

The API key is read from GEMINI_API_KEY (or GOOGLE_API_KEY) and sent in the
x-goog-api-key header. If neither variable is set, the request is sent without
a key, which only works when a proxy in front of the API adds the header.
"""

from __future__ import annotations

import argparse
import base64
import binascii
import http.client
import json
import mimetypes
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path

API_BASE = "https://generativelanguage.googleapis.com/v1beta"
DEFAULT_MODEL = os.environ.get("GEMINI_IMAGE_MODEL", "gemini-2.5-flash-image")
ASPECT_RATIOS = ["1:1", "2:3", "3:2", "3:4", "4:3", "4:5", "5:4", "9:16", "16:9", "21:9"]


class GeminiError(RuntimeError):
    """Raised when the API returns an error or no image."""


def build_request(prompt: str, aspect_ratio: str | None = None) -> dict:
    """Build the generateContent request body for an image-only response."""
    config: dict = {"responseModalities": ["TEXT", "IMAGE"]}
    if aspect_ratio:
        config["imageConfig"] = {"aspectRatio": aspect_ratio}
    return {"contents": [{"parts": [{"text": prompt}]}], "generationConfig": config}


def call_gemini(body: dict, model: str, api_key: str | None, timeout: float = 120) -> dict:
    """POST the body to models/{model}:generateContent and return the JSON reply."""
    headers = {"Content-Type": "application/json"}
    if api_key:
        headers["x-goog-api-key"] = api_key
    req = urllib.request.Request(
        f"{API_BASE}/models/{model}:generateContent",
        data=json.dumps(body).encode("utf-8"),
        headers=headers,
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read()
    except http.client.HTTPException as err:
        raise GeminiError(f"Reading the Gemini API reply failed: {err!r}") from None
    except urllib.error.HTTPError as err:
        detail = err.read().decode("utf-8", "replace")
        try:
            detail = json.loads(detail)["error"]["message"]
        except (ValueError, KeyError, TypeError):
            pass
        raise GeminiError(f"Gemini API returned HTTP {err.code}: {detail}") from None
    try:
        reply = json.loads(raw.decode("utf-8"))
    except ValueError:
        reply = None
    if not isinstance(reply, dict):
        raise GeminiError("Gemini API reply was not a JSON object.")
    return reply


def extract_images(response: dict) -> tuple[list[tuple[bytes, str]], list[str]]:
    """Return ([(image_bytes, mime_type), ...], [text, ...]) from a response."""
    images, texts = [], []
    for candidate in response.get("candidates", []):
        for part in candidate.get("content", {}).get("parts", []):
            inline = part.get("inlineData") or part.get("inline_data")
            if inline and inline.get("data"):
                mime = inline.get("mimeType") or inline.get("mime_type") or "image/png"
                try:
                    data = base64.b64decode(inline["data"], validate=True)
                except (binascii.Error, ValueError):
                    raise GeminiError("Gemini API returned image data that is not valid base64.") from None
                images.append((data, mime))
            elif part.get("text"):
                texts.append(part["text"])
    if not images:
        reason = response.get("promptFeedback", {}).get("blockReason")
        if not reason and response.get("candidates"):
            reason = response["candidates"][0].get("finishReason")
        extra = f" (reason: {reason})" if reason else ""
        message = " ".join(texts).strip()
        raise GeminiError(f"No image in the response{extra}. {message}".strip())
    return images, texts


def output_paths(out: Path, count: int, mime: str) -> list[Path]:
    """One path per image: out.png, or out-1.png, out-2.png ... for several.

    The extension always matches the image format the API returned, so asking
    for fox.png and getting JPEG bytes back saves fox.jpg.
    """
    if not out.suffix or mimetypes.guess_type(out.name)[0] != mime:
        out = out.with_suffix(mimetypes.guess_extension(mime) or ".png")
    if count == 1:
        return [out]
    return [out.with_name(f"{out.stem}-{i}{out.suffix}") for i in range(1, count + 1)]


def generate(prompt: str, out: Path, model: str = DEFAULT_MODEL,
             aspect_ratio: str | None = None, api_key: str | None = None) -> list[Path]:
    """Generate image(s) for the prompt, write them, and return the saved paths."""
    response = call_gemini(build_request(prompt, aspect_ratio), model, api_key)
    images, texts = extract_images(response)
    for text in texts:
        print(text.strip(), file=sys.stderr)
    saved = []
    for (data, mime), path in zip(images, output_paths(out, len(images), images[0][1])):
        path = path.with_suffix(output_paths(path, 1, mime)[0].suffix)
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
        except OSError as err:
            done = f" Saved before the failure: {', '.join(map(str, saved))}." if saved else ""
            raise GeminiError(f"Could not write {path}: {err.strerror or err}.{done}") from None
        saved.append(path)
    if out.suffix and any(p.suffix != out.suffix for p in saved):
        print("Note: the file extension was changed to match the image format the API returned.",
              file=sys.stderr)
    return saved


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Generate an image with the Gemini API.")
    parser.add_argument("prompt", help="text describing the image")
    parser.add_argument("-o", "--out", default="gemini-image.png",
                        help="output file (default: gemini-image.png)")
    parser.add_argument("-m", "--model", default=DEFAULT_MODEL,
                        help=f"image model (default: {DEFAULT_MODEL}, or $GEMINI_IMAGE_MODEL)")
    parser.add_argument("-a", "--aspect-ratio", choices=ASPECT_RATIOS,
                        help="aspect ratio of the image, such as 16:9")
    args = parser.parse_args(argv)

    api_key = os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")
    if not api_key:
        print("Note: GEMINI_API_KEY is not set; sending the request without a key.",
              file=sys.stderr)
    try:
        paths = generate(args.prompt, Path(args.out), args.model, args.aspect_ratio, api_key)
    except (GeminiError, OSError) as err:  # URLError and TimeoutError are OSErrors
        print(f"Error: {err}", file=sys.stderr)
        return 1
    for path in paths:
        print(path)
    return 0


if __name__ == "__main__":
    sys.exit(main())
