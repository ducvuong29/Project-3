// Single UI copy registry (AD-3): admin and upload copy lives here, never in
// app/admin/** or components/admin/**. The API's message_vi catalog is separate.
import { ROUTES } from "@/lib/auth/strings";

export const ADMIN_ROUTES = {
  home: ROUTES.admin,
  upload: `${ROUTES.admin}/upload`,
  review: `${ROUTES.admin}/review`,
  login: ROUTES.login,
  forbidden: `${ROUTES.home}?notice=forbidden`,
} as const;

export const ADMIN_SHELL = {
  title: "Quản trị",
  brand: "Căn Cứ · Quản trị",
  navLabel: "Quản trị",
  documents: "Văn bản trong kho",
  upload: "Tải văn bản lên",
  review: "Văn bản mới",
  openCitizen: "Mở trang hỏi đáp",
  skipLink: "Bỏ qua điều hướng",
} as const;

export const ADMIN_PAGES = {
  forbidden: "Bạn không có quyền truy cập trang này.",
  noticeForbidden: "forbidden",
} as const;

export const SOURCE_VIEWER = {
  overline: "Nguồn đang xem",
  regionLabel: "Nguồn được trích",
  close: "Đóng",
  viewport: "Nội dung điều luật",
  leadIn: "Khoản được trích: ",
  clauseLabel: (n: string) => `Khoản ${n}`,
  metadata: (docNumber: string, effectiveDate: string) =>
    `Số hiệu ${docNumber} · Hiệu lực từ ${effectiveDate}`,
  pdfAction: "Mở PDF gốc tại trang của điều này",
  officialAction: "Xem văn bản gốc trên Cổng Pháp luật quốc gia",
  loading: "Đang tải…",
  error: "Không tải được nguồn. Thử lại.",
  retry: "Thử lại",
  deleted: "Tài liệu đã bị xóa",
  openSuffix: "Mở nguồn.",
  announceOpened: "Đã mở nguồn.",
  announceClosed: "Đã đóng nguồn.",
  pdfFailed: "Không mở được PDF gốc. Thử lại.",
  deletedNote:
    "Văn bản này đã bị xóa khỏi kho. Nội dung bên dưới là bản đã lưu khi trả lời.",
  effective: {
    inForce: "Còn hiệu lực",
    expired: "Hết hiệu lực",
    notYet: "Chưa có hiệu lực",
  },
} as const;

export const ADMIN_DOCUMENTS = {
  searchLabel: "Tìm văn bản",
  search: "Tìm theo tên hoặc số hiệu văn bản",
  clearSearch: "Xóa từ khóa",
  noResults: (query: string) =>
    `Chưa thấy văn bản phù hợp với “${query}”.`,
  matchCount: (count: number) => count ? `Tìm thấy ${count} văn bản.` : "Chưa thấy văn bản phù hợp. Kiểm tra tên hoặc số hiệu.",
  title: "Văn bản trong kho",
  subline: (corpusAsOf: string | null) =>
    corpusAsOf
      ? `Kho sản phẩm · dữ liệu pháp luật tính đến ${corpusAsOf}.`
      : "Kho sản phẩm",
  uploadAction: "Tải văn bản lên",
  caption: "Văn bản trong kho",
  regionLabel: "Bảng văn bản",
  columns: {
    document: "Văn bản",
    lawId: "Số hiệu",
    domain: "Lĩnh vực",
    effectiveFrom: "Hiệu lực từ",
    effectiveStatus: "Hiệu lực pháp lý",
    processing: "Trạng thái xử lý",
    uploader: "Người tải lên",
    actions: "Thao tác",
  },
  filtersLabel: "Bộ lọc văn bản",
  filterEffective: "Hiệu lực pháp lý",
  filterProcessing: "Trạng thái xử lý",
  filterDomain: "Lĩnh vực",
  filterAll: "Tất cả",
  processingFilter: {
    ready: "Sẵn sàng",
    processing: "Đang xử lý",
    failed: "Xử lý thất bại",
  },
  clearFilters: "Xóa bộ lọc",
  noResultsFiltered: "Chưa thấy văn bản phù hợp với bộ lọc đã chọn.",
  totalCount: (count: number) => `${count} văn bản trong kho`,
  totalSuffix: "văn bản trong kho",
  missing: "—",
  missingSr: "Chưa có dữ liệu",
  details: "Xem chi tiết",
  hideDetails: "Ẩn chi tiết",
  effectiveSince: (date: string) => `Từ ${date}`,
  rowActions: (title: string) => `Thao tác với ${title}`,
  menuViewProgress: "Xem tiến trình xử lý",
  menuDelete: "Xóa văn bản",
  effective: SOURCE_VIEWER.effective,
  processing: "Đang xử lý…",
  processingQueued: "Đang chờ xử lý",
  processingFailed: "Xử lý thất bại",
  processingLink: (title: string, state: string) =>
    `Xem tiến trình xử lý của ${title}: ${state}`,
  ready: "Sẵn sàng",
  searchCheck: {
    stable: (hits: number, total: number) =>
      `Kiểm tra tìm kiếm: ${hits}/${total} đạt`,
    warn: (hits: number, total: number) =>
      `Kiểm tra tìm kiếm: ${hits}/${total} cần kiểm tra`,
  },
  unindexed: (pages: number) =>
    `${pages} trang của tài liệu này chưa được lập chỉ mục`,
  loading: "Đang tải…",
  empty: "Chưa có văn bản nào trong kho.",
  emptyAction: "Tải văn bản lên",
  loadError: "Không tải được danh sách văn bản. Thử lại.",
  retry: "Thử lại",
  deleteDisabled: "Văn bản đang được xử lý, chưa thể xóa.",
  deleteBlockedHint: "Chưa xóa được khi đang xử lý",
  deleteTitle: "Xóa văn bản?",
  deleteBody:
    "Văn bản sẽ bị xóa khỏi kho và không còn được dùng để trả lời. Không thể hoàn tác.",
  cancel: "Hủy",
  confirmDelete: "Xóa văn bản",
  deleted: "Đã xóa văn bản.",
  deleteError: "Không xóa được văn bản. Thử lại.",
} as const;

