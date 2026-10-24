import pytest

from fixtures.make_synthetic_pdfs import make_all


@pytest.fixture(scope="session")
def pdf_dir(tmp_path_factory):
    """Folder with the synthetic PDFs (generated once per test session)."""
    return make_all(tmp_path_factory.mktemp("pdfs"))
