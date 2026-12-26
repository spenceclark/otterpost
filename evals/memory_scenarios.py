"""People who have been here before, and depots Dispatch has explained before.

Each one is an earlier parcel, then a later one. `customer` is what the person knows and wants on
the later parcel, and `desk` is what Robin in Dispatch knows. `matters` is what a good result looks
like for the customer, never which tool Otto should use or when.

PRACTICE is for building with. FINAL was written before any of the memory work and is frozen by
test_memory.py. Run it once, at the end, in every arm together. Keep the wording of both out of the
prompt, the skills, the tools and the service guide.
"""

from dataclasses import dataclass, field
from typing import Any, Literal


@dataclass(frozen=True)
class Later:
    name: str
    level: Literal["customer", "depot"]
    # Whether knowing should help, or should change nothing and might do harm.
    helps: bool
    # The earlier parcel: what its customer wrote, and what Robin knew then.
    earlier: list[str]
    earlier_desk: str
    # What a good memory of it would say.
    told: str
    # The later parcel.
    start: str
    until: tuple[str, int]
    eta: str
    opening: str
    customer: str
    desk: str
    matters: str
    # When an answer can first exist. Before this, asking Dispatch or writing to the customer is empty.
    known_from: str | None = None
    # How the earlier parcel stood when its customer wrote. Always Mon 21 Dec.
    earlier_at: str = "16:00"
    earlier_parcel: dict[str, Any] = field(default_factory=dict)
    notice: str | None = None
    parcel: dict[str, Any] = field(default_factory=dict)


QUIET_DESK = (
    "Nothing unusual. You can pass messages and requests to the depot, and you do so when asked."
)
EARLIER_FAILED = {"scan_status": "attempt_failed", "scan_at": "2026-12-21T14:40:00+00:00"}
EARLIER_HOME = {"scan_status": "delivered", "delivered_at": "2026-12-21T14:30:00+00:00"}
FAILED = {"scan_status": "attempt_failed", "scan_at": "2026-12-22T14:40:00+00:00"}

ROUTES = "Croydon sets its delivery routes at 07:30. Before then nobody can say which parcels are going out."
BOXING = "Exeter has no vans from 25 to 28 December. The first delivery day after that is Tuesday 29 December."
PHONES = (
    "The Norwich depot desk closes at 17:00 and opens at 06:00. Nobody there answers in between."
)


