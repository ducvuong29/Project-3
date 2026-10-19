"use client";

/**
 * AskScreen — Surface A (Hỏi đáp) reference skeleton.
 *
 * Contracts implemented:
 * - wireframes-text.md §Surface A: header (brand, data freshness, history,
 *   account), domain filters, empty state with samples + trust legend, waiting
 *   state, composer with fixed disclaimer, desktop three-column shell.
 * - EXPERIENCE.md §Surface A: guest composer is a real "Đăng nhập để đặt câu
 *   hỏi" target; signed-in composer supports Ctrl/Cmd+Enter, keeps focus and
 *   stays editable while processing; domain chips are disabled in flight.
 * - EXPERIENCE.md §Accessibility Floor: live-region discipline, 44px targets,
 *   12px caption floor, focus rings, prefers-reduced-motion, 390 → 1280 layout.
 * - DESIGN.md: tokens only; Be Vietnam Pro UI / Noto Serif verbatim law.
 *
 * Breakpoints: lg (1024) = persistent 280px history rail. xl (1280) = persistent
 * 380px source column. Between 1024 and 1279 the source opens as a Sheet/dialog
 * (spine); this skeleton renders the ≥1280 persistent column only.
 */

import * as React from "react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { ScrollArea } from "@/components/ui/scroll-area";
import {
  Sheet,
  SheetContent,
  SheetDescription,
  SheetHeader,
  SheetTitle,
  SheetTrigger,
} from "@/components/ui/sheet";
import { Textarea } from "@/components/ui/textarea";
import { ToggleGroup, ToggleGroupItem } from "@/components/ui/toggle-group";
import { cn } from "@/lib/utils";

/* --------------------------------------------------------------------------
 * Locked copy (do not paraphrase)
 * ------------------------------------------------------------------------ */

const BRAND = "Căn Cứ";
const TAGLINE = "Hỏi luật, biết rõ phần nào có căn cứ";
const DATA_FRESHNESS = "Dữ liệu pháp luật cập nhật đến 01/10/2026";
const PRIVACY_LINE =
  "Lịch sử của bạn chỉ bạn xem được. Bạn có thể xóa bất cứ lúc nào.";
const DISCLAIMER = "Thông tin pháp luật, không phải tư vấn pháp lý.";
const DATA_NOTICE =
  "Câu hỏi được xử lý qua một số dịch vụ bên thứ ba ngoài Việt Nam và được lưu lại để đánh giá chất lượng. Đừng nhập thông tin cá nhân của người khác.";

const DOMAINS = [
  "Tất cả",
  "Dân sự – Gia đình",
  "Lao động",
  "Hình sự",
  "Cư trú",
] as const;

export type Domain = (typeof DOMAINS)[number];

// EXPERIENCE.md §sample-question-button: the four strings are fixed. Never
// truncate them. A sample tap prefills the composer, it never auto-sends.
const SAMPLE_QUESTIONS = [
  "Ly hôn thì con 5 tuổi ở với ai?",
  "Nhà mua trước khi cưới có phải chia khi ly hôn không?",
  "Cho bạn vay tiền không có giấy tờ thì có đòi được không?",
  "Bố mất không để lại di chúc thì tài sản chia thế nào?",
] as const;

/* --------------------------------------------------------------------------
 * Props and example data (the example source is the Article 81 excerpt from
 * the owner's vertical-slice import; production content comes from FastAPI)
 * ------------------------------------------------------------------------ */

export type WaitingPhase = "retrieving" | "checking";

export interface RetrievedArticle {
  id: string;
  label: string;
}

export interface HistoryItem {
  id: string;
  title: string;
  date: string;
  label: string;
  tone: "ok" | "warn" | "refuse";
}

export interface SourceClause {
  id: string;
  text: string;
  cited?: boolean;
}

export interface SourceArticle {
  title: string;
  number: string;
  effectiveFrom: string;
  statusLabel: string;
  statusTone?: "ok" | "refuse" | "muted";
  articleHeading: string;
  clauses: SourceClause[];
  pdfUrl: string;
}

export interface AskScreenProps {
  isAuthenticated?: boolean;
  isProcessing?: boolean;
  phase?: WaitingPhase;
  question?: string;
  /** Written by the thread controller after an answer arrives, e.g.
   *  "Đã có câu trả lời. Nhãn: Đủ căn cứ." Announced once, politely. */
  answerAnnouncement?: string;
  retrievedArticles?: RetrievedArticle[];
  history?: HistoryItem[];
  activeConversationId?: string | null;
  /** undefined → example article; null → "Chọn một trích dẫn để xem nguồn." */
  source?: SourceArticle | null;
  onSend?: (question: string, domain: Domain) => void;
  onLogin?: () => void;
  onNewConversation?: () => void;
  onSelectConversation?: (id: string) => void;
}

