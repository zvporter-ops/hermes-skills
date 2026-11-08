# Fathom Video Transcript Extraction

## When to use
When the user provides Fathom.video links (`/share/` or `/calls/`) and wants transcripts extracted, analyzed, and ingested into the vault.

## Browser Navigation

Fathom is a single-page application (SPA). After `new_tab(url)`, the page body is initially empty — the JS framework renders it async.

**Required sequence:**
1. `new_tab(url)`
2. `wait_for_load()` — wait for the SPA framework to render
3. `js("document.title")` — verify title matches expected call (confirms correct tab loaded)
4. `click_at_xy(462, 392)` — click TRANSCRIPT tab (consistent coordinates across all Fathom call pages)
5. `time.sleep(3)` — for long calls (90+ min), transcript segments load progressively

**Coordinate reference:** TRANSCRIPT tab `(462, 392)`, Copy button `(742, 392)`.

## Sequential Tab Handling (Never Batch)

When extracting multiple Fathom links in one session: **DO NOT batch multiple `new_tab()` calls.** Each `new_tab()` executed in parallel or in quick succession returns stale/duplicate content because the browser context does not switch.

**Correct pattern** — strict sequential per URL:
```
new_tab(url_1) → wait_for_load() → verify title → extract → save
goto next URL (not new_tab, just navigate)
new_tab(url_2) → wait_for_load() → verify title → extract → save
```

**Verification:** Always check `document.title` after `wait_for_load()`. If the title doesn't match, the tab didn't switch and you're looking at stale content from the previous URL.

## DOM Extraction (Primary Method)

**The `Copy Transcript` button triggers macOS clipboard access denied.** Do not use clipboard as the primary extraction path.

**Use direct DOM traversal instead:**
```javascript
(() => {
    const figures = document.querySelectorAll('figure');
    if (figures.length === 0) return 'NO_FIGURES_FOUND';
    let text = '';
    for (const f of figures) {
        const figcaption = f.querySelector('figcaption');
        const blockquote = f.querySelector('blockquote');
        if (figcaption && blockquote) {
            const speaker = figcaption.innerText.trim();
            const p = blockquote.querySelector('p');
            const content = p ? p.innerText.trim() : blockquote.innerText.trim();
            if (speaker && content) {
                text += speaker + ': ' + content + '\n\n';
            }
        }
    }
    return text;
})()
```

**Selector reference:** Speaker = `figure > figcaption`, text = `figure > blockquote > p`. Do NOT use `figure > p` — the paragraph is nested inside a blockquote.

Save extracted text to a temp cache file, then parse into formatted transcripts in code.

## Post-Extraction Pipeline (Always Run as Batch)

After saving a transcript file, the complete pipeline includes:

1. **Save transcript** — `Vault_01/raw/transcripts/` with frontmatter (date, type, fathom URL, speakers)
2. **Deep analysis** — extract frameworks, action items, people mentions, quotes via regex/search
3. **Save to `fact_store`** — structured entries with tags (`transcripts`, `domain`, `framework`, `people`)
4. **Update wiki index** — create or extend the wiki index page with links to new analysis pages
5. **Update audit table** — append call entry to master audit (date-based index, status flags)

> **Rule:** Do this as a batch after extraction. A transcript without analysis is orphaned data.

## macOS Scheduling

For recurring scheduled tasks on macOS, use launchd (plist in `~/Library/LaunchAgents/`), not crontab. macOS system Python (`/usr/bin/python3`) is preferred over Anaconda Python for automation scripts (no conda init noise, packages available).
