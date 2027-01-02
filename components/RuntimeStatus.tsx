"use client";
import { useEffect, useState } from "react";

type Health = { ready: boolean; models: { yolo: boolean; rfdetr: boolean; yolo26: boolean }; executionProvider: string };
export function RuntimeStatus() {
  const [health, setHealth] = useState<Health | null>(null);
  const [unreachable, setUnreachable] = useState(false);
  useEffect(() => {
    const controller = new AbortController();
    fetch("/api/health", { signal: controller.signal, cache: "no-store" })
      .then(r => r.json()).then(setHealth).catch(() => { if (!controller.signal.aborted) setUnreachable(true); });
    return () => controller.abort();
  }, []);
  return <div className="flex w-full max-w-[1400px] flex-wrap items-center justify-between gap-2 border border-op-border bg-op-surface px-3 py-2 text-xs text-op-text-sec">
    <span>{health ? `${health.ready ? "Runtime ready" : "Runtime needs attention"} · ${health.executionProvider} · Models: YOLO ${health.models.yolo ? "present" : "missing"}, RF-DETR ${health.models.rfdetr ? "present" : "missing"}, YOLO26n ${health.models.yolo26 ? "verified" : "optional/not installed"}` : unreachable ? "Runtime status unavailable" : "Checking runtime…"} · LM Studio not checked</span>
    <a className="underline text-op-text-primary" href="/demo/test-pattern.mp4" download>Download synthetic test clip</a>
  </div>;
}
