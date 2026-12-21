"""Measure the benchmark designs with boceto and with the naive HTML + CSS workflow.

For every design in benchmarks/designs this script counts source characters,
source lines, estimated AI tokens (tiktoken o200k_base), end-to-end CLI render
time, peak process-tree memory, and output PNG size.

Run with:
    uv run --with playwright --with psutil --with tiktoken \
        python benchmarks/run_benchmarks.py
"""

from __future__ import annotations

import argparse
import json
import platform
import statistics
import subprocess
import sys
import tempfile
import time
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from pathlib import Path

import psutil
import tiktoken

BENCHMARKS_DIR = Path(__file__).resolve().parent
REPOSITORY = BENCHMARKS_DIR.parent
DESIGNS_DIR = BENCHMARKS_DIR / "designs"
HTML_RENDERER = BENCHMARKS_DIR / "render_html.py"
SKILL_PATH = REPOSITORY / "SKILL.md"
DEFAULT_RESULTS = BENCHMARKS_DIR / "results.json"
TIMED_RUNS = 7
MEMORY_RUNS = 3
MEMORY_SAMPLE_INTERVAL = 0.005


@dataclass
class RenderStats:
    """Aggregated source and runtime metrics for one renderer on one design."""

    files: int
    bytes: int
    chars: int
    lines: int
    tokens: int
    time_median_ms: float
    memory_median_mb: float
    output_bytes: int


@dataclass
class DesignResult:
    """Comparison metrics for one design."""

    slug: str
    width: int
    height: int
    boceto: RenderStats
    html: RenderStats


def yaml_dimensions(path: Path) -> tuple[int, int]:
    """Read canvas width and height from a design spec."""
    import re

    text = path.read_text(encoding="utf-8")
    width = int(re.search(r"^width:\s*(\d+)", text, re.MULTILINE).group(1))
    height = int(re.search(r"^height:\s*(\d+)", text, re.MULTILINE).group(1))
    return width, height


def source_metrics(
    parts: list[str], encoding: tiktoken.Encoding
) -> tuple[int, int, int, int]:
    """Return byte, character, line, and token counts for concatenated source text."""
    combined = "\n".join(parts)
    byte_count = len(combined.encode("utf-8"))
    chars = len(combined)
    lines = sum(len(part.splitlines()) for part in parts)
    tokens = len(encoding.encode(combined))
    return byte_count, chars, lines, tokens


def boceto_command_text(slug: str) -> str:
    """Return the CLI command shown and counted in the boceto source budget."""
    return f"boceto benchmarks/designs/{slug}.yaml --output {slug}.png"


def boceto_command(spec_path: Path, output_path: Path) -> list[str]:
    """Build the end-to-end boceto CLI command for one spec."""
    console_script = REPOSITORY / ".venv" / "Scripts" / "boceto.exe"
    if console_script.exists():
        return [str(console_script), str(spec_path), "--output", str(output_path)]
    return [
        sys.executable,
        "-c",
        "import sys; from boceto.main import cli; cli()",
        str(spec_path),
        "--output",
        str(output_path),
    ]


def html_command(
    html_path: Path, output_path: Path, width: int, height: int
) -> list[str]:
    """Build the end-to-end HTML + CSS browser screenshot command."""
    return [
        sys.executable,
        str(HTML_RENDERER),
        str(html_path),
        str(output_path),
        "--width",
        str(width),
        "--height",
        str(height),
    ]


def run_checked(command: list[str]) -> None:
    """Run one warmup command and raise with stderr text on failure."""
    completed = subprocess.run(command, capture_output=True, text=True)
    if completed.returncode != 0:
        joined = " ".join(command)
        raise RuntimeError(
            f"Command failed ({completed.returncode}): {joined}\n{completed.stderr}"
        )


def measure_time_ms(command: list[str], runs: int) -> float:
    """Measure median end-to-end wall time in milliseconds over fresh processes."""
    samples = []
    for _ in range(runs):
        started = time.perf_counter()
        subprocess.run(
            command, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True
        )
        samples.append((time.perf_counter() - started) * 1000)
    return statistics.median(samples)


def process_tree_memory(process: psutil.Process) -> int:
    """Return combined working set bytes for a process and all descendants."""
    total = 0
    for candidate in [process, *process.children(recursive=True)]:
        try:
            total += candidate.memory_info().rss
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            continue
    return total


def measure_peak_memory_mb(command: list[str], runs: int) -> float:
    """Measure median peak working-set memory in MB across process trees."""
    samples = []
    for _ in range(runs):
        child = subprocess.Popen(
            command, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
        )
        process = psutil.Process(child.pid)
        peak = 0
        while child.poll() is None:
            try:
                peak = max(peak, process_tree_memory(process))
            except psutil.NoSuchProcess:
                break
            time.sleep(MEMORY_SAMPLE_INTERVAL)
        if child.wait() != 0:
            raise RuntimeError(f"Memory run failed: {' '.join(command)}")
        samples.append(peak / (1024 * 1024))
    return statistics.median(samples)


