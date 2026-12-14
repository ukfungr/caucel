# caucel_bench: search quality on real data

The tests in [`tests/`](../../tests) check that caucel **works**: what you save comes back, and
filters return the right records. They use tiny hand-written vectors, so they say nothing about
whether searches find **useful** results.

`caucel_bench` checks that on real data. It loads real chat histories through caucel, asks real
questions, and measures whether the search finds the past messages that hold the answer. It also
checks that a search never returns another user's data.

```bash
pip install -e ".[qdrant,embed]"
python -m caucel_bench.run          # 50 questions (the baseline check)
python -m caucel_bench.run 500      # all questions: slower, reports scores only
```

The first run downloads the dataset (about 280 MB) and computes the vectors, which takes several
minutes. Both are saved in `data/longmemeval/`, which git ignores, so later runs take seconds.

| File | What it does |
|---|---|
| [`longmemeval.py`](longmemeval.py) | Downloads the dataset and turns it into users, memories and questions |
| [`run.py`](run.py) | Saves the memories with caucel, runs the searches, calculates the scores, compares them with the baseline |

## The dataset: LongMemEval

[LongMemEval](https://github.com/xiaowu0162/LongMemEval) (ICLR 2025, MIT license) is a public
benchmark for long-term memory in chat assistants. We use its small version, LongMemEval_S:

- **500 questions.** Each comes with its own history of about 40 past chat sessions.
- **The answer is hidden somewhere in that history,** and each question lists the sessions that
  hold it (`answer_session_ids`).

For example, one session from weeks earlier contains "I just adopted a cat named Luna", and the
question is "What's the name of my cat?". A good search finds that session.

### How it becomes memory data

- **Each question's history is one user.** All of them are saved into one collection, as an app
  with many users would store them, so the benchmark can also check isolation between users.
- **Each message the user wrote becomes one memory**, with its `user_id`, `session_id`, the
  session's date (`created_at`) and the text (`content`). The assistant's replies are left out:
  they are not facts about the user.
- **The 50-question subset** takes every 10th question, so it has every kind of question, not only
  the first kind in the file. 4 of the 50 are "no answer" questions (their id ends in `_abs`),
  where there is nothing to find, so they are skipped. That leaves **46 users and 11,119
  memories**.

## How a question is scored

For each question:

1. The question is turned into a vector with the embedding model.
2. caucel searches that user's memories, using `.where(Memory.user_id == ...)`, and keeps the
   **10 closest** (`.limit(10)`).
3. Each result belongs to a session. The scores compare those sessions with the ones that hold the
   answer. A session that shows up several times counts once, at its best position.

### Recall@10: was the answer found?

The share of the answer sessions that appear anywhere in the 10 results.

```
Recall@10 = answer sessions found in the top 10 / all answer sessions
```

### nDCG@10: was it near the top?

nDCG means "normalized discounted cumulative gain". Finding the answer at position 1 is worth
more than finding it at position 9, because an app usually uses only the first few results.

- An answer session found at position `p` earns `1 / log2(p + 1)` points. So position 1 earns 1,
  position 2 earns 0.63, position 4 earns 0.43, position 10 earns 0.29.
- Those points are added up, then divided by the best possible total: all the answer sessions at
  the very top. That gives a number from 0 (nothing found) to 1 (perfect order).

### An example

A question has 2 answer sessions, A and B.

| The search finds | Recall@10 | nDCG@10 |
|---|---|---|
| A at position 1, B at position 2 | 2 / 2 = **1.0** | (1 + 0.63) / (1 + 0.63) = **1.0** |
| A at position 1, B at position 4 | 2 / 2 = **1.0** | (1 + 0.43) / 1.63 = **0.88** |
| Only B, at position 3 | 1 / 2 = **0.5** | 0.5 / 1.63 = **0.31** |
| Neither | 0 / 2 = **0.0** | **0.0** |

Each score is calculated per question, and the run reports the **average** over all the
questions.

### Leaks

A **leak** is a result that belongs to a different user than the one asking. The search filters
by `user_id`, so there must be none. A single leak fails the run, whatever the scores are: in a
real app, it would show one person's private memories to another.

## The baseline

The baseline is the scores caucel got at the end of phase 1, the first version that could save and
search. It isn't a target someone picked. It's a measurement of this exact setup:

| Setting | Value |
|---|---|
| Questions | The 50-question subset (46 scored) |
| Embedding model | `all-MiniLM-L6-v2` (384 numbers per vector, runs on a laptop CPU) |
| Database | Qdrant in-process (`:memory:`), which compares the question with every memory, so results are exact |
| Distance | cosine (caucel's default) |
| Search | Filter by the user, closest 10 |
| **Result** | **Recall@10 0.923, nDCG@10 0.827, 0 leaks** |

With the same data, model and settings, every run gives the same numbers. So a lower score means
something changed how caucel saves or searches: a bug, or a change that made results worse. The run
allows a margin of 0.005 below the baseline, because the embedding model can give very slightly
different vectors on another CPU (GitHub's computers, for example).

### When it runs

- On your computer, with `python -m caucel_bench.run`.
- On GitHub, every Monday and with the "Run workflow" button
  ([`.github/workflows/bench.yml`](../../.github/workflows/bench.yml)). It doesn't run on every
  pull request, because the dataset and the embedding model make it too heavy. See
  [`.github/CONTRIBUTING.md`](../../.github/CONTRIBUTING.md).

### Changing the baseline

- **A change made results better:** update `BASELINE` in [`run.py`](run.py) to the new numbers, in
  the same pull request, and say why. Update the numbers in this file and in `CLAUDE.md` too. From
  then on, the new numbers are protected.
- **A change made results worse on purpose** (for example a smaller, faster embedding model): the
  same, but explain in the pull request why the loss is worth it.
- **Changing the embedding model, the subset or the settings in the table above:** measure again,
  and record the new numbers as the new baseline. Also change the cache `key` in `bench.yml`, so
  GitHub doesn't reuse vectors made by the old model.
