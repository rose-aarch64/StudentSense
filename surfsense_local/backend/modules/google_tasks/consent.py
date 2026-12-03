from sqlalchemy.orm import Session

from modules.canvas.consent import require_hosts

# What the consent prompt words its question by.
PURPOSE = "google_tasks"
# The sign-in page, the token endpoint and the Tasks API.
GOOGLE_HOSTS = (
    "https://accounts.google.com",
    "https://oauth2.googleapis.com",
    "https://tasks.googleapis.com",
)


def require_google(session: Session) -> None:
    """Refuses, in one question, every Google host not yet allowed."""
    require_hosts(session, GOOGLE_HOSTS, purpose=PURPOSE)
