# xMegaDrive TUI

A terminal-based user interface for searching and downloading videos from [xMegaDrive.com](https://www.xmegadrive.com).

Built with [Textual](https://textual.textualize.io/) for the TUI, [httpx](https://www.python-httpx.org/) for HTTP requests, [selectolax](https://github.com/rushter/selectolax) for HTML parsing, and [yt-dlp](https://github.com/yt-dlp/yt-dlp) for downloads.

## Features

- **Search** — Enter a query and browse results with vim-like keybindings
- **Pagination** — Navigate pages with `h`/`l` or click buttons
- **Video details** — Selected video info shown in a detail panel
- **Open in browser** — Press `o` to open the video URL in your default browser
- **Download** — Press `d` to download via yt-dlp with a live progress indicator
- **Animated spinner** — Shows search activity while fetching results
- **Help** — Press `?` to see all keybindings

## Requirements

- Python 3.10+
- [yt-dlp](https://github.com/yt-dlp/yt-dlp) (auto-installed with pip)

## Installation

```bash
python3 -m venv venv
source venv/bin/activate
pip install textual httpx selectolax yt-dlp
```

## Usage

```bash
python xmdd_tui.py
```

1. Type a search query and press Enter or click **Search**
2. Navigate results with `j`/`k` (vim-style up/down)
3. Press `o` to open a video in your browser
4. Press `d` to download the selected video
5. Navigate pages with `h` (prev) / `l` (next)

### Download Directory

Downloads default to `~/Downloads`. Override with:

```bash
export XMDD_DOWNLOAD_DIR=/path/to/your/videos
```

## Keybindings

| Key | Action |
|---|---|
| `j` / `k` | Move selection down / up |
| `h` / `l` | Previous / next page |
| `gg` / `G` | Go to first / last item |
| `ctrl+d` / `ctrl+u` | Page down / up (10 items) |
| `o` | Open video in browser |
| `d` | Download video |
| `r` | Refresh results |
| `?` | Show help |
| `q` / `esc` | Quit / go back |

## Project Files

- `xmdd_tui.py` — The TUI application
- `analysis.md` — Reverse-engineering notes on xMegaDrive's pagination

## How It Works

The app scrapes xMegaDrive's search results page by sending `from_videos=N` as a query parameter where `N` is the page number. It parses the returned HTML with selectolax, extracting video title, duration, rating, views, HD status, and URL from the `.list-videos .item` elements. Ad items (which share the `.item` class but lack `.title` / `.duration`) are filtered out during parsing.

Downloads run in a background thread using yt-dlp with `--newline` and `--progress-template` flags, outputting JSON progress lines that a polling timer on the main thread reads to update the progress display.

See [analysis.md](analysis.md) for the full reverse-engineering breakdown.
