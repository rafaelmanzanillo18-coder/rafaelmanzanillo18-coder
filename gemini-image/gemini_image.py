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
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as err:
        detail = err.read().decode("utf-8", "replace")
        try:
            detail = json.loads(detail)["error"]["message"]
        except (ValueError, KeyError, TypeError):
            pass
        raise GeminiError(f"Gemini API returned HTTP {err.code}: {detail}") from None


def extract_images(response: dict) -> tuple[list[tuple[bytes, str]], list[str]]:
    """Return ([(image_bytes, mime_type), ...], [text, ...]) from a response."""
    images, texts = [], []
    for candidate in response.get("candidates", []):
        for part in candidate.get("content", {}).get("parts", []):
            inline = part.get("inlineData") or part.get("inline_data")
            if inline and inline.get("data"):
                mime = inline.get("mimeType") or inline.get("mime_type") or "image/png"
                images.append((base64.b64decode(inline["data"]), mime))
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
    """One path per image: out.png, or out-1.png, out-2.png ... for several."""
    if not out.suffix:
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
    paths = output_paths(out, len(images), images[0][1])
    for path, (data, _) in zip(paths, images):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
    return paths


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
    except (GeminiError, urllib.error.URLError, TimeoutError) as err:
        print(f"Error: {err}", file=sys.stderr)
        return 1
    for path in paths:
        print(path)
    return 0


if __name__ == "__main__":
    sys.exit(main())
