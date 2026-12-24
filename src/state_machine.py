"""Finite State Machine driving the black kitty's autonomous behaviors."""

from __future__ import annotations

import random
from enum import Enum


class PetState(str, Enum):
    IDLE = "idle"
    WALK = "walk"
    SLEEP = "sleep"
    GROOM = "groom"
    DRAGGED = "drag"
    FALL = "fall"
    HAPPY = "happy"
    EAT = "eat"


# Timed interaction durations (in milliseconds)
STATE_DURATIONS_MS: dict[PetState, tuple[int, int]] = {
    PetState.IDLE: (3200, 7000),
    PetState.WALK: (2500, 6200),
    PetState.SLEEP: (7500, 15000),
    PetState.GROOM: (2600, 4200),
    PetState.HAPPY: (2200, 2600),
    PetState.EAT: (2800, 3400),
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
        if new_state in (PetState.DRAGGED, PetState.FALL):
            self._remaining_ms = 0
        else:
            self._remaining_ms = (
                duration_ms if duration_ms is not None else self._roll_duration(new_state)
            )
        if new_state == PetState.WALK:
            self.direction = random.choice([-1, 1])

    def update(self, dt_ms: int) -> bool:
        """Advance state timer. Returns True if an autonomous transition occurred."""
        if self.state in (PetState.DRAGGED, PetState.FALL):
            return False
        self._remaining_ms -= dt_ms
        if self._remaining_ms > 0:
            return False
        self._decide_next()
        return True

    def _decide_next(self) -> None:
        if self.state == PetState.IDLE:
            next_state = random.choices(
                [PetState.IDLE, PetState.WALK, PetState.GROOM, PetState.SLEEP],
                weights=[30, 42, 16, 12],
            )[0]
        elif self.state == PetState.WALK:
            next_state = random.choices(
                [PetState.IDLE, PetState.GROOM, PetState.WALK],
                weights=[58, 22, 20],
            )[0]
        elif self.state == PetState.SLEEP:
            next_state = random.choices(
                [PetState.IDLE, PetState.GROOM, PetState.SLEEP],
                weights=[55, 20, 25],
            )[0]
        else:
            # From GROOM / HAPPY / EAT -> return gently to IDLE or WALK
            next_state = random.choices(
                [PetState.IDLE, PetState.WALK],
                weights=[70, 30],
            )[0]
        self.set_state(next_state)

    @property
    def animation_name(self) -> str:
        if self.state == PetState.FALL:
            return "drag"
        return self.state.value
