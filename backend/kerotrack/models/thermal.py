"""Hourly indoor and outdoor observations in local time and degrees Celsius."""

from sqlalchemy import Float, Text
from sqlalchemy.orm import Mapped, mapped_column

from kerotrack.models.base import Base


class ThermalSample(Base):
    __tablename__ = "thermal_samples"

    hour: Mapped[str] = mapped_column(Text, primary_key=True)
    indoor: Mapped[float] = mapped_column(Float, nullable=False)
    outdoor: Mapped[float] = mapped_column(Float, nullable=False)
