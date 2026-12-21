import { QueryClient, useQuery } from "@tanstack/react-query";
import { useState } from "react";
export const cache = new QueryClient({
  defaultOptions: {
    queries: {
      retry: false,
      refetchOnWindowFocus: false,
      networkMode: "always",
    },
  },
});
export type Profile = {
  email: string;
  role: "instructor" | "student";
  csrf: string;
  provider: string;
};
export type Lesson = { id: string; name: string; completed: boolean };
export type Test = {
  id: string;
  title: string;
  count: number;
  minutes: number;
  score: number | null;
  attempt: string | null;
};
export type Course = {
  id: string;
  title: string;
  description: string;
  lessons: number;
  quizzes: number;
  published: boolean;
  enrolled: boolean;
  progress: { done: number; total: number };
  materials: Lesson[];
  tests: Test[];
};
export type Option = { id: string; text: string };
export type Prompt = { id: string; stem: string; options: Option[] };
export type Draft = Prompt & {
  revision: string;
  correctOptionId: string;
  approved: boolean;
  verification: string;
  feedback: string;
  quote: string;
  explanation: string;
  difficulty: string;
  chunkId: string;
  location: string;
  passage: string;
  source: string;
};
export type Studio = {
  id: string;
  title: string;
  version: number;
  questions: Draft[];
  minutes: number;
};
export type Attempt = {
  id: string;
  questions: Prompt[];
  answers: Record<string, string>;
  expiry: string;
  serverTime: string;
  submitted: boolean;
};
export type Id = { id: string };
export const go = (path: string) => {
  location.hash = path;
};
export class RequestError extends Error {
  status: number;
  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}
export async function api<T = Id>(
  path: string,
  method = "GET",
  body?: unknown,
  signal?: AbortSignal,
): Promise<T> {
  const form = body instanceof FormData;
  const headers: Record<string, string> = {
    "X-Requested-With": "EduNexus",
    "X-CSRF": cache.getQueryData<Profile>(["/me"])?.csrf || "",
  };
  if (!form) headers["Content-Type"] = "application/json";
  const res = await fetch("/api" + path, {
    method,
    signal,
    headers,
    body: form ? body : JSON.stringify(body),
  }).catch(() => {
    throw new RequestError(0, "Connection lost. Reconnect and retry.");
  });
  if (!res.ok) {
    if (res.status === 401 && !path.startsWith("/auth") && path != "/me") {
      cache.clear();
      location.reload();
    }
    throw new RequestError(
      res.status,
      (await res.json().catch(() => null))?.detail ||
        "Request failed. Please retry.",
    );
  }
  return res.json();
}
export const post = <T = Id>(path: string, data?: unknown) =>
  api<T>(path, "POST", data);
export function useData<T>(path: string) {
  return useQuery({ queryKey: [path], queryFn: () => api<T>(path) });
}
export function useAction() {
  const [busy, set] = useState(false),
    [error, warn] = useState("");
  async function run(fn: () => Promise<unknown>) {
    if (busy) return;
    set(true);
    warn("");
    try {
      await fn();
    } catch (e) {
      warn((e as Error).message);
    } finally {
      set(false);
    }
  }
  return { busy, error, run };
}
