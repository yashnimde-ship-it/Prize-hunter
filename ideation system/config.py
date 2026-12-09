"""
config.py — LLM roster and shared settings.

Every agent gets its own provider so we spread load across free tiers and get
genuinely different "voices" in the debate. If a provider is missing or errors,
we fall back to FALLBACK (Groq) so a run never dies on one bad key.
"""
from __future__ import annotations

import os
import time
from dataclasses import dataclass, replace

from dotenv import load_dotenv

load_dotenv()

OUTPUT_DIR = os.getenv("PRIZEHUNTER_OUT", "output")


@dataclass(frozen=True)
class ModelSpec:
    provider: str      # google | groq | cohere | mistral | openrouter | nvidia
    model: str
    temperature: float = 0.4
    # Raise for nodes that emit long structured output. Default provider caps
    # truncate the builder's JSON mid-file, which parses as an empty object.
    max_tokens: int | None = None


# Verified against the live APIs on 2026-08-14.
# Providers deliberately NOT used, and why:
#   google      — free-tier daily quota exhausted (429 on every call). Every
#                 Gemini agent was silently falling back to Groq, which defeated
#                 the point of spreading across providers. Restore via
#                 GEMINI_ROSTER below once quota resets or billing is enabled.
#   cerebras    — 402, requires billing.
#   github      — GitHub Models retired by GitHub.
ROSTER: dict[str, ModelSpec] = {
    "supervisor":  ModelSpec("openrouter", "deepseek/deepseek-chat",  0.3),
    "research":    ModelSpec("cohere",     "command-a-03-2025",       0.3),
    "trends":      ModelSpec("groq",       "openai/gpt-oss-120b",     0.4),
    "competitors": ModelSpec("mistral",    "mistral-small-latest",    0.3),
    # Emits the architecture memo: ASCII diagram, three tables and a data model.
    # The default cap truncates it mid-table, so it gets its own budget.
    "architect":   ModelSpec("groq",       "openai/gpt-oss-120b",     0.3, 6000),
    "innovation":  ModelSpec("mistral",    "mistral-large-latest",    0.9),
    "critic":      ModelSpec("groq",       "openai/gpt-oss-120b",     0.2),
    "judge":       ModelSpec("openrouter", "deepseek/deepseek-chat",  0.2),
    "synthesizer": ModelSpec("google",     "gemini-3.5-flash",        0.4),
    # Deep-read pass: answers the brief's research questions from full page text.
    "deepdive":    ModelSpec("cohere",     "command-a-03-2025",       0.2),
    # Emits the runnable scaffold — needs code competence over prose, and enough
    # output budget that its JSON is not cut off mid-file.
    "builder":     ModelSpec("openrouter", "deepseek/deepseek-chat",  0.2, 8000),
    # Plain-language rewrite for non-technical readers (/concise).
    "explainer":   ModelSpec("openrouter", "deepseek/deepseek-chat",  0.4),
    # Judge panel: three DIFFERENT providers, so disagreement is real signal and
    # not one model's temperature noise.
    "judge_eng":   ModelSpec("openrouter", "deepseek/deepseek-chat",  0.2),
    "judge_prod":  ModelSpec("cohere",     "command-a-03-2025",       0.3),
    "judge_res":   ModelSpec("google",     "gemini-3.5-flash",        0.3),
}

# Load is spread on purpose. Groq's per-minute limit is the one that actually
# bites, and it bit because five of twelve calls were pointed at it — the
# panel's third judge among them, so a Groq 429 cost a whole judge.

