// Fake Supabase auth + FastAPI backend for Playwright. The e2e build points
// NEXT_PUBLIC_SUPABASE_URL, NEXT_PUBLIC_SUPABASE_ANON_KEY and
// NEXT_PUBLIC_API_URL here so CI never needs a real Supabase project.
import { createServer } from "node:http";

const PORT = Number(process.env.FAKE_BACKEND_PORT ?? "4100");
const ORIGIN = `http://127.0.0.1:${PORT}`;

const DOMAINS = [
  { value: "lao_dong", label: "Lao động" },
  { value: "hinh_su", label: "Hình sự" },
  { value: "dan_su", label: "Dân sự" },
];

const EXISTING_DOC_ID = "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa";
const DUPLICATE_DOC_ID = "bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb";
const STORAGE_FULL = "Kho văn bản đã đầy. Hãy xóa bớt văn bản trước khi tải lên.";
const ASK_REQUEST_ID = "30000000-0000-4000-8000-000000000001";
const ASK_ARTICLE = {
  article_id: "dieu-36-bo-luat-lao-dong-2019",
  chunk_id: "40000000-0000-4000-8000-000000000001",
  doc_number: "45/2019/QH14",
  law_id: "45/2019/QH14",
  title: "Điều 36. Quyền đơn phương chấm dứt hợp đồng lao động",
};

const SOURCE_TEXT =
  "Điều 36. Quyền đơn phương chấm dứt hợp đồng lao động 1. Người sử dụng lao động có quyền. " +
  "2. Người lao động có quyền đơn phương chấm dứt hợp đồng lao động nhưng phải báo trước. " +
  "3. Các trường hợp khác. " +
  "Nội dung bổ sung cho điều luật dài để vùng đọc có thể cuộn. ".repeat(40);
const SOURCE_START = Array.from(
  "Điều 36. Quyền đơn phương chấm dứt hợp đồng lao động 1. Người sử dụng lao động có quyền. ",
).length;
const SOURCE_END = SOURCE_START + Array.from(
  "2. Người lao động có quyền đơn phương chấm dứt hợp đồng lao động nhưng phải báo trước. ",
).length;
const CITATION = {
  article_id: ASK_ARTICLE.article_id,
  chunk_id: ASK_ARTICLE.chunk_id,
  clause: "khoản 2",
  display: ASK_ARTICLE.title,
  display_accessible: null,
  doc_id: "10000000-0000-4000-8000-000000000001",
  doc_number: ASK_ARTICLE.doc_number,
  effective_date: "2020-01-01",
  expiry_date: null,
  law_id: ASK_ARTICLE.law_id,
  source: "checker",
  version_note: null,
};

const STORED_CONVERSATION_ID = "50000000-0000-4000-8000-000000000001";
const ASK_CONVERSATION_ID = "50000000-0000-4000-8000-000000000002";
const STORED_TITLE = "Nghỉ việc cần báo trước bao lâu";
// A second, older stored conversation, present only in the "history-many" scenario.
const SECOND_CONVERSATION_ID = "50000000-0000-4000-8000-000000000003";
const SECOND_TITLE = "Đăng ký kết hôn cần giấy tờ gì";
const TRUST_FULLY = {
  emoji: "✅",
  label: "Đủ căn cứ",
  text: "Mỗi ý dưới đây kèm điều luật được trích để bạn tự đối chiếu.",
};

function storedAnswer(id, text) {
  return {
    message_id: id,
    role: "assistant",
    content: text,
    answer_status: "fully",
    error_code: null,
    citations: [CITATION],
    answer_payload: {
      payload_version: 1,
      claims: [
        {
          claim_id: "claim-1",
          part_id: "part-1",
          kind: "answer",
          text,
          citations: [CITATION],
          verdict: "grounded",
        },
      ],
      gaps: [],
      trust_summary: TRUST_FULLY,
      suggestions: [],
      status_counts: null,
      interpretation: null,
      reminders: [],
    },
    corpus_as_of: "2026-10-01",
    created_at: "2026-11-02T10:00:05Z",
  };
}

function storedUser(id, text) {
  return {
    message_id: id,
    role: "user",
    content: text,
    answer_status: null,
    error_code: null,
    citations: [],
    answer_payload: null,
    corpus_as_of: null,
    created_at: "2026-11-02T10:00:00Z",
  };
}