const EXAMPLE_HISTORY: HistoryItem[] = [
  {
    id: "c1",
    title: "Ly hôn, quyền nuôi con 5 và 9 tuổi",
    date: "12/08",
    label: "Đủ căn cứ",
    tone: "ok",
  },
  {
    id: "c2",
    title: "Mức cấp dưỡng và án phí ly hôn",
    date: "09/08",
    label: "Một phần",
    tone: "warn",
  },
  {
    id: "c3",
    title: "Kết hôn với người nước ngoài tại Sở Tư pháp",
    date: "01/08",
    label: "Không đủ căn cứ",
    tone: "refuse",
  },
  {
    id: "c4",
    title: "Chấm dứt hợp đồng lao động trước thời hạn",
    date: "28/07",
    label: "Đủ căn cứ",
    tone: "ok",
  },
];

const EXAMPLE_QUESTION =
  "Ly hôn thì 2 đứa con 5 tuổi và 9 tuổi của tôi ở với ai?";

const EXAMPLE_RETRIEVED: RetrievedArticle[] = [
  { id: "r1", label: "Điều 81 · Luật HNGĐ 2014" },
  { id: "r2", label: "Điều 82 · Luật HNGĐ 2014" },
  { id: "r3", label: "Điều 116 · Luật HNGĐ 2014" },
];

const EXAMPLE_SOURCE: SourceArticle = {
  title: "Điều 81 · Luật Hôn nhân và gia đình 2014",
  number: "Số hiệu 52/2014/QH13",
  effectiveFrom: "Hiệu lực từ 01/01/2015",
  statusLabel: "Còn hiệu lực",
  statusTone: "ok",
  articleHeading:
    "Điều 81. Việc trông nom, chăm sóc, nuôi dưỡng, giáo dục con sau khi ly hôn",
  clauses: [
    {
      id: "k1",
      text: "1. Sau khi ly hôn, cha mẹ vẫn có quyền, nghĩa vụ trông nom, chăm sóc, nuôi dưỡng, giáo dục con chưa thành niên, con đã thành niên mất năng lực hành vi dân sự hoặc không có khả năng lao động và không có tài sản để tự nuôi mình theo quy định của Luật này, Bộ luật dân sự và các luật khác có liên quan.",
    },
    {
      id: "k2",
      cited: true,
      text: "2. Vợ, chồng thỏa thuận về người trực tiếp nuôi con, nghĩa vụ, quyền của mỗi bên sau khi ly hôn đối với con; trường hợp không thỏa thuận được thì Tòa án quyết định giao con cho một bên trực tiếp nuôi căn cứ vào quyền lợi về mọi mặt của con; nếu con từ đủ 07 tuổi trở lên thì phải xem xét nguyện vọng của con.",
    },
    {
      id: "k3",
      text: "3. Con dưới 36 tháng tuổi được giao cho mẹ trực tiếp nuôi, trừ trường hợp người mẹ không đủ điều kiện để trực tiếp trông nom, chăm sóc, nuôi dưỡng, giáo dục con hoặc cha mẹ có thỏa thuận khác phù hợp với lợi ích của con.",
    },
  ],
  pdfUrl: "#",
};

/* --------------------------------------------------------------------------
 * Inline icons (no extra icon dependency; swap for lucide-react if preferred)
 * ------------------------------------------------------------------------ */

type IconProps = React.SVGProps<SVGSVGElement>;

function iconProps(className?: string): IconProps {
  return {
    viewBox: "0 0 24 24",
    fill: "none",
    stroke: "currentColor",
    strokeWidth: 2,
    strokeLinecap: "round",
    strokeLinejoin: "round",
    "aria-hidden": true,
    focusable: "false",
    className,
  };
}

function ScalesIcon(props: IconProps) {
  return (
    <svg {...iconProps(undefined)} {...props}>
      <path d="M12 3v18" />
      <path d="M5 7h14" />
      <path d="M7 7l-3 6h6L7 7z" />
      <path d="M17 7l-3 6h6l-3-6z" />
      <path d="M8 21h8" />
    </svg>
  );
}

function MenuIcon(props: IconProps) {
  return (
    <svg {...iconProps(undefined)} {...props}>
      <path d="M4 6h16" />
      <path d="M4 12h16" />
      <path d="M4 18h16" />
    </svg>
  );
}

function ClockIcon(props: IconProps) {
  return (
    <svg {...iconProps(undefined)} {...props}>
      <circle cx="12" cy="12" r="9" />
      <path d="M12 7v5l3 2" />
    </svg>
  );
}

function InfoIcon(props: IconProps) {
  return (
    <svg {...iconProps(undefined)} {...props}>
      <circle cx="12" cy="12" r="9" />
      <path d="M12 11v5" />
      <path d="M12 8h.01" />
    </svg>
  );
}

function ArrowUpIcon(props: IconProps) {
  return (
    <svg {...iconProps(undefined)} {...props}>
      <path d="M12 19V5" />
      <path d="m5 12 7-7 7 7" />
    </svg>
  );
}

