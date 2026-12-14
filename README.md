# PDF Tools

[![CI](https://github.com/namangoyal-21/pdf-tools/actions/workflows/ci.yml/badge.svg)](https://github.com/namangoyal-21/pdf-tools/actions/workflows/ci.yml)

A private, offline PDF merger and compressor for macOS. It lives in the menu bar, runs entirely on your machine, and has **zero third-party dependencies**: no pip, no npm, no Ghostscript.

![PDF Tools with four files stacked and ready to merge](docs/screenshot.jpg)

## Highlights

- **Real compression for real scans.** A 29-page phone scan went from **48.6 MB to 12.2 MB**, with page renders that match the original closely.
- **Native end to end.** A Swift menu bar app, a Python service, and a PDFKit/Quartz pipeline, using only what macOS and Apple's Command Line Tools provide.
- **Private by construction.** Files never leave the loopback interface and temporary copies are deleted after every request.
- **A UI with personality.** A hand-built 3D paper press in plain CSS and JavaScript: sheets fly in, rows glide on reorder, the press squashes the stack as you raise compression.
- **Accessible.** Keyboard reordering with preserved focus, labelled controls, live status messages, and a reduced-motion mode.

## Features

- Merge any number of PDFs, ordered by drag and drop or arrow buttons
- Compress a single file, or merge and compress in one step, at two strengths
- Name the output file
- Start at login, controlled from the menu bar icon
- Clear errors that name the damaged or password-protected file

## Install

Requires macOS 13 or later and Apple's Command Line Tools (`xcode-select --install`).

```bash
git clone https://github.com/namangoyal-21/pdf-tools.git
cd pdf-tools
./build.sh
open "$HOME/Applications/PDF Tools.app"
```

The app turns on **Open at Login** the first time it runs. Untick it in the menu bar icon's menu to opt out.

To run without installing the app:

```bash
python3 src/server.py
```

## Architecture

```mermaid
flowchart LR
    M[Menu bar app<br/>Swift, AppKit] -- starts and stops --> S
    B[Browser UI<br/>HTML, CSS, JS] -- loopback HTTP --> S[server.py<br/>validation and routing]
    S --> E[engine.py<br/>temp files and policy]
    E -- osascript --> J[merge.js<br/>PDFKit and Quartz]
```

Each layer has one job. The server validates requests and knows nothing about PDFs. The engine owns file handling and compression policy and knows nothing about HTTP. The bridge script only talks to Apple's frameworks.

## Engineering decisions

**Why a Quartz filter instead of PDFKit's compression options.** PDFKit's built-in `saveImagesAsJPEG` and `optimizeImagesForScreen` options shrank a synthetic test image dramatically, yet left phone scans byte-for-byte the same size: images that were already JPEG were copied straight through. A custom Quartz filter downsamples and re-encodes them. The test suite now includes a JPEG scan so this cannot regress.

**Never make a file worse.** Re-encoding can enlarge an already optimised PDF. The engine compares sizes and keeps the smaller result; a single file that cannot be improved is returned untouched.

**Local does not mean trusted.** Any web page can send requests to `127.0.0.1`. The server therefore:

- checks the `Host` header, which blocks DNS rebinding;
- requires a non-simple `Content-Type`, so cross-origin posts fail the CORS preflight;
- serves only an explicit allow-list of files, so there is no path traversal surface;
- validates declared sizes against the body and caps uploads at 500 MB.

**No multipart parser.** The browser sends the files back to back with their sizes in the query string. It is a few lines on each side, with nothing to get subtly wrong.

**A server that cannot be orphaned for long.** The menu bar app stops its child process on quit, and on launch clears out any server left behind by a crash or force quit.

## Testing

```bash
python3 -m unittest discover -s tests -v
```

The tests are end to end: real HTTP requests against the real macOS PDF engine, covering page order, compression of raw and JPEG images, both strengths, error reporting and request rejection. All fixtures are generated in code, so the repository carries no binary test data. CI runs them on macOS and builds the app on every push.

## Project layout

```
src/     server, engine, PDFKit bridge, web UI, Quartz filters
macos/   menu bar app and Info.plist
tests/   end-to-end tests and PDF fixtures
build.sh compile, sign and install the app
```

## Limitations

- macOS only, by design.
- Compression lowers image resolution and JPEG quality. Keep originals of anything you may need to print.
- Merging can drop bookmarks and interactive form fields.
- Uploads are held in memory, hence the 500 MB cap.

## License

[MIT](LICENSE)
