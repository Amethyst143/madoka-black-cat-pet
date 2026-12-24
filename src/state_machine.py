"""Finite State Machine driving the black kitty's autonomous and interactive behaviors."""

from __future__ import annotations

import random
from enum import Enum

from src.fortune import is_late_night


class PetState(str, Enum):
    IDLE = "idle"
    WALK = "walk"
    SLEEP = "sleep"
    GROOM = "groom"
    DRAGGED = "drag"
    FALL = "fall"
    HAPPY = "happy"
    EAT = "eat"
    CHASE = "chase"


# Timed state durations (in milliseconds)
STATE_DURATIONS_MS: dict[PetState, tuple[int, int]] = {
    PetState.IDLE: (3200, 6800),
    PetState.WALK: (2600, 5800),
    PetState.SLEEP: (8000, 16000),
    PetState.GROOM: (2600, 4200),
    PetState.HAPPY: (2200, 2800),
    PetState.EAT: (2800, 3500),
}


class PetStateMachine:
    """Handles state transitions, facing direction, and autonomous timers."""

    def __init__(self) -> None:
        self.state: PetState = PetState.IDLE
        self.direction: int = 1  # 1 = right, -1 = left
        self._remaining_ms: int = self._roll_duration(PetState.IDLE)

    def _roll_duration(self, state: PetState) -> int:
        lo, hi = STATE_DURATIONS_MS.get(state, (3500, 6000))
        return random.randint(lo, hi)

    def set_state(self, new_state: PetState, duration_ms: int | None = None) -> None:
        self.state = new_state
        if new_state in (PetState.DRAGGED, PetState.FALL, PetState.CHASE):
            self._remaining_ms = 0
        else:
            self._remaining_ms = (
                duration_ms if duration_ms is not None else self._roll_duration(new_state)
            )
        if new_state == PetState.WALK:
            self.direction = random.choice([-1, 1])

    def update(self, dt_ms: int) -> bool:
        """Advance state timer. Returns True if an autonomous transition occurred."""
        if self.state in (PetState.DRAGGED, PetState.FALL, PetState.CHASE):
            return False
        self._remaining_ms -= dt_ms
        if self._remaining_ms > 0:
            return False
        self._decide_next()
        return True

    def _decide_next(self) -> None:
        sleepy_bonus = 24 if is_late_night() else 12
        if self.state == PetState.IDLE:
            next_state = random.choices(
                [PetState.IDLE, PetState.WALK, PetState.GROOM, PetState.SLEEP],
                weights=[28, 40, 18, sleepy_bonus],
            )[0]
        elif self.state == PetState.WALK:
            next_state = random.choices(
                [PetState.IDLE, PetState.GROOM, PetState.WALK],
                weights=[58, 24, 18],
            )[0]
        elif self.state == PetState.SLEEP:
            next_state = random.choices(
                [PetState.IDLE, PetState.GROOM, PetState.SLEEP],
                weights=[45, 20, 35 if is_late_night() else 20],
            )[0]
        else:
            next_state = random.choices(
                [PetState.IDLE, PetState.WALK],
                weights=[72, 28],
            )[0]
        self.set_state(next_state)

    @property
    def animation_name(self) -> str:
        if self.state == PetState.FALL:
            return "drag"
        return self.state.value
