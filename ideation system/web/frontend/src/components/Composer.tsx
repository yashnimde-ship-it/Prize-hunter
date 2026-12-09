import { useRef, useState } from "react";
import { motion } from "framer-motion";
import {
  ArrowUp,
  Paperclip,
  Settings2,
  Sparkles,
  X,
  FlaskConical,
  Cpu,
  Leaf,
} from "lucide-react";
import { Button, Tooltip } from "./ui";
import { cn } from "@/lib/utils";
import type { StartArgs } from "@/lib/api";

const EXAMPLES = [
  {
    icon: Cpu,
    label: "Smart context compression",
    text: "Build a post-retrieval optimization pipeline that strips filler sentences from RAG chunks before they reach the LLM, with a dashboard showing compression ratio and latency drop.",
  },
  {
    icon: FlaskConical,
    label: "Zero-serialization API gateway",
    text: "Build an API gateway and microservice middleware that replaces JSON with a flat binary transport layer, with a benchmark dashboard tracking CPU utilization and throughput under load.",
  },
  {
    icon: Leaf,
    label: "Cut restaurant food waste",
    text: "Build a system that helps small restaurants cut food waste by predicting daily demand from past sales and local signals.",
  },
];

export function Composer({
  onStart,
  disabled,
  error,
}: {
  onStart: (a: StartArgs) => void;
  disabled: boolean;
  error: string | null;
}) {
  const [problem, setProblem] = useState("");
  const [context, setContext] = useState("");
  const [rounds, setRounds] = useState(2);
  const [concise, setConcise] = useState(true);
  const [file, setFile] = useState<File | null>(null);
  const [showOptions, setShowOptions] = useState(false);
  const fileRef = useRef<HTMLInputElement>(null);
  const taRef = useRef<HTMLTextAreaElement>(null);

  const ready = (problem.trim().length > 0 || file !== null) && !disabled;

  function submit() {
    if (!ready) return;
    onStart({ problem, context, rounds, concise, file });
  }

  function grow(el: HTMLTextAreaElement) {
    el.style.height = "auto";
    el.style.height = `${Math.min(el.scrollHeight, 260)}px`;
  }

  return (
    <div className="mx-auto flex w-full max-w-[760px] flex-col items-center px-5">
      <motion.h1
        initial={{ opacity: 0, y: 8 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.35, ease: "easeOut" }}
        className="mb-8 text-center text-[30px] font-normal tracking-[-0.02em]"
      >
        What are we winning?
      </motion.h1>

      <motion.div
        initial={{ opacity: 0, y: 12 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.4, delay: 0.05, ease: "easeOut" }}
        className="w-full"
      >
        {/* The elevated composer — the single focal element, as in the reference. */}
        <div
          className={cn(
            "rounded-[26px] border border-line bg-elevated",
            "shadow-[0_2px_14px_rgba(0,0,0,0.05)] transition-shadow",
            "focus-within:shadow-[0_2px_22px_rgba(0,0,0,0.09)]",
          )}
        >
          <textarea
            ref={taRef}
            value={problem}
            disabled={disabled}
            onChange={(e) => {
              setProblem(e.target.value);
              grow(e.target);
            }}
            onKeyDown={(e) => {
              if (e.key === "Enter" && (e.metaKey || e.ctrlKey)) submit();
            }}
            placeholder="Paste the hackathon problem statement…"
            rows={1}
            className="w-full resize-none bg-transparent px-5 pt-4 pb-1 text-[15px] leading-relaxed outline-none placeholder:text-muted"
          />

          {file && (
            <div className="mx-4 mb-2 inline-flex items-center gap-2 rounded-lg bg-surface px-2.5 py-1.5 text-[13px]">
              <Paperclip className="h-3.5 w-3.5 text-muted" />
              <span className="max-w-[260px] truncate">{file.name}</span>
              <button
                onClick={() => {
                  setFile(null);
                  if (fileRef.current) fileRef.current.value = "";
                }}
                className="text-muted hover:text-ink"
                aria-label="Remove file"
              >
                <X className="h-3.5 w-3.5" />
              </button>
            </div>
          )}

          <div className="flex items-center gap-1.5 px-3 pb-3">
            <input
              ref={fileRef}
              type="file"
              accept=".txt,.md,.markdown,text/plain"
              className="hidden"
              onChange={(e) => setFile(e.target.files?.[0] ?? null)}
            />
            <Tooltip label="Attach a .txt or .md file">
              <Button
                variant="ghost"
                size="icon"
                disabled={disabled}
                onClick={() => fileRef.current?.click()}
                aria-label="Attach file"
              >
                <Paperclip className="h-[18px] w-[18px]" />
              </Button>
            </Tooltip>

            <Tooltip label="Run options">
              <Button
                variant="ghost"
                size="icon"
                disabled={disabled}
                onClick={() => setShowOptions((v) => !v)}
                aria-label="Run options"
                className={cn(showOptions && "bg-surface")}
              >
                <Settings2 className="h-[18px] w-[18px]" />
              </Button>
            </Tooltip>

            <div className="flex-1" />

            <span className="mr-1 hidden text-[12px] text-muted sm:block">
              ⌘↵
            </span>
            <Button
              size="icon"
              disabled={!ready}
              onClick={submit}
              aria-label="Run the team"
              className="h-9 w-9"
            >
              <ArrowUp className="h-[18px] w-[18px]" />
            </Button>
          </div>

          {showOptions && (
            <motion.div
              initial={{ opacity: 0, height: 0 }}
              animate={{ opacity: 1, height: "auto" }}
              className="overflow-hidden border-t border-line"
            >
              <div className="grid gap-4 px-5 py-4 sm:grid-cols-2">
                <label className="flex flex-col gap-1.5">
                  <span className="text-[12px] font-medium text-muted">
                    Context
                  </span>
                  <input
                    value={context}
                    onChange={(e) => setContext(e.target.value)}
                    placeholder="AI track, 36h, team of 3"
                    className="h-9 rounded-lg border border-line bg-canvas px-3 text-[14px] outline-none focus:border-accent"
                  />
                </label>
                <label className="flex flex-col gap-1.5">
                  <span className="text-[12px] font-medium text-muted">
                    Debate rounds
                  </span>
                  <input
                    type="number"
                    min={0}
                    max={5}
                    value={rounds}
                    onChange={(e) => setRounds(Number(e.target.value))}
                    className="h-9 w-24 rounded-lg border border-line bg-canvas px-3 text-[14px] outline-none focus:border-accent"
                  />
                </label>
                <label className="flex cursor-pointer items-center gap-2.5 sm:col-span-2">
                  <input
                    type="checkbox"
                    checked={concise}
                    onChange={(e) => setConcise(e.target.checked)}
                    className="h-4 w-4 accent-accent"
                  />
                  <span className="text-[14px]">
                    Also write the plain-language version
                  </span>
                </label>
              </div>
            </motion.div>
          )}
        </div>

        {error && (
          <p className="mt-3 text-center text-[13px] text-bad">
            {error}
          </p>
        )}
      </motion.div>

      {/* Example chips, mirroring the reference's suggestion row. */}
      <motion.div
        initial={{ opacity: 0 }}
        animate={{ opacity: 1 }}
        transition={{ delay: 0.18, duration: 0.4 }}
        className="mt-7 flex w-full flex-col gap-1"
      >
        {EXAMPLES.map((ex) => (
          <button
            key={ex.label}
            disabled={disabled}
            onClick={() => {
              setProblem(ex.text);
              requestAnimationFrame(() => {
                if (taRef.current) {
                  grow(taRef.current);
                  taRef.current.focus();
                }
              });
            }}
            className="group flex items-center gap-3 rounded-xl px-4 py-2.5 text-left text-[14px] text-muted transition-colors hover:bg-surface hover:text-ink disabled:pointer-events-none disabled:opacity-50"
          >
            <ex.icon className="h-[17px] w-[17px] shrink-0" />
            <span>{ex.label}</span>
            <Sparkles className="ml-auto h-3.5 w-3.5 opacity-0 transition-opacity group-hover:opacity-60" />
          </button>
        ))}
      </motion.div>

      <p className="mt-8 text-center text-[12.5px] text-muted">
        Nine agents research, debate and score competing solutions — about five
        minutes per run.
      </p>
    </div>
  );
}
