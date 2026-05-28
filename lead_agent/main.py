"""Main entry point for the lead agent system."""

import argparse
import logging
import sys

from lead_agent.agent import LeadGenAgent, RunMode
from lead_agent.config import Settings
from lead_agent.database.store import LeadStore


def create_parser() -> argparse.ArgumentParser:
    """Create the CLI argument parser."""
    parser = argparse.ArgumentParser(
        prog="lead_agent",
        description="ABEtworks Lead Generation and Nurturing Agent - "
        "AI-powered system for finding, contacting, and nurturing business leads.",
    )
    parser.add_argument(
        "mode",
        nargs="?",
        default="full",
        choices=["scrape", "outreach", "nurture", "listen", "full"],
        help="Agent mode to run (default: full). "
        "scrape=find new leads, outreach=send initial messages, "
        "nurture=run warming campaigns, listen=start webhook server, "
        "full=run all modes in sequence",
    )
    parser.add_argument(
        "--init-db",
        action="store_true",
        help="Initialize the database tables and exit",
    )
    parser.add_argument(
        "--loop",
        action="store_true",
        help="Run continuously in a loop (applies to scrape, outreach, nurture, full)",
    )
    parser.add_argument(
        "--interval",
        type=int,
        default=300,
        help="Seconds between loop iterations (default: 300)",
    )
    parser.add_argument(
        "--status",
        action="store_true",
        help="Print agent status and exit",
    )
    parser.add_argument(
        "--verbose", "-v",
        action="store_true",
        help="Enable verbose (DEBUG) logging",
    )
    return parser


def setup_logging(verbose: bool = False) -> None:
    """Configure logging for the application.

    Args:
        verbose: If True, set level to DEBUG. Otherwise INFO.
    """
    level = logging.DEBUG if verbose else logging.INFO
    logging.basicConfig(
        level=level,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )


def main() -> None:
    """Main entry point for the lead agent."""
    parser = create_parser()
    args = parser.parse_args()

    setup_logging(verbose=args.verbose)

    # Load configuration
    settings = Settings()

    # Handle --init-db
    if args.init_db:
        store = LeadStore(database_url=settings.database_url)
        store.init_db()
        print("Database initialized successfully.")
        return

    # Create the agent
    agent = LeadGenAgent(settings=settings)

    # Handle --status
    if args.status:
        agent.initialize()
        status = agent.get_status()
        print(f"Agent Status for {status['business_name']}")
        print(f"  Initialized: {status['initialized']}")
        print(f"  Services: {', '.join(status['services'])}")
        print(f"  Active Campaigns: {status['active_campaigns']}")
        print(f"  Upcoming Festivals (30 days): {status['upcoming_festivals']}")
        return

    # Map CLI mode string to RunMode enum
    mode_map = {
        "scrape": RunMode.SCRAPE,
        "outreach": RunMode.OUTREACH,
        "nurture": RunMode.NURTURE,
        "listen": RunMode.LISTEN,
        "full": RunMode.FULL,
    }
    mode = mode_map[args.mode]

    print(f"Starting {settings.business_name} Lead Agent in '{args.mode}' mode...")
    print(f"Services: {', '.join(settings.services_list)}")

    # Run the agent
    agent.run(mode=mode, loop=args.loop, interval=args.interval)


if __name__ == "__main__":
    main()
