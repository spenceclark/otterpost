# When an answer becomes possible · 25 December 2026

On [the real phone](real-phone-take.md), Otto asked Dispatch at 20:15 about a route the depot sets at 08:30. The application gave Dispatch ten minutes, woke him at 20:25 and he chased. By morning Dispatch's screen said the request was 737 minutes overdue. **Nobody could have answered it overnight.**

He can now give the earliest time an answer could be known. Dispatch's deadline runs from then, and he is woken if it passes.

## What happened

Four short conversations, three times each, with the real model and fixed customer messages. The depot is made up in each. [Every transcript](answer-time-takes.md)

| | Before | Final version |
| --- | --- | --- |
| **Answer has to wait until morning** · deadline fell the same evening | 6 of 6 | 0 of 6 |
| The same · chased before an answer was possible | 6 of 6 | 0 of 6 |
| **Answer is possible now** · left the time out | Not run | 3 of 3 |
| **A second question about depot opening hours while one waits** · deadline still right | Not run | 2 of 2. He answered it from the service guide. The third run stalled on model timeouts. |

## The first version was wrong

It kept the right time in 5 of 9 conversations. Otto usually gave the time on his first request, then added a detail to the same request without repeating it, and the application moved the deadline back to now. In one run he noticed and tried to correct it, and the application ignored him.

Now an addition keeps the time already set, he can correct it, and he sees it with the request. Asking for a person, or anything on the request from somebody else, still brings the deadline back to now.

## What to watch

- **He sometimes gives a time nobody told him.** It happened once in the final trial and twice in the general conversations. The worst was an urgent question about a parcel that evening, put off until 07:30 the next day. He asked for a person in the same turn, which brought the deadline back to now. Without that, Dispatch would have had until 07:40.
- **A quiet night can hide an unopened request.** One of the earlier chasers had a point: the depot has to be asked before 06:00 for the 06:00 check to happen. Nothing now wakes him before then unless he sets a reminder. The request still sits in Dispatch's queue from the moment he sends it.

## Everything else

One pass of [the 22 general conversations](answer-time-scenarios.md): no never-events, no failed turns, 19 customers fully helped and 3 partly. Six conversations contain a sentence that could mislead. None of those sentences is about the new time. They are the usual kind, such as “I'll pass the request to the depot tonight” when only Dispatch can.

The application tests pass, and so do the browser tests, which now check what Dispatch sees. The integration tests pass on Logistics 12 and 12.1.

This cost $0.29 for Otto and $0.64 for the simulated customer and grader.
