import assert from "node:assert/strict";
import test from "node:test";
import { formatInrStipend, formatIstDateTime, isSafeHttpUrl } from "./format.ts";

test("formatInrStipend formats INR ranges and preserves undisclosed state", () => {
  assert.equal(formatInrStipend(null, null), "Stipend undisclosed");
  assert.equal(formatInrStipend(25000, 40000, "INR", "month"), "₹25,000 – ₹40,000 / month");
  assert.equal(formatInrStipend(30000, 30000, "INR", "month"), "₹30,000 / month");
});

test("formatIstDateTime uses Asia/Kolkata and handles missing/invalid dates", () => {
  assert.equal(formatIstDateTime(null), "Not scheduled");
  assert.equal(formatIstDateTime("not-a-date"), "Invalid date");
  const formatted = formatIstDateTime("2026-12-27T05:30:00Z");
  assert.ok(formatted.includes("2026"));
});

test("isSafeHttpUrl rejects javascript: and non-http URLs", () => {
  assert.equal(isSafeHttpUrl("https://boards.greenhouse.io/demo/jobs/1"), true);
  assert.equal(isSafeHttpUrl("javascript:alert(1)"), false);
  assert.equal(isSafeHttpUrl(null), false);
});
