import { useEffect, useMemo, useRef } from "react";
import { AnimatePresence, motion } from "framer-motion";
import * as Tabs from "@radix-ui/react-tabs";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import {
  Check,
  Download,
  Loader2,
  Terminal,
  FileDown,
  FileText,
  Sparkles,
  TriangleAlert,
  Trophy,
} from "lucide-react";
import { Badge, Button, Card, StatusDot } from "./ui";
import { cn, formatDuration } from "@/lib/utils";
import {
  reportPdfUrl,
  scaffoldUrl,
  stageOf,
  type LogLine,
  type RunSummary,
} from "@/lib/api";

/** The eight stages the pipeline prints, in order. */
const STAGES = [
  "Supervisor",
  "Research",
  "Deep Read",
  "Ideate",
  "Debate",
  "Judge Panel",
  "Synthesizer",
  "Build",
];

function stageIndex(lines: LogLine[]): number {
  let idx = -1;
  for (const l of lines) {
    const s = stageOf(l.text);
    if (!s) continue;
    const label = s.label.toLowerCase();
    if (label.includes("supervisor")) idx = Math.max(idx, 0);
    else if (label.includes("deep read")) idx = Math.max(idx, 2);
    else if (label.includes("critic") || label.includes("rebuttal"))
      idx = Math.max(idx, 4);
    else if (label.includes("judge")) idx = Math.max(idx, 5);
    else if (label.includes("synthes")) idx = Math.max(idx, 6);
    else if (label.includes("build")) idx = Math.max(idx, 7);
    else if (label.includes("innovation agent —") || label.includes("generating"))
      idx = Math.max(idx, 3);
    else idx = Math.max(idx, 1);
  }
  return idx;
}

export function RunView({
  lines,
  status,
  summary,
  error,
  jobId,
  detailed,
  concise,
  tab,
  onTab,
  onReset,
}: {
  lines: LogLine[];
  status: "running" | "done" | "error";
  summary: RunSummary | null;
  error: string | null;
  jobId: string;
  detailed: string | null;
  concise: string | null;
  tab: string;
  onTab: (t: string) => void;
  onReset: () => void;
}) {
  const logRef = useRef<HTMLDivElement>(null);
  const active = useMemo(() => stageIndex(lines), [lines]);

  useEffect(() => {
    const el = logRef.current;
    if (el && tab === "progress") el.scrollTop = el.scrollHeight;
  }, [lines, tab]);

  return (
    <div className="mx-auto flex h-full w-full max-w-[980px] flex-col px-5">
      {/* status strip */}
      <div className="flex flex-wrap items-center gap-3 py-4">
        <StatusDot
          state={status === "running" ? "run" : status === "done" ? "done" : "err"}
        />
        <span className="text-[14px] font-medium">
          {status === "running" && "The team is working"}
          {status === "done" && "Run complete"}
          {status === "error" && "Run failed"}
        </span>

        {summary && (
          <>
            <Badge tone="good">
              <Trophy className="h-3 w-3" />
              {summary.winner}
            </Badge>
            <Badge>{formatDuration(summary.elapsed)}</Badge>
            {summary.uncited > 0 && (
              <Badge tone="warn">
                <TriangleAlert className="h-3 w-3" />
                {summary.uncited} to verify
              </Badge>
            )}
          </>
        )}

        <div className="flex-1" />

        {summary && summary.scaffold_count > 0 && (
          <a
            href={scaffoldUrl(jobId)}
            download
            className="inline-flex h-8 items-center gap-2 rounded-full border border-line bg-elevated px-3 text-[13px] font-medium transition-colors hover:bg-surface"
          >
            <Download className="h-3.5 w-3.5" />
            Scaffold ({summary.scaffold_count})
          </a>
        )}
        {status !== "running" && (
          <Button variant="outline" size="sm" onClick={onReset}>
            New run
          </Button>
        )}
      </div>

      {error && (
        <Card className="mb-4 border-bad/35 bg-bad/6 p-4 text-[14px] text-bad">
          {error}
        </Card>
      )}

      {/* stage timeline */}
      <div className="mb-4 flex flex-wrap items-center gap-1.5">
        {STAGES.map((s, i) => {
          const state =
            status === "done" || i < active
              ? "done"
              : i === active
                ? "current"
                : "todo";
          return (
            <div
              key={s}
              className={cn(
                "flex items-center gap-1.5 rounded-full border px-2.5 py-1 text-[12px] transition-colors",
                state === "done" &&
                  "border-good/25 bg-good/10 text-good",
                state === "current" &&
                  "border-accent/30 bg-accent/10 text-accent",
                state === "todo" &&
                  "border-line text-muted",
              )}
            >
              {state === "done" && <Check className="h-3 w-3" />}
              {state === "current" && (
                <Loader2 className="h-3 w-3 animate-spin" />
              )}
              {s}
            </div>
          );
        })}
      </div>

      <Tabs.Root
        value={tab}
        onValueChange={onTab}
        className="flex min-h-0 flex-1 flex-col"
      >
        <Tabs.List className="flex gap-1 border-b border-line">
          <TabTrigger value="progress" icon={Terminal}>
            Progress
          </TabTrigger>
          <TabTrigger value="detailed" icon={FileText} disabled={!detailed}>
            Full report
          </TabTrigger>
          <TabTrigger value="concise" icon={Sparkles} disabled={!concise}>
            Plain English
          </TabTrigger>
        </Tabs.List>

        <Tabs.Content
          value="progress"
          className="min-h-0 flex-1 outline-none data-[state=inactive]:hidden"
        >
          <div
            ref={logRef}
            className="scroll-slim h-full overflow-y-auto py-4 font-mono text-[12.5px] leading-[1.65]"
          >
            <AnimatePresence initial={false}>
              {lines.map((l, i) => (
                <motion.div
                  key={i}
                  initial={{ opacity: 0, x: -4 }}
                  animate={{ opacity: 1, x: 0 }}
                  transition={{ duration: 0.14 }}
                  className={cn(
                    "whitespace-pre-wrap",
                    l.kind === "stage" &&
                      "mt-3 font-semibold text-accent",
                    l.kind === "good" && "text-good",
                    l.kind === "warn" && "text-warn",
                    l.kind === "detail" && "text-muted",
                  )}
                >
                  {l.text || " "}
                </motion.div>
              ))}
            </AnimatePresence>
            {status === "running" && (
              <div className="mt-3 flex items-center gap-2 text-muted">
                <Loader2 className="h-3.5 w-3.5 animate-spin" />
                working…
              </div>
            )}
          </div>
        </Tabs.Content>

        <ReportTab value="detailed" md={detailed} jobId={jobId} />
        <ReportTab value="concise" md={concise} jobId={jobId} />
      </Tabs.Root>
    </div>
  );
}