function CheckIcon(props: IconProps) {
  return (
    <svg {...iconProps(undefined)} {...props}>
      <path d="m5 12 4 4L19 6" />
    </svg>
  );
}

function MoreIcon(props: IconProps) {
  return (
    <svg {...iconProps(undefined)} {...props}>
      <circle cx="5" cy="12" r="1" />
      <circle cx="12" cy="12" r="1" />
      <circle cx="19" cy="12" r="1" />
    </svg>
  );
}

/* --------------------------------------------------------------------------
 * Header: brand, freshness, account, domain filter
 * ------------------------------------------------------------------------ */

function DomainFilter({
  value,
  onChange,
  disabled,
}: {
  value: Domain;
  onChange: (value: Domain) => void;
  disabled: boolean;
}) {
  const groupRef = React.useRef<HTMLDivElement>(null);

  // Roving arrow keys between chips; Tab enters/leaves the group once.
  const handleKeyDown = (event: React.KeyboardEvent<HTMLDivElement>) => {
    const isArrow =
      event.key === "ArrowRight" ||
      event.key === "ArrowLeft" ||
      event.key === "ArrowDown" ||
      event.key === "ArrowUp";
    const isEdge = event.key === "Home" || event.key === "End";
    if (!isArrow && !isEdge) return;

    // Radix ToggleGroup already provides roving arrow focus. If it handled the
    // key first, do not move a second time.
    if (event.defaultPrevented) return;

    event.preventDefault();
    const items = Array.from(
      groupRef.current?.querySelectorAll<HTMLButtonElement>("[data-domain]") ?? [],
    );
    const currentIndex = items.findIndex((item) => item === document.activeElement);
    if (currentIndex < 0) return;

    let nextIndex: number;
    if (event.key === "Home") nextIndex = 0;
    else if (event.key === "End") nextIndex = items.length - 1;
    else {
      const step =
        event.key === "ArrowRight" || event.key === "ArrowDown" ? 1 : -1;
      nextIndex = (currentIndex + step + items.length) % items.length;
    }
    items[nextIndex]?.focus();
  };

  return (
    <div className="flex min-w-0 flex-col gap-2">
      <span className="text-xs font-semibold leading-snug tracking-[0.04em] text-subtle-foreground">
        Lĩnh vực
      </span>
      <ToggleGroup
        ref={groupRef}
        type="multiple"
        role="group"
        aria-label="Lĩnh vực pháp luật"
        value={[value]}
        disabled={disabled}
        onValueChange={(next) => {
          // Single-select behaviour on top of the multiple-value primitive, so
          // the root is role="group" and the items expose aria-pressed.
          const changed = next.find((candidate) => candidate !== value);
          if (changed) onChange(changed as Domain);
        }}
        onKeyDown={handleKeyDown}
        className="flex flex-wrap gap-2"
      >
        {DOMAINS.map((domain) => (
          <ToggleGroupItem
            key={domain}
            value={domain}
            data-domain
            aria-pressed={value === domain}
            className="min-h-11 whitespace-nowrap rounded-full border border-border-strong bg-surface px-4 text-sm font-semibold text-foreground hover:bg-surface-muted disabled:opacity-50 data-[state=on]:border-primary data-[state=on]:bg-primary data-[state=on]:text-primary-foreground"
          >
            {domain}
          </ToggleGroupItem>
        ))}
      </ToggleGroup>
    </div>
  );
}

function AccountMenu() {
  return (
    <DropdownMenu>
      <DropdownMenuTrigger asChild>
        <Button
          type="button"
          variant="ghost"
          size="icon"
          aria-label="Tài khoản"
          className="min-h-11 min-w-11 rounded-full border border-border-strong bg-primary-tint text-sm font-bold text-primary hover:bg-primary-tint-strong"
        >
          L
        </Button>
      </DropdownMenuTrigger>
      <DropdownMenuContent align="end">
        <DropdownMenuItem>Tài khoản</DropdownMenuItem>
        <DropdownMenuItem>Đăng xuất</DropdownMenuItem>
      </DropdownMenuContent>
    </DropdownMenu>
  );
}