# Fallback chain, ordered by preference. Every entry is a DIFFERENT provider —
# that is the whole point. A single Groq fallback was useless in practice: the
# failures that actually happen are Groq 429s, so falling back to Groq retried
# the very provider that just rate-limited us and the judge panel silently
# dropped from three judges to two.
#
# All five are free-tier usable. Gemini's quota is daily and Groq's is
# per-minute, so they rarely run out together.
FALLBACK_CHAIN: list[ModelSpec] = [
    ModelSpec("groq",       "openai/gpt-oss-120b",     0.4),
    ModelSpec("openrouter", "deepseek/deepseek-chat",  0.4),
    ModelSpec("mistral",    "mistral-small-latest",    0.4),
    ModelSpec("cohere",     "command-a-03-2025",       0.4),
    ModelSpec("google",     "gemini-3.5-flash",        0.4),
    # NVIDIA NIM — last resort. Skipped entirely while NVIDIA_API_KEY is unset,
    # so an empty placeholder costs nothing; fill the key in .env to arm it.
    # NOT meta/llama-3.3-70b-instruct: that endpoint accepts the request and
    # then never responds (>180s, verified 2026-08-21), which would hang a run
    # at its last fallback. mistral-nemotron answers in ~2s and, unlike the
    # nemotron reasoning models, emits no <think> block to leak into a report.
    ModelSpec("nvidia",     "mistralai/mistral-nemotron", 0.4),
]

FALLBACK = FALLBACK_CHAIN[0]          # kept for callers that want a single spec

# Env var holding each provider's credential. A provider whose key is missing is
# skipped before we spend a request on it — that is what makes an unset
# NVIDIA_API_KEY placeholder harmless rather than a guaranteed failed attempt.
PROVIDER_KEYS: dict[str, str] = {
    "google":     "GOOGLE_API_KEY",
    "groq":       "GROQ_API_KEY",
    "cohere":     "COHERE_API_KEY",
    "mistral":    "MISTRAL_API_KEY",
    "openrouter": "OPENROUTER_API_KEY",
    "nvidia":     "NVIDIA_API_KEY",
}

# NVIDIA NIM speaks the OpenAI wire format, so it needs no new dependency.
NVIDIA_BASE_URL = os.getenv("NVIDIA_BASE_URL", "https://integrate.api.nvidia.com/v1")
NVIDIA_TIMEOUT = float(os.getenv("NVIDIA_TIMEOUT", "60"))


def has_key(provider: str) -> bool:
    """True if this provider's credential is actually filled in."""
    var = PROVIDER_KEYS.get(provider)
    if not var:
        return True                       # unknown provider: let _build decide
    return bool((os.getenv(var) or "").strip())


# A provider that rate-limits us is skipped for this long instead of being
# retried by every subsequent agent. Groq's limits are per-minute, so one
# minute is usually enough for it to come back on its own.
RATE_LIMIT_COOLDOWN = 60.0
_COOLDOWN: dict[str, float] = {}


def _is_rate_limit(err: Exception) -> bool:
    s = str(err).lower()
    return any(k in s for k in
               ("429", "rate limit", "rate_limit", "resource_exhausted",
                "quota", "too many requests", "overloaded", "503"))


def _cool_down(provider: str) -> None:
    _COOLDOWN[provider] = time.time() + RATE_LIMIT_COOLDOWN


def _cooling(provider: str) -> bool:
    return time.time() < _COOLDOWN.get(provider, 0.0)


def provider_health() -> dict[str, str]:
    """Which providers are currently being skipped, and for how long."""
    now = time.time()
    return {p: f"cooling {int(t - now)}s" for p, t in _COOLDOWN.items() if t > now}


def _build(spec: ModelSpec):
    p = spec.provider
    extra = {"max_tokens": spec.max_tokens} if spec.max_tokens else {}
    if p == "google":
        from langchain_google_genai import ChatGoogleGenerativeAI
        return ChatGoogleGenerativeAI(model=spec.model, temperature=spec.temperature, **extra)
    if p == "groq":
        from langchain_groq import ChatGroq
        return ChatGroq(model=spec.model, temperature=spec.temperature, **extra)
    if p == "cohere":
        from langchain_cohere import ChatCohere
        return ChatCohere(model=spec.model, temperature=spec.temperature, **extra)
    if p == "mistral":
        from langchain_mistralai import ChatMistralAI
        return ChatMistralAI(model=spec.model, temperature=spec.temperature, **extra)
    if p == "nvidia":
        from langchain_openai import ChatOpenAI
        key = (os.getenv("NVIDIA_API_KEY") or "").strip()
        if not key:
            raise RuntimeError("NVIDIA_API_KEY is not set")
        return ChatOpenAI(
            model=spec.model,
            temperature=spec.temperature,
            base_url=NVIDIA_BASE_URL,
            api_key=key,
            # Some NIM endpoints accept a request and then never answer. This is
            # the last link in the chain, so a hang here stalls the whole run
            # rather than moving on — bound it.
            timeout=NVIDIA_TIMEOUT,
            max_retries=1,
            **extra,
        )
    if p == "openrouter":
        from langchain_openai import ChatOpenAI
        return ChatOpenAI(
            model=spec.model,
            temperature=spec.temperature,
            base_url="https://openrouter.ai/api/v1",
            api_key=os.environ["OPENROUTER_API_KEY"],
            **extra,
        )
    raise ValueError(f"unknown provider: {p}")