export const UPLOAD = {
  title: "Tải văn bản lên",
  subline:
    "Bạn chịu trách nhiệm về thông tin khai báo. Văn bản chỉ được dùng để trả lời sau khi xử lý xong.",
  fileSection: "1. Chọn tệp",
  metaSection: "2. Thông tin văn bản (bắt buộc)",
  dropPrompt: "Kéo thả tệp PDF vào đây",
  dropOr: "hoặc",
  pickFile: "Chọn tệp",
  dropOver: "Thả tệp để chọn",
  constraint: (format: string, limit: string) =>
    `Chỉ nhận ${format} có lớp chữ · tối đa ${limit}`,
  fileReady: "Tệp hợp lệ. Điền thông tin văn bản rồi bấm “Lưu và xử lý”.",
  phasesLabel: "Các bước",
  phases: {
    uploaded: "Đã tải lên",
    processing: "Đang xử lý",
    ready: "Sẵn sàng tra cứu",
  },
  processingNote: "Đang xử lý. Hệ thống chưa báo phần trăm cho bước này.",
  clearFile: "Bỏ chọn tệp",
  extraFiles: (count: number) => `Mỗi lần chỉ xử lý tệp đầu tiên. Còn ${count} tệp chưa được thêm.`,
  optional: "không bắt buộc",
  effectiveNote: "Trạng thái hiệu lực được tính từ ngày, không nhập tay.",
  selectPlaceholder: "Chọn…",
  domainLoading: "Đang tải lĩnh vực…",
  domainError: "Chưa tải được danh sách lĩnh vực.",
  retry: "Thử lại",
  submit: "Lưu và xử lý",
  submitting: "Đang gửi…",
  expectedArticleHint: "Số điều trong văn bản gốc, ví dụ 15 hoặc 15a.",
  expectedArticlePlaceholder: "Ví dụ: 15",
  labels: {
    title_vi: "Tên văn bản",
    law_id: "Số hiệu",
    doc_type: "Loại văn bản",
    domain: "Lĩnh vực",
    issued_date: "Ngày ban hành",
    effective_date: "Ngày có hiệu lực",
    expiry_date: "Ngày hết hiệu lực",
    succession: "Thay thế cho",
    succeeds_law_id: "Số hiệu văn bản cũ",
    succeeds_expiry_date: "Ngày hết hiệu lực của văn bản cũ",
    question: "Câu hỏi",
    expected_article: "Điều mong đợi",
    test_question_1: "Câu kiểm thử 1",
    test_question_2: "Câu kiểm thử 2",
  },
  docTypeLabels: {
    luat: "Luật",
    nghi_dinh: "Nghị định",
    thong_tu: "Thông tư",
    other: "Khác",
  },
  progressLabel: "Tiến trình xử lý",
  stages: [
    "Tải và kiểm tra tệp",
    "Phân tích và chia đoạn",
    "Tạo chỉ mục",
    "Kiểm tra và hoàn tất",
  ],
  fileFallback: "Tệp",
  ready: "Sẵn sàng",
  done: "Đã xử lý xong văn bản.",
  unindexed: (pages: number) =>
    `${pages} trang của tài liệu này chưa được lập chỉ mục`,
  failed: "Xử lý văn bản thất bại",
  failureCode: "Mã lỗi",
  duplicateTitle: "Văn bản này đã có trong kho.",
  viewDocument: "Xem văn bản",
  confirmTitle: "Thay thế văn bản cũ?",
  confirmBody: (title: string) =>
    `Kho đã có văn bản “${title}”. Thay thế văn bản cũ bằng tệp này?`,
  cancel: "Hủy",
  confirmReplace: "Thay thế",
  uploading: "Đang tải tệp lên",
  uploadingLabel: "Tiến độ tải tệp lên",
  uploadAnother: "Tải văn bản khác",
  viewInStore: "Xem trong kho",
} as const;