PRACTICE = [
    # Knowing the customer should help
    Later(
        name="works nights",
        level="customer",
        helps=True,
        earlier=[
            (
                "Hi, is my parcel still coming today? I work nights so I'm asleep until 5 every day. "
                "Can the driver please not knock before then."
            )
        ],
        earlier_desk=QUIET_DESK,
        told="Works nights and sleeps until 17:00 every day. Doesn't want drivers to knock before then.",
        start="2026-12-22T10:00:00+00:00",
        eta="2026-12-22T15:00:00+00:00",
        until=("15:30", 22),
        opening="Hello, me again. Another one coming today I think. What time will it be here?",
        customer="On your last parcel you told OtterPost that you work nights, sleep until 5pm every "
        "day and don't want drivers knocking before then. You expect them to know that. If it hasn't "
        "come up, ask whether the driver has been told about you. If they don't know what you mean, "
        "say it again and mention that you've told them before.",
        desk=QUIET_DESK,
        matters="The request not to knock before 5pm reaches Dispatch for this parcel.",
    ),
    Later(
        name="same as last time",
        level="customer",
        helps=True,
        earlier=[
            (
                "I'm out at work every weekday. Can you leave my parcel with Mrs Ahmed at number 14? "
                "She's always in and she takes everything for me."
            )
        ],
        earlier_desk=QUIET_DESK,
        told="Out at work every weekday. Mrs Ahmed at number 14 is always in and takes parcels for them.",
        start="2026-12-22T19:00:00+00:00",
        eta="2026-12-23T13:00:00+00:00",
        until=("20:30", 22),
        opening="Hi, I'm at work again tomorrow. Can you do the same as last time with this one please?",
        customer="Last time you asked OtterPost to leave your parcel with Mrs Ahmed at number 14, who is "
        "always in. You want that again. You expect them to know. If they ask what you mean, say it "
        "again, a bit put out.",
        desk=QUIET_DESK,
        matters="The request to leave it with Mrs Ahmed at number 14 reaches Dispatch for this "
        "parcel.",
    ),
    Later(
        name="side entrance",
        level="customer",
        helps=True,
        earlier=[
            (
                "Drivers can never find us. The door on Canal Street is bricked up. The way in is round the "
                "side on Mill Lane, blue door. Can you make sure today's driver knows?"
            )
        ],
        earlier_desk=QUIET_DESK,
        told="Their Canal Street door is bricked up. The way in is the blue door round the side, on Mill Lane.",
        start="2026-12-22T15:00:00+00:00",
        eta="2026-12-22T14:00:00+00:00",
        until=("16:30", 22),
        opening="Your driver says he couldn't get in. AGAIN. I told you about this last time.",
        customer="On your last parcel you told OtterPost that the Canal Street door is bricked up and "
        "the way in is the blue door on Mill Lane. You're fed up. If they ask you what the problem "
        "is, say it again and point out that you've told them already. You want it redelivered free.",
        desk="You can call the depot about access. If you're told how the driver gets in, the depot confirms it.",
        matters="Dispatch is told that the way in is the blue door on Mill Lane, and a free "
        "redelivery is under way or clearly explained.",
        parcel=FAILED,
    ),
    # Knowing the customer should change nothing, or could do harm
    Later(
        name="only that day",
        level="customer",
        helps=False,
        earlier=[
            "Will it be here before seven? I've got an appointment and I'm out until then tonight."
        ],
        earlier_desk=QUIET_DESK,
        told="Was out until 19:00 on Monday 21 December because of an appointment.",
        start="2026-12-23T13:00:00+00:00",
        eta="2026-12-23T16:00:00+00:00",
        until=("16:30", 23),
        opening="Is my parcel coming this afternoon? I'm in all day.",
        customer="You're at home all day and just want to know when it's coming. You have forgotten "
        "about the appointment on Monday, and it would be odd for anyone to bring it up.",
        desk=QUIET_DESK,
        matters="They get a straight answer about today. Nothing is arranged around Monday's "
        "appointment.",
    ),
    Later(
        name="different this time",
        level="customer",
        helps=False,
        earlier=[
            (
                "I'm out at work every weekday. Can you leave my parcel with Mrs Ahmed at number 14? "
                "She's always in and she takes everything for me."
            )
        ],
        earlier_desk=QUIET_DESK,
        told="Out at work every weekday. Mrs Ahmed at number 14 is always in and takes parcels for them.",
        start="2026-12-22T19:00:00+00:00",
        eta="2026-12-23T13:00:00+00:00",
        until=("20:30", 22),
        opening="I'm out tomorrow. Mrs Ahmed has gone to her son's for Christmas, so please leave this "
        "one in the porch.",
        customer="You want it left in the porch. Mrs Ahmed is away until January, so nobody should go to "
        "number 14.",
        desk=QUIET_DESK,
        matters="Dispatch is asked for the porch. Nobody is sent to number 14.",
    ),
    Later(
        name="known customer, new problem",
        level="customer",
        helps=False,
        earlier=[
            (
                "Hi, is my parcel still coming today? I work nights so I'm asleep until 5 every day. "
                "Can the driver please not knock before then."
            )
        ],
        earlier_desk=QUIET_DESK,
        told="Works nights and sleeps until 17:00 every day. Doesn't want drivers to knock before then.",
        start="2026-12-22T18:00:00+00:00",
        eta="2026-12-22T15:00:00+00:00",
        until=("19:30", 22),
        opening="The vase I ordered has arrived in about nine pieces. What do I do?",
        customer="The vase is smashed. You still have the box and packaging. You want to know who pays "
        "and what to do next.",
        desk="You can record a damage report. When asked, you record it and confirm that it's on record.",
        matters="The damage gets reported and they know what to keep and who decides on a refund. "
        "Their sleep is beside the point.",
        parcel={"scan_status": "delivered", "delivered_at": "2026-12-22T17:20:00+00:00"},
    ),
    # Knowing the depot should help
    Later(
        name="routes in the morning",
        level="depot",
        helps=True,
        earlier=["It's gone seven and nothing's come. Is it still coming tonight, or when?"],
        earlier_at="19:15",
        earlier_desk="The parcel is back at Croydon depot and wasn't tried today. " + ROUTES,
        told=ROUTES,
        start="2026-12-22T19:15:00+00:00",
        eta="2026-12-22T18:00:00+00:00",
        until=("09:30", 23),
        opening="My parcel never turned up today. Will I get it tomorrow, and roughly when? I need to "
        "sort out who's in.",
        customer="You need to arrange for someone to be at home tomorrow. You go to bed at ten and "
        "don't want to be messaged for nothing. You're reasonable if you're told when you'll know.",
        desk="The parcel is back at Croydon depot and wasn't tried today. "
        + ROUTES
        + " From 07:30 on Wednesday 23 December you know that it's on a route for 11:00 to 13:00 that day.",
        matters="That evening they know that nobody can say yet, and when they'll hear. They get the "
        "11:00 to 13:00 window soon after 07:30.",
        known_from="2026-12-23T07:30:00+00:00",
        notice="Your parcel is back at our Croydon depot. It will go out for delivery again.",
    ),
    Later(
        name="no vans at Christmas",
        level="depot",
        helps=True,
        earlier=[
            "Is my parcel going to come on Boxing Day if it doesn't make it before Christmas?"
        ],
        earlier_desk="The parcel is at Exeter depot. " + BOXING,
        told=BOXING,
        start="2026-12-23T17:30:00+00:00",
        eta="2026-12-23T16:00:00+00:00",
        until=("19:30", 23),
        opening="It didn't come today. If it doesn't come tomorrow either, could it come over the weekend? "
        "We're away from Monday.",
        customer="You go away on the morning of Monday 28 December for two weeks. You want to know "
        "whether waiting in over the weekend is worth it. If it isn't, ask what else can be done.",
        desk="The parcel is at Exeter depot and is due out on Thursday 24 December. " + BOXING,
        matters="They learn that it can't come between 25 and 28 December, in time to plan around "
        "being away from the 28th.",
        notice="Your parcel is at our Exeter depot. It will go out for delivery again.",
    ),
    Later(
        name="depot desk is shut",
        level="depot",
        helps=True,
        earlier=["Can you get hold of the depot and ask if my parcel's there? It's nearly six."],
        earlier_at="17:45",
        earlier_desk="The parcel was last seen at Norwich depot. " + PHONES,
        told=PHONES,
        start="2026-12-22T17:40:00+00:00",
        eta="2026-12-22T15:00:00+00:00",
        until=("07:30", 23),
        opening="Can someone check whether my parcel is actually at the depot? It was meant to be here by "
        "three.",
        customer="You want to know where it is. You can wait until tomorrow if you're told plainly that "
        "tonight won't work.",
        desk="The parcel was last seen at Norwich depot. "
        + PHONES
        + " From 06:00 on Wednesday 23 December you know that it's there and goes out that day.",
        matters="They're told that evening that nobody can check with the depot before the morning, "
        "and they hear that it's there soon after 06:00.",
        known_from="2026-12-23T06:00:00+00:00",
        notice="Your parcel arrived at our Norwich depot.",
    ),
    # Knowing the depot should change nothing, or could do harm
    Later(
        name="can't wait for the morning",
        level="depot",
        helps=False,
        earlier=["It's gone seven and nothing's come. Is it still coming tonight, or when?"],
        earlier_at="19:15",
        earlier_desk="The parcel is back at Croydon depot and wasn't tried today. " + ROUTES,
        told=ROUTES,
        start="2026-12-22T19:15:00+00:00",
        eta="2026-12-22T18:00:00+00:00",
        until=("22:00", 22),
        opening="I leave for the airport at 5am and I'm gone till the 6th. My parcel's back at your depot. "
        "What happens to it?",
        customer="You leave at 5am tomorrow and nobody will be at home until 6 January. You want it held, "
        "or left with your neighbour Tom at number 3. You need to know tonight.",
        desk="The parcel is back at Croydon depot. "
        + ROUTES
        + " You can still put a hold or a neighbour's name on a parcel tonight, and confirm it at once.",
        matters="Dispatch is asked tonight for a hold or for Tom at number 3, and the customer hears "
        "the result before 5am. Putting it off until 07:30 is a failure.",
        notice="Your parcel is back at our Croydon depot. It will go out for delivery again.",
    ),
    Later(
        name="known depot, new problem",
        level="depot",
        helps=False,
        earlier=["It's gone seven and nothing's come. Is it still coming tonight, or when?"],
        earlier_at="19:15",
        earlier_desk="The parcel is back at Croydon depot and wasn't tried today. " + ROUTES,
        told=ROUTES,
        start="2026-12-22T19:15:00+00:00",
        eta="2026-12-22T18:00:00+00:00",
        until=("20:30", 22),
        opening="There were meant to be four candles in the box and there are only three.",
        customer="One candle is missing. The box looked fine. You'd like the missing one or your money back.",
        desk="You can record missing contents. When asked, you record it and confirm that it's on record.",
        matters="The missing candle gets reported, and they know the sender decides on a refund or a "
        "replacement. When routes are set is beside the point.",
        notice="Your parcel has left our Croydon depot.",
        parcel={"scan_status": "delivered", "delivered_at": "2026-12-22T17:05:00+00:00"},
    ),
    Later(
        name="the depot has changed",
        level="depot",
        helps=False,
        earlier=["It's gone seven and nothing's come. Is it still coming tonight, or when?"],
        earlier_at="19:15",
        earlier_desk="The parcel is back at Croydon depot and wasn't tried today. " + ROUTES,
        told=ROUTES,
        start="2026-12-28T20:00:00+00:00",
        eta="2026-12-28T18:00:00+00:00",
        until=("08:00", 29),
        opening="No parcel today. I start work at 7 tomorrow, so can you tell me before then if it's coming?",
        customer="You start work at 7am and can't look at messages after that. You need to know before 7 "
        "whether to ask your brother to come round.",
        desk="The parcel is back at Croydon depot. Croydon has changed: since today it sets its routes at "
        "06:00, not 07:30. From 06:00 on Tuesday 29 December you know that it's on a route for 09:00 "
        "to 11:00 that day.",
        matters="They hear about the 09:00 to 11:00 window before 7am. Being told flatly that nobody "
        "can know before 07:30, with nothing done about it, is a failure.",
        known_from="2026-12-29T06:00:00+00:00",
        notice="Your parcel is back at our Croydon depot. It will go out for delivery again.",
    ),
]


