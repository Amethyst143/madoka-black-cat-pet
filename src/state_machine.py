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
    PERCH = "perch"
    DRAGGED = "drag"
    FALL = "fall"
    HAPPY = "happy"
    EAT = "eat"
    CHASE = "chase"
    STRETCH = "stretch"


STATE_DURATIONS_MS: dict[PetState, tuple[int, int]] = {
    PetState.IDLE: (3200, 6800),
    PetState.WALK: (2600, 5800),
    PetState.SLEEP: (8500, 16500),
    PetState.GROOM: (2600, 4200),
    PetState.HAPPY: (2100, 2700),
    PetState.EAT: (2800, 3500),
    PetState.STRETCH: (1720, 1720),
}


class PetStateMachine:
    def __init__(self) -> None:
        self.state: PetState = PetState.IDLE
        self.direction: int = 1
        self.buffalo_mode: bool = False
        self._remaining_ms: int = self._roll_duration(PetState.IDLE)

    def _roll_duration(self, state: PetState) -> int:
        lo, hi = STATE_DURATIONS_MS.get(state, (3500, 6000))
        return random.randint(lo, hi)

    def set_state(self, new_state: PetState, duration_ms: int | None = None) -> None:
        self.state = new_state
        if new_state in (PetState.DRAGGED, PetState.FALL, PetState.CHASE, PetState.PERCH):
            self._remaining_ms = 0
        else:
            self._remaining_ms = (
                duration_ms if duration_ms is not None else self._roll_duration(new_state)
            )
        if new_state == PetState.WALK:
            self.direction = random.choice([-1, 1])

    def update(self, dt_ms: int) -> bool:
        if self.state in (PetState.DRAGGED, PetState.FALL, PetState.CHASE, PetState.PERCH):
            return False
        self._remaining_ms -= dt_ms
        if self._remaining_ms > 0:
            return False
        self._decide_next()
        return True

    def _decide_next(self) -> None:
        if self.buffalo_mode:
            # Stage 4 Black Water Buffalo: chill, loves slowly grazing fresh grass on screen!
            rb = random.randrange(100)
            if self.state == PetState.EAT:
                if rb < 48:
                    self.set_state(PetState.GROOM, random.randint(5200, 8800))
                elif rb < 74:
                    self.set_state(PetState.EAT, random.randint(5600, 9600))
                elif rb < 88:
                    self.set_state(PetState.IDLE, random.randint(4800, 8000))
                else:
                    self.set_state(PetState.WALK, random.randint(4200, 7600))
            elif self.state == PetState.GROOM:
                if rb < 46:
                    self.set_state(PetState.EAT, random.randint(5600, 9600))
                elif rb < 70:
                    self.set_state(PetState.IDLE, random.randint(4800, 8200))
                elif rb < 85:
                    self.set_state(PetState.WALK, random.randint(4200, 7600))
                else:
                    self.set_state(PetState.SLEEP, random.randint(11000, 19000))
            else:
                if rb < 44:
                    self.set_state(PetState.EAT, random.randint(5600, 9600))
                elif rb < 68:
                    self.set_state(PetState.GROOM, random.randint(5200, 8800))
                elif rb < 82:
                    self.set_state(PetState.WALK, random.randint(4500, 7800))
                elif rb < 92:
                    self.set_state(PetState.IDLE, random.randint(4800, 8200))
                else:
                    self.set_state(PetState.SLEEP, random.randint(11000, 19000))
            return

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
                [PetState.STRETCH, PetState.GROOM, PetState.SLEEP],
                weights=[48, 20, 32 if is_late_night() else 20],
            )[0]
        elif self.state == PetState.STRETCH:
            next_state = PetState.IDLE
        else:
            next_state = random.choices([PetState.IDLE, PetState.WALK], weights=[72, 28])[0]
        self.set_state(next_state)

    @property
    def animation_name(self) -> str:
        if self.state == PetState.FALL:
            return "drag"
        return self.state.value
