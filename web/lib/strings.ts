// Single UI copy registry (AD-3): admin and upload copy lives here, never in
// app/admin/** or components/admin/**. The API's message_vi catalog is separate.
import { ROUTES } from "@/lib/auth/strings";

export const ADMIN_ROUTES = {
  home: ROUTES.admin,
  upload: `${ROUTES.admin}/upload`,
  login: ROUTES.login,
  forbidden: `${ROUTES.home}?notice=forbidden`,
} as const;

export const ADMIN_SHELL = {
  title: "Quản trị",
  brand: "Căn Cứ · Quản trị",
  navLabel: "Quản trị",
  documents: "Văn bản trong kho",
  upload: "Tải văn bản lên",
} as const;

export const ADMIN_PAGES = {
  forbidden: "Bạn không có quyền truy cập trang này.",
  noticeForbidden: "forbidden",
} as const;

export const ADMIN_DOCUMENTS = {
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
    effectiveStatus: "Trạng thái hiệu lực",
    processing: "Xử lý",
    uploader: "Người tải lên",
    actions: "Thao tác",
  },
  effective: {
    inForce: "Còn hiệu lực",
    expired: "Hết hiệu lực",
    notYet: "Chưa có hiệu lực",
  },
  processing: "Đang xử lý…",
  ready: "Sẵn sàng",
  searchCheck: {
    stable: (hits: number, total: number) =>
      `Kiểm tra tìm kiếm: ${hits}/${total} đạt ✓ ổn định`,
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
  deleteName: (title: string) => `Xóa văn bản ${title}`,
  deleteDisabled: "Văn bản đang được xử lý, chưa thể xóa.",
  deleteTitle: (title: string) => `Xóa văn bản “${title}”?`,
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
  dropPrompt: "Kéo thả PDF vào đây hoặc chọn tệp",
  dropConstraint: "Chỉ nhận PDF có lớp chữ · tối đa 50 MB",
  clearFile: "Bỏ chọn tệp",
  optional: "không bắt buộc",
  effectiveNote: "Trạng thái hiệu lực được tính từ ngày, không nhập tay.",
  selectPlaceholder: "Chọn…",
  domainLoading: "Đang tải lĩnh vực…",
  domainError: "Chưa tải được danh sách lĩnh vực.",
  retry: "Thử lại",
  submit: "Lưu và xử lý",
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
  invalidDate: "Ngày không hợp lệ; dùng định dạng YYYY-MM-DD.",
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
  scanned: (name: string) =>
    `${name} không dùng được. File là bản scan, không có lớp chữ. Hãy dùng bản PDF có chữ, ví dụ tải từ Công báo.`,
} as const;

export const UPLOAD_ALERTS = {
  network: "Không có kết nối mạng. Câu hỏi của bạn vẫn được giữ.",
  storageFull:
    "Kho văn bản đã đầy. Hãy xóa bớt văn bản trước khi tải lên.",
  generic: "Chưa gửi được văn bản. Thử lại.",
} as const;
