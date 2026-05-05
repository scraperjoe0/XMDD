#!/usr/bin/env python3
import asyncio
import json
import os
import re
import subprocess
import sys
import threading
import webbrowser
import httpx
from pathlib import Path
from selectolax.parser import HTMLParser
from textual.app import App, ComposeResult
from textual.containers import Container, Vertical, Horizontal
from textual.reactive import reactive
from textual.screen import Screen
from textual.widgets import Header, Footer, Input, Button, Static, ListView, ListItem, Label
from textual.binding import Binding

BASE_URL = "https://www.xmegadrive.com"
DOWNLOAD_DIR = Path(
    os.environ.get("XMDD_DOWNLOAD_DIR") or
    os.environ.get("XDG_DOWNLOAD_DIR", "") or
    str(Path.home() / "Downloads")
)

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/120.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.5",
    "Referer": BASE_URL,
}


class Video:
    def __init__(self, title, url, duration, rating, views, added, hd, thumb):
        self.title = title
        self.url = url
        self.duration = duration
        self.rating = rating
        self.views = views
        self.added = added
        self.hd = hd
        self.thumb = thumb


def parse_items(html):
    parser = HTMLParser(html)
    videos = []
    items = parser.css(".list-videos .item")

    for item in items:
        a_tag = item.css_first("a")
        if not a_tag:
            continue
        url = a_tag.attributes.get("href", "")
        if not url.startswith("http"):
            url = BASE_URL + url

        title_el = item.css_first(".title")
        title = title_el.text(strip=True) if title_el else ""

        dur_el = item.css_first(".duration")
        duration = dur_el.text(strip=True) if dur_el else ""

        rating_el = item.css_first(".rating")
        rating = rating_el.text(strip=True) if rating_el else ""

        views_el = item.css_first(".views")
        views = views_el.text(strip=True) if views_el else ""

        added_el = item.css_first(".added")
        added = added_el.text(strip=True) if added_el else ""

        hd_el = item.css_first(".is-hd")
        hd = hd_el is not None

        img_el = item.css_first("img.thumb")
        thumb = img_el.attributes.get("data-original", "") if img_el else ""

        if title and url:
            videos.append(Video(title, url, duration, rating, views, added, hd, thumb))

    return videos


def fetch_page(query, page=1):
    url = f"{BASE_URL}/search/?q={query}"
    if page > 1:
        url += f"&from_videos={page}"
    with httpx.Client(timeout=30.0, follow_redirects=True, verify=False) as client:
        resp = client.get(url, headers=HEADERS)
        resp.raise_for_status()
        return parse_items(resp.text)


class VideoItem(ListItem):
    def __init__(self, video, index):
        self.video = video
        self.idx = index
        hd_tag = "[bold yellow]HD[/] " if video.hd else ""
        label = (
            f"[bold]{video.title}[/]\n"
            f"  {hd_tag}[cyan]{video.duration}[/] | {video.rating} | "
            f"[green]{video.views} views[/] | [dim]{video.added}[/]"
        )
        super().__init__(Label(label))


class Spinner(Static):
    frames = ["⠋", "⠙", "⠹", "⠸", "⠼", "⠴", "⠦", "⠧", "⠇", "⠏"]

    def __init__(self, message="Loading..."):
        super().__init__()
        self._message = message
        self._task = None

    def on_mount(self):
        self._task = self.set_interval(0.08, self._tick)
        self._tick()

    def _tick(self):
        frame = self.frames[int(self._tick_count or 0) % len(self.frames)]
        self.update(f" {frame} {self._message}")

    _tick_count = 0

    def on_interval(self):
        self._tick_count = (self._tick_count + 1) % len(self.frames)
        self._tick()

    def set_message(self, msg):
        self._message = msg


