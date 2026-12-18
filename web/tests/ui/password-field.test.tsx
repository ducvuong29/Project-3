// @vitest-environment jsdom
import { createRef } from "react"
import { render, screen } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { describe, expect, it } from "vitest"

import { PasswordField } from "@/components/ui/password-field"

function Pair() {
  return (
    <>
      <PasswordField id="a" label="Mật khẩu mới" autoComplete="new-password" showLabel="Hiện mật khẩu mới" hideLabel="Ẩn mật khẩu mới" />
      <PasswordField id="b" label="Nhập lại" autoComplete="new-password" showLabel="Hiện nhập lại" hideLabel="Ẩn nhập lại" error="Không khớp" />
    </>
  )
}

describe("PasswordField", () => {
  it("toggles each field independently with its own accessible name", async () => {
    const user = userEvent.setup()
    render(<Pair />)
    const a = screen.getByLabelText("Mật khẩu mới")
    const b = screen.getByLabelText("Nhập lại")
    await user.click(screen.getByRole("button", { name: "Hiện mật khẩu mới" }))
    expect(a).toHaveAttribute("type", "text")
    expect(b).toHaveAttribute("type", "password")
    expect(screen.getByRole("button", { name: "Ẩn mật khẩu mới" })).toHaveAttribute("aria-pressed", "true")
    expect(screen.getByRole("button", { name: "Hiện nhập lại" })).toHaveAttribute("aria-pressed", "false")
  })

  it("keeps the typed value when toggling", async () => {
    const user = userEvent.setup()
    render(<Pair />)
    const a = screen.getByLabelText("Mật khẩu mới")
    await user.type(a, "bí-mật-123")
    await user.click(screen.getByRole("button", { name: "Hiện mật khẩu mới" }))
    expect(a).toHaveValue("bí-mật-123")
    await user.click(screen.getByRole("button", { name: "Ẩn mật khẩu mới" }))
    expect(a).toHaveValue("bí-mật-123")
  })

  it("does not take focus from the input on a mouse press", async () => {
    const user = userEvent.setup()
    render(<Pair />)
    const a = screen.getByLabelText("Mật khẩu mới")
    await user.click(a)
    await user.click(screen.getByRole("button", { name: "Hiện mật khẩu mới" }))
    expect(a).toHaveFocus()
  })

  it("renders the toggle as type=button controlling the input, inside a wrapper holding only both", () => {
    render(<Pair />)
    const a = screen.getByLabelText("Mật khẩu mới")
    const toggle = screen.getByRole("button", { name: "Hiện mật khẩu mới" })
    expect(toggle).toHaveAttribute("type", "button")
    expect(toggle).toHaveAttribute("aria-controls", "a")
    expect(toggle.parentElement).toBe(a.parentElement)
    expect(a.parentElement?.children).toHaveLength(2)
    expect(a.className).toContain("pr-13")
    expect(a).toHaveClass("h-field")
  })

  it("renders the error below the wrapper, wired by aria-describedby", () => {
    render(<Pair />)
    const b = screen.getByLabelText("Nhập lại")
    const error = screen.getByRole("alert")
    expect(error).toHaveTextContent("Không khớp")
    expect(b).toHaveAttribute("aria-invalid", "true")
    expect(b.getAttribute("aria-describedby")).toContain(error.id)
    expect(b.parentElement?.contains(error)).toBe(false)
    expect(b.parentElement?.nextElementSibling).toBe(error)
  })

  it("puts the label action on the label row after the input in DOM order, and forwards the ref", () => {
    const ref = createRef<HTMLInputElement>()
    render(
      <PasswordField ref={ref} id="p" label="Mật khẩu" autoComplete="current-password" hint="Ít nhất 8 ký tự" labelAction={<a href="/x">Quên mật khẩu?</a>} showLabel="Hiện" hideLabel="Ẩn" />,
    )
    const input = screen.getByLabelText("Mật khẩu")
    expect(ref.current).toBe(input)
    expect(input).toHaveAttribute("autocomplete", "current-password")
    expect(input.getAttribute("aria-describedby")).toBe("p-hint")
    const link = screen.getByRole("link", { name: "Quên mật khẩu?" })
    expect(input.compareDocumentPosition(link) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy()
  })
})
