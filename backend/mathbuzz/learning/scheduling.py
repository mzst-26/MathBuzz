#spaced repetition with fsrs (py-fsrs 6), one card per mastered concept
from datetime import datetime
from datetime import timedelta
from datetime import timezone

from fsrs import Card
from fsrs import Rating
from fsrs import Scheduler

#a concept enters fsrs only once it is mastered, so cards start directly in review
scheduler = Scheduler(
    desired_retention=0.9,
    learning_steps=(),
    relearning_steps=(timedelta(minutes=10),),
    maximum_interval=3650,
    enable_fuzzing=True,
)

demoteRetrievability = 0.7


#score to rating, under 0.5 again, under 0.75 hard, good otherwise, easy when fast and confident
def ratingFor(score, confident=False, fast=False):
    if score < 0.5:
        return Rating.Again
    if score < 0.75:
        return Rating.Hard
    if score >= 0.95 and confident and fast:
        return Rating.Easy
    return Rating.Good


#the json of a fresh card that just had a good first review
def newCardJson():
    card, log = scheduler.review_card(Card(), Rating.Good)
    return card.to_json()


#review a card, returns the new card json and the due timestamp
def review(cardJson, score, confident=False, fast=False, when=None):
    card = Card()
    if cardJson:
        card = Card.from_json(cardJson)
    if when is None:
        when = datetime.now(timezone.utc)
    card, log = scheduler.review_card(card, ratingFor(score, confident, fast), review_datetime=when)
    return card.to_json(), card.due.timestamp()


#how likely the student still remembers the concept, None without a card
def retrievability(cardJson, when=None):
    if not cardJson:
        return None
    if when is None:
        when = datetime.now(timezone.utc)
    card = Card.from_json(cardJson)
    return float(scheduler.get_card_retrievability(card, current_datetime=when))


#when the card is due as a timestamp
def dueAt(cardJson):
    return Card.from_json(cardJson).due.timestamp()
