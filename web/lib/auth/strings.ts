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
  submit: "Tạo tài khoản",
  loginLink: "Đã có tài khoản? Đăng nhập",
  disclaimer: "Thông tin pháp luật, không phải tư vấn pháp lý.",
} as const;

export const REGISTER_ERRORS = {
  password: "Mật khẩu cần ít nhất 8 ký tự",
  email: "Email không hợp lệ.",
  confirm: "Mật khẩu nhập lại không khớp.",
  generic: "Không tạo được tài khoản. Kiểm tra email hoặc đăng nhập.",
  network: "Không kết nối được. Kiểm tra mạng và thử lại.",
} as const;

export const VERIFY = {
  title: "Kiểm tra email của bạn",
  sent: (email: string) => `Chúng tôi đã gửi link xác nhận đến ${email}.`,
  instruction: "Mở link trong email để hoàn tất đăng ký.",
  resend: "Gửi lại link",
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
  registerLink: "Chưa có tài khoản? Đăng ký",
  passwordRequired: "Nhập mật khẩu.",
  confirmed: "Email đã được xác nhận.",
  returnTo: "Đăng nhập để tiếp tục câu hỏi của bạn.",
} as const;

export const LOGIN_ALERTS = {
  credentials: "Email hoặc mật khẩu không đúng",
  unconfirmed: "Email chưa được xác nhận, gửi lại link?",
  confirmLink: "Link xác nhận đã hết hạn hoặc đã được dùng. Gửi lại link?",
  expired: "Phiên đăng nhập đã hết hạn. Đăng nhập lại để tiếp tục.",
  network: REGISTER_ERRORS.network,
} as const;

export const ADMIN = {
  title: "Quản trị",
  role: (role: string) => `Vai trò: ${role}`,
  signOut: "Đăng xuất",
} as const;

export const ROUTES = {
  home: "/",
  admin: "/admin",
  register: "/auth/register",
  verifyEmail: "/auth/verify-email",
  login: "/auth/login",
  forgotPassword: "/auth/forgot-password",
} as const;
