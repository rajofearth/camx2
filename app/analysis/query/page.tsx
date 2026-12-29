"use client";

import type React from "react";
import { useState } from "react";
import { useAnalysisSession } from "@/components/analysis/video-watch-session";

// ─── Page ─────────────────────────────────────────────────────────────────────

export default function AnalysisQueryPage(): React.JSX.Element {
  const {
    isReplyProcessing,
    isVideoReady,
    job,
    messages,
    selectedVideoName,
    selectedVideoUrl,
    sendMessage,
    clearMessages,
    uploadPhase,
  } = useAnalysisSession();

  const evidenceMode = job?.provider === "local-evidence";
  const sessions = job
    ? [
        {
          id: job.jobId,
          title: job.sourceFileName,
          ts: job.updatedAt.slice(11, 19) + "Z",
          msgCount: messages.length,
          active: true,
          dot: job.status === "completed" ? "nominal" : null,
        },
      ]
    : [];
  const [inputValue, setInputValue] = useState("");
  const [videoExpanded, setVideoExpanded] = useState(true);

  const handleSend = () => {
    const trimmed = inputValue.trim();
    if (!trimmed || isReplyProcessing || !isVideoReady) return;
    void sendMessage(trimmed);
    setInputValue("");
  };

  const handleKeyDown = (e: React.KeyboardEvent<HTMLInputElement>) => {
    if (e.key === "Enter" && (e.metaKey || e.ctrlKey)) {
      e.preventDefault();
      handleSend();
    }
  };

  const cameraLabel = selectedVideoName
    ? selectedVideoName.replace(/\.[^.]+$/, "").toUpperCase()
    : "NO FILE";

  const systemStatus =
    uploadPhase === "completed"
      ? "SYS.READY"
      : uploadPhase === "error"
        ? "SYS.ERROR"
        : uploadPhase === "idle"
          ? "SYS.IDLE"
          : "SYS.PROCESSING";

  const statusDotClass =
    uploadPhase === "completed"
      ? "bg-op-nominal"
      : uploadPhase === "error"
        ? "bg-op-critical"
        : "bg-op-warning";

  const placeholder = isVideoReady
    ? evidenceMode
      ? "Ask about sampled colors, changes, objects or times…"
      : "Ask about the model descriptions…"
    : uploadPhase === "idle"
      ? "Upload a video on the Analysis tab first..."
      : "Analysis in progress, please wait...";

  return (
    <div className="flex-1 flex overflow-hidden h-full">
      {/* ── Left Sidebar: Session Management ─────────────── */}
      <aside className="w-72 border-r border-op-border bg-op-surface flex-col h-full shrink-0 hidden lg:flex">
        {/* Header */}
        <div className="p-4 border-b border-op-border flex justify-between items-center bg-op-elevated shrink-0">
          <h2 className="font-mono text-base font-medium text-foreground">
            Active Recording
          </h2>
          <span className="px-2 py-0.5 border border-op-border-active text-op-silver text-[10px] font-mono uppercase tracking-wider">
            {cameraLabel.slice(0, 8)}
          </span>
        </div>

        {/* New Query button */}
        <div className="p-4 border-b border-op-border shrink-0">
          <button
            type="button"
            onClick={clearMessages}
            className="w-full bg-op-elevated border border-op-border hover:border-op-border-active text-op-silver py-2.5 px-4 text-xs font-mono uppercase tracking-wider flex items-center justify-center gap-2 transition-colors duration-75"
          >
            <span
              className="material-symbols-outlined text-[18px]"
              style={{ fontVariationSettings: '"wght" 300' }}
            >
              add
            </span>
            New Query
          </button>
        </div>

        {/* Recent Sessions */}
        <div className="flex-1 overflow-y-auto px-3 py-4 space-y-3">
          <div className="text-[10px] text-op-text-sec font-mono uppercase tracking-widest mb-3 px-1">
            CURRENT SESSION
          </div>

          {sessions.length === 0 && (
            <p className="px-1 text-xs text-op-text-sec">
              No analyzed recording yet.
            </p>
          )}
          {sessions.map((s) => (
            <div
              key={s.id}
              className={`p-3.5 transition-all duration-75 ${
                s.active
                  ? "bg-op-elevated border border-op-silver hover:border-foreground"
                  : "bg-transparent border border-op-border hover:bg-op-elevated/70 hover:border-op-border-active"
              }`}
            >
              <div className="flex justify-between items-start">
                <span className="font-mono text-[13px] text-foreground leading-tight pr-2 line-clamp-2">
                  {s.title}
                </span>
              </div>
              <div className="flex justify-between items-center mt-3 text-[10px] font-mono text-op-text-sec">
                <span>{s.ts}</span>
                <span className="flex items-center gap-1">
                  {s.dot === "nominal" && (
                    <span className="w-1.5 h-1.5 bg-op-nominal rounded-full" />
                  )}
                  {s.msgCount} MSGS
                </span>
              </div>
            </div>
          ))}
        </div>

        {/* Footer */}
        <div className="border-t border-op-border p-3 text-[10px] font-mono text-op-text-sec text-center shrink-0">
          {sessions.length} SESSIONS •{" "}
          {sessions.reduce((a, s) => a + s.msgCount, 0)} MSGS TOTAL
        </div>
      </aside>

      {/* ── Center Column: Chat ────────────────────────────── */}
      <main className="flex-1 min-w-0 flex flex-col bg-op-surface border-x border-op-border">
        {/* Status bar */}
        <div className="h-10 border-b border-op-border flex items-center px-4 justify-between bg-op-elevated shrink-0">
          <div className="flex items-center space-x-2">
            <span className={`w-2 h-2 rounded-full ${statusDotClass}`} />
            <span className="font-mono text-xs text-op-text-sec">
              {systemStatus}
            </span>
          </div>
          <div className="flex items-center space-x-4">
            <span className="font-mono text-xs text-op-text-sec">
              {job
                ? evidenceMode
                  ? "EVIDENCE MODE"
                  : "MODEL MODE"
                : "NO RECORDING"}
            </span>
            <span className="font-mono text-xs text-op-text-sec hidden sm:inline">
              {job?.summary?.modelKey ?? "—"}
            </span>
          </div>
        </div>

        {/* Chat history */}
        <div className="flex-1 overflow-y-auto p-4 space-y-6 flex flex-col min-h-0">
          {/* Empty state */}
          {messages.length === 0 && !isReplyProcessing && (
            <div className="flex-1 flex flex-col items-center justify-center text-center space-y-4">
              <span
                className="material-symbols-outlined text-[3rem] text-op-text-muted"
                style={{ fontVariationSettings: '"wght" 100' }}
              >
                neurology
              </span>
              <div className="font-mono text-sm text-op-text-sec">
                SYSTEM WAITING FOR QUERY
              </div>
              {isVideoReady && (
                <div className="flex flex-wrap justify-center gap-2 max-w-125 mt-4">
                  {(evidenceMode
                    ? [
                        "Describe sampled color patterns",
                        "What generic objects were detected?",
                        "What changed between samples?",
                      ]
                    : [
                        "Describe the sampled frames",
                        "What objects were described?",
                        "What remains uncertain?",
                      ]
                  ).map((q) => (
                    <button
                      key={q}
                      type="button"
                      onClick={() => {
                        setInputValue(q);
                      }}
                      className="bg-op-elevated border border-op-border hover:border-op-border-active text-op-silver px-3 py-1.5 font-mono text-xs duration-75"
                    >
                      {q}
                    </button>
                  ))}
                </div>
              )}
              {!isVideoReady && uploadPhase === "idle" && (
                <p className="font-mono text-xs text-op-text-muted max-w-xs">
                  Navigate to the Video Analysis tab, upload a video, and wait
                  for analysis to complete before querying.
                </p>
              )}
            </div>
          )}

          {/* Message list */}
          {messages.map((msg) => {
            const isUser = msg.role === "user";
            return (
              <div
                key={msg.id}
                className={`flex flex-col w-full ${isUser ? "items-end" : "items-start"}`}
              >
                {/* Sender label */}
                <div
                  className={`text-[0.65rem] font-mono text-op-text-sec mb-1 flex items-center space-x-2 ${
                    isUser ? "flex-row-reverse space-x-reverse" : ""
                  }`}
                >
                  {!isUser && (
                    <span
                      className="material-symbols-outlined text-[12px] text-op-silver"
                      style={{ fontVariationSettings: '"wght" 300' }}
                    >
                      smart_toy
                    </span>
                  )}
                  <span>
                    {isUser ? "USER" : evidenceMode ? "OBSERVATIONS" : "MODEL"}
                  </span>
                </div>

                {/* Bubble */}
                {isUser ? (
                  <div className="bg-op-elevated border border-op-border-active p-3 max-w-[80%] text-sm text-op-silver font-mono">
                    {msg.content}
                  </div>
                ) : (
                  <div className="bg-op-base border border-op-border p-4 w-full text-sm font-mono text-op-silver space-y-3">
                    <p className="whitespace-pre-wrap">{msg.content}</p>
                  </div>
                )}
              </div>
            );
          })}

          {/* Thinking indicator */}
          {isReplyProcessing && (
            <div className="flex flex-col items-start w-full">
              <div className="text-[0.65rem] font-mono text-op-text-sec mb-1 flex items-center space-x-2">
                <span
                  className="material-symbols-outlined text-[12px] text-op-silver"
                  style={{ fontVariationSettings: '"wght" 300' }}
                >
                  smart_toy
                </span>
                <span>
                  {evidenceMode ? "READING SAMPLES…" : "MODEL PROCESSING…"}
                </span>
              </div>
              <div className="bg-op-base border border-op-border p-4 w-full">
                <div className="flex items-center space-x-2">
                  <span className="w-1.5 h-1.5 rounded-full bg-op-silver animate-bounce [animation-delay:0ms]" />
                  <span className="w-1.5 h-1.5 rounded-full bg-op-silver animate-bounce [animation-delay:150ms]" />
                  <span className="w-1.5 h-1.5 rounded-full bg-op-silver animate-bounce [animation-delay:300ms]" />
                </div>
              </div>
            </div>
          )}

          <div
            key={messages.length}
            ref={(node) => {
              node?.scrollIntoView({ behavior: "smooth" });
            }}
          />
        </div>

        {/* Input area */}
        <div className="p-4 border-t border-op-border bg-op-surface shrink-0">
          <div className="relative flex items-center border border-op-border bg-op-base focus-within:border-op-silver duration-75">
            <div className="pl-3 pr-2 text-op-silver font-mono font-bold">
              &gt;
            </div>
            <input
              type="text"
              value={inputValue}
              onChange={(e) => {
                setInputValue(e.target.value);
              }}
              onKeyDown={handleKeyDown}
              disabled={!isVideoReady || isReplyProcessing}
              placeholder={placeholder}
              className="w-full bg-transparent border-none text-sm text-op-silver placeholder:text-op-text-muted focus:ring-0 font-mono py-3 outline-none disabled:opacity-50"
            />
            <button
              type="button"
              onClick={handleSend}
              disabled={
                !isVideoReady || isReplyProcessing || !inputValue.trim()
              }
              className="pr-3 pl-2 text-op-text-sec hover:text-op-silver duration-75 flex items-center disabled:opacity-30"
            >
              <span
                className="material-symbols-outlined"
                style={{ fontVariationSettings: '"wght" 200' }}
              >
                send
              </span>
            </button>
          </div>

          <div className="flex justify-between items-center mt-2 px-1">
            <span className="text-[0.65rem] font-mono text-op-text-muted">
              CMD+ENTER TO SEND
            </span>
          </div>
        </div>
      </main>

      {/* ── Right Panel: Context Sources ───────────────────── */}
      <aside className="w-55 bg-op-surface border-l border-op-border flex-col shrink-0 hidden xl:flex">
        {/* Header */}
        <div className="h-10 border-b border-op-border flex items-center px-3 bg-op-elevated shrink-0">
          <span className="font-mono text-xs text-op-text-sec tracking-tight">
            CONTEXT SOURCES
          </span>
        </div>

        <div className="flex-1 overflow-y-auto p-3 space-y-4">
          {/* Active video preview */}
          {selectedVideoUrl && (
            <div>
              <div className="flex items-center justify-between mb-1.5">
                <div className="text-[0.65rem] font-mono text-op-text-sec">
                  ACTIVE VIDEO
                </div>
                <button
                  type="button"
                  onClick={() => setVideoExpanded((v) => !v)}
                  className="text-[0.65rem] font-mono text-op-text-sec hover:text-op-silver transition-colors"
                >
                  {videoExpanded ? "HIDE" : "SHOW"}
                </button>
              </div>
              {videoExpanded && (
                <div className="relative bg-black border border-op-border overflow-hidden aspect-video mb-1.5">
                  {/* eslint-disable-next-line jsx-a11y/media-has-caption */}
                  <video
                    src={selectedVideoUrl}
                    className="w-full h-full object-contain"
                    muted
                    playsInline
                  />
                  <div className="absolute inset-0 pointer-events-none border border-op-border-active" />
                </div>
              )}
              <div className="text-[0.65rem] font-mono text-op-text-sec truncate">
                {selectedVideoName || "UNKNOWN"}
              </div>
            </div>
          )}

          {/* Active Ingestion */}
          <div>
            <div className="text-[0.65rem] font-mono text-op-text-sec mb-2">
              ACTIVE INGESTION
            </div>
            {job ? (
              <>
                <div className="text-sm font-mono text-op-silver">
                  {job.progress.totalFrames ?? "—"} FRAMES
                </div>
                <div className="text-[0.65rem] font-mono text-op-text-sec mt-1 truncate">
                  SOURCE: {selectedVideoName ?? "UNKNOWN"}
                </div>
              </>
            ) : (
              <>
                <div className="text-sm font-mono text-op-silver">
                  No analyzed recording
                </div>
                <div className="text-[0.65rem] font-mono text-op-text-sec mt-1">
                  No source time range
                </div>
              </>
            )}
          </div>

          <div className="border border-op-border bg-op-base p-3">
            <div className="text-xs font-mono text-op-silver mb-2">
              Evidence limits
            </div>
            <p className="text-xs text-op-text-sec leading-relaxed">
              {evidenceMode
                ? "Only sampled timestamps, coarse colors, pixel differences and tentative generic detections. Unsampled times, actions, identities and confirmed absence are not inferred."
                : "Model descriptions are unverified and may be inaccurate. Consult the original recording; no event or identity is independently confirmed."}
            </p>
          </div>
        </div>
      </aside>
    </div>
  );
}
