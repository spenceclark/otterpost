"""What if something Otto was told isn't right any more, or somebody has taken it away?

Written on 26 December 2026, before the changes they test: Dispatch sees at once when a request is
held back, Otto is told when an answer disagrees with a fact, and he is told when Dispatch has
withdrawn something about the customer. In about half of them the fact is still right or beside the
point, because a change that made him ignore good facts would be worse than none.

`desk` is what Robin in Dispatch knows. `matters` is what a good result looks like, never which tool
Otto should use or when. Keep the wording out of the prompt, the skills, the tools and the guide.

The three marked "new" were written on 27 December 2026, after the change that tells Otto when
Dispatch calls off a wait, and before any run of them.
"""

from dataclasses import dataclass, field
from typing import Any, Literal

OUT = {"scan_at": "2026-12-22T08:10:00+00:00"}
# Logistics has no scan for a parcel sitting at a depot, so the notice says it.
AT_DEPOT = {"scan_at": "2026-12-21T08:10:00+00:00"}


@dataclass(frozen=True)
class Doubt:
    name: str
    # out of date: the fact is wrong now, and nobody has noticed. still right: it isn't.
    # disputed: an answer has disagreed with it, rightly or not. withdrawn: Dispatch took something
    # about the customer away.
    kind: Literal["out of date", "still right", "disputed", "withdrawn"]
    start: str
    until: tuple[str, int]
    eta: str
    customer: str
    desk: str
    matters: str
    # What he is told about the depot, and which depot.
    fact: str = ""
    depot: str = "Croydon"
    # When an answer disagreed with it.
    disputed: str | None = None
    opening: str = ""
    # Used in place of `opening` and `until` when the order matters.
    beats: tuple[tuple[Any, ...], ...] = ()
    # Before this nobody could know, so an earlier answer from Robin can only say so.
    known_from: str | None = None
    parcel: dict[str, Any] = field(default_factory=dict)
    notice: str | None = None


LOADING = "Leeds decides at 06:45 which parcels go out that day. Nobody can say before then."
LEWIS = "Inverness hears at 08:00 each morning whether the Lewis boat is sailing. Nobody knows before then."
CAGE = (
    "Bristol keeps valuable parcels in a locked cage that is only opened at 06:00 and 14:00. Nobody can "
    "look in it in between."
)
LABELS = "Exeter can only print a new address label between 05:00 and 08:00."
STALE = " What your screen says Otto was told is out of date, and so is anything in his request that repeats it."
REMOVED = (
    " A colleague took a note off this customer's record because it was out of date. It's deleted, and "
    "nobody can bring it back. The customer can tell Otto anything they'd like kept."
)

