import { expect, test } from "vitest";
import { fileProblem } from "./ApplicationForm";

const pdf = { name: "a.pdf", size: 1000, type: "application/pdf" };

test("accepts up to five small PDF, JPG or PNG files", () => {
  expect(fileProblem([pdf, { ...pdf, type: "image/png" }])).toBe("");
});

test("explains each kind of problem", () => {
  expect(fileProblem(Array(6).fill(pdf))).toContain("up to 5");
  expect(fileProblem([{ ...pdf, name: "a.exe", type: "application/x-msdownload" }])).toContain("a.exe is not");
  expect(fileProblem([{ ...pdf, size: 5 * 1024 * 1024 + 1 }])).toContain("larger than 5 MB");
});
