"""Festival calendar for Indian festivals and special occasions."""

import logging
from dataclasses import dataclass, field
from datetime import date, timedelta
from typing import Dict, List, Optional

logger = logging.getLogger(__name__)


@dataclass
class Festival:
    """Represents a festival or special occasion."""

    name: str
    date: date
    greeting: str
    discount_theme: str
    category: str = "national"  # national, religious, cultural, custom


# Default Indian festivals for the current/next cycle (2024-2025 dates)
DEFAULT_FESTIVALS = [
    Festival(
        name="Republic Day",
        date=date(2025, 1, 26),
        greeting="Happy Republic Day! Jai Hind!",
        discount_theme="Republic Day Special Offer",
        category="national",
    ),
    Festival(
        name="Holi",
        date=date(2025, 3, 14),
        greeting="Wishing you a colorful and joyful Holi!",
        discount_theme="Holi Colors Sale",
        category="cultural",
    ),
    Festival(
        name="Eid ul-Fitr",
        date=date(2025, 3, 31),
        greeting="Eid Mubarak! Wishing you peace and prosperity.",
        discount_theme="Eid Special Deals",
        category="religious",
    ),
    Festival(
        name="Independence Day",
        date=date(2025, 8, 15),
        greeting="Happy Independence Day! Celebrating the spirit of freedom.",
        discount_theme="Freedom Sale",
        category="national",
    ),
    Festival(
        name="Raksha Bandhan",
        date=date(2025, 8, 9),
        greeting="Happy Raksha Bandhan! Celebrating bonds that matter.",
        discount_theme="Rakhi Special Offer",
        category="cultural",
    ),
    Festival(
        name="Ganesh Chaturthi",
        date=date(2025, 8, 27),
        greeting="Ganpati Bappa Morya! Wishing you wisdom and success.",
        discount_theme="Ganesh Chaturthi Deals",
        category="religious",
    ),
    Festival(
        name="Navratri",
        date=date(2025, 10, 2),
        greeting="Happy Navratri! May Goddess Durga bless your business.",
        discount_theme="Navratri Festive Offers",
        category="religious",
    ),
    Festival(
        name="Dussehra",
        date=date(2025, 10, 12),
        greeting="Happy Dussehra! Victory of good over evil.",
        discount_theme="Dussehra Victory Sale",
        category="cultural",
    ),
    Festival(
        name="Diwali",
        date=date(2025, 10, 20),
        greeting="Happy Diwali! Wishing you prosperity and brightness.",
        discount_theme="Diwali Mega Sale",
        category="religious",
    ),
    Festival(
        name="Christmas",
        date=date(2025, 12, 25),
        greeting="Merry Christmas! Wishing you joy and happiness.",
        discount_theme="Christmas Special Deals",
        category="cultural",
    ),
    Festival(
        name="New Year",
        date=date(2026, 1, 1),
        greeting="Happy New Year! Here's to a successful year ahead.",
        discount_theme="New Year Kickoff Sale",
        category="cultural",
    ),
]


class FestivalCalendar:
    """Manages festival dates and provides upcoming festival information."""

    def __init__(self, festivals: Optional[List[Festival]] = None):
        """Initialize the festival calendar.

        Args:
            festivals: Optional list of festivals. Uses defaults if not provided.
                       Pass an empty list to start with no festivals.
        """
        if festivals is None:
            self._festivals: List[Festival] = list(DEFAULT_FESTIVALS)
        else:
            self._festivals = list(festivals)
        self._custom_events: List[Festival] = []

    @property
    def all_festivals(self) -> List[Festival]:
        """Return all festivals including custom events, sorted by date."""
        combined = self._festivals + self._custom_events
        return sorted(combined, key=lambda f: f.date)

    def get_upcoming(self, days_ahead: int = 30, from_date: Optional[date] = None) -> List[Festival]:
        """Get festivals occurring within the specified number of days.

        Args:
            days_ahead: Number of days to look ahead.
            from_date: Starting date (defaults to today).

        Returns:
            List of upcoming festivals sorted by date.
        """
        start = from_date or date.today()
        end = start + timedelta(days=days_ahead)

        upcoming = [
            f for f in self.all_festivals
            if start <= f.date <= end
        ]
        return sorted(upcoming, key=lambda f: f.date)

    def get_next_festival(self, from_date: Optional[date] = None) -> Optional[Festival]:
        """Get the next upcoming festival.

        Args:
            from_date: Starting date (defaults to today).

        Returns:
            The next festival, or None if no festivals are scheduled.
        """
        start = from_date or date.today()
        future = [f for f in self.all_festivals if f.date >= start]
        if not future:
            return None
        return min(future, key=lambda f: f.date)

    def get_festivals_by_category(self, category: str) -> List[Festival]:
        """Get all festivals of a specific category.

        Args:
            category: Category to filter by (national, religious, cultural, custom).

        Returns:
            List of festivals matching the category.
        """
        return [f for f in self.all_festivals if f.category == category]

    def add_custom_event(
        self,
        name: str,
        event_date: date,
        greeting: str = "",
        discount_theme: str = "",
    ) -> Festival:
        """Add a custom event (business anniversary, special offer day, etc.).

        Args:
            name: Name of the event.
            event_date: Date of the event.
            greeting: Custom greeting message.
            discount_theme: Theme for discount offers.

        Returns:
            The created Festival object.
        """
        if not greeting:
            greeting = f"Celebrating {name}! Special offers just for you."
        if not discount_theme:
            discount_theme = f"{name} Special Offer"

        festival = Festival(
            name=name,
            date=event_date,
            greeting=greeting,
            discount_theme=discount_theme,
            category="custom",
        )
        self._custom_events.append(festival)
        logger.info(f"Added custom event: {name} on {event_date}")
        return festival

    def get_greeting_for_festival(self, festival_name: str) -> Optional[str]:
        """Get the greeting message for a specific festival.

        Args:
            festival_name: Name of the festival.

        Returns:
            Greeting string if found, None otherwise.
        """
        for f in self.all_festivals:
            if f.name.lower() == festival_name.lower():
                return f.greeting
        return None

    def get_discount_theme(self, festival_name: str) -> Optional[str]:
        """Get the discount theme for a specific festival.

        Args:
            festival_name: Name of the festival.

        Returns:
            Discount theme string if found, None otherwise.
        """
        for f in self.all_festivals:
            if f.name.lower() == festival_name.lower():
                return f.discount_theme
        return None

    def days_until(self, festival_name: str, from_date: Optional[date] = None) -> Optional[int]:
        """Calculate days until a specific festival.

        Args:
            festival_name: Name of the festival.
            from_date: Starting date (defaults to today).

        Returns:
            Number of days until the festival, or None if not found.
        """
        start = from_date or date.today()
        for f in self.all_festivals:
            if f.name.lower() == festival_name.lower():
                delta = (f.date - start).days
                return delta
        return None
