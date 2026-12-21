"""Run the test backend from a disposable working directory."""
import os
import shutil
from pathlib import Path
from tempfile import TemporaryDirectory

import uvicorn


def main() -> None:
    root = Path.cwd()
    with TemporaryDirectory(prefix="dnd-e2e-") as directory:
        work = Path(directory)
        for name in ("test-campaign", "spell-test-campaign"):
            source = Path("campaigns") / name
            shutil.copytree(source, work / source, ignore=shutil.ignore_patterns("saves"))
        (work / "shared").symlink_to(root / "shared", target_is_directory=True)
        os.chdir(work)
        try:
            uvicorn.run("dnd_board.server:app", host="127.0.0.1", port=18000)
        finally:
            os.chdir(root)


if __name__ == "__main__":
    main()
