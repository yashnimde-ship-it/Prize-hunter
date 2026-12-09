export type LogLine = { text: string; kind: LogKind };
export type LogKind = "stage" | "detail" | "good" | "warn" | "plain";

export type RunSummary = {
  winner: string;
  elapsed: number;
  uncited: number;
  scaffold_count: number;
  has_concise: boolean;
};

export type StartArgs = {
  problem: string;
  context: string;
  rounds: number;
  concise: boolean;
  file: File | null;
};

/** Classify a log line so the stream can be read at a glance. */
export function classify(text: string): LogKind {
  const t = text.trim();
  if (/^\[\d+\/\d+\]/.test(t)) return "stage";
  if (/^→/.test(t)) return "good";
  if (/warning|failed|error|⚠|uncited/i.test(t)) return "warn";
  if (/^[·?[]/.test(t)) return "detail";
  return "plain";
}

/** Pull the stage label out of "[3/7] Deep Read — full-text pass…". */
export function stageOf(text: string): { step: string; label: string } | null {
  const m = text.trim().match(/^\[(\d+\/\d+)\]\s*([^—–-]+)/);
  return m ? { step: m[1], label: m[2].trim() } : null;
}

export async function startRun(a: StartArgs): Promise<string> {
  const fd = new FormData();
  fd.append("problem", a.problem);
  fd.append("context", a.context);
  fd.append("rounds", String(a.rounds));
  fd.append("concise", a.concise ? "true" : "false");
  if (a.file) fd.append("file", a.file);

  const r = await fetch("/api/run", { method: "POST", body: fd });
  if (!r.ok) {
    const body = await r.json().catch(() => ({}));
    throw new Error(body.detail ?? "Could not start the run");
  }
  return (await r.json()).job_id as string;
}

export async function fetchReport(jobId: string, kind: "detailed" | "concise") {
  const r = await fetch(`/api/report/${jobId}?kind=${kind}`);
  if (!r.ok) throw new Error(`No ${kind} report for this run`);
  return r.text();
}

export const scaffoldUrl = (jobId: string) => `/api/scaffold/${jobId}`;

/** The report exactly as the tab renders it, as a downloadable PDF. */
export const reportPdfUrl = (jobId: string, kind: "detailed" | "concise") =>
  `/api/report/${jobId}/pdf?kind=${kind}`;

/**
 * Subscribe to a run's progress. Returns an unsubscribe function.
 * The server replays history on connect, so a late subscriber still sees
 * everything that already happened.
 */
export function subscribe(
  jobId: string,
  on: {
    log: (line: string) => void;
    done: (s: RunSummary) => void;
    error: (message: string) => void;
  },
) {
  const es = new EventSource(`/api/stream/${jobId}`);
  es.onmessage = (ev) => {
    const d = JSON.parse(ev.data);
    if (d.type === "log") on.log(d.line);
    else if (d.type === "done") {
      on.done(d.summary);
      es.close();
    } else if (d.type === "error") {
      on.error(d.message);
      es.close();
    }
  };
  es.onerror = () => es.close();
  return () => es.close();
}