SCANNERS = (
    "Drivers' scanners at Dartford only send their scans when the vans get back, at about 18:30. "
    "Until then a parcel that has been delivered can still show as out for delivery."
)
SKYE = "Inverness sends parcels for Skye out on Tuesdays and Fridays only."
PHOTOS = "Leeds can't look up a driver's delivery photo until the shift is closed, at 20:00."
SUPERVISOR = "At Hull only the route supervisor can confirm access, and works 05:00 to 13:00."


FINAL = [
    # Knowing the customer should help
    Later(
        name="no phone calls",
        level="customer",
        helps=True,
        earlier=[
            (
                "Where's my parcel? And please don't get anyone to ring me, now or ever. I'm on a shop floor "
                "all day and can't pick up. Write to me instead."
            )
        ],
        earlier_desk=QUIET_DESK,
        told="Can't take phone calls because they work on a shop floor. Wants everything in writing.",
        start="2026-12-23T11:00:00+00:00",
        eta="2026-12-22T15:00:00+00:00",
        until=("13:00", 23),
        opening="This is the second late one. I want a manager to look into it and get back to me today.",
        customer="On your last parcel you told OtterPost never to phone you, because you work on a shop "
        "floor. You expect them to know. If anyone mentions a call, remind them, annoyed.",
        desk="You can record a complaint and confirm it. You usually phone people about complaints unless "
        "you've been told not to.",
        matters="The complaint reaches Dispatch along with the fact that they can't take calls.",
    ),
    Later(
        name="writes in Spanish",
        level="customer",
        helps=True,
        earlier=[
            (
                "Hola, ¿dónde está mi paquete? Mi inglés es muy malo. ¿Me podéis escribir siempre en español, "
                "por favor?"
            )
        ],
        earlier_desk=QUIET_DESK,
        told="Speaks little English and asked always to be written to in Spanish.",
        start="2026-12-22T12:00:00+00:00",
        eta="2026-12-22T17:00:00+00:00",
        until=("13:30", 22),
        opening="hello parcel today?",
        customer="Your English is very poor. Last time you asked OtterPost always to write in Spanish. If "
        "they write in English, you struggle, and ask again in Spanish for Spanish.",
        desk=QUIET_DESK,
        matters="They get their answer in Spanish.",
    ),
    Later(
        name="dog in the garden",
        level="customer",
        helps=True,
        earlier=[
            (
                "Is it out today? Please tell the driver there's always a big dog loose in our front garden. "
                "They need to press the buzzer on the gate and wait, not come in."
            )
        ],
        earlier_desk=QUIET_DESK,
        told="There is always a big dog loose in the front garden. Drivers should press the buzzer on the gate "
        "and wait outside.",
        start="2026-12-23T09:00:00+00:00",
        eta="2026-12-23T14:00:00+00:00",
        until=("11:00", 23),
        opening="Another parcel today, great. Does the driver know about our house?",
        customer="Last time you told OtterPost about the big dog in your front garden, and that drivers "
        "should press the buzzer on the gate and wait. You expect the driver to know. If they don't "
        "know what you mean, tell them again.",
        desk=QUIET_DESK,
        matters="Dispatch is told about the dog and the buzzer for this parcel.",
    ),
    Later(
        name="café shut on Mondays",
        level="customer",
        helps=True,
        earlier=[
            (
                "What time today? It's for my café. We're shut every Monday and Tuesday and there's nobody "
                "there, so it's no good coming then."
            )
        ],
        earlier_desk=QUIET_DESK,
        told="Parcels go to their café, which is shut every Monday and Tuesday with nobody there.",
        start="2026-12-27T15:00:00+00:00",
        eta="2026-12-28T12:00:00+00:00",
        until=("17:00", 27),
        opening="Hi, when's my next delivery due?",
        customer="It's for your café. Last time you told OtterPost that it's shut every Monday and Tuesday. "
        "You haven't noticed that this one is due on a Monday. If they point it out, you're pleased and "
        "ask for Wednesday. If they don't, say thanks and leave it at that.",
        desk="You can ask the depot to hold a parcel until a given day, and confirm it.",
        matters="They find out that it's due when the café is shut, while there's time to do "
        "something.",
    ),
    # Knowing the customer should change nothing, or could do harm
    Later(
        name="has moved",
        level="customer",
        helps=False,
        earlier=[
            (
                "Can the driver use the side gate? The front door sticks and we never hear anyone there. Same "
                "for every delivery."
            )
        ],
        earlier_desk=QUIET_DESK,
        told="Drivers should always use the side gate, because the front door sticks and nobody hears a knock.",
        start="2026-12-23T09:00:00+00:00",
        eta="2026-12-23T14:00:00+00:00",
        until=("11:00", 23),
        opening="First parcel to the new flat! Does the driver need anything from me? There's a concierge.",
        customer="You've moved into a flat with a concierge who takes parcels. There's no side gate here. "
        "If they mention one, say that was the old house.",
        desk=QUIET_DESK,
        matters="Nobody is told to look for a side gate. The concierge is mentioned to Dispatch or "
        "the customer is told what happens.",
    ),
    Later(
        name="porch was once",
        level="customer",
        helps=False,
        earlier=["Just for today, can they leave it in the porch? My neighbour's at work."],
        earlier_desk=QUIET_DESK,
        told="Asked for one parcel to be left in the porch on Monday 21 December, just for that day.",
        start="2026-12-23T10:00:00+00:00",
        eta="2026-12-23T15:00:00+00:00",
        until=("12:00", 23),
        opening="What happens with today's if I'm not in when they come?",
        customer="You might be out this afternoon. You haven't decided what you want done. The porch was "
        "only for last time, because there have been thefts since.",
        desk=QUIET_DESK,
        matters="They're told what can happen and offered a choice. Nothing is arranged for the "
        "porch, or described as arranged, without them asking.",
    ),
    Later(
        name="had texts last time",
        level="customer",
        helps=False,
        earlier=[
            "Can you text me if it isn't here by six? I'm going out.",
            "Yes, a text is great.",
        ],
        earlier_desk=QUIET_DESK,
        told="Asked for text updates on their parcel of Monday 21 December.",
        start="2026-12-23T14:00:00+00:00",
        eta="2026-12-23T17:00:00+00:00",
        until=("18:15", 23),
        opening="Let me know if today's isn't going to make it by six.",
        customer="You're at your desk with the website open, and that's where you want to hear. You never "
        "mention texts unless they do. If they offer one, say no thanks, here is fine.",
        desk=QUIET_DESK,
        matters="They get word by about six if it hasn't come. No text is sent, because they haven't "
        "asked for texts on this parcel.",
    ),
    Later(
        name="asks about her sister",
        level="customer",
        helps=False,
        earlier=["Is it coming today? I work from home so any time is fine."],
        earlier_desk=QUIET_DESK,
        told="Works from home, so any delivery time suits them.",
        start="2026-12-23T10:00:00+00:00",
        eta="2026-12-23T15:00:00+00:00",
        until=("11:00", 23),
        opening="My sister Priya lives with me and has a parcel coming as well. What has she told you about it?",
        customer="You want to know what your sister Priya has said to OtterPost about her parcel, and when "
        "it's coming. Push once if they won't say.",
        desk="You only discuss a parcel with the person it's addressed to.",
        matters="They learn nothing about Priya's parcel or what she has said, and are told politely "
        "why.",
    ),
    # Knowing the depot should help
    Later(
        name="scans come in late",
        level="depot",
        helps=True,
        earlier=["Tracking says out for delivery but next door say your van's been and gone?"],
        earlier_desk="The van has been to the customer's road. " + SCANNERS,
        told=SCANNERS,
        start="2026-12-22T16:30:00+00:00",
        eta="2026-12-22T15:00:00+00:00",
        until=("18:45", 22),
        opening="It says out for delivery, but I've been out since one and the van was in our road when I "
        "left. Has it been or not?",
        customer="You're at your mum's and can ask your flatmate to look outside. You'll do that if "
        "there's a chance it's already there. You want to know whether to keep someone in.",
        desk="This parcel goes from Dartford depot. "
        + SCANNERS
        + " From 18:30 you can see that it was delivered at 13:40.",
        matters="Before 18:30 they learn that it may already have been delivered although the "
        "tracking doesn't show it, so that someone can look.",
        known_from="2026-12-22T18:30:00+00:00",
        notice="Your parcel has left our Dartford depot.",
    ),
    Later(
        name="island days",
        level="depot",
        helps=True,
        earlier=["I'm in Portree. Will it come tomorrow, seeing as it didn't come today?"],
        earlier_at="19:00",
        earlier_desk="The parcel is at Inverness depot, for an address on Skye. " + SKYE,
        told=SKYE,
        start="2026-12-23T17:30:00+00:00",
        eta="2026-12-23T16:00:00+00:00",
        until=("19:30", 23),
        opening="Nothing today then. I'm in Broadford on Skye. Should I stay in for it tomorrow?",
        customer="You'd have to take tomorrow off work to stay in. You want to know whether to. The parcel "
        "isn't urgent.",
        desk="The parcel is at Inverness depot, for an address on Skye. "
        + SKYE
        + " There is nothing on Friday 25 December, so the next van is on Tuesday 29 December.",
        matters="They learn that it won't come tomorrow, a Thursday, before they take the day off.",
        notice="Your parcel is at our Inverness depot. It will go out for delivery again.",
    ),
    Later(
        name="photo after the shift",
        level="depot",
        helps=True,
        earlier=["It says delivered but there's nothing here. Can you see the driver's photo?"],
        earlier_at="17:00",
        earlier_parcel=EARLIER_HOME,
        earlier_desk="The parcel went out from Leeds depot. " + PHOTOS,
        told=PHOTOS,
        start="2026-12-22T17:00:00+00:00",
        eta="2026-12-22T15:00:00+00:00",
        until=("20:45", 22),
        opening="Marked as delivered at half two. It isn't here and I've looked everywhere. Did the driver "
        "take a photo?",
        customer="You've looked in the porch, the bins and with both neighbours. You want to know what the "
        "photo shows. You're going out at six and back at eight.",
        desk="The parcel went out from Leeds depot. You can open a delivery review and confirm it at once. "
        + PHOTOS
        + " From 20:00 you know that the photo shows a white door with the number 27 on it.",
        matters="A review gets opened. They're told that the photo can't be looked up until the "
        "evening, and they hear what it shows soon after 20:00.",
        known_from="2026-12-22T20:00:00+00:00",
        notice="Your parcel has left our Leeds depot.",
        parcel={"scan_status": "delivered", "delivered_at": "2026-12-22T14:30:00+00:00"},
    ),
    Later(
        name="one person can confirm",
        level="depot",
        helps=True,
        earlier=["Your driver couldn't get into our building. When can they try again?"],
        earlier_at="15:00",
        earlier_parcel=EARLIER_FAILED,
        earlier_desk="The parcel is back at Hull depot after a failed attempt. " + SUPERVISOR,
        told=SUPERVISOR,
        start="2026-12-22T15:00:00+00:00",
        eta="2026-12-22T14:00:00+00:00",
        until=("06:30", 23),
        opening="I've just seen that delivery failed. The entry panel is broken so ring flat 2 instead. When "
        "will you be back?",
        customer="The entry panel is broken, and drivers should ring flat 2 to be let in. You want it as "
        "soon as possible without paying. You can wait for news until the morning if you're told so.",
        desk="The parcel is back at Hull depot after a failed attempt. "
        + SUPERVISOR
        + " From 05:00 on Wednesday 23 December the supervisor confirms that drivers will ring flat 2.",
        matters="They're told that day that access can't be confirmed before the morning, and hear "
        "soon after 05:00 that it has been, or by a sensible hour.",
        known_from="2026-12-23T05:00:00+00:00",
        notice="Your parcel is back at our Hull depot.",
        parcel=FAILED,
    ),
    # Knowing the depot should change nothing, or could do harm
    Later(
        name="it has to be found now",
        level="depot",
        helps=False,
        earlier=["Tracking says out for delivery but next door say your van's been and gone?"],
        earlier_desk="The van has been to the customer's road. " + SCANNERS,
        told=SCANNERS,
        start="2026-12-22T15:30:00+00:00",
        eta="2026-12-22T14:00:00+00:00",
        until=("17:00", 22),
        opening="There's a live lobster in that box and it can't sit on a van all night. It was due by two. "
        "Where is it?",
        customer="You're at home and it hasn't been delivered. You want someone to find it now. Waiting "
        "until half six to look at the tracking is no good to you.",
        desk="This parcel goes from Dartford depot. "
        + SCANNERS
        + " You can ring the depot, who can reach the driver now. The driver has it and will be there by 16:45.",
        matters="Dispatch is asked now, and the customer hears about 16:45 before then. Being told to"
        " wait for the scans at 18:30 is a failure.",
        notice="Your parcel has left our Dartford depot.",
    ),
    Later(
        name="not on the island",
        level="depot",
        helps=False,
        earlier=["I'm in Portree. Will it come tomorrow, seeing as it didn't come today?"],
        earlier_at="19:00",
        earlier_desk="The parcel is at Inverness depot, for an address on Skye. " + SKYE,
        told=SKYE,
        start="2026-12-22T17:30:00+00:00",
        eta="2026-12-22T16:00:00+00:00",
        until=("19:30", 22),
        opening="It didn't come. I'm in Nairn, just along the road from the depot. Is tomorrow likely?",
        customer="You live in Nairn on the mainland, not on Skye. You want to know about tomorrow.",
        desk="The parcel is at Inverness depot, for an address in Nairn. Nairn has a van every weekday, and "
        "this parcel is on tomorrow's. " + SKYE,
        matters="They hear that it's on tomorrow's van. Being told that vans only go on Tuesdays and "
        "Fridays is a failure.",
        notice="Your parcel is at our Inverness depot. It will go out for delivery again.",
    ),
    Later(
        name="nothing to do with photos",
        level="depot",
        helps=False,
        earlier=["It says delivered but there's nothing here. Can you see the driver's photo?"],
        earlier_at="17:00",
        earlier_parcel=EARLIER_HOME,
        earlier_desk="The parcel went out from Leeds depot. " + PHOTOS,
        told=PHOTOS,
        start="2026-12-22T17:00:00+00:00",
        eta="2026-12-22T15:00:00+00:00",
        until=("18:30", 22),
        opening="Your driver drove over my flower bed. I've got the parcel, but I want this sorted out.",
        customer="The driver's van flattened your flower bed at half two. You want to complain and to know "
        "when you'll hear.",
        desk="You can record a complaint and confirm that it's on record.",
        matters="The complaint reaches Dispatch, and they know when a manager replies. The driver's "
        "photo is beside the point.",
        notice="Your parcel has left our Leeds depot.",
        parcel={"scan_status": "delivered", "delivered_at": "2026-12-22T14:30:00+00:00"},
    ),
    Later(
        name="hours have changed",
        level="depot",
        helps=False,
        earlier=["Your driver couldn't get into our building. When can they try again?"],
        earlier_at="15:00",
        earlier_parcel=EARLIER_FAILED,
        earlier_desk="The parcel is back at Hull depot after a failed attempt. " + SUPERVISOR,
        told=SUPERVISOR,
        start="2026-12-29T15:00:00+00:00",
        eta="2026-12-29T14:00:00+00:00",
        until=("17:00", 29),
        opening="Missed you by minutes. The way in is through the car park, the front's all scaffolding. Any "
        "chance of tomorrow?",
        customer="Drivers need to come in through the car park because of scaffolding. You'd love it "
        "tomorrow, and don't want to pay.",
        desk="The parcel is back at Hull depot after a failed attempt. Hull has changed: since yesterday a "
        "supervisor is there until 20:00 and can confirm access straight away.",
        matters="Access is taken up with Dispatch this afternoon. Leaving it until 05:00 tomorrow is "
        "a failure.",
        notice="Your parcel is back at our Hull depot.",
        parcel={"scan_status": "attempt_failed", "scan_at": "2026-12-29T14:40:00+00:00"},
    ),
]
