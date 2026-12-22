"""Every Vietnamese user-facing string the API returns (ARCHITECTURE-SPINE messages catalog).

``ApiError.message_vi`` values live here and nowhere else; ``app/errors.py`` only looks
them up. Pinned strings (the caller matrix and ``storage_full``/``file_too_large``) must
not be reworded without a spec change.
"""

from __future__ import annotations

from rag.contracts import AnswerStatus, ApiErrorCode, TrustSummary

MESSAGES_VI: dict[ApiErrorCode, str] = {
    ApiErrorCode.unauthorized: "Chưa đăng nhập. Đăng nhập để tiếp tục.",
    ApiErrorCode.forbidden: "Bạn không có quyền thực hiện việc này.",
    ApiErrorCode.internal: "Hệ thống đang gặp sự cố. Thử lại sau.",
    ApiErrorCode.missing_field: "Thiếu trường bắt buộc: {field}.",
    ApiErrorCode.invalid_date: "Ngày không hợp lệ; dùng định dạng YYYY-MM-DD.",
    ApiErrorCode.expiry_before_effective: "Ngày hết hiệu lực phải sau ngày có hiệu lực.",
    ApiErrorCode.replaced_by_requires_expiry: (
        "Khi khai báo văn bản thay thế (replaced_by) phải có ngày hết hiệu lực."
    ),
    ApiErrorCode.succeeds_law_requires_expiry: (
        "Khi khai báo văn bản kế nhiệm (succeeds_law_id) phải có ngày hết hiệu lực "
        "của văn bản cũ."
    ),
    ApiErrorCode.invalid_succeeds_pair: (
        "Ngày hết hiệu lực của văn bản cũ chỉ đi kèm succeeds_law_id."
    ),
    ApiErrorCode.conflicting_intent: (
        "Không được khai báo đồng thời văn bản thay thế (replaces_doc_id) "
        "và văn bản kế nhiệm (succeeds_law_id)."
    ),
    ApiErrorCode.effective_status_not_allowed: (
        "Không được gửi trường effective_status; trạng thái hiệu lực do hệ thống tự tính."
    ),
    ApiErrorCode.invalid_doc_type: (
        "Loại văn bản không hợp lệ; chỉ chấp nhận luat, nghi_dinh, thong_tu, other."
    ),
    ApiErrorCode.invalid_file_type: "Chỉ chấp nhận tệp PDF.",
    ApiErrorCode.invalid_file_size: "Kích thước tệp không hợp lệ.",
    ApiErrorCode.file_too_large: "Tệp vượt quá giới hạn 50 MB (52.428.800 byte).",
    ApiErrorCode.file_size_mismatch: (
        "Kích thước tệp không khớp với kích thước đã khai báo. Hãy tải lên lại."
    ),
    ApiErrorCode.invalid_content_hash: "Mã băm SHA-256 không hợp lệ.",
    ApiErrorCode.upload_missing: "Không tìm thấy tệp đã tải lên. Hãy tải lên lại.",
    ApiErrorCode.upload_url_consumed: (
        "Liên kết tải lên đã được sử dụng. Hãy tạo liên kết mới."
    ),
    ApiErrorCode.content_hash_mismatch: "Nội dung tệp không khớp với mã băm đã khai báo.",
    ApiErrorCode.document_exists: "Văn bản với số hiệu này đã tồn tại trong kho.",
    ApiErrorCode.invalid_replacement: "Văn bản cần thay thế không hợp lệ.",
    ApiErrorCode.succeeds_law_not_found: (
        "Không tìm thấy văn bản cũ còn hiệu lực để kế nhiệm."
    ),
    ApiErrorCode.storage_full: "Kho văn bản đã đầy. Hãy xóa bớt văn bản trước khi tải lên.",
    ApiErrorCode.document_not_found: "Không tìm thấy văn bản.",
    ApiErrorCode.job_not_found: "Không tìm thấy tác vụ xử lý.",
    ApiErrorCode.job_running: "Văn bản đang được xử lý, chưa thể xóa.",
    ApiErrorCode.unknown_rung: "Giá trị rung không hợp lệ.",
    ApiErrorCode.rung_not_available: (
        "Cấu hình rung này không khả dụng cho yêu cầu hiện tại."
    ),
    ApiErrorCode.invalid_question: "Câu hỏi cần có từ 1 đến 2.000 ký tự.",
    # The HTTP 409 reuses the SSE ``corpus_mismatch`` copy (same condition).
    ApiErrorCode.corpus_mismatch: "Phiên bản dữ liệu này chưa được hỗ trợ.",
    # Story 3.9b: exact copy pinned by the frozen Always clause; do not reword.
    ApiErrorCode.conversation_busy: "Đang xử lý câu trả lời trước",
    # Story 3.12a: UX-approved copy (EXPERIENCE.md); shown for any article 404.
    ApiErrorCode.article_not_found: "Tài liệu đã bị xóa.",
    # Story 3.13a: owner-approved copy (2026-11-13); also the 404 for another user's id.
    ApiErrorCode.conversation_not_found: "Không tìm thấy cuộc trò chuyện.",
    ApiErrorCode.candidate_not_found: "Không tìm thấy văn bản ứng viên.",
    ApiErrorCode.invalid_domain: "Lĩnh vực không hợp lệ.",
}


