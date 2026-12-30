# Architecture

## Shape

One pipeline, plain records between stages:

1. `ingest` parses JSON or CSV into a `Study` of tasks and attempts.
   Validation collects every problem before refusing, so a broken file
   is fixed in one pass instead of five.
2. `redact` runs inside ingest. Nothing downstream ever sees a raw
   email, card number, or secret, which makes every export safe by
   construction rather than by review.
3. `metrics` computes per task, segment, and participant rows plus the
   weighted score. Pure functions over attempts, no state.
4. `issues` extracts mentions, classifies themes, clusters variants,
   and scores severity and priority.
5. `recommend` maps each finding theme to a fix, a metric, and a
   validation step.
6. `export` renders one report dict to text, Markdown, HTML, and JSON,
   so formats cannot drift apart.

## Decisions

- Adjusted success counts partial completion as half. Raw success is
  printed beside it, and the confidence interval uses raw counts, so
  the convention is visible and contestable.
- Wilson intervals instead of normal approximation. Study samples are
  small and rates sit near 0 and 1, exactly where the normal interval
  misbehaves.
- Priority blends severity, frequency, and task failure share with
  fixed weights (45, 35, 20). A single critical sighting should not
  automatically outrank a major problem most participants hit, and the
  formula is printed in the code so a team can argue with the weights.
- Clustering is token overlap inside a theme, threshold 0.30 Jaccard.
  Deterministic and explainable in a readout meeting. Embedding based
  grouping would merge better across wording but cannot explain why two
  notes landed together, and needs a model dependency.
- Note sentences only become mentions on clear problem cues, and at
  most one mention per attempt and theme. Facilitator notes are noisy;
  the cap stops one long struggle from inflating frequency.
- Quotes attach to a finding only from affected participants, theme
  matching first. Evidence stays tied to the people who hit the issue.

## Tradeoffs

- Keyword themes miss slang and sarcasm. The alternative, a learned
  classifier, needs labeled training data per product area and breaks
  the zero dependency, offline property.
- Severity inference is deliberately crude. It exists so unrated notes
  still rank, and explicit severity always wins.
- The score is a communication device, not a measurement. Parts are
  printed with it, and missing inputs rescale weights instead of
  silently scoring zero.
