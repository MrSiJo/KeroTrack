"""`watchdog_state` table: the sensor watchdog's single row state.

Row ``id=1`` records when the "no tank readings" alert went out
(``alerted_at``, None while readings are arriving) and the newest reading
seen at that point, so a restart never sends the alert twice.
"""

from __future__ import annotations

from sqlalchemy import Integer, Text
from sqlalchemy.orm import Mapped, mapped_column

from kerotrack.models.base import Base


class WatchdogState(Base):
    __tablename__ = "watchdog_state"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    # Local naive 'YYYY-MM-DD HH:MM:SS'.
    alerted_at: Mapped[str | None] = mapped_column(Text, nullable=True)
    last_heard_at: Mapped[str | None] = mapped_column(Text, nullable=True)
