"""File output shared by the interchange commands."""
import os
from pathlib import Path
from tempfile import NamedTemporaryFile


def write_file(path, contents, replace=False):
    """Write one file, removing an incomplete write if it fails."""
    path = Path(path)
    if replace:
        unfinished = None
        try:
            with NamedTemporaryFile(dir=path.parent, delete=False) as output:
                unfinished = Path(output.name)
                output.write(contents)
            os.replace(unfinished, path)
        finally:
            if unfinished is not None:
                unfinished.unlink(missing_ok=True)
        return

    try:
        output = path.open("xb")
    except FileExistsError as error:
        raise ValueError(f"{path} already exists (--replace overwrites it)") from error
    try:
        with output:
            output.write(contents)
    except OSError:
        path.unlink(missing_ok=True)
        raise
