---
name: gram-gatherer-twos-mcp
description: Drain Instagram links from a Twos list via Twos MCP, run gram-gatherer into library/, then write extracted text back through MCP. Book Rex Inbox posts get a note, one tagged shelf line per book, and the source thing moves to Book Rex Archive. Other lists still get a new gathered list. Use when Twos MCP is connected and the user wants interactive Twos in/out without TWOS_API_KEY.
---

# Gram-gatherer — Twos MCP path

This path uses **Cursor’s Twos MCP connection** for Twos I/O. The Python CLI only extracts into `library/` and emits a write-back payload. It does **not** call the Twos REST API.

Repo root contains `scripts/gather.py` and `library/`.

For headless backlog automation (`TWOS_API_KEY`, `--from-twos`), see the separate REST Workflow 1 branch / PR and [docs/PATHS.md](../../../docs/PATHS.md).

## When to use

- Twos MCP is connected in this Cursor session
- User wants: Twos list of IG links → gather → library **and** the text back in Twos
- Interactive / desk session (not cron, not phone automation alone)
- Book Rex Inbox is the normal capture list. Filing from it is the default Book Rex write-back.

## Workflow

```
Task Progress:
- [ ] Confirm Twos MCP tools are available (list_lists / get_list / create_list / create_things / update_thing)
- [ ] Resolve source list (name from user or list_lists)
- [ ] Extract Instagram URLs from things (url field + text/note)
- [ ] Write URLs to cache/twos-mcp-urls.txt
- [ ] Run gather.py --from-file … --emit-twos-payload
- [ ] For needs_media rows: ask user; re-run those URLs singly
- [ ] Book Rex Inbox: note on the existing thing, shelf lines, archive the source
- [ ] Any other list: create_list + create_things from twos_mcp_writeback
- [ ] Reply with library paths, where each thing landed, and what stayed in the inbox
```

### Step 1 — Read the Twos list (MCP)

Use Twos MCP:

1. `list_lists` if you need to find the list
2. `get_list` for the chosen list (things in display order)

Collect Instagram post/reel URLs from each thing’s `url`, `text`, and `note`. Deduplicate by shortcode. Skip a shortcode already in `library/index.json` unless the user asked to overwrite.

### Step 2 — Hand off to the CLI

Write one URL per line to `cache/twos-mcp-urls.txt` (gitignored under `cache/`).

```bash
python scripts/gather.py --from-file cache/twos-mcp-urls.txt --emit-twos-payload \
  --twos-source-title "SOURCE LIST TITLE" \
  --cookies-from-browser opera
```

Opera is the browser that works on this machine. Cookies are copied once for the file; each URL then does one metadata call, and a second call only when the caption is thin (thumbnails for an image carousel, the video for a reel).

### Step 3 — Handle per-URL statuses

Same codes as single-URL gather (`saved` / `duplicate` / `needs_media` / `error`).

For `needs_media`, stop that URL only: ask for caption/media, then:

```bash
python scripts/gather.py "URL" --caption "…" --media "…"
```

Then rebuild write-back from saved library files, or re-run the file batch with `--overwrite` only if the user asked.

### Step 4 — Book Rex Inbox write-back

Use this when the source list is **Book Rex Inbox**. Do not create a parallel gathered list.

1. Write the library body (no frontmatter) onto the **existing** thing’s `note`. Leave its text and Instagram `url` as they are.
2. Read that note. When it names specific books, add **one line per book** on the matching shelf: type `dash`, text `Title by Author`, tag `gram-gatherer`, no URL. Use `create_things` with `skip_duplicates: true`. Skip a title already on that shelf. Correct an obvious speech-to-text name when the book is recognizable (the shelf line uses the real title).
3. Move that source thing to **Book Rex Archive** with `update_thing` / `update_things` `list_id`. The thing keeps its text, url, and note.
4. Leave the thing in the inbox when the note does not name the books (caption or hashtags only), the fetch failed, or the post is not Instagram.

Shelves, parent first. A post whose books share one child shelf goes there. A post with no matching child shelf lands on Fiction Books or Non-Fiction Books. Do not invent a new shelf. Resolve by these names if an id no longer matches:

| List | Id |
|---|---|
| Book Rex | `63f7074687a40e8c80bab895` |
| Book Rex Inbox | `6a95dfec6dd41b6669a2db72` |
| Book Rex Archive | `6afe624b2fc43ea7e5c5f5c1` |
| Fiction Books | `68e95634f67ae7cb7f2b779d` |
| Science Fiction Books | `68e955ddf67ae7cb7f2b7795` |
| Fantasy Books | `68e955ecf67ae7cb7f2b7797` |
| Non-Fiction Books | `68e95649f67ae7cb7f2b779f` |
| Science Books | `68e9561df67ae7cb7f2b779b` |
| Business & Economics Books | `6a95e1986dd41b6669a2db78` |
| Philosophy Books | `6a95e6666dd41b6669a2db7d` |
| History Books | `68e95604f67ae7cb7f2b7799` |

Book Rex Archive is already linked from Book Rex. Do not create a second archive list.

### Step 4b — Any other Twos list

The CLI JSON includes `twos_mcp_writeback`:

- `create_list` → call MCP `create_list` (title + emoji)
- `things[]` → call MCP `create_things` on the new list  
  Each thing: `text`, `type: note`, `url` (Instagram), `note` (library markdown body), `tags`

Do **not** invent Twos ids. Use the list id returned by `create_list`.

### Step 5 — Reply

- Source Twos list
- For Book Rex: shelf lines written (list + title), source things moved to Book Rex Archive, and anything left in the inbox
- For any other list: new Twos list title / id
- Each item: type, `library/…` path, MCP write ok/fail
- Any `needs_media` / errors left

## Do not

- Call Twos REST or require `TWOS_API_KEY` on this path
- Scrape Instagram in a browser automation loop
- Skip the CLI and hand-write library files
- Split a thin caption into shelf lines
- Append DONE to Book Rex Inbox; it stays the capture list
- Use this skill when Twos MCP tools are missing — fall back to paste URLs, `--from-file` only, or the REST Workflow 1 path
