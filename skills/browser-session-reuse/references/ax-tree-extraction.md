# Reading a page out of the accessibility tree

When the site is behind the user's own login, `computer_use` (AX route) is the
read path. `browser_exec`/CDP against the debug profile has no session; the AX
tree of the user's running app does.

## Capture modes

| mode | use for |
|---|---|
| `ax` | text-only models, reading data, cheapest |
| `som` | screenshot + numbered overlays, when you need to click by index visually |
| `vision` | plain screenshot only |

Every capture returns an `elements_file` path. That file is the full element
tree; the inline `elements` list in the response is capped (~100 entries) and
`truncated_elements` tells you how many were dropped.

## Element fields

- `role` — `AXStaticText`, `AXLink`, `AXButton`, `AXHeading`, `AXCell`, `AXRow`,
  `AXRadioButton`, `AXPopUpButton`, `AXTable`, `AXWebArea`.
- `label` — the text, untruncated in the file (inline labels can be clipped to
  ~120 chars with `label_truncated: true`).
- `bounds` — `[x, y, w, h]`, useful for ordering and for `coordinate` clicks when
  no index is available.
- `index` — the SOM index for `computer_use(action='click', element=<idx>)`.

## Parsing recipe

```python
import json
d = json.load(open(path_from_result))
els = d if isinstance(d, list) else d.get('elements', d)
for e in els:
    lb = (e.get('label') or '').strip()
    if lb and e.get('role') not in ('AXMenu', 'AXMenuItem', 'AXMenuBar', 'AXMenuBarItem'):
        print(f"{e.get('role')} | {lb}")
```

Skip the menu roles — they flood the output with the app's own menu bar. Slice
from the first heading you care about (`els[66:]` after the browser chrome and
site sidebar) when you only want the content pane.

## Data shapes worth knowing

- **Tables**: a header `AXRow` holds column-name `AXButton`s (sortable headers);
  each data `AXRow` holds one `AXCell` per column, each cell carrying one
  `AXStaticText`. Read row-by-row and zip against the header order.
- **Totals**: table titles carry the count (`All sales (80)`); totals rows repeat
  the sums as trailing `AXStaticText`s.
- **Grouped lists** (payout history, order details): heading → date → activity
  range → section headings (`Sales`, `Direct sales fees`) → amounts. Amounts with
  a leading `-` are deductions; the last figure in a group is the net paid out.
- **Onboarding checklists** are `AXButton`s whose label concatenates title +
  description; they say nothing about whether the account is complete, so report
  real figures instead.

## Clicking through

- Prefer `element=<index>` over coordinates; it routes AXPress and survives small
  layout shifts.
- Sidebar/nav indices repeat across pages of one app shell, so the same index
  usually reaches the same section on the next page.
- `capture_after=true` is convenient but can return the pre-navigation paint.
  Follow with `wait` 2–3s and a fresh `capture` before trusting the title.
- If an input's `verdict` says `verify_fresh_state`, re-capture; do not repeat the
  click on the escalation hint alone.
