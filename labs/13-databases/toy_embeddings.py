"""A toy embedding model, so the vector search lab needs no download.

Real embedding models (for example from Azure OpenAI) map text to hundreds of numbers learned
from huge amounts of text. This toy maps a few words to five hand-made "meaning" dimensions:
money, leave, bill, broken, buy. Words with similar meaning get similar vectors, which is the
whole idea of vector search. Words not in the table carry no meaning here.
"""

#          money  leave  bill  broken  buy
CONCEPTS = {
    "refund":    (1.0, 0.0, 0.2, 0.0, 0.0),
    "money":     (0.9, 0.0, 0.3, 0.0, 0.0),
    "back":      (0.4, 0.1, 0.0, 0.0, 0.0),
    "returned":  (0.7, 0.0, 0.0, 0.0, 0.0),
    "reimburse": (1.0, 0.0, 0.3, 0.0, 0.0),
    "charge":    (0.5, 0.0, 0.6, 0.0, 0.0),
    "cancel":    (0.0, 1.0, 0.0, 0.0, 0.0),
    "close":     (0.0, 0.8, 0.0, 0.0, 0.0),
    "subscription": (0.0, 0.5, 0.3, 0.0, 0.2),
    "account":   (0.0, 0.4, 0.2, 0.0, 0.0),
    "invoice":   (0.2, 0.0, 1.0, 0.0, 0.0),
    "bill":      (0.2, 0.0, 1.0, 0.0, 0.0),
    "higher":    (0.1, 0.0, 0.4, 0.0, 0.0),
    "crashing":  (0.0, 0.0, 0.0, 1.0, 0.0),
    "hear":      (0.0, 0.0, 0.0, 0.8, 0.0),
    "broken":    (0.0, 0.0, 0.0, 1.0, 0.0),
    "upgrade":   (0.0, 0.0, 0.0, 0.0, 1.0),
    "seats":     (0.0, 0.0, 0.1, 0.0, 0.8),
    "cost":      (0.2, 0.0, 0.2, 0.0, 0.6),
    "wants":     (0.0, 0.0, 0.0, 0.0, 0.0),
}
DIMENSIONS = 5
