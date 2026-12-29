"""pumplab: a small, readable toolkit for pump maintenance and energy decisions.

Three ideas, three modules:
    profile      -> "What does the fleet look like?"
    maintenance  -> "When is maintenance worth paying for?"
    energy       -> "What does the fleet cost to run, and how does speed change that?"
"""
from .config import Assumptions

__all__ = ["Assumptions"]