const mid = (n) => `60000000-0000-4000-8000-${String(n).padStart(12, "0")}`;

// The stored conversation: an answer, then a question whose ask failed.
function storedMessages() {
  return [
    storedUser(mid(1), "Tôi muốn nghỉ việc thì cần báo trước bao lâu?"),
    storedAnswer(mid(2), "Người lao động phải báo trước theo loại hợp đồng."),
    storedUser(mid(3), "Còn trợ cấp thôi việc thì sao?"),
    {
      ...storedAnswer(mid(4), "Chưa kiểm tra được căn cứ của câu trả lời."),
      answer_status: null,
      error_code: "grounding_unavailable",
      citations: [],
      answer_payload: null,
      corpus_as_of: null,
    },
  ];
}

let pdfHits = 0;
let pdfProbes = 0;

let scenario = "success";
let askedQuestion = null;
let messageRequests = 0;
let conversations = [];
let askCount = 0;
let docSeq = 0;
let jobSeq = 0;
let documents = [];
const jobs = new Map();

function reset(nextScenario) {
  scenario = typeof nextScenario === "string" ? nextScenario : "success";
  askCount = 0;
  askedQuestion = null;
  messageRequests = 0;
  conversations = [
    {
      conversation_id: STORED_CONVERSATION_ID,
      title: STORED_TITLE,
      created_at: "2026-11-02T10:00:00Z",
      updated_at: "2026-11-02T10:00:10Z",
      last_answer_status: null,
    },
  ];
  if (scenario === "history-many") {
    conversations.push({
      conversation_id: SECOND_CONVERSATION_ID,
      title: SECOND_TITLE,
      created_at: "2026-10-20T08:00:00Z",
      updated_at: "2026-10-20T08:00:10Z",
      // Matches its stored answer (storedAnswer: answer_status "fully").
      last_answer_status: "fully",
    });
  }
  pdfHits = 0;
  pdfProbes = 0;
  docSeq = 0;
  jobSeq = 0;
  jobs.clear();
  documents = makeDocuments();
  candidates = makeCandidates();
}

const docId = (n) => `10000000-0000-4000-8000-${String(n).padStart(12, "0")}`;
const jobId = (n) => `20000000-0000-4000-8000-${String(n).padStart(12, "0")}`;

function makeDocuments() {
  return [
    {
      doc_id: docId(3),
      law_id: "22/2026/QH15",
      title_vi: "Luật Trọng tài",
      domain: "trong_tai",
      effective_date: "2026-12-01",
      expiry_date: null,
      effective_status: "not_yet_in_force",
      status: "processing",
      uploaded_by: "admin@example.test",
      uploaded_at: "2026-10-28T01:15:00Z",
      pages_unindexed: 0,
      latest_job_id: jobId(900),
      latest_job_status: "running",
      search_check: null,
    },
    {
      doc_id: docId(1),
      law_id: "45/2019/QH14",
      title_vi: "Bộ luật Lao động",
      domain: "lao_dong",
      effective_date: "2020-01-01",
      expiry_date: null,
      effective_status: "in_force",
      status: "ready",
      uploaded_by: "admin@example.test",
      uploaded_at: "2026-10-27T18:30:00Z",
      pages_unindexed: 2,
      latest_job_id: null,
      latest_job_status: null,
      search_check: {
        summary_hits: 2,
        summary_total: 2,
        status: "stable",
        checked_at: "2026-10-27T19:00:00Z",
      },
    },
    {
      doc_id: docId(2),
      law_id: "100/2015/QH13",
      title_vi: "Bộ luật Hình sự",
      domain: "hinh_su",
      effective_date: "2018-01-01",
      expiry_date: "2025-01-01",
      effective_status: "replaced_repealed",
      status: "replaced",
      uploaded_by: "editor@example.test",
      uploaded_at: "2026-10-26T03:00:00Z",
      pages_unindexed: 0,
      latest_job_id: null,
      latest_job_status: null,
      search_check: {
        summary_hits: 0,
        summary_total: 2,
        status: "warn",
        checked_at: "2026-10-26T04:00:00Z",
      },
    },
    {
      doc_id: docId(4),
      law_id: "01/2026/TT-BTP",
      title_vi: "Thông tư về trọng tài",
      domain: "khac",
      effective_date: "2026-02-01",
      expiry_date: null,
      effective_status: "in_force",
      status: "ready",
      uploaded_by: null,
      uploaded_at: "2026-10-25T10:00:00Z",
      pages_unindexed: 0,
      latest_job_id: null,
      latest_job_status: null,
      search_check: null,
    },
  ];
}

