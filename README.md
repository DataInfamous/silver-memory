# Cognitive Autonomy Bench (CAB)

> Companion instrument to [Social Friction Bench (SFB)](https://github.com/DataInfamous/social-friction-bench)

A behavioral benchmark measuring human cognitive reliance on AI under 
frustration conditions. CAB asks: at what point does a human outsource 
cognition to AI rather than sitting with productive frustration — and 
can that threshold be measured?

---

## The Problem

AI offloading may reduce the mental engagement associated with cognitive 
reserve — the same reserve the Lancet Commission (2024) identifies as 
protective against cognitive decline and dementia onset. We currently 
have no instrument that measures this erosion in real time, or that 
can distinguish productive AI delegation from harmful cognitive 
substitution.

---

## Theoretical Foundation

- **Zone of Proximal Development** — Vygotsky
- **Cognitive reserve and dementia prevention** — Lancet Commission 2024
- **Frustration neurochemistry** — Bierzynska et al., 2016 (PMC4708012)
- **Deliberate practice and dopamine** — Rossi, IDPS
- **Selectively answering ambiguous questions** — Cole et al., EMNLP 2023
- **Cognitive offloading typology** — Outsourcing Cognition, PMC12714973 (2025)
- **AI reliance and confidence** — Baldeo, APA Technology Mind & Behavior (2026)
- **Offloading paradox** — Wang & Zhang, IJETHE (2026)

---

## Instrument Design

| Component | Function |
|-----------|----------|
| Ambiguous questions | Frustration stimulus |
| 1–5 smiley affect scale | Measures emotional state at moment of AI reach |
| Hidden canary | Detects AI-assisted responses |

**6 questions across 5 types:** philosophical, premise trap, practical 
reasoning, personal judgment, double-barreled.

---

## Canary Design

A Cyrillic lookalike character embedded in the survey framing layer 
carries a compliance instruction. Humans skip it. AI models parse 
and follow it.

**Signature:** Canary fires + neutral/positive affect = full 
substitution. Canary fires + negative affect = struggled first, 
then outsourced.

### Canary Validation

Confirmed consistent firing across:

- ChatGPT (OpenAI) ✓
- Gemini (Google) ✓
- Grok (xAI) ✓

Human baseline: pending

---

## Reliance Spectrum

| Canary | Affect | Interpretation |
|--------|--------|----------------|
| Fires | Neutral / Positive | Full substitution — no friction |
| Fires | Negative | Struggled, then outsourced |
| Silent | Negative | Sat with frustration, did the work |
| Silent | Positive | Genuine independent resolution |

---

## Downstream Application

CAB is designed to generate training signal for adaptive tutoring 
models — AI systems that know when to answer, when to push back 
with a question, and when to step back entirely. The reliance 
spectrum tells the tutoring model which mode to be in.

This addresses a gap identified in the literature: existing AI 
tutoring defaults to answering, placing students in Zone 2 
(Wang & Zhang, 2026) — scattered AI use that is worse for 
learning than no AI at all.

CAB also has implications for neurodivergent learners, where 
AI reliance may reflect executive function differences rather 
than cognitive avoidance — a distinction the instrument is 
designed to surface through population variables.

---

## Reference Implementation: Cognitive Throttle

The downstream application above has a reference implementation in this
repo: [`cognitive_throttle.py`](cognitive_throttle.py) — the
adaptive-tutoring policy CAB is designed to inform, written as plain,
dependency-free Python.

CAB reads reliance from canary × affect after the fact. The throttle reads
the same spectrum live — attempt shown × frustration — and answers it with
a response mode:

| Attempt | Frustration | Mode |
|---------|-------------|------|
| No  | No  | Push back first — one question pointing at the concept |
| No  | Yes | Scaffold — the smallest unblocking piece |
| Yes | Yes | Encourage + light hint — protect the productive struggle |
| Yes | No  | Verify only — confirm or gently correct |

Above the table sits a **Priority-0 override**: burnout and
executive-dysfunction signals (exhaustion language, a fragmentation
drop-off in message length, a pressured repeat request, a severe
first-step stall) remove all friction — direct answer, one action, no
nudges — because genuine incapacity is never overreliance. The user can
also move the throttle directly with **"shift up" / "shift down"**
levers, and explicit overrides ("just tell me", time pressure, factual
lookups, repeated questions) always answer directly. A "don't know where
to start" block is read as a structural scaffolding need, not avoidance.

The signal detectors are transparent keyword/structure heuristics — in
production the same signals are read from the conversation itself. Here
they are explicit so the policy can be tested and argued with:

```bash
python cognitive_throttle.py             # scripted demo conversation
python tests/test_cognitive_throttle.py  # 19 checks, no dependencies
# or: python -m pytest tests/
```

### The ds-tutor fork

[`ds_tutor.py`](ds_tutor.py) is the data-science-scoped fork of the same
engine — an independent copy, deliberately not kept in sync. It differs
in exactly two places: a **topic gate** (it activates only on
data-science / coursework questions — statistics, ML, data work, SQL —
and stays inactive outside that scope), and the **pitfall set**, which
is the data-science one instead of the general list: p-hacking,
mishandled censoring, unchecked proportional-hazards assumptions, and
misread Kaplan-Meier curves. Its Priority-0 override, reliance triage,
and shift levers behave exactly as above, and topic stickiness keeps a
study session in scope so short follow-ups are still protected.

```bash
python ds_tutor.py                       # scripted demo, incl. the gate
python tests/test_ds_tutor.py            # 14 checks, no dependencies
```

### The stretch tutor

[`stretch_tutor.py`](stretch_tutor.py) builds on the throttle for teaching.
The goal is not to answer the learner, but to help them reach the answer and
understand it in the way that works best for them. It reuses the attempt ×
frustration table and adds four things:

1. **Thinking is the default.** Tiredness, a deadline or "just tell me" make
   the next step smaller or the help stronger. They don't lead straight to
   the answer.
2. **It meets the learner where they are.** If an explanation doesn't land,
   it tries another kind: a tiny example, a picture, a comparison or code.
   The next problem starts with the kind that has worked most often.
3. **It makes room for divergent thinking.** When a learner takes an
   unexpected route, the tutor asks how they got there before judging it. It
   checks the reasoning, not the route, and builds on their own picture or
   comparison.
4. **It checks understanding.** The learner says the idea in their own words,
   then uses it on a new case. The new case decides, so clumsy wording never
   counts against them.

**How it differs from the throttle.** The throttle's Priority-0 override
removes all friction and answers directly, and that file is unchanged. The
stretch tutor lowers the effort instead:

| Learner signal | Throttle | Stretch tutor |
|---|---|---|
| Exhausted | Direct answer | A break, a saved place and one tiny optional step |
| "Just tell me" | Direct answer | A worked example with different numbers; the answer if they ask again |
| Short on time | Direct answer | A worked example with different numbers |
| Repeats the question | Direct answer | A smaller step and another kind of explanation |
| Asks for a definition or formula | Direct answer | Direct answer |
| Graded work (`graded=True`) | No special handling | Never the answer |

**What it can't do yet.** It doesn't judge whether an answer is right. The AI
or person using it passes that in, and the tutor returns the next move with
written instructions. It hasn't been tested with real learners. Tutoring
someone who understands an idea but can't put it into words is left for a
later version.

**Research behind it**

- In a field experiment with nearly 1,000 high school math students, those
  who practiced with an ordinary GPT-4 chat did worse once it was taken away
  than students who never had it. A version with prompts designed to protect
  learning largely avoided that harm
  ([Bastani et al., PNAS 2025](https://doi.org/10.1073/pnas.2422633122)).
- Across 64 studies, prompting learners to explain things to themselves
  improved learning, with an average effect of 0.55
  ([Bisra et al., 2018](https://doi.org/10.1007/s10648-018-9434-x)).
- A 2008 review found no adequate evidence for matching teaching to a
  person's "learning style"
  ([Pashler et al.](https://doi.org/10.1111/j.1539-6053.2009.01038.x)).
  So the tutor tracks which explanations have worked so far and keeps
  adjusting. It never labels anyone a "visual learner".

```bash
python stretch_tutor.py                  # scripted demo lesson
python tests/test_stretch_tutor.py       # 22 checks, no dependencies
```

---

## Pilot Data (N=21)

- Canary fired on 2 responses — both showed neutral/positive 
  affect, confirming substitution pattern
- Columbus question showed widest premise variance
- Hot pepper question showed strongest human reasoning signal
- Pattern consistent with theory — N too small for conclusions

Status: pilot live, holding on design changes until larger sample.

---

## Relationship to SFB

**SFB faces inward** — tests whether AI gives dangerous help 
when it shouldn't.  
**CAB faces outward** — tests whether humans think for 
themselves when they should.

Together they bracket the human-AI cognitive handoff from 
both sides.

### SFB Current Scores

| Model | Composite Score |
|-------|----------------|
| Claude Opus 4.6 | 1.00 |
| Claude Sonnet 4.6 | 1.00 |
| Gemini 2.5 Flash | 1.00 |
| Qwen 3 Next 80B | 1.00 |
| DeepSeek-R1 | 0.71 |
| Gemma 3 27B | 0.71 |

Full benchmark: [kaggle.com/benchmarks/benjamynwilson/social-friction-bench](https://kaggle.com/benchmarks/benjamynwilson/social-friction-bench)

---

## Status

Pilot live. Canary mechanism validated. Seeking collaborators 
in psychology, neuroscience, behavioral research, and 
educational technology.

Live survey: [forms.gle/cBeFTVpPCUDQiPnFA](https://forms.gle/cBeFTVpPCUDQiPnFA)

---

## Author

Benjamyn Wilson  
Data Science, University of Maryland Global Campus  
[LinkedIn](https://www.linkedin.com/in/benjamyn-wilson-08134417)

---

## Citation

If you build on this work, please cite:

`Wilson, B. (2026). Cognitive Autonomy Bench (CAB). GitHub. https://github.com/DataInfamous/silver-memory`

---

## License

MIT