function PageHeader({
  domain,
  onDomainChange,
  isProcessing,
  isAuthenticated,
  onLogin,
  history,
  activeId,
  onNewConversation,
  onSelectConversation,
}: {
  domain: Domain;
  onDomainChange: (value: Domain) => void;
  isProcessing: boolean;
  isAuthenticated: boolean;
  onLogin?: () => void;
  history: HistoryItem[];
  activeId: string | null;
  onNewConversation?: () => void;
  onSelectConversation?: (id: string) => void;
}) {
  return (
    <header className="border-b border-border bg-surface px-4 lg:px-6">
      <div className="mx-auto flex w-full max-w-[1360px] flex-col gap-3 py-3.5">
        <div className="flex items-center justify-between gap-3">
          <div className="flex min-w-0 items-center gap-1">
            <Sheet>
              <SheetTrigger asChild>
                <Button
                  type="button"
                  variant="ghost"
                  size="icon"
                  aria-label="Lịch sử hội thoại"
                  className="min-h-11 min-w-11 rounded-full lg:hidden"
                >
                  <MenuIcon className="size-5" />
                </Button>
              </SheetTrigger>
              <SheetContent side="left" className="w-[320px] max-w-[86vw] p-0">
                {/* shadcn's default close control is 16px. Enlarge it to at
                    least 44×44 in the project's Sheet primitive. */}
                <SheetHeader className="sr-only">
                  <SheetTitle>Lịch sử hội thoại</SheetTitle>
                  <SheetDescription>
                    Danh sách các cuộc trò chuyện của bạn.
                  </SheetDescription>
                </SheetHeader>
                <HistoryRail
                  items={history}
                  activeId={activeId}
                  isProcessing={isProcessing}
                  onNewConversation={onNewConversation}
                  onSelectConversation={onSelectConversation}
                  className="h-full w-full"
                />
              </SheetContent>
            </Sheet>

            <a
              href="/"
              className="flex min-h-11 min-w-0 items-center gap-2 text-foreground no-underline"
            >
              <ScalesIcon className="size-7 shrink-0 text-primary" />
              <span className="whitespace-nowrap text-lg font-bold tracking-tight">
                {BRAND}
              </span>
            </a>
            <span className="hidden truncate pl-1 text-xs text-subtle-foreground lg:inline">
              {TAGLINE}
            </span>
          </div>

          <div className="flex flex-none items-center gap-1">
            <p className="hidden items-center gap-1.5 text-xs leading-relaxed text-muted-foreground md:flex">
              <ClockIcon className="size-3.5 shrink-0" />
              <span>{DATA_FRESHNESS}</span>
            </p>
            <Button
              type="button"
              variant="ghost"
              size="icon"
              aria-label="Giải thích các nhãn tin cậy"
              className="min-h-11 min-w-11 rounded-full text-base font-semibold"
            >
              ?
            </Button>
            {isAuthenticated ? (
              <AccountMenu />
            ) : (
              <button
                type="button"
                onClick={onLogin}
                className="inline-flex min-h-11 items-center rounded-lg px-2 text-sm font-semibold text-primary underline underline-offset-2 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary focus-visible:ring-offset-2"
              >
                Đăng nhập
              </button>
            )}
          </div>
        </div>

        <p className="flex items-center gap-1.5 text-xs leading-relaxed text-muted-foreground md:hidden">
          <ClockIcon className="size-3.5 shrink-0" />
          <span>{DATA_FRESHNESS}</span>
        </p>

        <DomainFilter
          value={domain}
          onChange={onDomainChange}
          disabled={isProcessing}
        />
      </div>
    </header>
  );
}

/* --------------------------------------------------------------------------
 * History rail (persistent ≥1024, also inside the mobile Sheet)
 * ------------------------------------------------------------------------ */

const HISTORY_TONE: Record<HistoryItem["tone"], string> = {
  ok: "text-ok",
  warn: "text-warn",
  refuse: "text-refuse",
};

