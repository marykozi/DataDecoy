from importlib.metadata import PackageNotFoundError, version

from .core import synthesize_file, synthesize_table
from .io import DataDecoyError

try:
    __version__ = version("datadecoy")
except PackageNotFoundError:
    __version__ = "0.1.0.dev0"

__all__ = ["synthesize_file", "synthesize_table", "DataDecoyError", "__version__"]
