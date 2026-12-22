"""Supabase Storage adapter for the ObjectStore port, against a stub storage client."""

from __future__ import annotations

from datetime import datetime, timezone

import httpx
import pytest
from storage3.exceptions import StorageApiError

from adapters.object_store import supabase as mod
from adapters.object_store.supabase import SupabaseObjectStore
from rag.ports import ObjectStoreUnavailable


def entry(name: str, created: str | None = "2026-10-24T08:30:00.123456Z", *, folder: bool = False) -> dict:
    return {"name": name, "id": None if folder else f"id-{name}", "created_at": created}


class StubBucket:
    """Stands in for ``client.storage.from_(bucket)``: ``list``/``download``/``upload``/``remove``."""

    def __init__(self, entries: list[dict], blobs: dict[str, bytes] | None = None) -> None:
        self.entries, self.list_calls, self.removed, self.uploads = entries, [], [], []
        self.blobs = dict(blobs or {})
        self.signed_calls: list[str] = []
        self.signed_result = {"signed_url": "https://abc.supabase.co/storage/v1/object/upload/sign/b/documents/a.pdf?token=t"}

    def list(self, path, options):
        self.list_calls.append((path, options))
        return self.entries[options["offset"] : options["offset"] + options["limit"]]

    def download(self, path):
        return self.blobs[path]

    def upload(self, path, data, options):
        self.uploads.append((path, data, options))

    def remove(self, paths):
        self.removed.append(paths)

    def create_signed_upload_url(self, path):
        self.signed_calls.append(path)
        return self.signed_result


@pytest.fixture(autouse=True)
def small_pages(monkeypatch):
    monkeypatch.setattr(mod, "PAGE_SIZE", 3)
    monkeypatch.setattr(mod, "REMOVE_BATCH", 2)


def test_list_pages_until_a_short_page_and_returns_full_paths():
    bucket = StubBucket([entry(f"{i}.pdf") for i in range(7)])
    objects = SupabaseObjectStore(bucket).list("documents")
    assert [o.name for o in objects] == [f"documents/{i}.pdf" for i in range(7)]
    assert [c[1]["offset"] for c in bucket.list_calls] == [0, 3, 6]
    assert all(c[0] == "documents" and c[1]["limit"] == 3 for c in bucket.list_calls)
    assert bucket.list_calls[0][1]["sortBy"] == {"column": "created_at", "order": "asc"}


def test_a_full_last_page_costs_one_more_call_that_ends_the_listing():
    bucket = StubBucket([entry(f"{i}.pdf") for i in range(6)])
    assert len(SupabaseObjectStore(bucket).list("documents/")) == 6
    assert [c[1]["offset"] for c in bucket.list_calls] == [0, 3, 6]


def test_folders_are_skipped_and_duplicate_names_collapse():
    bucket = StubBucket([entry("a.pdf"), entry("sub", None, folder=True), entry("a.pdf"), entry("b.pdf")])
    assert [o.name for o in SupabaseObjectStore(bucket).list("documents")] == ["documents/a.pdf", "documents/b.pdf"]


def test_entries_without_a_timestamp_are_never_returned():
    bucket = StubBucket([entry("a.pdf", None), entry("b.pdf")])
    assert [o.name for o in SupabaseObjectStore(bucket).list("documents")] == ["documents/b.pdf"]


def test_z_timestamps_become_timezone_aware_utc():
    [obj] = SupabaseObjectStore(StubBucket([entry("a.pdf", "2026-10-24T08:30:00.123456Z")])).list("documents")
    assert obj.created_at == datetime(2026, 10, 24, 8, 30, 0, 123456, tzinfo=timezone.utc)
    [naive] = SupabaseObjectStore(StubBucket([entry("a.pdf", "2026-10-24T08:30:00")])).list("documents")
    assert naive.created_at.tzinfo is not None


def test_remove_gets_full_paths_in_batches():
    bucket = StubBucket([])
    SupabaseObjectStore(bucket).remove([f"documents/{i}.pdf" for i in range(5)])
    assert bucket.removed == [["documents/0.pdf", "documents/1.pdf"], ["documents/2.pdf", "documents/3.pdf"], ["documents/4.pdf"]]


def test_put_uploads_with_upsert_and_maps_errors():
    bucket = StubBucket([])
    SupabaseObjectStore(bucket).put("documents/a.pdf", b"%PDF-1.7 bytes")
    assert bucket.uploads == [
        ("documents/a.pdf", b"%PDF-1.7 bytes", {"upsert": "true", "content-type": "application/pdf"})
    ]

    class Boom:
        def upload(self, *args, **kwargs):
            raise StorageApiError("down", "Unavailable", 503)

    with pytest.raises(ObjectStoreUnavailable):
        SupabaseObjectStore(Boom()).put("documents/a.pdf", b"%PDF-1.7 bytes")


def test_put_leaves_content_type_to_storage_for_unknown_extensions():
    bucket = StubBucket([])
    SupabaseObjectStore(bucket).put("snapshots/x.gz.part-001", b"bytes")
    assert bucket.uploads == [("snapshots/x.gz.part-001", b"bytes", {"upsert": "true"})]