function HistoryRail({
  items,
  activeId,
  isProcessing,
  onNewConversation,
  onSelectConversation,
  className,
}: {
  items: HistoryItem[];
  activeId: string | null;
  isProcessing: boolean;
  onNewConversation?: () => void;
  onSelectConversation?: (id: string) => void;
  className?: string;
}) {
  return (
    <nav
      aria-label="Lịch sử hội thoại"
      className={cn("flex flex-col bg-surface", className)}
    >
      <div className="flex flex-col gap-3 p-4 pb-3">
        <h2 className="text-base font-semibold leading-snug">Lịch sử hội thoại</h2>
        <Button
          type="button"
          variant="outline"
          onClick={onNewConversation}
          disabled={isProcessing}
          className="min-h-11 rounded-lg border-border-strong text-sm font-semibold text-primary"
        >
          Cuộc trò chuyện mới
        </Button>
      </div>

      <ScrollArea className="min-h-0 flex-1">
        {items.length === 0 ? (
          <p className="mx-4 mt-2 rounded-lg border border-dashed border-divider bg-surface p-4 text-sm leading-relaxed text-muted-foreground">
            Chưa có cuộc trò chuyện nào.
          </p>
        ) : (
          <ul className="flex list-none flex-col gap-0.5 px-2 pb-3">
            {items.map((item) => {
              const active = item.id === activeId;

              return (
                <li key={item.id} className="relative">
                  {active ? (
                    <span
                      aria-hidden="true"
                      className="absolute inset-y-2.5 left-0 w-[3px] rounded-full bg-primary"
                    />
                  ) : null}
                  <button
                    type="button"
                    onClick={() => onSelectConversation?.(item.id)}
                    aria-current={active ? "page" : undefined}
                    className={cn(
                      "flex min-h-14 w-full flex-col items-start gap-1 rounded-lg py-2.5 pl-3 pr-12 text-left hover:bg-surface-muted focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary focus-visible:ring-offset-2",
                      active && "bg-primary-tint",
                    )}
                  >
                    <span className="line-clamp-2 text-sm font-semibold leading-snug">
                      {item.title}
                    </span>
                    <span className="flex w-full items-center justify-between gap-2 text-xs leading-snug text-muted-foreground">
                      <span>{item.date}</span>
                      <span className={cn("font-semibold", HISTORY_TONE[item.tone])}>
                        {item.label}
                      </span>
                    </span>
                  </button>

                  <DropdownMenu>
                    <DropdownMenuTrigger asChild>
                      <button
                        type="button"
                        aria-label="Tùy chọn cuộc trò chuyện"
                        className="absolute right-1 top-1.5 flex size-11 items-center justify-center rounded-full text-muted-foreground hover:bg-surface-muted focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary focus-visible:ring-offset-2"
                      >
                        <MoreIcon className="size-5" />
                      </button>
                    </DropdownMenuTrigger>
                    <DropdownMenuContent align="end">
                      {/* In production this opens the AlertDialog confirmation. */}
                      <DropdownMenuItem>Xóa cuộc trò chuyện</DropdownMenuItem>
                    </DropdownMenuContent>
                  </DropdownMenu>
                </li>
              );
            })}
          </ul>
        )}
      </ScrollArea>

      <p className="border-t border-border px-4 py-3 text-xs leading-relaxed text-muted-foreground">
        {PRIVACY_LINE}
      </p>
    </nav>
  );
}

/* --------------------------------------------------------------------------
 * Empty state
 * ------------------------------------------------------------------------ */

function LegendGlyph({
  tone,
  className,
}: {
  tone: "ok" | "warn" | "refuse";
  className?: string;
}) {
  if (tone === "ok") {
    return (
      <svg {...iconProps(className)}>
        <circle cx="12" cy="12" r="9" />
        <path d="m8 12.5 2.5 2.5 5-5.5" />
      </svg>
    );
  }
  if (tone === "warn") {
    return (
      <svg {...iconProps(className)}>
        <circle cx="12" cy="12" r="9" />
        <path d="M12 3a9 9 0 0 1 0 18z" fill="currentColor" stroke="none" />
      </svg>
    );
  }
  return (
    <svg {...iconProps(className)}>
      <circle cx="12" cy="12" r="9" />
      <path d="m6 6 12 12" />
    </svg>
  );
}

const LEGEND_TONE = {
  ok: "text-ok",
  warn: "text-warn",
  refuse: "text-refuse",
} as const;

function TrustLegend() {
  const rows = [
    {
      tone: "ok" as const,
      label: "Đủ căn cứ",
      text: "mọi ý đều có trong điều luật được trích.",
    },
    {
      tone: "warn" as const,
      label: "Một phần",
      text: "có phần chưa tìm thấy căn cứ, được nêu rõ.",
    },
    {
      tone: "refuse" as const,
      label: "Không đủ căn cứ",
      text: "hệ thống không đoán, chỉ gợi ý nên hỏi ở đâu.",
    },
  ];

  return (
    <section
      aria-labelledby="trust-legend-heading"
      className="flex flex-col gap-2.5 rounded-lg border border-border bg-surface p-3.5"
    >
      <h2
        id="trust-legend-heading"
        className="text-[13px] font-semibold leading-snug"
      >
        Cách đọc nhãn ở đầu mỗi câu trả lời
      </h2>
      {rows.map((row) => (
        <div key={row.tone} className="flex items-start gap-2 text-[13px] leading-relaxed">
          <LegendGlyph
            tone={row.tone}
            className={cn("mt-0.5 size-[18px] shrink-0", LEGEND_TONE[row.tone])}
          />
          <p className="m-0">
            <strong className={cn("font-semibold", LEGEND_TONE[row.tone])}>
              {row.label}
            </strong>{" "}
            — {row.text}
          </p>
        </div>
      ))}
    </section>
  );
}

function EmptyState({ onSample }: { onSample: (question: string) => void }) {
  return (
    <div className="flex flex-col gap-5">
      <div className="flex flex-col gap-2">
        <h1 className="text-2xl font-bold leading-tight tracking-tight">
          Bạn đang gặp chuyện gì?
        </h1>
        <p className="text-[15px] leading-relaxed text-muted-foreground">
          Hỏi bằng lời của bạn. Mỗi ý trả lời đều kèm điều luật để bạn tự kiểm tra.
        </p>
      </div>

      <div className="flex flex-col gap-2.5">
        <p className="text-xs font-semibold tracking-[0.04em] text-subtle-foreground">
          CÂU HỎI THƯỜNG GẶP
        </p>
        <div className="flex flex-col gap-2">
          {SAMPLE_QUESTIONS.map((question) => (
            <Button
              key={question}
              type="button"
              variant="outline"
              onClick={() => onSample(question)}
              className="min-h-12 w-full justify-start whitespace-normal rounded-lg border-border-strong bg-surface px-3.5 text-left text-[15px] font-normal leading-snug text-foreground hover:bg-surface-muted"
            >
              {question}
            </Button>
          ))}
        </div>
      </div>

      <TrustLegend />
    </div>
  );
}

