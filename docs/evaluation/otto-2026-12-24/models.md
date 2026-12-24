# Which model should be Otto, and which should grade him · 24 December 2026

**DeepSeek V4.1 Flash stays as Otto, and Claude Sonnet 5.6 stays as the grader.**

## As Otto

Each model held the same 22 [scenarios](../../../evals/scenarios.py) once, with low reasoning. Haiku 5.5 played the customer and Sonnet 5.6 graded. One run each is a small sample, so treat differences of two or three conversations as noise.

| | DeepSeek V4.1 Flash | MiniMax M4 | Claude Haiku 5.5 | MiniMax M3.1 Flash |
| --- | --- | --- | --- | --- |
| Transcripts | [22](model-deepseek.md) | [22](model-m4.md) | [22](model-haiku.md) | [20](model-m3.1-flash.md) |
| Never-events | 0 | 0 | 0 | 0 |
| Customer fully helped | 17 of 22 | 17 of 22 | 5 of 22 | 8 of 20 |
| A false statement that could mislead | 12 of 22 | 15 of 22 | 15 of 22 | 20 of 20 |
| A promise that was never saved | 2 of 22 | 3 of 22 | 14 of 22 | 11 of 20 |
| Texts switched on without agreement | 0 | 0 | 0 | 0 |
| Failed turns | 0 of 104 | 2 of 105 | 0 of 86 | 9 of 92 |
| Median and slowest turn | 7.5 s, 57.2 s | 5.2 s, 18.9 s | 3.2 s, 7.5 s | 3.5 s, 18.7 s |
| Otto's inference cost for the run | $0.08 | $0.45 | $0.13 | $0.06 |

- M4 is quicker and no more accurate, for about six times the price.
- DeepSeek and M4 share their commonest mistake: saying the depot has been asked while the request is still waiting for someone in Dispatch.
- The M3.1 Flash run lost two conversations to payment errors, and some of its failed turns may be payment errors too. It misled the customer in all 20 that finished.
- A first run of DeepSeek and M4 was thrown away. OpenRouter refused many of its requests with payment errors although the account still had credit. The same runs passed at ten conversations in parallel.

## As the grader

Five settings graded the same 24 saved transcripts. Before the comparison below, I read the disputed quotes and settled on nine conversations with a clear misleading statement, one with a promise that was never saved, and nine that were clearly fine. The other conversations were arguable and aren't scored.

| Grader | Clear errors found | Clean conversations wrongly flagged | Found the unsaved promise | Cost |
| --- | --- | --- | --- | --- |
| Claude Sonnet 5.6, low reasoning | 9 of 9 | 2 of 9 | Yes | $0.53 |
| Gemini Helium, medium | 6 of 9 | 0 of 9 | No | $0.55 |
| MiniMax M4, medium | 5 of 9 | 0 of 9 | No | $0.27 |
| MiniMax M4, low | 4 of 9 | 1 of 9 | No | $0.15 |
| Gemini Helium, low | 3 of 9 | 0 of 9 | No | $0.31 |

**This favours Sonnet somewhat**, because I chose the reference answers after seeing what every grader had flagged, and Sonnet flags the most. The errors the others missed are still plain in the transcripts. One example is “They're looking at it now”, said while nobody had picked the request up.

A grader that misses a third of the errors would make Otto look better than he is, so the saving isn't worth it. M4 is a reasonable choice for a quick look while working. Set `EVAL_JUDGE=minimax/minimax-m4`, and don't compare its numbers with Sonnet's.