CSS = """
Screen {
    background: #1a1a2e;
}

#main-container {
    margin: 1;
    padding: 1;
}

#app-title {
    text-align: center;
    text-style: bold;
    color: #e94560;
    padding: 1 0;
}

#search-area {
    align: center middle;
    width: 50;
    height: 12;
}

#prompt-label {
    margin: 1 0 0 2;
}

#search-input {
    margin: 1 2;
    width: 40;
}

#btn-search {
    margin: 0 2;
    width: 20;
}

#search-header {
    padding: 1 0;
    background: #16213e;
    color: white;
    text-align: center;
}

#video-list {
    height: 1fr;
    border: solid #0f3460;
    margin: 0 0 1 0;
}

#video-list > ListItem {
    padding: 0 1;
}

#video-list > ListItem:hover {
    background: #16213e;
}

#video-list > ListItem:focus {
    background: #0f3460;
}

.button-row {
    align: center middle;
    height: 3;
}

.button-row Button {
    margin: 0 1;
    min-width: 14;
}

Header {
    background: #0f3460;
    color: white;
}

Footer {
    background: #0f3460;
    color: white;
}

#detail-panel {
    border: solid #0f3460;
    background: #16213e;
    height: 5;
    padding: 1 2;
    margin: 0 0 1 0;
}

#detail-title {
    color: #e94560;
    text-style: bold;
}

#detail-info {
    color: #cccccc;
}

#detail-url {
    color: #888888;
}

#spinner-box {
    dock: bottom;
    height: 3;
    background: #0f3460;
    padding: 0 2;
}

#spinner-box Static {
    color: #a8d8ff;
    text-style: bold;
}

#dl-progress-box {
    dock: bottom;
    height: 5;
    background: #0f3460;
    padding: 0 2;
    border-top: solid #e94560;
}

#dl-progress-box > #dl-title {
    color: #e94560;
    text-style: bold;
}

#dl-progress-box > #dl-status {
    color: #88cc88;
}

#overlay-spinner {
    width: 100%;
    height: 100%;
    background: #1a1a2e 70%;
    align: center middle;
}

#overlay-spinner > #spinner-label {
    text-style: bold;
    color: #e94560;
}
"""