function TabTrigger({
  value,
  icon: Icon,
  disabled,
  children,
}: {
  value: string;
  icon: React.ElementType;
  disabled?: boolean;
  children: React.ReactNode;
}) {
  return (
    <Tabs.Trigger
      value={value}
      disabled={disabled}
      className={cn(
        "-mb-px inline-flex items-center gap-2 border-b-2 border-transparent px-3.5 py-2.5 text-[13.5px]",
        "text-muted transition-colors outline-none",
        "hover:text-ink disabled:pointer-events-none disabled:opacity-35",
        "data-[state=active]:border-ink data-[state=active]:text-ink",
      )}
    >
      <Icon className="h-4 w-4" />
      {children}
    </Tabs.Trigger>
  );
}

function ReportTab({
  value,
  md,
  jobId,
}: {
  value: "detailed" | "concise";
  md: string | null;
  jobId: string;
}) {
  return (
    <Tabs.Content
      value={value}
      className="min-h-0 flex-1 outline-none data-[state=inactive]:hidden"
    >
      <div className="scroll-slim h-full overflow-y-auto py-6 pr-2">
        {md ? (
          <>
            {/* Sticky so the download stays reachable in a 20-page report. */}
            <div className="sticky top-0 z-10 -mt-2 mb-3 flex justify-end bg-canvas/85 pb-2 backdrop-blur">
              <a
                href={reportPdfUrl(jobId, value)}
                download
                className="inline-flex h-8 items-center gap-2 rounded-full border border-line bg-elevated px-3 text-[13px] font-medium transition-colors hover:bg-surface"
                title="Download this report exactly as shown, as a PDF"
              >
                <FileDown className="h-3.5 w-3.5" />
                Download PDF
              </a>
            </div>
            <div className="prose-report">
              <ReactMarkdown remarkPlugins={[remarkGfm]}>{md}</ReactMarkdown>
            </div>
          </>
        ) : (
          <p className="text-muted">Not available for this run.</p>
        )}
      </div>
    </Tabs.Content>
  );
}
