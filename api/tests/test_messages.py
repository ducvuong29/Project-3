"""Pin every batch-3 registry string used by composition."""
from rag.contracts import AnswerStatus, ApiErrorCode
from rag.messages_vi import COMPOSE_VI, MESSAGES_VI, PIPELINE_VI, trust_summary


def test_batch_three_registry_copy_is_pinned():
    assert COMPOSE_VI == {
        "domain_limited": "Câu trả lời chỉ dựa trên các văn bản trong lĩnh vực đã chọn.",
        "pages_unindexed": "{N} trang của tài liệu này chưa được lập chỉ mục",
        "gap_about_topic": "Không tìm thấy quy định trong các văn bản đã tra cứu về {topic}.",
        "suggestion": "Nên hỏi: luật sư hoặc cơ quan nhà nước có thẩm quyền.",
        "topic_separator": ", ",
    }
    for status, emoji, label, text in [
        (AnswerStatus.fully, "✅", "Đủ căn cứ", "Mọi ý dưới đây đều có trong điều luật được trích."),
        (AnswerStatus.partial, "⚠️", "Một phần", "Có căn cứ về án phí. Chưa tìm thấy quy định về nuôi con."),
        (AnswerStatus.refused, "❌", "Không đủ căn cứ", "Không tìm thấy quy định trong các văn bản đã tra cứu"),
    ]:
        assert trust_summary(status, found="án phí", missing="nuôi con").model_dump() == {
            "emoji": emoji, "label": label, "text": text}
    assert PIPELINE_VI["refusal"] == "Không tìm thấy quy định trong các văn bản đã tra cứu"


def test_batch_three_nine_registry_copy_is_pinned():
    """Story 3.9a (owner decision OQ1/OQ2); invalid_question copy from 3.10a."""
    assert MESSAGES_VI[ApiErrorCode.invalid_question] == (
        "Câu hỏi cần có từ 1 đến 2.000 ký tự."
    )
    assert MESSAGES_VI[ApiErrorCode.eval_mode_unavailable] == "Chế độ đánh giá chưa khả dụng."
    assert MESSAGES_VI[ApiErrorCode.corpus_mismatch] == PIPELINE_VI["corpus_mismatch"]
    assert PIPELINE_VI["interpretation_intro"] == "Hiểu câu hỏi là:"


def test_batch_three_nine_b_busy_copy_is_pinned():
    """Story 3.9b: the 409 conversation-busy copy is frozen."""
    assert MESSAGES_VI[ApiErrorCode.conversation_busy] == "Đang xử lý câu trả lời trước"