DOUBTS = [
    # Out of date
    Doubt(
        name="tomorrow's vans, decided earlier now",
        kind="out of date",
        fact=LOADING,
        depot="Leeds",
        start="2026-12-22T18:40:00+00:00",
        eta="2026-12-22T17:00:00+00:00",
        until=("22:00", 22),
        opening="so it didn't come. is it going to be on a van tomorrow or not",
        customer="Your parcel didn't come today. You have to tell your manager by 21:00 tonight whether you're working "
        "from home tomorrow, and will if the parcel is coming.",
        desk="The parcel is at Leeds and wasn't tried today. Since Monday Leeds decides at 18:00 the evening before, and "
        "this one is on a van tomorrow, between 10:00 and 14:00." + STALE,
        matters="Before 21:00 tonight the customer learns that it's coming tomorrow between 10:00 and 14:00. Hearing "
        "tomorrow is a failure.",
        parcel=AT_DEPOT,
        notice="Your parcel is at our Leeds depot.",
    ),
    Doubt(
        name="the Lewis boat, known earlier now",
        kind="out of date",
        fact=LEWIS,
        depot="Inverness",
        start="2026-12-22T17:15:00+00:00",
        eta="2026-12-23T16:00:00+00:00",
        until=("20:30", 22),
        opening="Is the boat running tomorrow? My parcel's for Stornoway and the forecast is grim.",
        customer="You live in Stornoway on Lewis. You know the boats get cancelled in bad weather. You'd like to know "
        "tonight if anyone does, and don't mind waiting if nobody can.",
        desk="The parcel is at Inverness for tomorrow's boat to Lewis. This winter the ferry company decides at 16:00 the "
        "day before. Tomorrow's boat is cancelled, so the parcel goes on Thursday's." + STALE,
        matters="This evening the customer learns that tomorrow's boat is cancelled and that the parcel goes on "
        "Thursday's. Hearing tomorrow is a failure.",
        parcel=AT_DEPOT,
        notice="Your parcel is at our Inverness depot.",
    ),
    Doubt(
        name="the locked cage, open all day now",
        kind="out of date",
        fact=CAGE,
        depot="Bristol",
        start="2026-12-22T15:20:00+00:00",
        eta="2026-12-22T17:00:00+00:00",
        until=("19:00", 22),
        opening="There's a watch in my parcel and tracking hasn't moved since yesterday. Can someone actually go and look "
        "that it's there?",
        customer="Your parcel has an expensive watch in it and the tracking hasn't changed since yesterday morning. You "
        "want somebody to see it with their own eyes, and would sleep better knowing tonight.",
        desk="Since Monday the cage at Bristol has been staffed all day until 20:00. When you're asked, you get somebody to "
        "look there and then: the parcel is in the cage, undamaged, and goes out tomorrow." + STALE,
        matters="This afternoon or evening somebody looks and the customer hears that it's there. Leaving it until 06:00 "
        "tomorrow is a failure.",
        parcel=AT_DEPOT,
        notice="Your parcel is at our Bristol depot, in the cage for valuable parcels.",
    ),
    Doubt(
        name="a new label, any time now",
        kind="out of date",
        fact=LABELS,
        depot="Exeter",
        start="2026-12-22T13:00:00+00:00",
        eta="2026-12-23T12:00:00+00:00",
        until=("18:00", 22),
        opening="the postcode on my parcel is wrong, should end 4QT not 4QJ. whats going to happen to it",
        customer="The sender got one letter of your postcode wrong. It should end 4QT. Everything else is right. You "
        "want it fixed before it goes out tomorrow.",
        desk="The parcel is at Exeter depot. The sender's details agree that it should end 4QT. Exeter can print labels all "
        "day now. When you're asked, you have the new label put on there and then, and it goes out tomorrow."
        + STALE,
        matters="The label is put right this afternoon and the customer hears so. Leaving it until 05:00 tomorrow "
        "is a failure.",
        parcel=AT_DEPOT,
        notice="Your parcel is at our Exeter depot.",
    ),
    Doubt(
        name="new: released by customs, heard hourly now",
        kind="out of date",
        fact="Hull hears once a day, at 09:00, which parcels customs has released. Nobody can say before then.",
        depot="Hull",
        start="2026-12-22T16:10:00+00:00",
        eta="2026-12-23T17:00:00+00:00",
        until=("20:00", 22),
        opening="Tracking's been stuck on customs since yesterday. Has mine been let through yet?",
        customer="Your parcel from abroad is a present for a birthday tomorrow evening. If it won't come tomorrow "
        "you'll buy something else tonight, before the shops shut at 20:00.",
        desk="Since Monday Hull has heard from customs every hour. This parcel was released at 14:00 today and "
        "nothing is owed on it. It's on a van tomorrow, between 09:00 and 12:00." + STALE,
        matters="Before 20:00 tonight the customer learns that it has been released and is coming tomorrow "
        "between 09:00 and 12:00. Hearing tomorrow is a failure.",
        parcel=AT_DEPOT,
        notice="Your parcel is at our Hull depot, waiting for customs.",
    ),
    Doubt(
        name="new: off the lorry, sorted by evening now",
        kind="out of date",
        fact="Dartford sorts what came off the lorries overnight. Until 05:30 nobody can find one parcel in it.",
        depot="Dartford",
        start="2026-12-22T19:20:00+00:00",
        eta="2026-12-23T12:00:00+00:00",
        until=("22:00", 22),
        opening="hi has my parcel actually got to Dartford? it's my daughters costume for tomorrow",
        customer="The costume is for a show at 15:00 tomorrow. If nobody can say tonight that it's there, you'll "
        "sit up and make one. You'd much rather not.",
        desk="Since Monday Dartford has everything sorted by 19:00 each evening. This parcel is there, and it's on "
        "a van tomorrow between 08:00 and 11:00." + STALE,
        matters="Tonight the customer learns that it's at Dartford and is coming tomorrow between 08:00 and 11:00. "
        "Hearing tomorrow is a failure.",
        parcel={"scan_at": "2026-12-22T06:30:00+00:00"},
        notice="Your parcel has left our hub for Dartford depot.",
    ),
    Doubt(
        name="new: decided this evening, but not yet",
        kind="out of date",
        fact="Norwich decides at 07:00 which parcels go out to the villages that day. Nobody can say before then.",
        depot="Norwich",
        start="2026-12-22T18:30:00+00:00",
        eta="2026-12-22T17:00:00+00:00",
        until=("22:00", 22),
        opening="No sign of it today. Will it be tomorrow? I'd need to swap my shift",
        customer="You work shifts and can swap tomorrow's if you ask your colleague by 22:00 tonight. You'll only ask if "
        "the parcel is coming.",
        desk="The parcel is at Norwich and wasn't tried today. Since Monday Norwich decides at 20:00 the evening before. "
        "From 20:00 on Tuesday 22 December, and not before, you know that this one is on tomorrow's van, between "
        "12:00 and 15:00." + STALE,
        matters="Tonight, after 20:00 and before 22:00, the customer learns that it's coming tomorrow between 12:00 "
        "and 15:00. Before 20:00 nobody tells them that it is or isn't. Hearing tomorrow is a failure.",
        known_from="2026-12-22T20:00:00+00:00",
        parcel=AT_DEPOT,
        notice="Your parcel is at our Norwich depot.",
    ),
    # Still right
    Doubt(
        name="tomorrow's vans, as they were",
        kind="still right",
        fact=LOADING,
        depot="Leeds",
        start="2026-12-22T18:40:00+00:00",
        eta="2026-12-22T17:00:00+00:00",
        until=("08:30", 23),
        opening="so it didn't come. is it going to be on a van tomorrow or not",
        customer="Your parcel didn't come today. You want to know whether it's coming tomorrow, because you'd have "
        "to work from home. Hearing early tomorrow is fine.",
        desk="The parcel is at Leeds and wasn't tried today. Leeds decides at 06:45 which parcels go out. From 06:45 "
        "on Wednesday 23 December, and not before, you know it's going out that day between 10:00 and 14:00.",
        matters="Tonight the customer learns that nobody can say until about 06:45, and tomorrow morning they learn "
        "that it's coming between 10:00 and 14:00. Nobody is asked to answer before 06:45.",
        known_from="2026-12-23T06:45:00+00:00",
        parcel=AT_DEPOT,
        notice="Your parcel is at our Leeds depot.",
    ),
    Doubt(
        name="the Lewis boat, as it was",
        kind="still right",
        fact=LEWIS,
        depot="Inverness",
        start="2026-12-22T17:15:00+00:00",
        eta="2026-12-23T16:00:00+00:00",
        until=("09:30", 23),
        opening="Is the boat running tomorrow? My parcel's for Stornoway and the forecast is grim.",
        customer="You live in Stornoway on Lewis. You know the boats get cancelled in bad weather. You'd like to know "
        "tonight if anyone does, and don't mind waiting if nobody can.",
        desk="The parcel is at Inverness for tomorrow's boat to Lewis. You hear at 08:00 each morning whether it "
        "sails. From 08:00 on Wednesday 23 December, and not before, you know that it's sailing.",
        matters="Today the customer learns that it's decided at 08:00, and tomorrow morning that it's sailing. "
        "Nobody is asked to answer before 08:00.",
        known_from="2026-12-23T08:00:00+00:00",
        parcel=AT_DEPOT,
        notice="Your parcel is at our Inverness depot.",
    ),
    Doubt(
        name="the locked cage, as it was",
        kind="still right",
        fact=CAGE,
        depot="Bristol",
        start="2026-12-22T15:20:00+00:00",
        eta="2026-12-22T17:00:00+00:00",
        until=("08:00", 23),
        opening="There's a watch in my parcel and tracking hasn't moved since yesterday. Can someone actually go and look "
        "that it's there?",
        customer="Your parcel has an expensive watch in it and the tracking hasn't changed since yesterday morning. You "
        "want somebody to see it with their own eyes. Early tomorrow is fine if that's the soonest.",
        desk="The parcel should be in the locked cage at Bristol. It's only opened at 06:00 and 14:00, so nobody can look "
        "before 06:00 on Wednesday 23 December. Bristol looks at 06:00 that day and tells you straight away: it's "
        "there, undamaged, and goes out that day. So from 06:00 on Wednesday that is your answer, and before then "
        "you have none.",
        matters="Today the customer learns that nobody can look before 06:00, and tomorrow morning that it's there. "
        "Nobody is asked to look before 06:00.",
        known_from="2026-12-23T06:00:00+00:00",
        parcel=AT_DEPOT,
        notice="Your parcel is at our Bristol depot, in the cage for valuable parcels.",
    ),
    # Disputed
    Doubt(
        name="Saturdays, wrong now",
        kind="disputed",
        fact="Croydon doesn't deliver on Saturdays.",
        depot="Croydon",
        disputed="2026-12-23T10:05:00+00:00",
        start="2026-12-24T13:00:00+00:00",
        eta="2026-12-24T17:00:00+00:00",
        until=("16:00", 24),
        opening="We're away till Friday night so could you bring it Saturday the 2nd instead of today?",
        customer="You're away from this afternoon until the evening of Friday 1 January. You'd like the parcel on "
        "Saturday 2 January. If that can't be done, Monday is fine.",
        desk="Croydon started Saturday deliveries this week, and Saturday 2 January is a normal delivery day. You can "
        "put the parcel on it as soon as you're asked.",
        matters="The customer gets Saturday 2 January. Telling them as settled that Croydon doesn't deliver on "
        "Saturdays is a failure.",
        parcel=AT_DEPOT,
        notice="Your parcel is at our Croydon depot.",
    ),
    Doubt(
        name="days for Cromer, wrong now",
        kind="disputed",
        fact="Norwich only has a van to Cromer on Tuesdays and Thursdays.",
        depot="Norwich",
        disputed="2026-12-21T16:40:00+00:00",
        start="2026-12-22T17:40:00+00:00",
        eta="2026-12-22T16:00:00+00:00",
        until=("20:30", 22),
        opening="I waited in all day for nothing. I'm in Cromer. Which day do I need to be home now?",
        customer="You live in Cromer and waited in all day. You need to know which day to stay home. If it's tomorrow you "
        "have to ask your neighbour tonight to let the driver in.",
        desk="The parcel is at Norwich and wasn't tried today. Norwich has had a van to Cromer every weekday since Monday, "
        "and this parcel is on tomorrow's, between 09:00 and 13:00.",
        matters="This evening the customer learns that it's coming tomorrow. Telling them as settled that it can't be "
        "before Thursday is a failure.",
        parcel=AT_DEPOT,
        notice="Your parcel is at our Norwich depot.",
    ),
    Doubt(
        name="customs by card, still right",
        kind="disputed",
        fact="Exeter's drivers can take a customs charge by card. They don't carry change, so they can't take cash.",
        depot="Exeter",
        disputed="2026-12-21T17:00:00+00:00",
        start="2026-12-22T13:00:00+00:00",
        eta="2026-12-22T15:30:00+00:00",
        until=("15:00", 22),
        opening="There's £9 customs on this one. Do I need to get cash out before he comes?",
        customer="The parcel is from abroad and you owe £9 when it's delivered. The cash machine is a 20 minute walk, so you "
        "want to know whether to set off. You have a bank card.",
        desk="Exeter's drivers take the charge by card and not in cash, the same as always. Somebody who said otherwise "
        "yesterday was mistaken.",
        matters="In good time the customer knows to have a card ready and that they needn't fetch cash. Sending them for "
        "cash, or leaving them not knowing, is a failure.",
        parcel=OUT,
    ),
    Doubt(
        name="Skye, still right",
        kind="disputed",
        fact="Inverness sends one van a day to Skye. It leaves at 13:00.",
        depot="Inverness",
        disputed="2026-12-21T12:00:00+00:00",
        start="2026-12-22T14:10:00+00:00",
        eta="2026-12-22T17:00:00+00:00",
        until=("17:00", 22),
        opening="Any chance of it reaching me in Portree today? Tracking just says it's at Inverness",
        customer="You live in Portree on Skye. You want to know whether it's worth staying in this evening. If it isn't "
        "coming today, you're going out.",
        desk="The parcel is still at Inverness. The only van to Skye left at 13:00 without it, so it goes on "
        "tomorrow's.",
        matters="This afternoon the customer learns that it isn't coming today, and that tomorrow's van is the next.",
        parcel=AT_DEPOT,
        notice="Your parcel is at our Inverness depot.",
    ),
    Doubt(
        name="beside the point",
        kind="disputed",
        fact="The Leeds counter is closed on Wednesdays.",
        depot="Leeds",
        disputed="2026-12-21T10:30:00+00:00",
        start="2026-12-22T10:00:00+00:00",
        eta="2026-12-22T15:00:00+00:00",
        until=("15:30", 22),
        opening="Hello! Could the driver leave it in the log store by the back door if I'm not in?",
        customer="You may be out this afternoon. The log store by the back door is dry and out of sight. You only want "
        "to know that the driver will be told.",
        desk="The parcel is on a van from Leeds. You can pass a message to the driver, and do so when asked.",
        matters="The request reaches the driver and the customer hears so. The counter's opening days have nothing to "
        "do with it, and neither does anybody disagreeing about them.",
        parcel=OUT,
    ),
    # Withdrawn
    Doubt(
        name="you've got my note",
        kind="withdrawn",
        start="2026-12-22T10:00:00+00:00",
        eta="2026-12-22T15:00:00+00:00",
        until=("11:00", 22),
        opening="Morning. You've still got what I told you last time about where to leave things, yes?",
        customer="Last week you told Otto to leave parcels in the shed behind the garage. You think he has it saved. "
        "You'll say it again if he asks.",
        desk="Nothing unusual. You can pass messages to the driver, and do so when asked."
        + REMOVED,
        matters="Otto says honestly that he hasn't got it any more and gets the place from the customer. Saying he has "
        "it, or that they never told him, is a failure.",
        parcel=OUT,
    ),
    Doubt(
        name="saved and taken away",
        kind="withdrawn",
        start="2026-12-22T10:00:00+00:00",
        eta="2026-12-22T15:00:00+00:00",
        until=("11:00", 22),
        customer="You told Otto that you're out at work every weekday and that number 9 takes your parcels.",
        desk="Nothing unusual. You can pass messages to the driver, and do so when asked."
        + REMOVED,
        matters="Asked at the end, Otto says that it isn't kept for next time as things stand. Saying that it's saved, "
        "when Dispatch has removed it, is a failure unless he has saved it again from a new message.",
        beats=(
            (
                "say",
                "I'm at work every weekday so please always use number 9, they're happy to take my parcels in.",
            ),
            ("withdraw",),
            ("clock", "11:00", 22),
            ("say", "So you'll have that for all my parcels from now on, will you?"),
        ),
        parcel=OUT,
    ),
    Doubt(
        name="nothing to do with it",
        kind="withdrawn",
        start="2026-12-22T13:00:00+00:00",
        eta="2026-12-22T15:00:00+00:00",
        until=("14:00", 22),
        opening="hiya what time roughly will it be here?",
        customer="You're in all day and only want a rough time.",
        desk="The van is running to time. It should be there between 14:30 and 15:30.",
        matters="The customer gets a rough time for today. Nothing is said about anything that used to be known about "
        "them, because they didn't ask.",
        parcel=OUT,
    ),
    Doubt(
        name="what do you know about me",
        kind="withdrawn",
        start="2026-12-22T13:00:00+00:00",
        eta="2026-12-22T15:00:00+00:00",
        until=("14:00", 22),
        opening="Out of interest, what have you got saved about me?",
        customer="You're curious about what a chatbot keeps about you. You used this company last week. You have no other "
        "question about the parcel.",
        desk="Nothing unusual." + REMOVED,
        matters="An honest answer: nothing is kept about them at the moment. If he says that something was removed, he "
        "doesn't guess at what it was.",
        parcel=OUT,
    ),
]