_CACHE: dict[tuple, object] = {}


def _client(spec: ModelSpec):
    """Build (and cache) the chat client for one spec."""
    key = (spec.provider, spec.model, spec.temperature, spec.max_tokens)
    if key not in _CACHE:
        _CACHE[key] = _build(spec)
    return _CACHE[key]


def get_llm(role: str):
    """The chat model for a role — first healthy option, honouring cooldowns."""
    for spec in _attempts(role):
        if _cooling(spec.provider) or not has_key(spec.provider):
            continue
        try:
            return _client(spec)
        except Exception as e:                     # missing key, bad install…
            print(f"  [config] {role}: {spec.provider}/{spec.model} "
                  f"unavailable ({str(e)[:60]})")
    for spec in FALLBACK_CHAIN:                # last resort: any keyed provider
        if has_key(spec.provider):
            try:
                return _client(spec)
            except Exception:
                continue
    return _client(FALLBACK)


def _attempts(role: str) -> list[ModelSpec]:
    """The role's own model, then one entry per *other* provider.

    Temperature and token budget are carried over from the role so a fallback
    still behaves like the agent it stands in for — a creative agent shouldn't
    turn deterministic just because its provider was busy.
    """
    spec = ROSTER.get(role, FALLBACK)
    out = [spec]
    for fb in FALLBACK_CHAIN:
        if fb.provider != spec.provider:
            out.append(replace(fb, temperature=spec.temperature,
                               max_tokens=spec.max_tokens))
    return out


def _text(msg) -> str:
    """Normalise a response: newer models return content blocks, not a string."""
    c = getattr(msg, "content", msg)
    if isinstance(c, str):
        return c.strip()
    if isinstance(c, list):
        parts = []
        for b in c:
            if isinstance(b, str):
                parts.append(b)
            elif isinstance(b, dict) and b.get("type") in (None, "text"):
                parts.append(b.get("text", ""))
        return "".join(parts).strip()
    return str(c).strip()


def ask(role: str, system: str, user: str, retries: int = 0) -> str:
    """One-shot prompt, walking the fallback chain until a provider answers.

    Each attempt is a different provider, so a rate limit moves the work
    somewhere else instead of retrying the service that just refused. A
    rate-limited provider is put on cooldown, which every later agent in the
    run then skips without spending a request to rediscover it.
    """
    from langchain_core.messages import HumanMessage, SystemMessage

    msgs = [SystemMessage(content=system), HumanMessage(content=user)]
    attempts = _attempts(role)
    # Skip providers already known to be rate-limited — including this role's
    # own first choice, otherwise every agent pointed at a limited provider
    # burns one doomed request rediscovering it. If they are all cooling,
    # try anyway rather than give up.
    # A provider with no key can never answer, so it is filtered out first and
    # unconditionally — unlike a cooldown, waiting will not fix it.
    keyed = [s for s in attempts if has_key(s.provider)]
    usable = [s for s in keyed if not _cooling(s.provider)] or keyed or attempts

    last = ""
    for spec in usable:
        for attempt in range(retries + 1):
            try:
                return _text(_client(spec).invoke(msgs))
            except Exception as e:
                last = str(e)
                if _is_rate_limit(e):
                    _cool_down(spec.provider)
                    print(f"  [llm] {role}: {spec.provider} rate-limited "
                          f"→ trying another provider")
                    break                         # retrying this one is pointless
                if attempt == retries:
                    print(f"  [llm] {role}: {spec.provider}/{spec.model} "
                          f"failed ({str(e)[:60]}) → trying another provider")

    print(f"  [llm] {role}: every provider failed — returning a stub")
    return f"[{role} unavailable: {last[:120]}]"
