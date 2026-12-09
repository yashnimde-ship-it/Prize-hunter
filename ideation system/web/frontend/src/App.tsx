import { useCallback, useEffect, useRef, useState } from "react";
import { AnimatePresence, motion } from "framer-motion";
import { Moon, Sun, Trophy } from "lucide-react";
import { Composer } from "./components/Composer";
import { RunView } from "./components/RunView";
import { Button, Tooltip } from "./components/ui";
import {
  classify,
  fetchReport,
  startRun,
  subscribe,
  type LogLine,
  type RunSummary,
  type StartArgs,
} from "./lib/api";

type Phase = "idle" | "running" | "done" | "error";

export default function App() {
  const [phase, setPhase] = useState<Phase>("idle");
  const [jobId, setJobId] = useState<string | null>(null);
  const [lines, setLines] = useState<LogLine[]>([]);
  const [summary, setSummary] = useState<RunSummary | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [detailed, setDetailed] = useState<string | null>(null);
  const [concise, setConcise] = useState<string | null>(null);
  const [tab, setTab] = useState("progress");
  const [dark, setDark] = useState(
    () => window.matchMedia?.("(prefers-color-scheme: dark)").matches ?? false,
  );
  const unsub = useRef<(() => void) | null>(null);

  useEffect(() => {
    document.documentElement.classList.toggle("dark", dark);
  }, [dark]);

  useEffect(() => () => unsub.current?.(), []);

  const start = useCallback(async (a: StartArgs) => {
    setError(null);
    setLines([]);
    setSummary(null);
    setDetailed(null);
    setConcise(null);
    setTab("progress");
    setPhase("running");

    let id: string;
    try {
      id = await startRun(a);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Could not start the run");
      setPhase("idle");
      return;
    }
    setJobId(id);

    unsub.current = subscribe(id, {
      log: (line) =>
        setLines((prev) => [...prev, { text: line, kind: classify(line) }]),
      error: (message) => {
        setError(message);
        setPhase("error");
      },
      done: async (s) => {
        setSummary(s);
        setPhase("done");
        try {
          setDetailed(await fetchReport(id, "detailed"));
        } catch {
          /* report tab simply stays disabled */
        }
        if (s.has_concise) {
          try {
            const c = await fetchReport(id, "concise");
            setConcise(c);
            setTab("concise");
            return;
          } catch {
            /* fall through to the detailed tab */
          }
        }
        setTab("detailed");
      },
    });
  }, []);

  function reset() {
    unsub.current?.();
    setPhase("idle");
    setJobId(null);
    setLines([]);
    setSummary(null);
    setError(null);
    setDetailed(null);
    setConcise(null);
    setTab("progress");
  }

  return (
    <div className="flex h-dvh flex-col bg-canvas">
      <header className="flex items-center gap-3 px-5 py-3">
        <div className="flex h-7 w-7 items-center justify-center rounded-lg bg-ink text-canvas">
          <Trophy className="h-[15px] w-[15px]" />
        </div>
        <span className="text-[14px] font-medium tracking-[-0.01em]">
          PrizeHunter
        </span>
        <span className="hidden text-[12.5px] text-muted sm:block">
          running locally
        </span>
        <div className="flex-1" />
        <Tooltip label={dark ? "Light mode" : "Dark mode"}>
          <Button
            variant="ghost"
            size="icon"
            onClick={() => setDark((v) => !v)}
            aria-label="Toggle theme"
          >
            {dark ? (
              <Sun className="h-[17px] w-[17px]" />
            ) : (
              <Moon className="h-[17px] w-[17px]" />
            )}
          </Button>
        </Tooltip>
      </header>

      <main className="flex min-h-0 flex-1 flex-col">
        <AnimatePresence mode="wait">
          {phase === "idle" ? (
            <motion.div
              key="composer"
              exit={{ opacity: 0, y: -10 }}
              transition={{ duration: 0.2 }}
              className="flex flex-1 items-center justify-center overflow-y-auto py-10"
            >
              <Composer onStart={start} disabled={false} error={error} />
            </motion.div>
          ) : (
            <motion.div
              key="run"
              initial={{ opacity: 0, y: 10 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ duration: 0.25 }}
              className="flex min-h-0 flex-1 flex-col"
            >
              <RunView
                lines={lines}
                status={phase}
                summary={summary}
                error={error}
                jobId={jobId ?? ""}
                detailed={detailed}
                concise={concise}
                tab={tab}
                onTab={setTab}
                onReset={reset}
              />
            </motion.div>
          )}
        </AnimatePresence>
      </main>
    </div>
  );
}
