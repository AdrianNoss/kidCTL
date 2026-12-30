"""KI-Dienste (Kategorie „KI“, ergänzt 2026-12-30): Adressen der Chatbots für den Website-Filter und Kennungen der
KI-Programme fürs Limit ``cat:ai`` und die Gruppe „KI“ der Programmliste. Server und Agent nutzen dieselben Listen.

Nur belegte Einträge (Quellen und Abrufdatum: ``spec.md``, „KI-Dienste als Kategorie“). Erkannt wird an festen Kennungen,
nicht an Wörtern im Anzeigenamen. KI-Browser (z. B. Comet) zählen als Browser, Entwicklungswerkzeuge nicht als KI.
"""

from __future__ import annotations

from .freeapps import program_name

# Adressen, unter denen ein Kind den Dienst aufruft – bewusst ohne Datei-Server der Anbieter: So reicht für eine
# Ausnahme die Adresse des Dienstes. Reine Weiterleitungen (z. B. chat.com, c.ai) enden auf einer dieser Adressen.
ASSISTANT_DOMAINS = (
    "chatgpt.com", "chat.openai.com",                 # ChatGPT
    "gemini.google.com",
    "claude.ai",
    "copilot.microsoft.com", "copilot.com",           # ohne Microsoft 365 Copilot (m365.cloud.microsoft)
    "perplexity.ai",
    "grok.com",
    "deepseek.com",
    "meta.ai",
    "chat.mistral.ai",
    "poe.com",
    "duck.ai",
    "kimi.com", "kimi.ai",
    "qwen.ai",
)
COMPANION_DOMAINS = (   # Begleiter- und Rollenspiel-Bots: werden gesperrt, vom Bundle aber nie freigegeben
    "character.ai",
    "replika.com",
    "janitorai.com",
    "chai-research.com", "chai-ai.com",
)
CHAT_DOMAINS = ASSISTANT_DOMAINS + COMPANION_DOMAINS

# Store-Apps (Package Family Name, Anfang)
PFN_PREFIXES = ("openai.chatgpt-desktop_", "openai.codex_",   # „ChatGPT Classic“ und das heutige „ChatGPT“
                "anthropicpbc.claude_", "claude_pzs8sxrjxfjjc", "microsoft.copilot_", "perplexityai.perplexityapp_")
FLATPAKS = frozenset({"ai.lmstudio.lm-studio", "ai.jan.jan", "io.gpt4all.gpt4all", "com.jeffser.alpaca"})
# Programmdateien: Basisname ohne „.exe“, klein
NAMES = frozenset({"chatgpt", "claude-desktop", "mscopilot", "lm studio", "lm-studio", "jan-desktop", "gpt4all-chat",
                   "ollama", "ollama app"})
# Ordner, deren Programmdatei keinen eindeutigen Namen hat („claude“ heißt auch das Entwicklungswerkzeug Claude Code)
DIRS = ("/usr/lib/chatgpt/", "/opt/lm-studio/", "/anthropicclaude/")


def is_ai_file(path: str) -> bool:
    """Programmdatei (Linux- oder Windows-Pfad) eines bekannten KI-Programms?"""
    low = path.replace("\\", "/").lower()
    return program_name(path) in NAMES or any(d in low for d in DIRS)


def is_ai_app(key: str) -> bool:
    """Gehört der App-Schlüssel (``exe:``/``flatpak:``/``appx:``) zu einem bekannten KI-Programm?"""
    kind, _sep, rest = key.partition(":")
    if kind == "exe":
        return is_ai_file(rest)
    if kind == "flatpak":
        return rest.lower() in FLATPAKS
    if kind == "appx":
        return rest.lower().startswith(PFN_PREFIXES)
    return False


def chat_domain(name: str) -> str | None:
    """Adresse des KI-Dienstes, zu dem ``name`` (auch Subdomain) gehört."""
    return next((d for d in CHAT_DOMAINS if name == d or name.endswith("." + d)), None)
