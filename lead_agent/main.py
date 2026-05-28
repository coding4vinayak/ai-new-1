"""Main entry point for the lead agent system."""

import argparse
import sys

from lead_agent.config import Settings
from lead_agent.database.store import LeadStore
from lead_agent.knowledge_base import KnowledgeBase


def create_parser() -> argparse.ArgumentParser:
    """Create the CLI argument parser."""
    parser = argparse.ArgumentParser(
        description="ABEtworks Lead Generation and Nurturing Agent"
    )
    parser.add_argument(
        "mode",
        nargs="?",
        default="full",
        choices=["scrape", "outreach", "campaign", "listen", "full"],
        help="Agent mode to run (default: full)",
    )
    parser.add_argument(
        "--init-db",
        action="store_true",
        help="Initialize the database tables",
    )
    return parser


def main() -> None:
    """Main entry point for the lead agent."""
    parser = create_parser()
    args = parser.parse_args()

    # Load configuration
    settings = Settings()

    # Initialize database
    store = LeadStore(database_url=settings.database_url)

    if args.init_db:
        store.init_db()
        print("Database initialized successfully.")
        return

    # Initialize knowledge base
    kb = KnowledgeBase()

    print(f"Starting {settings.business_name} Lead Agent in '{args.mode}' mode...")
    print(f"Services: {', '.join(settings.services_list)}")
    print(f"Database: {settings.database_url}")

    if args.mode == "scrape":
        print("Scraping mode - not yet implemented")
    elif args.mode == "outreach":
        print("Outreach mode - not yet implemented")
    elif args.mode == "campaign":
        print("Campaign mode - not yet implemented")
    elif args.mode == "listen":
        print("Listen mode - not yet implemented")
    elif args.mode == "full":
        print("Full mode - not yet implemented")


if __name__ == "__main__":
    main()
