# Benchmarks

Comparison fixtures and measurement harness for the README section
"Comparison with HTML + CSS".

## Layout

- `designs/` contains 10 designs, each with a boceto YAML spec, an HTML page,
  and its CSS stylesheet.
- `render_html.py` is the naive HTML + CSS workflow: it opens a page in headless
  Chromium with Playwright and saves a viewport screenshot as PNG.
- `run_benchmarks.py` measures source bytes, characters, lines, tokens
  (`o200k_base`), end-to-end render time, peak process-tree memory, and output
  PNG size for every design. Boceto counts include the CLI render command;
  HTML + CSS counts include `render_html.py`. Boceto token totals with
  `SKILL.md` add the skill's 2,918 tokens once for the 10-design session.
- `make_charts.py` reads `results.json` and renders `comparison.png` with
  boceto.
- `results.json` stores the last recorded run: median of 7 fresh-process
  timing runs after one warmup, and median peak working set of 3 runs.

## Run

```bash
uv run --with playwright --with psutil --with tiktoken python benchmarks/run_benchmarks.py
uv run python benchmarks/make_charts.py
```

The HTML renderer needs a Chromium executable. It first checks
`PLAYWRIGHT_CHROMIUM_EXECUTABLE`, then looks for an installed Playwright
Chromium build under `%LOCALAPPDATA%\ms-playwright` on Windows. Elsewhere,
install Playwright browsers with `playwright install chromium`.
