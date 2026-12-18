# Hi, I'm a Test Engineer exploring AI & Automation 👋

I'm a Test Engineer II with experience in power electronics, systems validation, engineering troubleshooting, Python/C# automation, and API testing.

I'm building practical projects focused on:
- AI-assisted process improvement and workflow automation
- Python scripting and automated testing
- REST API testing and systems integration
- Engineering data analysis and reporting

My goal is to combine hands-on engineering experience with software and AI tools to develop reliable, efficient, and measurable workflows.


## Gemini image generator

[`gemini-image/gemini_image.py`](gemini-image/gemini_image.py) turns a text prompt into an image with the Gemini API and saves it to disk. It uses only the Python standard library (Python 3.8+), so there is nothing to install.

```bash
export GEMINI_API_KEY=your-key          # from https://aistudio.google.com/apikey
python gemini-image/gemini_image.py "a watercolor fox reading a book" -o fox.png
python gemini-image/gemini_image.py "city skyline at dusk" -o skyline.png --aspect-ratio 16:9
```

| Option | What it does |
| --- | --- |
| `prompt` | Text describing the image (required). |
| `-o`, `--out` | Output file. Default `gemini-image.png`. If the model returns several images they are saved as `name-1.png`, `name-2.png`, ... The extension is changed to match the format the API returns (for example `.jpg` for JPEG). |
| `-m`, `--model` | Image model. Default `gemini-2.5-flash-image`, or the `GEMINI_IMAGE_MODEL` environment variable. |
| `-a`, `--aspect-ratio` | One of `1:1`, `2:3`, `3:2`, `3:4`, `4:3`, `4:5`, `5:4`, `9:16`, `16:9`, `21:9`. |

The key is read from `GEMINI_API_KEY` (or `GOOGLE_API_KEY`) and sent in the `x-goog-api-key` header. If neither is set, the request goes out without a key, which works only behind a proxy that adds that header. The script prints the saved path(s) and exits with status 1 and an error message if the API refuses the request or returns no image.

Run the offline tests (the HTTP call is mocked):

```bash
cd gemini-image && python -m unittest -v
```