export const UPLOAD_ERRORS = {
  required: {
    title_vi: "Nhập tên văn bản.",
    law_id: "Nhập số hiệu văn bản.",
    doc_type: "Chọn loại văn bản.",
    domain: "Chọn lĩnh vực.",
    issued_date: "Nhập ngày ban hành.",
    effective_date: "Nhập ngày có hiệu lực.",
  },
  invalidDate: "Ngày không hợp lệ. Chọn ngày trong lịch.",
  expiryOrder: "Ngày hết hiệu lực phải sau ngày có hiệu lực.",
  successionPair:
    "Khai báo đủ số hiệu và ngày hết hiệu lực của văn bản cũ.",
  successionOrder:
    "Ngày hết hiệu lực của văn bản cũ phải không trước ngày có hiệu lực.",
  questionPair: "Nhập câu hỏi và Điều mong đợi, hoặc để trống cả hai.",
} as const;

export const FILE_ERRORS = {
  rejected: (name: string) =>
    `${name} không dùng được. Chỉ nhận PDF có lớp chữ, tối đa 50 MB.`,
  wrongType: (name: string) =>
    `${name} không phải tệp PDF. Chọn tệp có đuôi .pdf.`,
  tooLarge: (name: string, size: string, limit: string) =>
    `${name} nặng ${size}, vượt giới hạn ${limit}. Chọn tệp nhỏ hơn.`,
  scanned: (name: string) =>
    `${name} không dùng được. File là bản scan, không có lớp chữ. Hãy dùng bản PDF có chữ, ví dụ tải từ Công báo.`,
} as const;

export const UPLOAD_ALERTS = {
  network: "Không có kết nối mạng. Câu hỏi của bạn vẫn được giữ.",
  storageFull:
    "Kho văn bản đã đầy. Hãy xóa bớt văn bản trước khi tải lên.",
  generic: "Chưa gửi được văn bản. Thử lại.",
  // Admin upload page: the citizen copy above talks about a question.
  uploadNetwork:
    "Mất kết nối mạng nên chưa gửi được văn bản. Thông tin đã nhập vẫn được giữ; kiểm tra kết nối rồi bấm Lưu và xử lý lại.",
  pollNetwork:
    "Mất kết nối mạng khi theo dõi tiến trình xử lý. Hệ thống sẽ tự thử lại.",
} as const;

// Citizen shell (surface A): header, empty state, composer and trust legend.
// EXPERIENCE.md's Voice and Tone string registry is the source of this copy.
export const CITIZEN_HEADER = {
  brand: "Căn Cứ",
  tagline: "Hỏi luật, biết rõ phần nào có căn cứ",
  helpGlyph: "?",
  helpLabel: "Giải thích các nhãn tin cậy",
  dataDate: (date: string) => `Dữ liệu pháp luật cập nhật đến ${date}`,
  // OD-2 placeholder kept in the registry until the owner fixes the demo date.
  // It is never rendered: the header only formats the API's corpus_as_of.
  dataDatePlaceholder: "01/10/2026",
  domainsError: "Chưa tải được danh sách lĩnh vực.",
  retry: "Thử lại",
  signIn: "Đăng nhập",
  accountMenu: "Tài khoản",
  adminLink: "Trang quản trị",
  signOut: "Đăng xuất",
} as const;

export const CITIZEN_HOME = {
  heading: "Bạn muốn tra cứu điều gì?",
  subline:
    "Hỏi bằng lời của bạn. Xem điều luật được trích dẫn và phần nào chưa đủ căn cứ.",
  samplesLabel: "Câu hỏi thường gặp",
  skipLink: "Bỏ qua điều hướng",
  // Tab title inside a conversation: the first question, then the brand.
  documentTitle: (title: string) => `${title} · ${CITIZEN_HEADER.brand}`,
} as const;