def benchmark_design(
    slug: str,
    workdir: Path,
    encoding: tiktoken.Encoding,
) -> DesignResult:
    """Run source, timing, memory, and output-size measurements for one design."""
    yaml_path = DESIGNS_DIR / f"{slug}.yaml"
    html_path = DESIGNS_DIR / f"{slug}.html"
    css_path = DESIGNS_DIR / f"{slug}.css"
    width, height = yaml_dimensions(yaml_path)

    boceto_output = workdir / f"{slug}_boceto.png"
    html_output = workdir / f"{slug}_html.png"
    boceto_cmd = boceto_command(yaml_path, boceto_output)
    html_cmd = html_command(html_path, html_output, width, height)

    run_checked(boceto_cmd)
    run_checked(html_cmd)

    html_renderer_source = HTML_RENDERER.read_text(encoding="utf-8")
    boceto_render_command = boceto_command_text(slug)
    results = {}
    for name, command, parts, file_count, output_path in (
        (
            "boceto",
            boceto_cmd,
            [yaml_path.read_text(encoding="utf-8"), boceto_render_command],
            1,
            boceto_output,
        ),
        (
            "html",
            html_cmd,
            [
                html_path.read_text(encoding="utf-8"),
                css_path.read_text(encoding="utf-8"),
                html_renderer_source,
            ],
            3,
            html_output,
        ),
    ):
        byte_count, chars, lines, tokens = source_metrics(parts, encoding)
        results[name] = RenderStats(
            files=file_count,
            bytes=byte_count,
            chars=chars,
            lines=lines,
            tokens=tokens,
            time_median_ms=round(measure_time_ms(command, TIMED_RUNS), 1),
            memory_median_mb=round(measure_peak_memory_mb(command, MEMORY_RUNS), 1),
            output_bytes=output_path.stat().st_size,
        )
        print(
            f"{slug:24} {name:6} bytes={byte_count:5} chars={chars:5} "
            f"tokens={tokens:4} "
            f"time={results[name].time_median_ms:7.1f} ms "
            f"mem={results[name].memory_median_mb:6.1f} MB "
            f"png={results[name].output_bytes / 1024:6.1f} KB"
        )
    return DesignResult(
        slug=slug,
        width=width,
        height=height,
        boceto=results["boceto"],
        html=results["html"],
    )


def summarize(designs: list[DesignResult], skill_tokens: int) -> dict[str, object]:
    """Aggregate totals and ratios across all designs."""
    boceto = {
        "bytes": sum(item.boceto.bytes for item in designs),
        "chars": sum(item.boceto.chars for item in designs),
        "lines": sum(item.boceto.lines for item in designs),
        "tokens": sum(item.boceto.tokens for item in designs),
        "tokens_with_skill": sum(item.boceto.tokens for item in designs) + skill_tokens,
        "time_median_ms": statistics.median(
            item.boceto.time_median_ms for item in designs
        ),
        "mean_time_ms": statistics.mean(item.boceto.time_median_ms for item in designs),
        "memory_median_mb": statistics.median(
            item.boceto.memory_median_mb for item in designs
        ),
        "mean_memory_mb": statistics.mean(
            item.boceto.memory_median_mb for item in designs
        ),
        "output_bytes": sum(item.boceto.output_bytes for item in designs),
    }
    html = {
        "bytes": sum(item.html.bytes for item in designs),
        "chars": sum(item.html.chars for item in designs),
        "lines": sum(item.html.lines for item in designs),
        "tokens": sum(item.html.tokens for item in designs),
        "time_median_ms": statistics.median(
            item.html.time_median_ms for item in designs
        ),
        "mean_time_ms": statistics.mean(item.html.time_median_ms for item in designs),
        "memory_median_mb": statistics.median(
            item.html.memory_median_mb for item in designs
        ),
        "mean_memory_mb": statistics.mean(
            item.html.memory_median_mb for item in designs
        ),
        "output_bytes": sum(item.html.output_bytes for item in designs),
    }
    return {
        "skill_tokens": skill_tokens,
        "boceto": boceto,
        "html": html,
        "ratios": {
            "bytes": round(html["bytes"] / boceto["bytes"], 2),
            "chars": round(html["chars"] / boceto["chars"], 2),
            "tokens": round(html["tokens"] / boceto["tokens"], 2),
            "tokens_with_skill": round(html["tokens"] / boceto["tokens_with_skill"], 2),
            "time_median": round(html["time_median_ms"] / boceto["time_median_ms"], 2),
            "memory_median": round(
                html["memory_median_mb"] / boceto["memory_median_mb"], 2
            ),
            "output_bytes": round(html["output_bytes"] / boceto["output_bytes"], 2),
        },
    }


def main() -> None:
    """Benchmark every design and write results JSON."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--results", type=Path, default=DEFAULT_RESULTS)
    parser.add_argument("--workdir", type=Path, default=None)
    args = parser.parse_args()

    encoding = tiktoken.get_encoding("o200k_base")
    skill_tokens = len(encoding.encode(SKILL_PATH.read_text(encoding="utf-8")))
    print(f"SKILL.md tokens: {skill_tokens}")
    slugs = sorted(path.stem for path in DESIGNS_DIR.glob("*.yaml"))
    workdir_context = (
        tempfile.TemporaryDirectory(prefix="boceto-bench-")
        if args.workdir is None
        else None
    )
    workdir = Path(workdir_context.name) if workdir_context else args.workdir
    workdir.mkdir(parents=True, exist_ok=True)

    try:
        designs = [benchmark_design(slug, workdir, encoding) for slug in slugs]
    finally:
        if workdir_context is not None:
            workdir_context.cleanup()

    payload = {
        "environment": {
            "timestamp_utc": datetime.now(UTC).isoformat(),
            "platform": platform.platform(),
            "processor": platform.processor(),
            "python": platform.python_version(),
            "timed_runs": TIMED_RUNS,
            "memory_runs": MEMORY_RUNS,
            "tokenizer": "o200k_base",
            "skill_file": "SKILL.md",
            "skill_tokens": skill_tokens,
        },
        "designs": [asdict(item) for item in designs],
        "summary": summarize(designs, skill_tokens),
    }
    args.results.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    print(f"\nWrote {args.results}")
    print(json.dumps(payload["summary"], indent=2))


if __name__ == "__main__":
    main()
