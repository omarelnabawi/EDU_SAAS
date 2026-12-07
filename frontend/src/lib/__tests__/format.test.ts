import { describe, expect, it } from "vitest";

import { formatArabicDate, groundingLabel, messageForCode } from "../format";

describe("messageForCode", () => {
  it("maps known API codes to Arabic UI copy", () => {
    expect(messageForCode("session_expired")).toContain("انتهت الجلسة");
    expect(messageForCode("out_of_academic_context")).toContain("خارج نطاقك");
  });

  it("falls back to the backend message, then to a generic message", () => {
    expect(messageForCode("unknown_code", "رسالة من الخادم")).toBe("رسالة من الخادم");
    expect(messageForCode("unknown_code")).toContain("حدث خطأ");
  });
});

describe("groundingLabel", () => {
  it("labels sourced answers explicitly", () => {
    expect(groundingLabel("sourced")?.text).toBe("معلومات من الدرس");
    expect(groundingLabel("sourced")?.tone).toBe("badge-sourced");
  });

  it("labels redirects and hides empty grounding", () => {
    expect(groundingLabel("declined_redirect")?.text).toBe("خارج نطاق الدرس");
    expect(groundingLabel(null)).toBeNull();
    expect(groundingLabel(undefined)).toBeNull();
  });
});

describe("formatArabicDate", () => {
  it("returns a dash for missing or invalid values", () => {
    expect(formatArabicDate(null)).toBe("—");
    expect(formatArabicDate("not-a-date")).toBe("—");
  });

  it("formats a valid ISO timestamp", () => {
    const formatted = formatArabicDate("2026-10-06T09:00:00Z");
    expect(formatted).not.toBe("—");
    expect(formatted.length).toBeGreaterThan(4);
  });
});