documents = makeDocuments();

// Crawl review queue: two pending candidates; the second is already in the
// corpus, so approving it needs replace=true (else requires_replace).
const CAND_1 = "30000000-0000-4000-8000-000000000001";
const CAND_2 = "30000000-0000-4000-8000-000000000002";
function makeCandidates() {
  const base = {
    doc_type_name: "Luật",
    agency_name: "Quốc hội",
    issue_date: "2024-06-01",
    effective_date: "2025-01-01",
    expiry_date: null,
    eff_status: "Còn hiệu lực",
    suggested_domain: "lao_dong",
    status: "pending",
    n_articles: 10,
    doc_id: null,
    reviewed_by: null,
    reviewed_at: null,
    portal_updated_at: null,
    created_at: "2026-12-01T00:00:00Z",
  };
  return [
    { ...base, failure_code: null, candidate_id: CAND_1, portal_id: "9001", law_id: "81/2024/QH15", title: "Luật Thử nghiệm Một", already_in_corpus: false },
    { ...base, failure_code: null, candidate_id: CAND_2, portal_id: "9002", law_id: "82/2024/QH15", title: "Luật Thử nghiệm Hai", already_in_corpus: true },
  ];
}
let candidates = makeCandidates();

function send(res, status, payload) {
  const body = JSON.stringify(payload);
  res.writeHead(status, { "Content-Type": "application/json" });
  res.end(body);
}

async function readJson(req) {
  const chunks = [];
  for await (const chunk of req) chunks.push(chunk);
  if (chunks.length === 0) return null;
  try {
    return JSON.parse(Buffer.concat(chunks).toString("utf8"));
  } catch {
    return null;
  }
}