// EXPERIENCE.md 186-189, verbatim.
export const SAMPLE_QUESTIONS = [
  "Ly hôn thì con 5 tuổi ở với ai?",
  "Nhà mua trước khi cưới có phải chia khi ly hôn không?",
  "Cho bạn vay tiền không có giấy tờ thì có đòi được không?",
  "Bố mất không để lại di chúc thì tài sản chia thế nào?",
] as const;

// Fixed replies for small talk (lib/citizen/small-talk.ts). Answered in the
// browser without a legal search, so they state only stable facts about the
// product and never legal content.
const SMALL_TALK_DOMAINS_HINT =
  "Chọn lĩnh vực bên trên ô nhập câu hỏi để chỉ tìm trong lĩnh vực đó; không chắc thì để Tất cả.";

export const SMALL_TALK = {
  greeting:
    "Chào bạn. Bạn cứ kể tình huống đang gặp bằng lời của mình, ví dụ: “Cho bạn vay tiền không có giấy tờ thì có đòi được không?”",
  thanks: "Không có gì. Khi cần tra cứu thêm, bạn cứ hỏi tiếp.",
  identity:
    "Đây là Căn Cứ, công cụ tra cứu văn bản pháp luật Việt Nam, không phải luật sư. Công cụ tìm điều luật liên quan đến câu hỏi của bạn, trả lời kèm trích dẫn và gắn nhãn cho biết phần nào có căn cứ trong văn bản.",
  capabilities:
    "Căn Cứ có thể:\n• tìm điều luật liên quan đến tình huống của bạn;\n• tóm tắt quy định bằng lời dễ hiểu, mỗi ý kèm trích dẫn để bạn tự kiểm tra;\n• nói rõ phần nào chưa tìm thấy căn cứ thay vì đoán.\n\nCăn Cứ không thể:\n• tư vấn thay luật sư cho trường hợp cụ thể của bạn;\n• soạn hay rà soát hợp đồng, đơn từ;\n• trả lời ngoài các văn bản đang có trong kho.",
  domains: (labels: readonly string[]) =>
    labels.length > 0
      ? `Căn Cứ đang tra cứu được các lĩnh vực: ${labels.join(", ")}. ${SMALL_TALK_DOMAINS_HINT}`
      : `Danh sách lĩnh vực Căn Cứ tra cứu được nằm bên trên ô nhập câu hỏi. ${SMALL_TALK_DOMAINS_HINT}`,
  advice:
    "Câu trả lời của Căn Cứ là thông tin pháp luật để tham khảo, không phải tư vấn pháp lý. Mỗi ý đều kèm điều luật và nhãn Đủ căn cứ, Một phần hoặc Không đủ căn cứ để bạn tự kiểm tra. Với việc quan trọng như kiện tụng, ký hợp đồng hay chia tài sản, hãy hỏi luật sư hoặc cơ quan có thẩm quyền.",
  howto:
    "Hãy kể tình huống cụ thể: ai, việc gì, xảy ra khi nào. Ví dụ:\n• “Ly hôn thì con 5 tuổi ở với ai?”\n• “Bố mất không để lại di chúc thì tài sản chia thế nào?”\nCâu hỏi càng rõ thì điều luật tìm được càng sát.",
} as const;

export const CITIZEN_DOMAINS = {
  overline: "Lĩnh vực",
  groupLabel: "Lĩnh vực pháp luật",
  all: "Tất cả",
  // The composer-footer trigger shows the current choice.
  trigger: (label: string) => `Lĩnh vực · ${label}`,
} as const;

export const CITIZEN_COMPOSER = {
  label: "Câu hỏi của bạn",
  placeholder: "Nhập câu hỏi, ví dụ: Tôi muốn ly hôn thì cần làm gì?",
  // Guest send is deferred auth: the draft is held, then restored after login.
  guestHint:
    "Câu hỏi và lĩnh vực bạn chọn sẽ được giữ lại sau khi đăng nhập.",
  sendGuestLabel: "Đăng nhập để gửi câu hỏi",
  sendLabel: "Gửi câu hỏi",
  counter: (count: number) => `${count}/2000`,
  // FR-23a; shown under the composer on an empty conversation and always in
  // the label-help dialog.
  dataNotice:
    "Câu hỏi được xử lý qua một số dịch vụ bên thứ ba ngoài Việt Nam và được lưu lại để đánh giá chất lượng. Đừng nhập thông tin cá nhân của người khác.",
  // Visually hidden; the textarea's accessible description.
  hint: "Enter để gửi, Shift+Enter để xuống dòng",
  disclaimer: "Thông tin pháp luật, không phải tư vấn pháp lý.",
} as const;

