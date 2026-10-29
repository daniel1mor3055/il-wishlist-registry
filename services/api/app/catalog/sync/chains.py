"""The four harvest hosts. Paste and the harvest script use the same set."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class ChainSpec:
    slug: str
    name_he: str
    host: str

    @property
    def origin(self) -> str:
        return f"https://{self.host}"


CHAINS = (
    ChainSpec("shilav", "שילב", "www.shilav.co.il"),
    ChainSpec("motsetsim", "מוצצים", "motsesim.co.il"),
    ChainSpec("agalis", "עגליס", "www.agalease-baby.co.il"),
    ChainSpec("baby-star", "בייבי סטאר", "www.baby-star.co.il"),
)