class SearchScreen(Screen):
    BINDINGS = [
        Binding("escape", "app.pop_screen", "Back"),
        Binding("j", "cursor_down", "Down"),
        Binding("k", "cursor_up", "Up"),
        Binding("h", "prev_page", "Prev Page"),
        Binding("l", "next_page", "Next Page"),
        Binding("gg", "go_first", "First"),
        Binding("G", "go_last", "Last"),
        Binding("ctrl+d", "page_down", "PgDn"),
        Binding("ctrl+u", "page_up", "PgUp"),
        Binding("o", "open_video", "Open"),
        Binding("d", "download_video", "Download"),
        Binding("r", "refresh", "Refresh"),
        Binding("q", "quit", "Quit"),
        Binding("?", "show_help", "Help"),
    ]

    def __init__(self, query):
        super().__init__()
        self.search_query = query
        self.videos = []
        self.current_page = 1
        self.loading = False
        self._dl_pct = 0.0
        self._dl_speed = ""
        self._dl_eta = ""
        self._dl_done = False
        self._dl_timer = None

    def compose(self):
        yield Header()
        yield Container(
            Label(f"", id="search-header"),
            ListView(id="video-list"),
            Static(id="detail-panel"),
            Horizontal(
                Button("Open (o)", id="btn-open", variant="primary"),
                Button("Download (d)", id="btn-download", variant="default"),
                Button("Prev (h)", id="btn-prev", variant="default"),
                Button("Next (l)", id="btn-next", variant="default"),
                Button("Refresh (r)", id="btn-refresh", variant="default"),
                classes="button-row",
            ),
            Static(id="spinner-box"),
            Container(id="dl-progress-box"),
            id="main-container",
        )
        yield Footer()

    def on_mount(self):
        self._hide_spinner()
        self._hide_dl_progress()
        self.call_after_refresh(self._do_search)

    def _show_spinner(self, msg="Searching..."):
        box = self.query_one("#spinner-box")
        box.remove_children()
        box.mount(Spinner(msg))
        box.styles.display = "block"

    def _hide_spinner(self):
        box = self.query_one("#spinner-box")
        box.remove_children()
        box.styles.display = "none"

    def _show_dl_progress(self, title):
        self._dl_pct = 0.0
        self._dl_speed = ""
        self._dl_eta = ""
        self._dl_done = False
        box = self.query_one("#dl-progress-box")
        box.remove_children()
        box.styles.display = "block"
        box.mount(
            Static(f"[bold #e94560]Downloading:[/] {title}", id="dl-title"),
            Static("", id="dl-status"),
        )
        self._dl_timer = self.set_interval(0.3, self._poll_dl_progress)

    def _poll_dl_progress(self):
        if self._dl_done:
            self._dl_timer.stop()
            self._hide_dl_progress()
            return
        pct = self._dl_pct
        speed = self._dl_speed
        eta = self._dl_eta
        try:
            w = self.query_one("#dl-status", Static)
            parts = [f"[bold #a8d8ff]{pct:.1f}%[/]"]
            if speed:
                parts.append(f"[green]{speed}/s[/]")
            if eta:
                parts.append(f"[dim]{eta}[/]")
            w.update("  " + "  ".join(parts))
        except Exception:
            pass

    def _hide_dl_progress(self):
        box = self.query_one("#dl-progress-box")
        box.remove_children()
        box.styles.display = "none"

    def _do_search(self):
        if self.loading:
            return
        self._show_spinner(f"Searching page {self.current_page}...")
        self.loading = True
        try:
            videos = fetch_page(self.search_query, self.current_page)
            if videos:
                self.videos = videos
                self._update_list()
            else:
                self.notify("No results found", severity="warning")
        except Exception as e:
            self.notify(f"Error: {e}", severity="error", timeout=5)
        finally:
            self.loading = False
            self._hide_spinner()

    def _update_list(self):
        list_view = self.query_one("#video-list", ListView)
        list_view.clear()
        for i, v in enumerate(self.videos):
            list_view.append(VideoItem(v, i))
        if self.videos:
            list_view.index = 0
            self._show_detail(0)
        self._update_header()

    def _update_header(self):
        total = len(self.videos)
        header = self.query_one("#search-header", Label)
        header.update(
            f"[bold white]Search: {self.search_query}[/]  —  "
            f"[cyan]Page {self.current_page}[/]  —  "
            f"[green]{total} results[/]"
        )

    def on_list_view_selected(self, event):
        if isinstance(event.item, VideoItem):
            self._show_detail(event.item.idx)

    def _show_detail(self, index):
        if index < 0 or index >= len(self.videos):
            return
        v = self.videos[index]
        panel = self.query_one("#detail-panel", Static)
        hd_tag = "[bold yellow]HD [/]" if v.hd else ""
        panel.update(
            f"[bold #e94560]#{index + 1}: {v.title}[/]\n"
            f"{hd_tag}[cyan]{v.duration}[/] | {v.rating} | "
            f"[green]{v.views} views[/] | [dim]{v.added}[/]\n"
            f"[dim]{v.url}[/]"
        )

    def action_open_video(self):
        lv = self.query_one("#video-list", ListView)
        if lv.index is not None and lv.index < len(self.videos):
            v = self.videos[lv.index]
            self.notify(f"Opening: {v.title}", timeout=2)
            webbrowser.open(v.url)

    def action_download_video(self):
        lv = self.query_one("#video-list", ListView)
        if lv.index is None or lv.index >= len(self.videos):
            self.notify("No video selected", severity="warning")
            return
        v = self.videos[lv.index]
        safe = re.sub(r'[^\w\s-]', '', v.title).strip()[:80]
        safe = re.sub(r'[-\s]+', '_', safe)
        template = str(DOWNLOAD_DIR / f"{safe}.%(ext)s")
        self._show_dl_progress(v.title)

        def run():
            try:
                proc = subprocess.Popen(
                    [sys.executable, "-m", "yt_dlp",
                     "--no-playlist",
                     "-o", template,
                     "--newline",
                     "--progress-template",
                     "json:{\"pct\":\"%(progress._percent)s\",\"speed\":\"%(progress._speed)s\",\"eta\":\"%(progress._eta)s\"}",
                     v.url],
                    stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                    text=True, bufsize=1,
                )
                for raw in iter(proc.stdout.readline, ""):
                    line = raw.strip()
                    if not line:
                        continue
                    if line.startswith("json:"):
                        try:
                            d = json.loads(line[5:])
                            pct_str = d.get("pct", "0").rstrip("%")
                            self._dl_pct = float(pct_str) if pct_str else 0.0
                            speed = d.get("speed", "")
                            eta = d.get("eta", "")
                            self._dl_speed = "" if speed in ("NA", "") else speed
                            self._dl_eta = "" if eta in ("NA", "") else f"{eta} remaining"
                        except json.JSONDecodeError:
                            continue
                proc.wait()
                if proc.returncode == 0:
                    self._dl_pct = 100.0
                    self._dl_done = True
                else:
                    self._dl_done = True
            except Exception as e:
                self._dl_done = True

        threading.Thread(target=run, daemon=True).start()

    def action_next_page(self):
        self.current_page += 1
        self._do_search()

    def action_prev_page(self):
        if self.current_page > 1:
            self.current_page -= 1
            self._do_search()
        else:
            self.notify("Already on first page", severity="warning")

    def action_refresh(self):
        self._do_search()

    def action_cursor_down(self):
        lv = self.query_one("#video-list", ListView)
        if lv.index is None:
            lv.index = 0
        elif lv.index < len(self.videos) - 1:
            lv.index += 1

    def action_cursor_up(self):
        lv = self.query_one("#video-list", ListView)
        if lv.index is None:
            lv.index = 0
        elif lv.index > 0:
            lv.index -= 1

    def action_go_first(self):
        lv = self.query_one("#video-list", ListView)
        if self.videos:
            lv.index = 0

    def action_go_last(self):
        lv = self.query_one("#video-list", ListView)
        if self.videos:
            lv.index = len(self.videos) - 1

    def action_page_down(self):
        lv = self.query_one("#video-list", ListView)
        if self.videos and lv.index is not None:
            lv.index = min(lv.index + 10, len(self.videos) - 1)

    def action_page_up(self):
        lv = self.query_one("#video-list", ListView)
        if self.videos and lv.index is not None:
            lv.index = max(lv.index - 10, 0)

    def action_show_help(self):
        self.notify(
            "j/k  up/down  h/l  prev/next page  gg/G  first/last  "
            "d  download  o  open  r  refresh  q  quit  ?  help",
            title="Keybindings", timeout=10,
        )


class MainScreen(Screen):
    BINDINGS = [
        Binding("escape", "quit", "Quit"),
        Binding("q", "quit", "Quit"),
    ]

    def compose(self):
        yield Header()
        yield Container(
            Vertical(
                Label("[bold #e94560]xMegaDrive Search[/]", id="app-title"),
                Label("Enter search query:", id="prompt-label"),
                Input(placeholder="e.g. femdom, bbc, feet...", id="search-input"),
                Button("Search", id="btn-search", variant="primary"),
                id="search-area",
            ),
            id="main-container",
        )
        yield Footer()

    def on_button_pressed(self, event):
        if event.button.id == "btn-search":
            self._do_search()

    def on_input_submitted(self, event):
        self._do_search()

    def _do_search(self):
        query = self.query_one("#search-input", Input).value.strip()
        if not query:
            self.notify("Please enter a search query", severity="warning")
            return
        self.app.push_screen(SearchScreen(query))


class XMDDApp(App):
    TITLE = "xMegaDrive TUI"
    CSS = CSS

    def on_mount(self):
        self.push_screen(MainScreen())


if __name__ == "__main__":
    app = XMDDApp()
    app.run()