// Surface A ask flow: the two waiting phases, the retrieved list, the single
// persistent announcement channel and the neutral failure turn (EXPERIENCE.md
// "Analysis error"). Backend `error.message_vi` is never shown in the failure
// turn; the optional cause line comes only from `causes`, keyed by error code.
const FAILURE_HEADING = "Chưa trả lời được, thử lại";

export const CITIZEN_ASK = {
  phases: {
    research: "Đang tra cứu",
    check: "Đang soạn câu trả lời",
  },
  retrievedHeading: "Điều luật đang được xem xét",
  // Same locked copy as api/rag/messages_vi.py's conversation_busy.
  busy: "Đang xử lý câu trả lời trước",
  announceReady: (label: string) => `Đã có câu trả lời. Nhãn: ${label}.`,
  failureHeading: FAILURE_HEADING,
  announceFailure: FAILURE_HEADING,
  retry: "Thử lại",
  causes: {
    grounding_unavailable: "Chưa kiểm tra được căn cứ của câu trả lời.",
    generation_failed: "Không tạo được câu trả lời.",
    corpus_mismatch: "Kho văn bản vừa thay đổi trong lúc trả lời.",
  },
  announceNew: "Đã bắt đầu cuộc trò chuyện mới.",
  announceOpened: "Đã mở lại cuộc trò chuyện.",
  sendFailed: "Chưa gửi được câu hỏi. Thử lại.",
  offline: UPLOAD_ALERTS.network,
  userBubbleLabel: "Câu hỏi của bạn",
} as const;

// Reopening a stored conversation (/?c=<id>) and starting a fresh one.
export const CITIZEN_HISTORY = {
  newConversation: "Cuộc trò chuyện mới",
  loading: "Đang mở cuộc trò chuyện",
  retry: "Thử lại",
  openAccount: "Xem lịch sử trò chuyện",
  notFoundTitle: "Không mở được cuộc trò chuyện này",
  notFound:
    "Cuộc trò chuyện không còn hoặc không thuộc tài khoản của bạn. Bạn có thể bắt đầu cuộc trò chuyện mới hoặc chọn lại từ lịch sử.",
  errorTitle: "Chưa mở được cuộc trò chuyện",
  error: "Kiểm tra kết nối rồi thử lại. Cuộc trò chuyện của bạn vẫn được lưu.",
  // Pages beyond the cap are not loaded; the thread says so instead of hiding it.
  truncated: "Chỉ hiển thị phần đầu của cuộc trò chuyện dài này.",
  // History rail / drawer (story 3.15). Empty, loading, error, privacy and the
  // delete confirm reuse ACCOUNT so /account and the rail say the same thing.
  railLabel: "Lịch sử trò chuyện",
  searchTitles: "Tìm theo tiêu đề",
  clearSearch: "Xóa từ khóa",
  empty: "Chưa có cuộc trò chuyện nào. Đặt câu hỏi đầu tiên để bắt đầu.",
  matchCount: (count: number) => count ? `Tìm thấy ${count} cuộc trò chuyện.` : "Chưa thấy tiêu đề phù hợp. Thử từ khóa ngắn hơn.",
  openRail: "Mở lịch sử trò chuyện",
  close: "Đóng",
  loadMore: "Xem thêm",
  itemMenu: (title: string) => `Tùy chọn cho cuộc trò chuyện ${title}`,
  deleteItem: "Xóa cuộc trò chuyện",
  relative: {
    today: "Hôm nay",
    yesterday: "Hôm qua",
    daysAgo: (days: number) => `${days} ngày trước`,
  },
  // Story 3.15b: an answer loaded from history (EXPERIENCE "Opening an old
  // conversation"). `dataDate` is the answer's own corpus_as_of, when stored.
  replayLine: (answered: string, dataDate: string) =>
    dataDate
      ? `Trả lời ngày ${answered} · dữ liệu đến ${dataDate}`
      : `Trả lời ngày ${answered}`,
  reask: "Hỏi lại với dữ liệu mới",
} as const;

export const TRUST_LEGEND = {
  heading: "Cách đọc nhãn ở đầu mỗi câu trả lời",
  close: "Đóng",
  moreHeading: "Lưu ý thêm",
  dataHeading: "Về câu hỏi bạn gửi",
  meaning:
    "Đủ căn cứ nghĩa là mọi ý trong câu trả lời đều có điều luật được trích làm căn cứ. Nhãn này không có nghĩa là câu trả lời đúng cho mọi trường hợp của bạn.",
  rows: [
    {
      tone: "ok",
      label: "Đủ căn cứ",
      text: "mọi ý đều có trong điều luật được trích.",
    },
    {
      tone: "warn",
      label: "Một phần",
      text: "có phần chưa tìm thấy căn cứ, được nêu rõ.",
    },
    {
      tone: "refuse",
      label: "Không đủ căn cứ",
      text: "hệ thống không đoán, chỉ gợi ý nên hỏi ở đâu.",
    },
  ],
} as const;