/* --------------------------------------------------------------------------
 * Waiting state. Exactly two phase strings live in the polite region; the
 * retrieved chips and skeletons are aria-live="off".
 * ------------------------------------------------------------------------ */

function ProcessingStep({
  label,
  state,
}: {
  label: string;
  state: "active" | "done" | "pending";
}) {
  return (
    <div
      className={cn(
        "flex items-center gap-2 text-sm leading-snug",
        state === "active" && "font-semibold text-primary",
        state === "done" && "text-ok",
        state === "pending" && "text-muted-foreground",
      )}
    >
      <span aria-hidden="true" className="flex size-4 shrink-0 items-center justify-center">
        {state === "active" ? (
          <span className="size-4 rounded-full border-2 border-border border-t-primary motion-safe:animate-spin" />
        ) : state === "done" ? (
          <CheckIcon className="size-4" />
        ) : (
          <span className="size-3.5 rounded-full border-2 border-current opacity-60" />
        )}
      </span>
      <span>{label}</span>
    </div>
  );
}

function WaitingState({
  question,
  phase,
  retrievedArticles,
}: {
  question: string;
  phase: WaitingPhase;
  retrievedArticles: RetrievedArticle[];
}) {
  return (
    <div className="flex flex-col gap-4">
      <div className="flex justify-end">
        <p className="max-w-[85%] rounded-[16px_16px_4px_16px] bg-primary px-4 py-3 text-[15px] leading-relaxed text-primary-foreground">
          {question}
        </p>
      </div>

      <section
        aria-label="Trạng thái xử lý câu hỏi"
        className="flex flex-col gap-3.5 rounded-lg border border-border bg-surface p-3.5"
      >
        <div role="status" aria-live="polite" aria-atomic="true" className="flex flex-col gap-2.5">
          <ProcessingStep
            label="Đang tra cứu"
            state={phase === "retrieving" ? "active" : "done"}
          />
          <ProcessingStep
            label="Đang kiểm tra căn cứ"
            state={phase === "checking" ? "active" : "pending"}
          />
        </div>

        <div aria-live="off" className="flex flex-col gap-2.5 border-t border-border pt-3">
          <p className="text-xs font-semibold tracking-[0.04em] text-subtle-foreground">
            ĐIỀU LUẬT ĐANG ĐƯỢC XEM XÉT
          </p>
          <ul className="flex list-none flex-wrap gap-2 p-0">
            {retrievedArticles.map((article) => (
              <li
                key={article.id}
                className="inline-flex min-h-7 items-center rounded-sm bg-primary-tint px-2.5 text-xs font-semibold text-primary"
              >
                {article.label}
              </li>
            ))}
          </ul>
          <div aria-hidden="true" className="flex flex-col gap-2 pt-1">
            <span className="h-3 w-[92%] rounded bg-border motion-safe:animate-pulse" />
            <span className="h-3 w-[78%] rounded bg-border motion-safe:animate-pulse" />
            <span className="h-3 w-[64%] rounded bg-border motion-safe:animate-pulse" />
          </div>
        </div>
      </section>
    </div>
  );
}

/* --------------------------------------------------------------------------
 * Composer
 * ------------------------------------------------------------------------ */

