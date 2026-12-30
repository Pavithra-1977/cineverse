import { create } from "zustand";

const PATIENCE_MS = 5_000;

/** How many pages of data have kept someone waiting for more than five seconds. */
export const useSlow = create<{ waiting: number }>(() => ({ waiting: 0 }));

const add = (change: number) => useSlow.setState(({ waiting }) => ({ waiting: waiting + change }));

/** Free hosting puts a quiet backend to sleep, and the first visit then takes about a minute. */
export async function slowly<T>(work: Promise<T>): Promise<T> {
  let counted = false;
  const timer = setTimeout(() => {
    counted = true;
    add(1);
  }, PATIENCE_MS);
  try {
    return await work;
  } finally {
    clearTimeout(timer);
    if (counted) add(-1);
  }
}
