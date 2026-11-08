# wiki_query.py --save Bug

## Problem (2026-07-30)
`scripts/wiki_query.py` has `--save` logic at line 149:
```python
if question == "--save":
```
This only matches if the question is exactly `"--save"` with no other text.
When called as `python3 scripts/wiki_query.py --save "some text"`, the
`--save` gets concatenated into the question string and the exact match
fails. The script never reaches `save_answer()`.

## Why it happens
`sys.argv[1:]` collects all arguments, then `question = " ".join(args)`.
So `--save foo bar` becomes question `"--save foo bar"`, which doesn't
equal `"--save"`.

## Workaround
Run the query to render the answer, then manually save it:
```python
write_file(path="wiki/integrations/<title-slug>.md", content=rendered_answer)
```
The `save_answer()` function at line 135 works correctly — it's only
the CLI argument parsing that's broken.

## Fix (would require script edit)
Change the CLI parsing to handle `--save` as a flag:
```python
if "--save" in args:
    save_idx = args.index("--save")
    content = " ".join(args[save_idx+1:-1])
    title = args[-1]
    ...
```