def test_copy_forwards_both_keys_and_maps_errors():
    calls = []

    class Bucket:
        def copy(self, from_path, to_path):
            calls.append((from_path, to_path))
            return {"message": "Successfully copied"}

    SupabaseObjectStore(Bucket()).copy("crawl/1/a.html", "documents/b.html")
    assert calls == [("crawl/1/a.html", "documents/b.html")]

    class Boom:
        def copy(self, *args):
            raise StorageApiError("down", "Unavailable", 503)

    with pytest.raises(ObjectStoreUnavailable):
        SupabaseObjectStore(Boom()).copy("a", "b")


def test_signed_upload_url_returns_the_signed_url_for_the_path():
    bucket = StubBucket([])
    url = SupabaseObjectStore(bucket).signed_upload_url("documents/a.pdf", expires_seconds=7200)
    assert url == bucket.signed_result["signed_url"]
    assert bucket.signed_calls == ["documents/a.pdf"]


def test_signed_upload_url_maps_storage_errors_to_unavailable():
    class Boom:
        def create_signed_upload_url(self, path):
            raise StorageApiError("down", "Unavailable", 503)

    with pytest.raises(ObjectStoreUnavailable):
        SupabaseObjectStore(Boom()).signed_upload_url("documents/a.pdf", expires_seconds=7200)


def test_download_returns_the_object_bytes():
    bucket = StubBucket([], {"documents/a.pdf": b"%PDF-1.7 bytes"})
    assert SupabaseObjectStore(bucket).download("documents/a.pdf") == b"%PDF-1.7 bytes"


def test_a_missing_download_is_mapped_to_unavailable():
    class Missing:
        def download(self, path):
            raise StorageApiError("not found", "Not Found", 404)

    with pytest.raises(ObjectStoreUnavailable):
        SupabaseObjectStore(Missing()).download("documents/missing.pdf")


@pytest.mark.parametrize(
    "error",
    [StorageApiError("down", "Unavailable", 503), httpx.ConnectError("refused"), httpx.ReadTimeout("slow")],
    ids=["5xx", "connect", "timeout"],
)
def test_store_errors_become_unavailable(error):
    class Boom:
        def list(self, *a, **k):
            raise error

        def download(self, *a, **k):
            raise error

        def upload(self, *a, **k):
            raise error

        def remove(self, *a, **k):
            raise error

    store = SupabaseObjectStore(Boom())
    with pytest.raises(ObjectStoreUnavailable) as info:
        store.list("documents")
    assert info.value.code == "object_store_unavailable"
    with pytest.raises(ObjectStoreUnavailable):
        store.download("documents/x.pdf")
    with pytest.raises(ObjectStoreUnavailable):
        store.put("documents/x.pdf", b"x")
    with pytest.raises(ObjectStoreUnavailable):
        store.remove(["documents/x.pdf"])


def test_connect_builds_the_client_with_url_key_then_selects_the_bucket(monkeypatch):
    import supabase

    bucket = StubBucket([])
    calls = []

    class Storage:
        def from_(self, name):
            calls.append(("from_", name))
            return bucket

    class Client:
        storage = Storage()

    def create_client(url, key):
        calls.append(("create_client", url, key))
        return Client()

    monkeypatch.setattr(supabase, "create_client", create_client)
    store = mod.connect("https://abc.supabase.co", "service-key", "my-bucket")
    assert calls == [("create_client", "https://abc.supabase.co", "service-key"), ("from_", "my-bucket")]
    store.remove(["documents/a.pdf"])
    assert bucket.removed == [["documents/a.pdf"]]


class SignedBucket:
    """A bucket whose ``create_signed_url`` returns a chosen payload."""

    def __init__(self, result):
        self.result, self.calls = result, []

    def create_signed_url(self, path, expires_in):
        self.calls.append((path, expires_in))
        return self.result


@pytest.mark.parametrize("key", ["signedURL", "signedUrl", "signed_url"])
def test_signed_download_url_reads_each_key_shape(key):
    bucket = SignedBucket({key: "https://abc.supabase.co/storage/v1/object/sign/b/x.pdf?token=t"})
    url = SupabaseObjectStore(bucket).signed_download_url("documents/x.pdf", expires_seconds=300)
    assert url == "https://abc.supabase.co/storage/v1/object/sign/b/x.pdf?token=t"
    assert bucket.calls == [("documents/x.pdf", 300)]


def test_signed_download_url_prefixes_the_base_for_a_relative_path():
    bucket = SignedBucket({"signedURL": "/object/sign/b/x.pdf?token=t"})
    bucket._base_url = "https://abc.supabase.co/storage/v1/"
    url = SupabaseObjectStore(bucket).signed_download_url("documents/x.pdf", expires_seconds=300)
    assert url == "https://abc.supabase.co/storage/v1/object/sign/b/x.pdf?token=t"


def test_signed_download_url_without_a_url_or_on_error_is_unavailable():
    with pytest.raises(ObjectStoreUnavailable):
        SupabaseObjectStore(SignedBucket({"signedURL": None})).signed_download_url("p", expires_seconds=300)

    class Boom:
        def create_signed_url(self, path, expires_in):
            raise StorageApiError("down", "Unavailable", 503)

    with pytest.raises(ObjectStoreUnavailable):
        SupabaseObjectStore(Boom()).signed_download_url("p", expires_seconds=300)
