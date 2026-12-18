// @vitest-environment jsdom
import { render, screen } from "@testing-library/react"
import { describe, expect, it, vi } from "vitest"

import { MotionProvider } from "@/components/ui/motion-provider"
import { dialogPop, duration, easeOut, enterRise, formSwitch, panelRight } from "@/lib/motion"

describe("lib/motion presets", () => {
  it("mirror the CSS duration and easing tokens", () => {
    expect(duration).toEqual({ fast: 0.12, base: 0.2, panel: 0.24, dialog: 0.16 })
    expect([...easeOut]).toEqual([0.23, 1, 0.32, 1])
  })

  it("only animate opacity plus an 8px / 24px translate or 0.97 scale", () => {
    expect(enterRise.hidden).toEqual({ opacity: 0, y: 8 })
    expect(formSwitch.enter).toMatchObject({ opacity: 0, y: 8 })
    expect(panelRight.hidden).toEqual({ opacity: 0, x: 24 })
    expect(dialogPop.hidden).toEqual({ opacity: 0, scale: 0.97 })
  })
})

describe("MotionProvider", () => {
  it("renders its children", () => {
    render(<MotionProvider><p>nội dung</p></MotionProvider>)
    expect(screen.getByText("nội dung")).toBeInTheDocument()
  })
})

describe("Magic UI smoke (installed via shadcn registry)", () => {
  it("BlurFade renders children and BorderBeam renders without color literals", async () => {
    // jsdom has no IntersectionObserver (BlurFade uses useInView); tests of components that use it need this stub.
    vi.stubGlobal("IntersectionObserver", class { observe() {} unobserve() {} disconnect() {} })
    const { BlurFade } = await import("@/components/ui/blur-fade")
    const { BorderBeam } = await import("@/components/ui/border-beam")
    const { readFileSync } = await import("node:fs")
    render(<BlurFade><p>xin chào</p></BlurFade>)
    expect(screen.getByText("xin chào")).toBeInTheDocument()
    render(<div data-testid="host"><BorderBeam /></div>)
    expect(screen.getByTestId("host")).toBeInTheDocument()
    const src = readFileSync(`${import.meta.dirname}/../../components/ui/border-beam.tsx`, "utf8")
    expect(src).not.toMatch(/#[0-9a-fA-F]{3,8}\b/)
  })
})