function askEvents() {
  const base = (seq, event) => ({
    schema_version: 6,
    request_id: ASK_REQUEST_ID,
    seq,
    ...event,
  });
  const citation = CITATION;
  const events = [
    base(1, {
      type: "meta",
      rung: "prod",
      config_hash: "fake",
      conversation_id: ASK_CONVERSATION_ID,
      corpus_as_of: "2026-10-01T00:00:00Z",
      corpus_version: "v1",
      git_commit: "fake",
      observe_only: false,
      question_date: "2025-06-01",
      question_date_source: "today",
    }),
    base(2, { type: "status", step: "split" }),
    base(3, { type: "status", step: "retrieve" }),
    base(4, { type: "retrieved", articles: [ASK_ARTICLE] }),
    base(5, { type: "status", step: "rerank" }),
    base(6, { type: "status", step: "generate" }),
    base(7, { type: "status", step: "check" }),
    base(8, {
      type: "claim",
      claim_id: "claim-1",
      part_id: "part-1",
      kind: "answer",
      text: "Người lao động được đơn phương chấm dứt hợp đồng lao động khi đáp ứng điều kiện luật định.",
      citations: [citation],
      verdict: "grounded",
    }),
    base(9, {
      type: "final",
      answer_status: "fully",
      trust_summary: {
        emoji: "✅",
        label: "Đủ căn cứ",
        text: "Mỗi ý dưới đây kèm điều luật được trích để bạn tự đối chiếu.",
      },
      suggestions: [],
      corpus_as_of: "2026-10-01T00:00:00Z",
      degraded: false,
      usage: { timings_ms: { total: 420 } },
      status_counts: null,
      stopped_after: null,
      documents_searched: null,
      eval: null,
      interpretation: null,
      message_vi: null,
    }),
  ];
  askCount += 1;
  if (scenario === "ask-error-then-ok" && askCount === 1) {
    return [
      events[0],
      events[1],
      base(3, {
        type: "error",
        code: "grounding_unavailable",
        message_vi: "Thông báo lỗi từ máy chủ không được hiển thị.",
        retryable: true,
      }),
    ];
  }
  if (scenario === "ask-non-vi") {
    return [
      events[0],
      events[1],
      {
        ...events.at(-1),
        seq: 3,
        answer_status: null,
        trust_summary: { emoji: "ℹ️", label: "Chưa hỗ trợ", text: "Tóm tắt" },
        message_vi: "Hệ thống hiện chỉ trả lời câu hỏi bằng tiếng Việt.",
      },
    ];
  }
  if (scenario !== "ask-partial") return events;
  const claim = (seq, id, partId, kind, text) =>
    base(seq, {
      type: "claim",
      claim_id: id,
      part_id: partId,
      kind,
      text,
      citations: [citation],
      verdict: "grounded",
    });
  const sequence = [
    ...events.slice(0, 4),
    base(0, {
      type: "parts",
      split_fallback: false,
      parts: [
        { part_id: "part-1", text: "Báo trước khi chấm dứt hợp đồng" },
        { part_id: "part-2", text: "Trợ cấp thôi việc" },
      ],
    }),
    ...events.slice(4, 7),
    claim(8, "claim-1", "part-1", "answer", "Phải báo trước theo loại hợp đồng."),
    claim(9, "claim-2", "part-2", "answer", "Trợ cấp tính theo thời gian làm việc."),
    claim(10, "claim-3", "part-1", "exception", "Một số trường hợp không cần báo trước."),
    base(11, {
      type: "gap",
      kind: "part_not_found",
      part_id: "part-2",
      text: "Chưa tìm thấy căn cứ về mức trợ cấp cụ thể.",
    }),
    base(12, {
      type: "gap",
      kind: "domain_limited",
      part_id: null,
      text: "Câu trả lời chỉ dựa trên các văn bản trong lĩnh vực đã chọn.",
    }),
    base(13, {
      type: "final",
      answer_status: "partial",
      trust_summary: {
        emoji: "⚠️",
        label: "Một phần",
        text: "Có căn cứ về báo trước. Chưa tìm thấy quy định về mức trợ cấp.",
      },
      suggestions: ["Nên hỏi: cơ quan lao động địa phương."],
      corpus_as_of: "2026-10-01T00:00:00Z",
      degraded: false,
      usage: { timings_ms: { total: 420 } },
      status_counts: {
        articles_checked: 2,
        claims_checked: 3,
        docs_retrieved: 1,
        segments_retrieved: 6,
      },
      stopped_after: null,
      documents_searched: null,
      eval: null,
      interpretation: {
        intro: "Hiểu câu hỏi là:",
        items: ["Báo trước bao lâu", "Trợ cấp thôi việc"],
      },
      message_vi: null,
    }),
  ];
  return sequence.map((event, index) => ({ ...event, seq: index + 1 }));
}

