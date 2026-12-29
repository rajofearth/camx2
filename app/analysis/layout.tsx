import { Suspense, type ReactNode } from "react";
import { AnalysisShell } from "@/components/analysis/analysis-shell";
import { AnalysisSessionProvider } from "@/components/analysis/video-watch-session";

export default function AnalysisLayout({
  children,
}: {
  readonly children: ReactNode;
}) {
  return (
    <Suspense fallback={<div role="status" className="p-4 text-sm text-op-text-sec">Loading analysis session…</div>}>
      <AnalysisSessionProvider>
        <AnalysisShell>{children}</AnalysisShell>
      </AnalysisSessionProvider>
    </Suspense>
  );
}
