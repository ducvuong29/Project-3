import sys
from pathlib import Path

import pytest

TOOLS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(TOOLS))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from make_synthetic_pdfs import make_all  # noqa: E402


@pytest.fixture(scope="session")
def pdf_dir(tmp_path_factory):
    """Folder with the synthetic PDFs (generated once per test session)."""
    return make_all(tmp_path_factory.mktemp("pdfs"))
