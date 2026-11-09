# NHL 24 Roster Tool - Qwen Instructions

See `AGENTS.md` for full project guidelines, hard rules, and architecture map.

## Reasoning & Execution Efficiency (Adaptive Thinking)
- **Proportional Thinking:** Scale your thinking depth to the actual complexity, ambiguity, and risk of the immediate step.
- **Trivial & Mechanical Steps:** For straightforward, low-risk operations (e.g., moving/renaming/deleting files, listing directories, reading a specific file, checking git status/diff, simple shell commands), keep internal thinking minimal (under 50–100 tokens) and proceed directly to the tool call. Do not generate long deliberative monologues or speculative hypotheses for deterministic actions.
- **Deep Deliberation:** Reserve exhaustive thinking and multi-angle analysis for architecture design, complex multi-file refactoring, subtle debugging, and ambiguous requirements.
