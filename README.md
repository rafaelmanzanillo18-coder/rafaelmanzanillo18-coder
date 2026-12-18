# Hi, I'm a Test Engineer exploring AI & Automation 👋

I'm a **Test Engineer II** building practical projects in AI and automation.

## 🧰 Experience

- Power electronics
- Systems validation
- Engineering troubleshooting
- Python and C# automation
- API testing

## 🚀 What I'm building

Practical projects focused on:

- **AI-assisted process improvement** and workflow automation
- **Python scripting** and automated testing
- **REST API testing** and systems integration
- **Engineering data analysis** and reporting

## 🎯 Goal

Combine hands-on engineering experience with software and AI tools to develop reliable, efficient, and measurable workflows.

## Gemini image generator

[`gemini-image/gemini_image.py`](gemini-image/gemini_image.py) turns a text prompt into an image and saves it to disk. It can use either of two providers:

- **Gemini API** (default). Image models need prepaid credits in AI Studio.
- **Cloudflare Workers AI** (`--provider cloudflare`). This one is free: the Workers Free plan includes 10,000 Neurons a day (about 170 images at 1024×1024 with FLUX.1 [schnell]), and it can't be billed. Once the allowance is used up, requests fail until it resets at 00:00 UTC.

It uses only the Python standard library (Python 3.8+), so there is nothing to install.

```bash
# Gemini
export GEMINI_API_KEY=your-key          # from https://aistudio.google.com/apikey
python gemini-image/gemini_image.py "a watercolor fox reading a book" -o fox.png
python gemini-image/gemini_image.py "city skyline at dusk" -o skyline.png --aspect-ratio 16:9

# Cloudflare Workers AI (free)
export CLOUDFLARE_ACCOUNT_ID=your-account-id
export CLOUDFLARE_API_TOKEN=your-token  # API token with the Workers AI permission
python gemini-image/gemini_image.py "a watercolor fox reading a book" -o fox --provider cloudflare
```

| Option | What it does |
| --- | --- |
| `prompt` | Text describing the image (required). |
| `-o`, `--out` | Output file. Default `gemini-image.png`. If the model returns several images they are saved as `name-1.png`, `name-2.png`, ... The extension is changed to match the format the API returns (for example `.jpg` for JPEG; FLUX on Cloudflare returns JPEG). |
| `-p`, `--provider` | `gemini` (default) or `cloudflare`, or set the `IMAGE_PROVIDER` environment variable. |
| `-m`, `--model` | Image model. Defaults: `gemini-2.5-flash-image` for Gemini (or `GEMINI_IMAGE_MODEL`), `@cf/black-forest-labs/flux-1-schnell` for Cloudflare (or `CLOUDFLARE_IMAGE_MODEL`). |
| `-a`, `--aspect-ratio` | Gemini only. One of `1:1`, `2:3`, `3:2`, `3:4`, `4:3`, `4:5`, `5:4`, `9:16`, `16:9`, `21:9`. |
| `--account-id` | Cloudflare account ID. Default: `CLOUDFLARE_ACCOUNT_ID`. |

Gemini's key is read from `GEMINI_API_KEY` (or `GOOGLE_API_KEY`) and sent in the `x-goog-api-key` header. Cloudflare's token is read from `CLOUDFLARE_API_TOKEN` and sent as `Authorization: Bearer`. If the key isn't set, the request goes out without it, which works only behind a proxy that adds the header. The script prints the saved path(s). If the API refuses the request or returns no image, it prints an error message and exits with status 1.

Run the offline tests (the HTTP calls are mocked):

```bash
cd gemini-image && python -m unittest -v
```