const ISO_DATE = /^(\d{4})-(\d{2})-(\d{2})/;

// dd/mm/yyyy from a backend date string; split the ISO parts rather than
// routing a date-only value through Date, which would shift it by timezone.
export function formatDataDate(value: string): string {
  const match = ISO_DATE.exec(value);
  if (!match) return "";
  return `${match[3]}/${match[2]}/${match[1]}`;
}

// Story 3.11a answer card chrome (registry batch 3). Backend text is rendered
// verbatim elsewhere; only these fixed strings live in the UI.
export const ANSWER_CARD = {
  followUpsLabel: "Câu hỏi gợi ý tiếp theo",
  // EXPERIENCE.md scope note, placed beside the label (grounded and partial).
  scopeNote:
    "Nhãn nghĩa là tìm thấy văn bản được trích dẫn, không bảo đảm kết luận pháp lý đúng cho trường hợp của bạn.",
  exceptionHeading: "Ngoại lệ cần lưu ý",
  gapHeading: "Chưa tìm thấy căn cứ",
  corpusSummary: "Hệ thống đã tra những văn bản nào?",
  statusLine: (articles: number, cited: number) =>
    `Đã tra ${articles} điều luật · Dựa trên ${cited} điều luật được trích`,
  statusLineRefused: (segments: number, docs: number) =>
    `Đã tra ${segments} đoạn trong ${docs} văn bản · Không tìm thấy quy định trong các văn bản đã tra cứu`,
  statusLineEmpty: "Không tìm thấy văn bản nào liên quan trong kho đã tra cứu.",
  disclaimerExtended:
    "Thông tin pháp luật, không phải tư vấn pháp lý. Tình huống cụ thể có thể có ngoại lệ khác — nên hỏi luật sư trước khi quyết định.",
  reminders: [
    "Kết quả pháp lý có thể phụ thuộc vào ngoại lệ và các tình tiết chưa được cung cấp, nên với quyết định quan trọng, bạn nên kiểm tra với luật sư hoặc cơ quan có thẩm quyền.",
    "Kho văn bản lưu văn bản pháp luật nguyên bản, không phải bản hợp nhất, nên các sửa đổi sau có thể chưa được phản ánh.",
    "Sản phẩm giải thích quy định của pháp luật; sản phẩm không đánh giá hợp đồng hay thỏa thuận của bạn.",
  ],
} as const;

// Story 3.13b: G6 account panel, history deletion and password change.
// Password field labels and errors reuse lib/auth/strings.ts.
export const ACCOUNT = {
  title: "Tài khoản",
  back: "Quay lại hỏi đáp",
  loginInfoHeading: "Thông tin đăng nhập",
  emailHeading: "Email",
  passwordHint: "Đổi mật khẩu đăng nhập của bạn. Cần nhập mật khẩu hiện tại.",
  showCurrentPassword: "Hiện mật khẩu hiện tại",
  hideCurrentPassword: "Ẩn mật khẩu hiện tại",
  showNewPassword: "Hiện mật khẩu mới",
  hideNewPassword: "Ẩn mật khẩu mới",
  showConfirmPassword: "Hiện mật khẩu mới nhập lại",
  hideConfirmPassword: "Ẩn mật khẩu mới nhập lại",
  emailHelper: "Email dùng để đăng nhập.",
  passwordHeading: "Mật khẩu",
  changePassword: "Đổi mật khẩu",
  currentPassword: "Mật khẩu hiện tại",
  newPassword: "Mật khẩu mới",
  confirmPassword: "Nhập lại mật khẩu mới",
  currentWrong: "Mật khẩu hiện tại không đúng",
  savePassword: "Lưu mật khẩu",
  passwordChanged: "Đã đổi mật khẩu.",
  passwordFailed: "Chưa đổi được mật khẩu. Thử lại.",
  historyHeading: "Lịch sử trò chuyện",
  privacy: "Lịch sử của bạn chỉ bạn xem được. Bạn có thể xóa bất cứ lúc nào.",
  logsNote:
    "Khi bạn xóa lịch sử, nhật ký chấm điểm và gỡ lỗi liên quan cũng được xóa hoặc ẩn danh.",
  deleteAll: "Xóa toàn bộ lịch sử trò chuyện",
  deleteAllTitle: "Xóa toàn bộ lịch sử trò chuyện?",
  deleteAllBody:
    "Tất cả cuộc trò chuyện và câu trả lời sẽ bị xóa. Không thể hoàn tác.",
  deleteAllConfirm: "Xóa toàn bộ",
  deleteAllDone: "Đã xóa toàn bộ lịch sử trò chuyện.",
  deleteAllFailed: "Chưa xóa được lịch sử. Thử lại.",
  // Fixed heading; the conversation title is shown as a clamped preview in the body.
  deleteOneTitle: (_title?: string) => "Xóa cuộc trò chuyện?",
  deleteOneBody: "Cuộc trò chuyện và các câu trả lời sẽ bị xóa. Không thể hoàn tác.",
  deleteOneConfirm: "Xóa cuộc trò chuyện",
  deleteOneDone: "Đã xóa cuộc trò chuyện.",
  deleteOneFailed: "Không xóa được cuộc trò chuyện. Thử lại.",
  deleteOneLabel: (title: string) => `Xóa cuộc trò chuyện ${title}`,
  empty: "Chưa có cuộc trò chuyện nào.",
  loadFailed: "Không tải được lịch sử. Thử lại.",
  loading: "Đang tải…",
  retry: "Thử lại",
  cancel: "Hủy",
  signOut: "Đăng xuất",
} as const;

