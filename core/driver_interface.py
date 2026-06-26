from abc import ABC, abstractmethod


class Driver(ABC):
    """Interface that every application driver must implement.

    Drivers provide structured, stateful control over external applications.
    Each driver wraps a single application (e.g. Chrome, VS Code, Spotify).
    """

    @abstractmethod
    def open(self, **kwargs) -> bool:
        """Launch the application."""

    @abstractmethod
    def close(self) -> bool:
        """Terminate the application."""

    @abstractmethod
    def focus(self) -> bool:
        """Bring the application window to foreground."""

    @abstractmethod
    def execute(self, action: str, **kwargs) -> str:
        """Execute an action within the application (e.g. search, click, type)."""

    @abstractmethod
    def verify(self, action: str, result) -> dict:
        """Verify that an action had the expected effect."""

    @abstractmethod
    def get_state(self) -> dict:
        """Return current application state (open windows, current document, etc.)."""

    @abstractmethod
    def is_available(self) -> bool:
        """Check if the application is installed and accessible."""
