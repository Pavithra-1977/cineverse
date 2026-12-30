import { afterEach, beforeEach, expect, test, vi } from "vitest";
import { slowly, useSlow } from "./slow";

beforeEach(() => void vi.useFakeTimers());
afterEach(() => void vi.useRealTimers());

const after = (ms: number) => new Promise((done) => setTimeout(done, ms));

test("only long waits are counted, and they stop counting when they end", async () => {
  const quick = slowly(after(1_000));
  const long = slowly(after(9_000));
  const failing = slowly(after(7_000).then(() => Promise.reject(new Error("no")))).catch(() => "failed");
  await vi.advanceTimersByTimeAsync(4_999);
  expect(useSlow.getState().waiting).toBe(0);
  await vi.advanceTimersByTimeAsync(1);
  expect(useSlow.getState().waiting).toBe(2);
  await vi.advanceTimersByTimeAsync(2_000);
  expect(useSlow.getState().waiting).toBe(1);
  await vi.advanceTimersByTimeAsync(2_000);
  expect(useSlow.getState().waiting).toBe(0);
  await quick;
  await long;
  expect(await failing).toBe("failed");
});
