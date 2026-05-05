# xMegaDrive Pagination Analysis

## Overview

xMegaDrive.com uses a **cursor/offset-based pagination** system. The search results page shows 25 videos at a time and supports a "Load more" pattern that appends additional results via AJAX.

## URL Structure

- **Search URL:** `https://www.xmegadrive.com/search/?q=<query>`
- **Canonical form:** `https://www.xmegadrive.com/search/<query>/`

## Pagination Parameter

The pagination is controlled by the `from_videos` query parameter:

```
https://www.xmegadrive.com/search/?q=femdom&from_videos=N
```

Where `N` is a page number starting from `1` (the default, no parameter needed).

- Page 1: `/search/?q=femdom` (no `from_videos` parameter)
- Page 2: `/search/?q=femdom&from_videos=2`
- Page 3: `/search/?q=femdom&from_videos=3`
- ...

Each page returns up to **25 video items**. There is approximately **1 duplicate item** between consecutive pages (the last item of page N overlaps with the first item of page N+1).

## How the Website's JS Handles It

The site uses a declarative HTML5 `data-*` attribute system backed by jQuery (in `main.min.js`).

### Load More Element

```html
<div class="load-more" id="list_videos_videos_list_search_result_pagination">
  <a href="#search"
     data-action="ajax"
     data-container-id="list_videos_videos_list_search_result_pagination"
     data-block-id="list_videos_videos_list_search_result"
     data-append-items-to="list_videos_videos_list_search_result_items"
     data-parameters="q:femdom;category_ids:;sort_by:;from_videos+from_albums:2">
    Load more...
  </a>
</div>
```

### Key `data-*` Attributes

| Attribute | Purpose |
|---|---|
| `data-action="ajax"` | Triggers AJAX request on click |
| `data-block-id` | Server-side block identifier for rendering |
| `data-append-items-to` | DOM element ID to append new items (instead of replace) |
| `data-parameters` | Semicolon-separated `key:value` pairs sent to the server |

### Parameter Format

The `data-parameters` string uses a custom format: `key1:value1;key2:value2;key3:value3`

The server-side JS (`h()` function) parses this by splitting on `;` then `:`.

The initial load-more offset is always `from_videos+from_albums:2` (starting from page 2). After each successful load, the JS increments the value.

### AJAX Request (Internal `w()` / `v()` functions)

The JavaScript constructs a GET request to the current page URL with these parameters appended:

```
/?mode=async&function=get_block&block_id=list_videos_videos_list_search_result
  &q=femdom&from_videos%2Bfrom_albums=2
```

The `%2B` is the URL-encoded `+` sign (literal `+`, not a space).

Key observations from the minified JS (`main.min.js`):

```javascript
// v() function — makes the actual AJAX call
function v(t, a, i, n) {
  var e = i.url || window.location.href;
  // strip hash
  e = e.substring(0, e.indexOf("#"));
  $.ajax({
    url: e + (e.indexOf("?") != -1 ? "&" : "?")
         + "mode=async&function=get_block&block_id=" + t
         + (n ? "&" + $.param(n) : ""),
    type: "GET",
    cache: false,
    beforeSend: function() { $(a).block({message: null}) },
    ...
  });
}

// h() function — parses the data-parameters string
// Splits by ';' then by ':'
function h(t) {
  // returns object like {q: "femdom", from_videos+from_albums: "2"}
}
```

### Error Handling

On AJAX failure, the JS decrements the `from_*` parameter value (decreasing the offset) and retries. If it still fails, it falls back to a full page reload.

### Server Response

The server returns full HTML for the block, including:
- The new video items (appended via `data-append-items-to`)
- An updated load-more element with the next offset

## How the TUI App Handles It

The TUI app uses a **simpler approach**: it requests the search page with `from_videos=N` as a direct GET parameter, parses the full HTML response with `selectolax`, and extracts video items using CSS selectors:

```python
def fetch_page(query, page=1):
    url = f"{BASE_URL}/search/?q={query}"
    if page > 1:
        url += f"&from_videos={page}"
    with httpx.Client(...) as client:
        resp = client.get(url, headers=HEADERS)
        return parse_items(resp.text)
```

This avoids needing to replicate the JS parameter parsing or AJAX state management.

## HTML Parsing Details

Each video item has this structure:

```html
<div class="item">
  <a href="https://www.xmegadrive.com/videos/<slug>/" title="<title>">
    <div class="img">
      <img class="thumb lazy-load" data-original="<thumbnail_url>" ... />
      <span class="is-hd">HD</span>  <!-- optional -->
    </div>
    <strong class="title"><title></strong>
    <div class="wrap">
      <div class="duration">MM:SS</div>
      <div class="rating positive|negative">N%</div>
    </div>
    <div class="wrap">
      <div class="added">time ago</div>
      <div class="views">N</div>
    </div>
  </a>
</div>
```

Note: The `.list-videos` container includes ad items (with `<iframe>`) that share the `.item` class but have no `.title` or `.duration` — these are filtered out during parsing.

## Summary

| Aspect | Detail |
|---|---|
| Pagination type | Cursor/offset-based |
| Parameter | `from_videos=N` (page number) |
| Items per page | ~25 |
| Overlap between pages | ~1 item (last of page N duplicates first of page N+1) |
| AJAX endpoint | Same page URL with `mode=async&function=get_block&block_id=...` |
| Sort options | `sort_by` parameter: `post_date`, `video_viewed`, `rating`, `duration`, `most_commented`, `most_favourited` |
| Total results | Available via `data-max-queries` attribute on the load-more element |
