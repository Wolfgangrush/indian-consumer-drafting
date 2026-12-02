#!/usr/bin/env python3
"""Cross-platform Markdown-to-DOCX pairing helper for the consumer drafting pipeline.

Converts a Markdown output artifact to a paired .docx using the shipped
reference.docx and the post-pandoc table-width fix script (fix_docx_tables.py).

Usage:
    python3 pair_md_to_docx.py <input.md> [<reference.docx>] [<output.docx>]
"""
from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path
from typing import Optional, Sequence, Tuple, Union


def resolve_paths(
    input_md: Union[str, Path],
    ref_docx: Optional[Union[str, Path]] = None,
    output_docx: Optional[Union[str, Path]] = None,
    base_dir: Optional[Union[str, Path]] = None,
) -> Tuple[Path, Path, Path]:
    """Resolve input markdown, reference.docx, and output .docx paths."""
    base = Path(base_dir) if base_dir is not None else Path(__file__).resolve().parent
    in_path = Path(input_md)
    ref_path = Path(ref_docx) if ref_docx else base / "reference.docx"
    if output_docx:
        out_path = Path(output_docx)
    elif in_path.suffix == ".md":
        out_path = in_path.with_suffix(".docx")
    else:
        out_path = Path(f"{in_path}.docx")
    return in_path, ref_path, out_path


def pair_md_to_docx(
    input_md: Union[str, Path],
    ref_docx: Optional[Union[str, Path]] = None,
    output_docx: Optional[Union[str, Path]] = None,
    base_dir: Optional[Union[str, Path]] = None,
) -> Path:
    """Render input_md to .docx via pandoc and run fix_docx_tables.py."""
    base = Path(base_dir) if base_dir is not None else Path(__file__).resolve().parent
    in_path, ref_path, out_path = resolve_paths(
        input_md, ref_docx=ref_docx, output_docx=output_docx, base_dir=base
    )

    if not ref_path.is_file():
        raise FileNotFoundError(f"reference.docx not found at {ref_path}")
    if not in_path.is_file():
        raise FileNotFoundError(f"input markdown not found at {in_path}")
    if shutil.which("pandoc") is None:
        raise FileNotFoundError(
            "pandoc executable not found on PATH; install pandoc to render .docx files"
        )

    subprocess.run(
        [
            "pandoc",
            str(in_path),
            "-o",
            str(out_path),
            f"--reference-doc={ref_path}",
            "--from=markdown+pipe_tables+raw_tex",
        ],
        check=True,
    )

    fix_script = base / "fix_docx_tables.py"
    if fix_script.is_file():
        subprocess.run([sys.executable, str(fix_script), str(out_path)], check=True)

    return out_path


def main(argv: Optional[Sequence[str]] = None) -> int:
    """CLI entrypoint compatible with pair_md_to_docx.sh positional arguments."""
    args = list(sys.argv[1:] if argv is None else argv)
    if not args:
        print(
            "Usage: pair_md_to_docx.py <input.md> [<reference.docx>] [<output.docx>]",
            file=sys.stderr,
        )
        return 1
    if args[0] in ("-h", "--help"):
        print("Usage: pair_md_to_docx.py <input.md> [<reference.docx>] [<output.docx>]")
        return 0

    input_md = args[0]
    ref_docx = args[1] if len(args) >= 2 and args[1] else None
    output_docx = args[2] if len(args) >= 3 and args[2] else None

    try:
        out_path = pair_md_to_docx(input_md, ref_docx=ref_docx, output_docx=output_docx)
    except FileNotFoundError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2
    except subprocess.CalledProcessError as exc:
        print(f"ERROR: command failed with exit code {exc.returncode}", file=sys.stderr)
        return exc.returncode or 2

    print(f"OK · paired {input_md} -> {out_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
