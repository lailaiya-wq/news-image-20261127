"""Copy the pre-rendered entry image to the requested output directory."""

import os
from pathlib import Path


def main() -> None:
    source = Path(__file__).resolve().with_name("entry.png")
    output_dir = Path(os.environ.get("MAKEFUN_OUTPUT_DIR", "/output"))
    output_dir.mkdir(parents=True, exist_ok=True)
    bytes_written = (output_dir / "entry.png").write_bytes(source.read_bytes())
    print(f"{bytes_written} bytes written")


if __name__ == "__main__":
    main()