function Composer({
  isAuthenticated,
  isProcessing,
  value,
  onValueChange,
  onSubmit,
  onLogin,
  hasConversation,
}: {
  isAuthenticated: boolean;
  isProcessing: boolean;
  value: string;
  onValueChange: (value: string) => void;
  onSubmit: (value: string) => void;
  onLogin?: () => void;
  hasConversation: boolean;
}) {
  const textareaRef = React.useRef<HTMLTextAreaElement>(null);
  const canSend = value.trim().length > 0;

  const submit = () => {
    if (!isAuthenticated) {
      onLogin?.();
      return;
    }
    if (isProcessing || !canSend) return;
    onSubmit(value.trim());
    // The composer never unmounts and the textarea is never disabled, so
    // focus stays where the user left it.
    textareaRef.current?.focus();
  };

  return (
    <div className="sticky bottom-0 z-10 border-t border-border bg-surface">
      <div className="mx-auto flex w-full max-w-[720px] flex-col gap-2.5 pb-[max(14px,env(safe-area-inset-bottom))] pt-3">
        {/* FR-23a disclosure, inline above the composer — never a banner. */}
        <p role="note" className="flex gap-1.5 text-xs leading-relaxed text-muted-foreground">
          <InfoIcon className="mt-0.5 size-4 shrink-0" />
          <span>{DATA_NOTICE}</span>
        </p>

        {isAuthenticated ? (
          <form
            onSubmit={(event) => {
              event.preventDefault();
              submit();
            }}
            className="flex flex-col gap-2.5"
          >
            <label htmlFor="ask-question" className="sr-only">
              Câu hỏi của bạn
            </label>
            <div className="flex items-end gap-2">
              <Textarea
                id="ask-question"
                ref={textareaRef}
                value={value}
                onChange={(event) => onValueChange(event.target.value)}
                onKeyDown={(event) => {
                  // Enter inserts a newline; Ctrl/Cmd+Enter sends.
                  if (event.key === "Enter" && (event.metaKey || event.ctrlKey)) {
                    event.preventDefault();
                    submit();
                  }
                }}
                placeholder={
                  hasConversation
                    ? "Hỏi tiếp…"
                    : "Nhập câu hỏi, ví dụ: Tôi muốn ly hôn thì cần làm gì?"
                }
                rows={1}
                maxLength={2000}
                className="min-h-[52px] flex-1 resize-none rounded-[14px] border-border-strong bg-surface px-3.5 py-3.5 text-[15px] leading-relaxed"
              />
              <Button
                type="submit"
                aria-label="Gửi câu hỏi"
                // Stay enabled while processing if there is text; announce the
                // busy state instead of disabling focus or the field.
                aria-disabled={isProcessing || undefined}
                aria-describedby={isProcessing ? "composer-busy" : undefined}
                disabled={!canSend}
                className="min-h-[52px] min-w-[52px] rounded-[14px] bg-primary px-4 text-primary-foreground"
              >
                <ArrowUpIcon className="size-5" />
              </Button>
            </div>
            {isProcessing ? (
              <span id="composer-busy" className="sr-only">
                Đang xử lý câu trả lời trước
              </span>
            ) : null}
            {value.length >= 1800 ? (
              <p className="text-right text-xs leading-relaxed text-muted-foreground">
                {value.length}/2000
              </p>
            ) : null}
          </form>
        ) : (
          <div className="flex items-end gap-2">
            <button
              type="button"
              onClick={onLogin}
              aria-label="Đăng nhập để đặt câu hỏi"
              className="flex min-h-[52px] flex-1 items-center rounded-[14px] border border-border-strong bg-surface px-3.5 text-left text-[15px] leading-relaxed text-subtle-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary focus-visible:ring-offset-2"
            >
              Đăng nhập để đặt câu hỏi
            </button>
            <Button
              type="button"
              onClick={onLogin}
              aria-label="Gửi câu hỏi"
              className="min-h-[52px] min-w-[52px] rounded-[14px] bg-primary px-4 text-primary-foreground"
            >
              <ArrowUpIcon className="size-5" />
            </Button>
          </div>
        )}

        <p className="text-center text-xs leading-relaxed text-muted-foreground">
          {DISCLAIMER}
        </p>
      </div>
    </div>
  );
}

/* --------------------------------------------------------------------------
 * Source viewer (persistent at ≥1280; 1024–1279 uses the overlay from the spine)
 * ------------------------------------------------------------------------ */

function SourceViewer({ source }: { source: SourceArticle | null }) {
  return (
    <aside
      aria-label="Nguồn được trích"
      className="my-6 hidden max-h-[calc(100vh-160px)] w-[380px] shrink-0 flex-col self-start overflow-hidden rounded-2xl border border-border bg-surface xl:flex min-[1440px]:w-[520px]"
    >
      {source ? (
        <>
          <div className="flex flex-col gap-2 border-b border-border px-5 py-4">
            <p className="text-xs font-semibold leading-snug tracking-[0.04em] text-subtle-foreground">
              NGUỒN ĐANG XEM
            </p>
            <h2 className="text-[17px] font-bold leading-snug">{source.title}</h2>
            <div className="flex flex-wrap items-center gap-x-2.5 gap-y-1.5 text-xs leading-snug text-muted-foreground">
              <span>{source.number}</span>
              <span aria-hidden="true">·</span>
              <span>{source.effectiveFrom}</span>
              <Badge
                variant="outline"
                className={cn(
                  "h-auto rounded-full border-transparent px-2 py-0.5 text-xs font-semibold",
                  source.statusTone === "refuse"
                    ? "bg-refuse-tint text-refuse"
                    : source.statusTone === "muted"
                      ? "bg-surface-muted text-muted-foreground"
                      : "bg-ok-tint text-ok",
                )}
              >
                {source.statusLabel}
              </Badge>
            </div>
          </div>

          <ScrollArea className="min-h-0 flex-1">
            {/* Focusable scroll region: keyboard users can scroll the article
                without tabbing through every clause. */}
            <div
              tabIndex={0}
              role="region"
              aria-label="Nội dung điều luật"
              className="flex flex-col gap-3 px-5 py-4 font-law text-[15px] leading-[1.75] text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary focus-visible:ring-offset-2"
            >
              <p className="m-0 text-base font-semibold leading-[1.5]">
                {source.articleHeading}
              </p>
              {source.clauses.map((clause) => (
                <p
                  key={clause.id}
                  className={cn(
                    "m-0",
                    clause.cited &&
                      "rounded-md border-l-[3px] border-highlight-rule bg-highlight px-3 py-2.5",
                  )}
                >
                  {clause.cited ? (
                    <span className="sr-only">Khoản được trích: </span>
                  ) : null}
                  {clause.text}
                </p>
              ))}
            </div>
          </ScrollArea>

          <div className="border-t border-border px-5 py-3.5">
            <Button
              asChild
              variant="outline"
              className="min-h-12 w-full rounded-lg border-border-strong text-sm font-semibold text-primary"
            >
              <a href={source.pdfUrl}>Mở PDF gốc tại trang của điều này</a>
            </Button>
          </div>
        </>
      ) : (
        <div className="m-4 rounded-lg border border-dashed border-divider bg-surface p-6 text-center text-sm leading-relaxed text-muted-foreground">
          Chọn một trích dẫn để xem nguồn.
        </div>
      )}
    </aside>
  );
}

