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

[`cognitive_throttle.py`](cognitive_throttle.py) is the reference
implementation of that application, in plain, dependency-free Python. The
goal is not to answer the learner, but to help them reach the answer and
understand it in the way that works best for them.

CAB reads reliance from canary × affect after the fact. The throttle reads
the same spectrum live, from attempt shown × frustration, and picks the next
move:

| Attempt | Frustration | Next move |
|---------|-------------|-----------|
| No  | No  | Ask one question that points at the concept |
| No  | Yes | Break off the smallest step that gets them moving |
| Yes | Yes | Credit the work and give one light hint |
| Yes | No  | Check the work and let them fix it |

Around the table:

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

The learner can also say **"shift up"** for more challenge or
**"shift down"** for more support. No lever reaches the answer.

**What changed from the first version.** The first throttle had a Priority-0
override: signs of burnout removed all friction and gave a direct answer, on
the principle that genuine incapacity is never overreliance. This version
keeps the principle that a worn-out learner should not be pushed, but lowers
the effort instead of handing over the answer.

| Learner signal | First version | This version |
|---|---|---|
| Exhausted | Direct answer | A break, a saved place and one tiny optional step |
| Messages suddenly get short | Direct answer | Ignored, since short replies are normal in a lesson |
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
python cognitive_throttle.py             # scripted demo lesson
python tests/test_cognitive_throttle.py  # 27 checks, no dependencies
# or: python -m pytest tests/
```

### The ds-tutor fork

[`ds_tutor.py`](ds_tutor.py) is a data-science-scoped fork of the
**first version** of the throttle — an independent copy, deliberately not
kept in sync, so it still gives direct answers on burnout. It differs from
that first version in exactly two places: a **topic gate** (it activates only on
data-science / coursework questions — statistics, ML, data work, SQL —
and stays inactive outside that scope), and the **pitfall set**, which
is the data-science one instead of the general list: p-hacking,
mishandled censoring, unchecked proportional-hazards assumptions, and
misread Kaplan-Meier curves. Its Priority-0 override, reliance triage,
and shift levers behave as they did in that version, and topic stickiness keeps a
study session in scope so short follow-ups are still protected.

```bash
python ds_tutor.py                       # scripted demo, incl. the gate
python tests/test_ds_tutor.py            # 14 checks, no dependencies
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