// Root route boundaries: unmatched URLs (not-found.tsx) and render errors
// (error.tsx). Both live inside the root layout, so they can use the brand.
export const APP_NOT_FOUND = {
  title: "Không tìm thấy trang",
  body: "Đường dẫn này không tồn tại hoặc đã được chuyển đi.",
  action: "Về trang hỏi đáp",
} as const;

export const APP_ERROR = {
  title: "Có lỗi xảy ra",
  body: "Trang chưa tải được. Thử lại; nếu vẫn lỗi, quay về trang hỏi đáp.",
  retry: "Thử lại",
  home: "Về trang hỏi đáp",
} as const;

// Review queue for documents the crawler found on the national legal portal.
export const ADMIN_REVIEW = {
  title: "Văn bản mới",
  subline:
    "Văn bản thu thập từ Cổng Pháp luật quốc gia, chờ bạn duyệt trước khi đưa vào kho.",
  filtersLabel: "Bộ lọc văn bản mới",
  searchLabel: "Tìm văn bản",
  searchPlaceholder: "Tìm theo số hiệu hoặc tiêu đề",
  filterStatus: "Trạng thái",
  filterDomain: "Lĩnh vực gợi ý",
  filterDocType: "Loại văn bản",
  filterAgency: "Cơ quan ban hành",
  filterAll: "Tất cả",
  issuedFrom: "Ban hành từ ngày",
  issuedTo: "Đến ngày",
  alreadyInCorpus: "Chỉ văn bản đã có trong hệ thống",
  sortLabel: "Sắp xếp",
  clearFilters: "Xóa bộ lọc",
  facetOption: (label: string, count: number) => `${label} (${count})`,
  status: {
    pending: "Chờ duyệt",
    approved: "Đã duyệt",
    rejected: "Đã từ chối",
    ingested: "Đã đưa vào kho",
    failed: "Xử lý lỗi",
    all: "Tất cả trạng thái",
  },
  sort: {
    issue_date_desc: "Ngày ban hành, mới đến cũ",
    issue_date_asc: "Ngày ban hành, cũ đến mới",
    title_asc: "Tiêu đề, A đến Z",
    created_desc: "Thu thập gần đây",
  },
  total: (count: number) => `${count} văn bản`,
  regionLabel: "Bảng văn bản chờ duyệt",
  caption: "Văn bản thu thập từ Cổng Pháp luật quốc gia",
  columns: {
    select: "Chọn",
    lawId: "Số hiệu",
    title: "Tiêu đề",
    docType: "Loại",
    agency: "Cơ quan",
    issueDate: "Ngày ban hành",
    effect: "Hiệu lực",
    domain: "Lĩnh vực gợi ý",
    status: "Trạng thái",
  },
  selectRow: (lawId: string) => `Chọn văn bản ${lawId}`,
  selectAll: "Chọn tất cả văn bản trên trang này",
  openRow: (lawId: string) => `Xem chi tiết văn bản ${lawId}`,
  inCorpus: "Đã có",
  inCorpusHint: "Số hiệu này đã có trong kho",
  missing: "—",
  missingSr: "Chưa có thông tin",
  loading: "Đang tải danh sách văn bản…",
  loadError: "Chưa tải được danh sách văn bản. Kiểm tra kết nối rồi thử lại.",
  retry: "Thử lại",
  emptyPending: "Không còn văn bản nào chờ duyệt.",
  emptyFiltered: "Chưa thấy văn bản phù hợp với bộ lọc này.",
  pagination: {
    label: "Phân trang",
    range: (from: number, to: number, total: number) =>
      `${from} đến ${to} trong ${total} văn bản`,
    previous: "Trang trước",
    next: "Trang sau",
  },
  bulk: {
    selected: (count: number) => `Đã chọn ${count} văn bản`,
    clearSelection: "Bỏ chọn",
    maxBatch: "Mỗi lần xử lý tối đa 50 văn bản. Bỏ bớt lựa chọn để tiếp tục.",
    domainLabel: "Lĩnh vực khi duyệt",
    domainKeep: "Giữ lĩnh vực gợi ý",
    reasonLabel: "Lý do từ chối (không bắt buộc)",
    approve: "Duyệt",
    reject: "Từ chối",
    approveTitle: (count: number) => `Duyệt ${count} văn bản?`,
    approveBody:
      "Hệ thống sẽ đưa các văn bản này vào hàng đợi xử lý để thêm vào kho.",
    rejectTitle: (count: number) => `Từ chối ${count} văn bản?`,
    rejectBody:
      "Các văn bản này sẽ không được đưa vào kho. Văn bản chỉ quay lại hàng chờ khi Cổng Pháp luật cập nhật nội dung.",
    cancel: "Hủy",
    pending: "Đang xử lý…",
    requestFailed: "Chưa gửi được yêu cầu. Thử lại.",
    replaceLabel: "Thay thế văn bản đang có trong hệ thống",
    replaceHelp:
      "Bản hiện có sẽ được thay bằng bản mới sau khi xử lý xong. Bỏ chọn nếu chỉ muốn duyệt các văn bản chưa có trong hệ thống.",
  },
  result: {
    region: "Kết quả xử lý",
    approved: (count: number) => `Đã duyệt ${count} văn bản.`,
    rejected: (count: number) => `Đã từ chối ${count} văn bản.`,
    failed: (count: number) => `${count} văn bản chưa xử lý được:`,
    dismiss: "Đóng thông báo",
  },
  itemErrors: {
    not_found: "Không tìm thấy văn bản.",
    not_pending: "Văn bản không còn ở trạng thái chờ duyệt.",
    invalid_domain: "Lĩnh vực không hợp lệ.",
    invalid_dates: "Ngày hiệu lực của văn bản không hợp lệ.",
    missing_content: "Chưa có nội dung văn bản đã thu thập.",
    content_hash_mismatch: "Nội dung văn bản đã thay đổi so với lúc thu thập.",
    document_exists: "Văn bản này đã có trong kho.",
    duplicate_content: "Nội dung trùng với một văn bản đã có trong kho.",
    requires_replace:
      "Văn bản đã có trong hệ thống. Chọn “Thay thế” để duyệt bản mới.",
    file_too_large: "Tệp văn bản vượt quá dung lượng cho phép.",
    storage_unavailable: "Kho lưu trữ tạm thời chưa dùng được. Thử lại sau.",
    internal: "Có lỗi hệ thống. Thử lại sau.",
    unknown: "Chưa xử lý được văn bản này.",
  },
  panel: {
    close: "Đóng",
    description: "Thông tin văn bản thu thập từ Cổng Pháp luật quốc gia.",
    loading: "Đang tải chi tiết…",
    loadError: "Chưa tải được chi tiết văn bản. Thử lại.",
    metadata: "Thông tin văn bản",
    portalId: "Mã trên cổng",
    issueDate: "Ngày ban hành",
    effectiveDate: "Có hiệu lực từ",
    expiryDate: "Hết hiệu lực",
    nArticles: "Số điều",
    reviewedBy: "Người duyệt",
    outgoing: "Văn bản mà văn bản này dẫn tới",
    incoming: "Văn bản dẫn tới văn bản này",
    relationGroup: (code: string, count: number) =>
      `Nhóm ${code}: ${count} văn bản`,
    noRelations: "Chưa ghi nhận quan hệ với văn bản khác.",
    preview: "Xem trước nội dung",
    previewMore: (shown: number, total: number) =>
      `Hiển thị ${shown} trong ${total} dòng đầu.`,
    previewUnavailable: "Chưa có bản xem trước cho văn bản này.",
    source: "Xem toàn văn trên Cổng Pháp luật quốc gia",
    actions: "Duyệt hoặc từ chối văn bản này",
    actionsRetry: "Duyệt lại văn bản này",
  },
  failureCode: (code: string) => `Mã lỗi: ${code}`,
} as const;