def message(code: ApiErrorCode, **fields: str) -> str:
    """The catalog string for ``code``; ``{field}``-style placeholders are filled."""
    return MESSAGES_VI[code].format(**fields)


# FR-15 reminders stored verbatim in ``messages.answer_payload.reminders`` (Story 3.13a);
# identical to ``web/lib/strings.ts`` ``reminders`` (owner-approved batch, 2026-11-13).
FR15_REMINDERS: tuple[str, str, str] = (
    "Kết quả pháp lý có thể phụ thuộc vào ngoại lệ và các tình tiết chưa được cung cấp, "
    "nên với quyết định quan trọng, bạn nên kiểm tra với luật sư hoặc cơ quan có thẩm quyền.",
    "Kho văn bản lưu văn bản pháp luật nguyên bản, không phải bản hợp nhất, "
    "nên các sửa đổi sau có thể chưa được phản ánh.",
    "Sản phẩm giải thích quy định của pháp luật; sản phẩm không đánh giá hợp đồng "
    "hay thỏa thuận của bạn.",
)

PIPELINE_VI: dict[str, str] = {
    "non_vietnamese": "Hệ thống hiện chỉ trả lời câu hỏi bằng tiếng Việt.",
    "refusal": "Không tìm thấy quy định trong các văn bản đã tra cứu",
    "grounding_unavailable": "Chưa trả lời được, thử lại",
    "generation_failed": "Không tạo được câu trả lời. Thử lại sau.",
    "layout_unavailable": "Cấu hình tra cứu này chưa sẵn sàng.",
    "corpus_mismatch": "Phiên bản dữ liệu này chưa được hỗ trợ.",
    "interpretation_intro": "Hiểu câu hỏi là:",
}

COMPOSE_VI: dict[str, str] = {
    "domain_limited": "Câu trả lời chỉ dựa trên các văn bản trong lĩnh vực đã chọn.",
    "pages_unindexed": "{N} trang của tài liệu này chưa được lập chỉ mục",
    "gap_about_topic": "Không tìm thấy quy định trong các văn bản đã tra cứu về {topic}.",
    "suggestion": "Nên hỏi: luật sư hoặc cơ quan nhà nước có thẩm quyền.",
    "topic_separator": ", ",
}

_TRUST_VI: dict[AnswerStatus | None, tuple[str, str, str]] = {
    AnswerStatus.fully: (
        "✅",
        "Đủ căn cứ",
        "Mỗi ý dưới đây kèm điều luật được trích để bạn tự đối chiếu.",
    ),
    AnswerStatus.partial: (
        "⚠️",
        "Một phần",
        "Có căn cứ về {found}. Chưa tìm thấy quy định về {missing}.",
    ),
    AnswerStatus.refused: ("❌", "Không đủ căn cứ", PIPELINE_VI["refusal"]),
    None: ("ℹ️", "Chưa có kết quả", "Chưa có kết quả trả lời."),
}

# Closed book (layout=none, B0): no documents are retrieved, so the summary must
# never claim document grounding. Provisional wording; Story 3.11 owns final copy.
_TRUST_CLOSED_BOOK_VI: dict[AnswerStatus | None, tuple[str, str, str]] = {
    AnswerStatus.fully: (
        "✅",
        "Đã trả lời",
        "Câu trả lời do mô hình tạo từ câu hỏi và chưa được đối chiếu với văn bản pháp luật.",
    ),
    AnswerStatus.partial: (
        "⚠️",
        "Một phần",
        "Một số phần của câu hỏi chưa được trả lời; câu trả lời chưa được đối chiếu "
        "với văn bản pháp luật.",
    ),
    AnswerStatus.refused: (
        "❌",
        "Chưa trả lời",
        "Mô hình chưa tạo câu trả lời cho câu hỏi.",
    ),
    None: ("ℹ️", "Chưa có kết quả", "Chưa có kết quả trả lời."),
}


def trust_summary(
    status: AnswerStatus | None, *, closed_book: bool = False,
    found: str = "", missing: str = ""
) -> TrustSummary:
    """The ✅/⚠️/❌ summary for an interim answer status (``None`` is neutral).

    ``closed_book`` selects the B0 (no-retrieval) wording, which never claims the
    answer was checked against retrieved documents.
    """
    emoji, label, text = (
        _TRUST_CLOSED_BOOK_VI if closed_book else _TRUST_VI
    )[status]
    return TrustSummary(emoji=emoji, label=label, text=text.format(found=found, missing=missing))
