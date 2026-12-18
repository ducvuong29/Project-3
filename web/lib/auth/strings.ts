// Every user-facing string of the sign-up and verify-email screens (G1, G2).
export const REGISTER = {
  title: "Đăng ký",
  subline: "Tạo tài khoản để lưu lịch sử và hỏi tiếp.",
  required: " (bắt buộc)",
  email: "Email",
  password: "Mật khẩu",
  passwordHint: "Ít nhất 8 ký tự.",
  confirm: "Nhập lại mật khẩu",
  showPassword: "Hiện mật khẩu",
  hidePassword: "Ẩn mật khẩu",
  showConfirm: "Hiện mật khẩu nhập lại",
  hideConfirm: "Ẩn mật khẩu nhập lại",
  submit: "Tạo tài khoản",
  hasAccount: "Đã có tài khoản?",
  loginLink: "Đăng nhập",
} as const;

export const REGISTER_ERRORS = {
  password: "Mật khẩu cần ít nhất 8 ký tự",
  email: "Email không hợp lệ.",
  confirm: "Mật khẩu nhập lại không khớp.",
  generic: "Không tạo được tài khoản. Kiểm tra email hoặc đăng nhập.",
  network: "Không kết nối được. Kiểm tra mạng và thử lại.",
  rateLimit: "Bạn đã thử quá nhiều lần. Đợi vài phút rồi thử lại.",
} as const;

export const VERIFY = {
  title: "Kiểm tra email của bạn",
  metaTitle: "Kiểm tra email",
  sent: (email: string) => `Chúng tôi đã gửi link xác nhận đến ${email}.`,
  instruction: "Mở link trong email để hoàn tất đăng ký.",
  resend: "Gửi lại email",
  resendIn: (seconds: number) => `Gửi lại sau ${seconds}s`,
  statusStart: "Gửi lại sau 60s",
  status30: "Gửi lại sau 30s",
  status10: "Gửi lại sau 10s",
  statusReady: "Có thể gửi lại",
  resendError: "Chưa gửi lại được. Thử lại sau.",
  changeEmail: "Đổi email",
  toLogin: "Về trang đăng nhập",
} as const;

// Login (G3) and the signed-in placeholders.
export const LOGIN = {
  title: "Đăng nhập",
  email: "Email",
  password: "Mật khẩu",
  submit: "Đăng nhập",
  forgotPassword: "Quên mật khẩu?",
  noAccount: "Chưa có tài khoản?",
  registerLink: "Đăng ký",
  passwordRequired: "Nhập mật khẩu.",
  confirmed: "Email đã được xác nhận.",
  passwordReset: "Đã đặt mật khẩu mới. Đăng nhập để tiếp tục.",
} as const;

// The question held in sessionStorage while the visitor signs in (auth.draft),
// previewed on G3: it is restored on the citizen home, never sent by the form.
export const DRAFT_PREVIEW = {
  heading: "Câu hỏi đang giữ",
  allDomains: "Tất cả",
  domain: (label: string) => `Lĩnh vực: ${label}`,
  restoreNote: "Câu hỏi sẽ được điền lại sau khi đăng nhập và không tự gửi.",
  discard: "Bỏ câu hỏi đã giữ",
  discarded: "Đã bỏ câu hỏi đã giữ.",
} as const;

// Brand link above every auth card: the accessible name says where it goes.
export const AUTH_CARD = {
  returnToQa: (brand: string) => `${brand}, về trang hỏi đáp`,
} as const;

// Illustration beside the auth forms (desktop only). The demo is an example,
// not live data; only the caption is read by assistive technology.
export const AUTH_SHOWCASE = {
  caption: "Minh họa: câu trả lời kèm điều luật được trích và nhãn mức căn cứ. Nội dung chỉ là ví dụ.",
  question: "Người lao động được nghỉ phép năm bao nhiêu ngày?",
  answer:
    "Người lao động làm việc đủ 12 tháng cho một người sử dụng lao động thì được nghỉ hằng năm, hưởng nguyên lương. Người làm công việc trong điều kiện bình thường được nghỉ 12 ngày làm việc mỗi năm.",
  trust: "Đủ căn cứ",
  chip: "Điều 113",
  sourceName: "Bộ luật Lao động 2019",
  sourceArticle: "Điều 113. Nghỉ hằng năm",
  excerpt:
    "1. Người lao động làm việc đủ 12 tháng cho một người sử dụng lao động thì được nghỉ hằng năm, hưởng nguyên lương theo hợp đồng lao động như sau: a) 12 ngày làm việc đối với người làm công việc trong điều kiện bình thường;",
} as const;

// Expired or used reset link (G3 and G5): the alert text and its action to G4.
export const RESET_LINK = {
  message: "Link đặt lại mật khẩu đã hết hạn hoặc đã được dùng. Gửi link mới để tiếp tục.",
  action: "Gửi link mới",
} as const;

export const LOGIN_ALERTS = {
  credentials: "Email hoặc mật khẩu không đúng",
  unconfirmed: "Email chưa được xác nhận. Gửi lại link để nhận email mới.",
  confirmLink: "Link xác nhận đã hết hạn hoặc đã được dùng. Gửi lại link để nhận email mới.",
  expired: "Phiên đăng nhập đã hết hạn. Đăng nhập lại để tiếp tục.",
  resetLink: RESET_LINK.message,
  network: REGISTER_ERRORS.network,
  rateLimit: "Bạn đã thử quá nhiều lần. Đợi vài phút rồi đăng nhập lại hoặc đặt lại mật khẩu.",
} as const;

// Forgot password (G4).
export const FORGOT = {
  title: "Quên mật khẩu",
  subline: "Nhập email đã đăng ký. Chúng tôi sẽ gửi link đặt lại mật khẩu.",
  email: "Email",
  submit: "Gửi link đặt lại",
  toLogin: "Về trang đăng nhập",
  sent: "Nếu email tồn tại, chúng tôi đã gửi link đặt lại mật khẩu.",
  emailRequired: "Nhập email.",
  network: "Chưa gửi được link. Thử lại.",
} as const;

// Reset password (G5).
export const RESET = {
  title: "Đặt mật khẩu mới",
  password: "Mật khẩu mới",
  passwordHint: "Ít nhất 8 ký tự.",
  showPassword: "Hiện mật khẩu mới",
  hidePassword: "Ẩn mật khẩu mới",
  submit: "Đặt mật khẩu mới",
  toLogin: "Về trang đăng nhập",
} as const;

export const RESET_ERRORS = {
  short: REGISTER_ERRORS.password,
  samePassword: "Mật khẩu mới phải khác mật khẩu cũ.",
  weakPassword: "Mật khẩu chưa đủ mạnh. Thử mật khẩu khác.",
  network: REGISTER_ERRORS.network,
  generic: "Chưa đặt được mật khẩu mới. Thử lại.",
} as const;

export const ADMIN = {
  signOut: "Đăng xuất",
} as const;

export const ROUTES = {
  home: "/",
  account: "/account",
  admin: "/admin",
  register: "/auth/register",
  verifyEmail: "/auth/verify-email",
  login: "/auth/login",
  forgotPassword: "/auth/forgot-password",
  resetPassword: "/auth/reset-password",
} as const;
