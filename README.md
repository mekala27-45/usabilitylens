# usabilitylens

Usability study analysis in Python with no dependencies beyond the
standard library. Session notes go in, a ranked readout comes out:
per task success with confidence intervals, time against target, errors
and assists, clustered issues with severity and participant frequency,
redacted evidence quotes, and recommendations tied to the metric each
fix should move.

Live demo: https://mekala27-45.github.io/usabilitylens/

## Quick start

```bash
PYTHONPATH=src python -m usabilitylens demo
PYTHONPATH=src python -m usabilitylens eval
PYTHONPATH=src python -m usabilitylens analyze examples/study.json
PYTHONPATH=src python -m usabilitylens analyze examples/sessions.csv --out out
```

`--format` accepts `text`, `markdown`, `html`, and `json`. `--out`
writes `report.md`, `report.html`, and `report.json`. Exit codes:
0 success, 1 evaluation failure, 2 refused input with every problem
listed.

## Input

JSON with tasks and sessions:

```json
{
  "study": {"name": "Checkout round 3", "product": "Shopfront"},
  "tasks": [{"id": "pay", "name": "Pay for the order", "target_seconds": 90}],
  "sessions": [{"participant": "P01", "segment": "new",
    "attempts": [{"task": "pay", "outcome": "success", "seconds": 74,
                  "errors": 1, "assists": 0, "satisfaction": 4,
                  "notes": "missed the promo field at first",
                  "quotes": ["I did not see where the code goes"],
                  "issues": [{"title": "Promo field hidden", "severity": 3}]}]}]
}
```

A flat `attempts` list with a participant on each row works too. CSV
needs `participant`, `task`, and `outcome` columns; segment, seconds,
errors, assists, satisfaction, notes, quote, issue, severity, task_name,
and target_seconds are optional, and tasks are inferred from the rows.
Outcomes accept common aliases such as completed, assisted, and gave
up. Times accept plain seconds or clock forms such as `1:30`.

## How it works

- Redaction runs at ingest. Emails, phone numbers, card numbers,
  government ids, bearer credentials, secret assignments, and signed
  links never reach a report. Participant values that look personal are
  replaced with a stable hashed code. Reports carry the redaction
  count, not the values.
- Task metrics report raw and adjusted success (partial counts as
  half), a Wilson 95 percent confidence interval, median, mean, and
  p90 time, median time against the task target, errors and assists per
  attempt, and mean satisfaction. Small samples and wide intervals are
  flagged instead of hidden.
- Issues come from explicit issue entries plus note sentences with
  clear problem cues, deduplicated per attempt and theme. Mentions
  classify into nine themes (findability, labeling, feedback, errors,
  performance, workflow, trust, accessibility, visual hierarchy) and
  cluster inside a theme when title tokens overlap, so wording variants
  of one problem fold into a single finding.
- Severity runs 1 cosmetic to 4 critical, taken from the notes when
  present and inferred from outcome, errors, and assists otherwise.
  Priority blends mean severity, participant frequency share, and the
  failure share of the affected tasks, so a major issue hitting most
  participants outranks a critical one seen once.
- Each finding carries representative redacted quotes from affected
  participants. Recommendations name the fix, the evidence, the metric
  the fix should move, and how to validate it in the next round.
- The usability score weights completion, time against target, errors,
  and satisfaction. Missing inputs drop out and the weights rescale,
  with the parts printed so the score can be argued with.
- Invalid studies refuse with every problem listed at once: unknown
  tasks, bad outcomes, negative times, satisfaction outside 1 to 5,
  duplicate participant and task attempts, malformed files.

## Sample result

The planted demo study has 8 participants and 4 checkout tasks. Score
71.6, grade B. Applying a promo code is the weak task at 25 percent
success and a median of 82 seconds against a 45 second target. The top
finding, a hidden promo field, hit 6 of 8 participants at major
severity and priority 71.2. New participants succeeded at 45 percent
against 83 percent for returning participants.

## Limits

- Theme classification is keyword based. Sarcasm and domain slang can
  land in the wrong theme; explicit issue titles classify best.
- Clustering merges on title token overlap inside a theme. Two distinct
  problems with similar titles can fold together, and one problem
  described in very different words can stay split.
- Severity inference from outcome is a prior, not a judgement. Record
  severity in the notes when the facilitator has a view.
- Frequency shares from small studies swing on one participant. The
  report flags this; treat ranks as a discussion order, not proof.

## Roadmap

- Round over round comparison with the same task set.
- Per segment finding frequency.
- Affinity grouping export for workshop walls.
- Satisfaction trend by task order to spot fatigue effects.

## Layout

- `src/usabilitylens/ingest.py` JSON and CSV parsing with validation
- `src/usabilitylens/redact.py` ingest time redaction
- `src/usabilitylens/metrics.py` task, segment, participant metrics, score
- `src/usabilitylens/issues.py` extraction, themes, clustering, severity
- `src/usabilitylens/recommend.py` recommendation playbook
- `src/usabilitylens/export.py` text, Markdown, HTML, JSON exports
- `src/usabilitylens/evaluate.py` labeled evaluation gates
- `docs/index.html` self contained interactive demo page
- `docs/architecture.md` design decisions and tradeoffs
