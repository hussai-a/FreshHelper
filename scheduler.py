"""
Builds the day-by-day timeline. This part is plain Python on purpose:
dates have to be exactly right, so no AI is involved here.

The plan for the algorithm:
1. Start from the deadline and work backward.
2. Leave a buffer: aim to finish a few days before the real deadline.
3. Spread tasks out so no single day gets overloaded.
4. Skip days the user marks as busy (midterm weeks, travel).
5. If there isn't enough time, say so clearly instead of cramming.
"""


def build_timeline(tasks, deadline, start_date, busy_days=None):
    """Return the tasks with a date assigned to each one."""
    raise NotImplementedError("Stage 4: the scheduling algorithm")
