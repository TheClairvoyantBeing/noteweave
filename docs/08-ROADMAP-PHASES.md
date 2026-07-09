# 08 — Roadmap & Phase Gates

Platform priority, as specified: **Windows first (full app), then Linux, then
Android if feasible, iOS optional.** This roadmap encodes that order as hard gates
— a phase does not start just because it would be interesting to start it.

| Phase | Delivers | Gate to Enter | Gate to Exit |
|---|---|---|---|
| 0 | Repo, env, tooling | — (first phase) | Empty service builds; pushed to human's GitHub |
| 1 | Windows/Linux MVP: record → transcribe → store | Phase 0 complete | Human can record→see transcript→see note, no manual steps |
| 2 | Local RAG Q&A | Phase 1 tagged | Chat panel gives grounded, source-cited answers |
| 3 | Knowledge graph view | Phase 2 working, **used for real for a few days** | Graph renders, is clickable, edges are explainable |
| 4 | Packaging/installers, Windows + Linux | Phase 3 done | Clean-machine install works on both OSes |
| 5 | Core hardening + native-port go/no-go | Phase 4 stable in daily use | Documented decision recorded, not silently assumed |
| 6 | Android port | Phase 5 decision recorded **and human explicitly approves scope jump** | Full loop works offline on a real device |
| 7 | iOS port (optional) | Human reconfirms want, given Apple dev account cost | UI + core ported |
| 8 | Voice cloning/TTS (unscoped) | Human answers `docs/09` OQ1 | Separate mini-PRD written first |

## Why the Gates Exist

The source plan's biggest risk (see `docs/09-RISKS-AND-OPEN-QUESTIONS.md` R3) was
implicitly targeting four platforms in parallel. Gates convert that into a
sequence where each platform is only attempted once the previous one has proven
the product is actually worth porting — cheap insurance against building three
extra UIs for a feature set that turns out to need reworking after real use.

## Explicit Non-Rule

Gates are about **sequencing risk**, not about permission to be slow. Phase 1
should be small and fast — it deliberately excludes Q&A and the graph so there's
a real, testable artifact quickly.