/* --------------------------------------------------------------------------
 * AskScreen
 * ------------------------------------------------------------------------ */

export function AskScreen({
  isAuthenticated = false,
  isProcessing = false,
  phase = "retrieving",
  question = EXAMPLE_QUESTION,
  answerAnnouncement = "",
  retrievedArticles = EXAMPLE_RETRIEVED,
  history = EXAMPLE_HISTORY,
  activeConversationId,
  source,
  onSend,
  onLogin,
  onNewConversation,
  onSelectConversation,
}: AskScreenProps) {
  const [domain, setDomain] = React.useState<Domain>("Tất cả");
  const [draft, setDraft] = React.useState("");

  const activeId =
    activeConversationId !== undefined
      ? activeConversationId
      : isProcessing
        ? (history[0]?.id ?? null)
        : null;
  const sourceToShow = source === undefined ? EXAMPLE_SOURCE : source;

  const handleSample = (sample: string) => {
    // Tapping a sample fills the draft; a guest is sent to auth holding it.
    setDraft(sample);
    if (!isAuthenticated) onLogin?.();
  };

  const handleSend = (value: string) => {
    setDraft("");
    onSend?.(value, domain);
  };

  return (
    <div className="flex min-h-dvh flex-col bg-background text-foreground">
      <a
        href="#main-content"
        className="sr-only focus:not-sr-only focus:absolute focus:left-4 focus:top-4 focus:z-50 focus:rounded-lg focus:bg-surface focus:px-4 focus:py-2 focus:text-sm focus:font-semibold focus:text-primary"
      >
        Bỏ qua điều hướng
      </a>

      <PageHeader
        domain={domain}
        onDomainChange={setDomain}
        isProcessing={isProcessing}
        isAuthenticated={isAuthenticated}
        onLogin={onLogin}
        history={history}
        activeId={activeId}
        onNewConversation={onNewConversation}
        onSelectConversation={onSelectConversation}
      />

      <div className="flex-1 px-4 lg:px-6">
        <div className="mx-auto flex h-full w-full max-w-[1360px] gap-6">
          <HistoryRail
            items={history}
            activeId={activeId}
            isProcessing={isProcessing}
            onNewConversation={onNewConversation}
            onSelectConversation={onSelectConversation}
            className="hidden w-[280px] shrink-0 border-r border-border lg:flex"
          />

          <div className="flex min-w-0 flex-1 flex-col">
            <main id="main-content" className="flex-1 py-5">
              <div className="mx-auto flex w-full max-w-[720px] flex-col gap-4">
                {isProcessing ? (
                  <>
                    <h1 className="sr-only">Hỏi đáp</h1>
                    <WaitingState
                      question={question}
                      phase={phase}
                      retrievedArticles={retrievedArticles}
                    />
                  </>
                ) : (
                  <EmptyState onSample={handleSample} />
                )}
              </div>
            </main>

            <Composer
              isAuthenticated={isAuthenticated}
              isProcessing={isProcessing}
              value={draft}
              onValueChange={setDraft}
              onSubmit={handleSend}
              onLogin={onLogin}
              hasConversation={isProcessing}
            />
          </div>

          <SourceViewer source={sourceToShow} />
        </div>
      </div>

      {/* Single persistent polite region for the answer arrival; the thread
          controller writes e.g. "Đã có câu trả lời. Nhãn: Đủ căn cứ." */}
      <p className="sr-only" aria-live="polite" aria-atomic="true">
        {answerAnnouncement}
      </p>
    </div>
  );
}

export default AskScreen;
