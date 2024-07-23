import dataclasses as dc
from typing import Optional, Callable, Coroutine, Dict


@dc.dataclass
class RegisterRow:
    """Register Row for response handling."""
    idx: int
    resp_func: Callable[..., Coroutine]
    kwargs: Optional[Dict] = None


class Register:
    """Register for response handling."""

    def __init__(self):
        self._register: Dict[int, RegisterRow] = {}

    def add(self, idx: int, resp_func: Callable[..., Coroutine], kwargs: Optional[Dict] = None):
        """Add a response function to the register."""
        kwargs = kwargs or {}
        self._register[idx] = RegisterRow(idx, resp_func, kwargs)

    def get(self, idx: int) -> RegisterRow:
        """Get a response function from the register."""
        return self._register.get(idx)

    def remove(self, idx: int):
        """Remove a response function from the register."""
        if idx in self._register:
            del self._register[idx]

    async def __call__(self, idx: int, resp: Dict, **kwargs):
        """Call response function in the register."""
        row = self._register[idx]
        return await row.resp_func(resp, **row.kwargs)

    def has_idx(self, idx: int) -> bool:
        """Check if the register has an index."""
        return idx in self._register