function sleep(ms) {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

function claimsFrom(req) {
  const auth = req.headers.authorization ?? "";
  const token = auth.startsWith("Bearer ") ? auth.slice("Bearer ".length) : "";
  const part = token.split(".")[1];
  if (!part) return null;
  try {
    return JSON.parse(Buffer.from(part, "base64url").toString("utf8"));
  } catch {
    return null;
  }
}

function userFor(claims) {
  const role = claims?.app_metadata?.user_role ?? "user";
  return {
    id: claims?.sub ?? "00000000-0000-4000-8000-0000000000aa",
    aud: "authenticated",
    role: "authenticated",
    email: `${role}@example.test`,
    email_confirmed_at: "2026-01-01T00:00:00Z",
    app_metadata: { user_role: role },
    user_metadata: {},
    created_at: "2026-01-01T00:00:00Z",
  };
}

const server = createServer(async (req, res) => {
  const origin = req.headers.origin;
  res.setHeader("Access-Control-Allow-Origin", origin ?? "*");
  res.setHeader(
    "Access-Control-Allow-Methods",
    "GET, POST, PUT, DELETE, OPTIONS",
  );
  res.setHeader(
    "Access-Control-Allow-Headers",
    "authorization, apikey, accept, content-type, x-client-info, range, x-supabase-api-version",
  );
  res.setHeader("Vary", "Origin");

  if (req.method === "OPTIONS") {
    res.writeHead(204);
    res.end();
    return;
  }

  const path = new URL(req.url ?? "/", ORIGIN).pathname;

  try {
    if (req.method === "GET" && path === "/healthz") {
      return send(res, 200, { ok: true });
    }

    if (req.method === "POST" && path === "/__reset") {
      const payload = await readJson(req);
      reset(payload?.scenario);
      return send(res, 200, { ok: true, scenario });
    }

    if (req.method === "GET" && path === "/auth/v1/user") {
      const claims = claimsFrom(req);
      if (!claims) return send(res, 401, { code: 401, msg: "invalid token" });
      return send(res, 200, userFor(claims));
    }

    if (req.method === "POST" && path === "/auth/v1/logout") {
      res.writeHead(204);
      res.end();
      return;
    }

    if (req.method === "GET" && path === "/v1/domains") {
      // "corpus-newer": the corpus was rebuilt after the stored answers (3.15b).
      return send(res, 200, {
        domains: DOMAINS,
        corpus_as_of: scenario === "corpus-newer" ? "2026-11-15" : "2026-10-01",
      });
    }

    if (req.method === "GET" && path.startsWith("/v1/articles/")) {
      if (scenario === "source-deleted") {
        return send(res, 404, {
          code: "article_not_found",
          message_vi: "Không tìm thấy.",
          retryable: false,
        });
      }
      if (scenario === "source-error") {
        return send(res, 503, {
          code: "unavailable",
          message_vi: "Tạm thời không khả dụng.",
          retryable: true,
        });
      }
      if (scenario === "source-slow") await sleep(400);
      return send(res, 200, {
        article_ids: [ASK_ARTICLE.article_id],
        article_title: ASK_ARTICLE.title,
        chunk_id: path.slice("/v1/articles/".length),
        clause_span: {
          clause_id: "k2",
          start_char: SOURCE_START,
          end_char: SOURCE_END,
        },
        doc_id: "10000000-0000-4000-8000-000000000001",
        doc_number: ASK_ARTICLE.doc_number,
        effective_date: "2021-01-01",
        effective_status:
          scenario === "source-expired" ? "replaced_repealed" : "in_force",
        expiry_date: null,
        law_id: ASK_ARTICLE.law_id,
        pdf_url: `${ORIGIN}/storage/doc.pdf?n=${++pdfHits}#page=2`,
        text: SOURCE_TEXT,
        title_vi: "Bộ luật Lao động",
      });
    }

    if (req.method === "GET" && path.startsWith("/storage/")) {
      pdfProbes += 1;
      const denied =
        scenario === "pdf-403-always" ||
        (scenario === "pdf-403-once" && pdfProbes === 1);
      if (denied) {
        res.writeHead(403, { "Content-Type": "application/json" });
        res.end("{}");
        return;
      }
      res.writeHead(206, {
        "Content-Type": "application/pdf",
        "Content-Range": "bytes 0-0/9",
      });
      res.end("%");
      return;
    }

    if (req.method === "POST" && path === "/v1/ask") {
      const body = await readJson(req);
      askedQuestion = typeof body?.question === "string" ? body.question : null;
      if (!conversations.some((c) => c.conversation_id === ASK_CONVERSATION_ID)) {
        conversations.unshift({
          conversation_id: ASK_CONVERSATION_ID,
          title: askedQuestion ?? "",
          created_at: new Date().toISOString(),
          updated_at: new Date().toISOString(),
          last_answer_status: "fully",
        });
      }
      if (scenario === "ask-unauthorized") {
        return send(res, 401, {
          code: "unauthorized",
          message_vi: "Phiên đăng nhập đã hết hạn.",
          retryable: false,
        });
      }
      res.writeHead(200, {
        "Content-Type": "text/event-stream",
        "Cache-Control": "no-cache, no-transform",
        Connection: "keep-alive",
      });
      res.flushHeaders();
      for (const event of askEvents()) {
        if (res.destroyed || res.writableEnded) return;
        try {
          res.write(`event: ${event.type}\ndata: ${JSON.stringify(event)}\n\n`);
        } catch {
          return;
        }
        // Keep the retrieved chips and the two-phase wait block on screen long
        // enough for the e2e assertions before the terminal replaces them.
        await sleep(event.type === "final" ? 0 : 120);
        if (event.type === "claim") await sleep(700);
      }
      if (!res.destroyed && !res.writableEnded) res.end();
      return;
    }

    if (path === "/v1/conversations" || path.startsWith("/v1/conversations/")) {
      const rest = path.slice("/v1/conversations".length).replace(/^\//, "");
      const [id, tail] = rest.split("/");
      const missing = () =>
        send(res, 404, {
          code: "conversation_not_found",
          message_vi: "Không tìm thấy cuộc trò chuyện.",
          retryable: false,
        });
      if (req.method === "GET" && id === "") {
        return send(res, 200, { items: conversations });
      }
      if (req.method === "DELETE" && !id) {
        conversations = [];
        res.writeHead(204);
        res.end();
        return;
      }
      if (req.method === "DELETE" && id && !tail) {
        if (!conversations.some((c) => c.conversation_id === id)) return missing();
        conversations = conversations.filter((c) => c.conversation_id !== id);
        res.writeHead(204);
        res.end();
        return;
      }
      if (req.method === "GET" && id && tail === "messages") {
        messageRequests += 1;
        if (scenario === "conversation-slow") await sleep(600);
        if (scenario === "conversation-error-once" && messageRequests === 1) {
          return send(res, 503, {
            code: "unavailable",
            message_vi: "Tạm thời không khả dụng.",
            retryable: true,
          });
        }
        if (scenario === "conversation-missing") return missing();
        let items = null;
        if (id === STORED_CONVERSATION_ID) items = storedMessages();
        else if (id === SECOND_CONVERSATION_ID) {
          items = [
            storedUser(mid(21), "Đăng ký kết hôn cần giấy tờ gì?"),
            storedAnswer(mid(22), "Cần tờ khai đăng ký kết hôn và giấy tờ tùy thân."),
          ];
        }
        else if (id === ASK_CONVERSATION_ID && askedQuestion) {
          items = [
            storedUser(mid(11), askedQuestion),
            storedAnswer(
              mid(12),
              "Người lao động được đơn phương chấm dứt hợp đồng lao động khi đáp ứng điều kiện luật định.",
            ),
          ];
        }
        if (!items) return missing();
        return send(res, 200, { items, has_more: false, next_cursor: null });
      }
    }

    if (path.startsWith("/v1/admin/crawl-candidates")) {
      const sub = path.slice("/v1/admin/crawl-candidates".length);
      const pending = candidates.filter((c) => c.status === "pending");
      if (req.method === "GET" && sub === "/facets") {
        return send(res, 200, {
          status: [{ value: "pending", count: pending.length }],
          suggested_domain: [{ value: "lao_dong", count: pending.length }],
          doc_type_name: [{ value: "Luật", count: pending.length }],
          agency_name: [{ value: "Quốc hội", count: pending.length }],
        });
      }
      if (req.method === "GET" && sub === "") {
        const status = new URL(req.url ?? "/", ORIGIN).searchParams.get("status") ?? "pending";
        const items = candidates.filter((c) => status === "all" || c.status === status);
        return send(res, 200, { items, total: items.length, limit: 25, offset: 0 });
      }
      if (req.method === "GET" && sub.startsWith("/")) {
        const found = candidates.find((c) => c.candidate_id === sub.slice(1));
        if (!found) return send(res, 404, { code: "not_found", message_vi: "Không tìm thấy." });
        return send(res, 200, {
          ...found,
          portal_fields: [],
          preview_available: true,
          preview_lines: ["Điều 1. Phạm vi điều chỉnh"],
          preview_total_lines: 1,
          relations: { outgoing: [], incoming: [] },
          source_url: `https://phapluat.gov.vn/legal-documents/${found.portal_id}`,
        });
      }
      if (req.method === "POST" && (sub === "/approve" || sub === "/reject")) {
        const payload = await readJson(req);
        const results = (payload?.candidate_ids ?? []).map((id) => {
          const found = candidates.find((c) => c.candidate_id === id);
          // An in-corpus candidate needs replace=true, like the real API.
          if (sub === "/approve" && found?.already_in_corpus && payload?.replace !== true) {
            return { candidate_id: id, ok: false, error_code: "requires_replace" };
          }
          candidates = candidates.map((c) =>
            c.candidate_id === id
              ? { ...c, status: sub === "/approve" ? "approved" : "rejected", failure_code: null }
              : c,
          );
          return { candidate_id: id, ok: true };
        });
        return send(res, 200, { results });
      }
    }

    if (req.method === "GET" && path === "/v1/documents") {
      if (scenario === "documents-empty") {
        return send(res, 200, { documents: [] });
      }
      return send(res, 200, { documents });
    }

    if (req.method === "DELETE" && path.startsWith("/v1/documents/")) {
      const id = path.slice("/v1/documents/".length);
      if (scenario === "job-running") {
        documents = documents.map((doc) =>
          doc.doc_id === id
            ? {
                ...doc,
                status: "processing",
                latest_job_id: jobId(901),
                latest_job_status: "running",
              }
            : doc,
        );
        return send(res, 409, {
          code: "job_running",
          message_vi: "Văn bản đang được xử lý, chưa thể xóa.",
          retryable: false,
        });
      }
      documents = documents.filter((doc) => doc.doc_id !== id);
      res.writeHead(204);
      res.end();
      return;
    }

    if (req.method === "GET" && path === "/v1/documents/check") {
      const existing =
        scenario === "duplicate-number"
          ? {
              doc_id: EXISTING_DOC_ID,
              title_vi: "Bộ luật Lao động (bản cũ)",
              status: "ready",
            }
          : null;
      return send(res, 200, { existing });
    }

    if (req.method === "POST" && path === "/v1/documents/upload-url") {
      if (scenario === "storage-full") {
        return send(res, 507, {
          code: "storage_full",
          message_vi: STORAGE_FULL,
          retryable: false,
        });
      }
      const doc = docId(++docSeq);
      return send(res, 200, {
        doc_id: doc,
        upload_url: `${ORIGIN}/storage/v1/object/upload/${doc}`,
        expires_at: new Date(Date.now() + 3_600_000).toISOString(),
      });
    }

    if (req.method === "POST" && path === "/v1/documents") {
      const payload = await readJson(req);
      if (scenario === "duplicate-bytes") {
        return send(res, 200, {
          doc_id: DUPLICATE_DOC_ID,
          title_vi: "Bộ luật Lao động",
          status: "ready",
        });
      }
      const job = jobId(++jobSeq);
      jobs.set(job, {
        docId: typeof payload?.doc_id === "string" ? payload.doc_id : docId(1),
        polls: 0,
      });
      return send(res, 202, { job_id: job });
    }

    if (req.method === "PUT" && path.startsWith("/storage/v1/object/")) {
      await readJson(req);
      res.writeHead(200, { "Content-Type": "application/json" });
      res.end("{}");
      return;
    }

    if (req.method === "GET" && path.startsWith("/v1/jobs/")) {
      const id = path.slice("/v1/jobs/".length);
      const entry = jobs.get(id);
      if (!entry) {
        return send(res, 404, {
          code: "job_not_found",
          message_vi: "Unknown job",
          retryable: false,
        });
      }
      entry.polls += 1;
      if (scenario === "failure") {
        return send(res, 200, {
          job_id: id,
          doc_id: entry.docId,
          state: "failed",
          stage: "gate",
          failure_code: "no_text_layer",
          detail: { pages: 3 },
        });
      }
      if (entry.polls === 1) {
        return send(res, 200, {
          job_id: id,
          doc_id: entry.docId,
          state: "running",
          stage: "parse",
        });
      }
      if (entry.polls === 2) {
        return send(res, 200, {
          job_id: id,
          doc_id: entry.docId,
          state: "running",
          stage: "verify",
        });
      }
      return send(res, 200, {
        job_id: id,
        doc_id: entry.docId,
        state: "done",
        stage: "ready",
        progress: 100,
      });
    }

    if (req.method === "GET" && path.startsWith("/v1/documents/")) {
      const id = path.slice("/v1/documents/".length);
      return send(res, 200, {
        doc_id: id,
        doc_type: "luat",
        domain: "lao_dong",
        effective_date: "2020-01-01",
        effective_status: "in_force",
        expiry_date: null,
        issued_date: "2019-11-20",
        law_id: "45/2019/QH14",
        pages_unindexed: 2,
        pages_unindexed_pages: [3, 4],
        replaced_by: null,
        succeeds_law_id: null,
        title_vi: "Bộ luật Lao động",
        status: "ready",
        uploaded_at: "2026-10-28T00:00:00Z",
        uploaded_by: null,
      });
    }

    return send(res, 404, {
      code: "not_found",
      message_vi: `No fake route for ${req.method} ${path}`,
      retryable: false,
    });
  } catch (error) {
    return send(res, 500, {
      code: "fake_backend_error",
      message_vi: String(error),
      retryable: false,
    });
  }
});

server.listen(PORT, "127.0.0.1", () => {
  console.log(`fake backend listening on ${ORIGIN}`);
});
