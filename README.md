# ABEtworks Lead Generation Agent

AI-powered lead generation, outreach, and nurturing system for ABEtworks.in. Automatically finds potential clients via Google Maps, sends personalized outreach via email and WhatsApp, nurtures leads with drip campaigns timed around Indian festivals, and uses LLM-based intent classification to auto-reply or escalate to the business owner.

## Architecture

```
+------------------------------------------------------------------+
|                       LeadGenAgent (Orchestrator)                  |
|                         lead_agent/agent.py                       |
+----------+-----------+-----------+-----------+-----------+--------+
           |           |           |           |           |
    +------+---+ +-----+----+ +---+------+ +--+------+ +--+--------+
    | Scraper  | | Outreach | | Campaign | | Intel   | | Webhooks  |
    | Module   | | Module   | | Module   | | Module  | | Module    |
    +------+---+ +-----+----+ +---+------+ +--+------+ +--+--------+
           |           |           |           |           |
    +------+---+ +-----+----+ +---+------+ +--+------+ +--+--------+
    | Google   | | Email    | | Festival | | Intent  | | FastAPI   |
    | Maps API | | Sender   | | Calendar | | Classif.| | Listener  |
    +----------+ +-----+----+ +----------+ +--+------+ +-----------+
                 | WhatsApp |              | Auto    |
                 | Sender   |              | Respond |
                 +-----+----+              +--+------+
                 | Personal.|              | Convo   |
                 | izer     |              | Manager |
                 +----------+              +---------+
                                                |
                                          +-----+------+
                                          | Owner      |
                                          | Notifier   |
                                          +------------+

                       +------------------+
                       |   SQLite/DB      |
                       |   (LeadStore)    |
                       +------------------+
```

## Modules

| Module | Description |
|--------|-------------|
| `lead_agent/scraper/` | Finds leads via Google Maps Places API |
| `lead_agent/outreach/` | Sends emails and WhatsApp messages with personalized templates |
| `lead_agent/campaigns/` | Festival calendar (Indian festivals) and drip campaign scheduler |
| `lead_agent/intelligence/` | LLM-based intent classification and auto-response generation |
| `lead_agent/notifications/` | Alerts the business owner about hot leads |
| `lead_agent/webhooks/` | FastAPI webhook server for incoming email/WhatsApp replies |
| `lead_agent/database/` | SQLAlchemy-based lead and interaction storage |

## Setup

### Prerequisites

- Python 3.11+
- API keys for: Google Maps, OpenAI, Twilio (WhatsApp), SMTP credentials

### Installation

```bash
# Clone the repository
git clone <repo-url>
cd ai-new-1

# Create and activate virtual environment
python -m venv venv
source venv/bin/activate  # Linux/Mac
# or: venv\Scripts\activate  # Windows

# Install dependencies
pip install -r requirements.txt

# Copy environment file and configure
cp .env.example .env
# Edit .env with your API keys (see Configuration section below)

# Initialize the database
python -m lead_agent --init-db
```

### Configuration

Create a `.env` file with the following keys:

```env
# OpenAI - for intent classification and auto-responses
OPENAI_API_KEY=sk-your-key-here

# Google Maps - for lead scraping
GOOGLE_MAPS_API_KEY=your-google-maps-key

# SMTP - for sending emails
SMTP_HOST=smtp.gmail.com
SMTP_PORT=587
SMTP_USER=your-email@gmail.com
SMTP_PASSWORD=your-app-password
SENDER_EMAIL=your-email@gmail.com

# Twilio - for WhatsApp messaging
TWILIO_ACCOUNT_SID=ACxxxxxxxxx
TWILIO_AUTH_TOKEN=your-auth-token
TWILIO_WHATSAPP_FROM=whatsapp:+14155238886

# Owner contact (where hot lead alerts go)
OWNER_PHONE=+919876543210
OWNER_EMAIL=owner@abetworks.in

# Business info
BUSINESS_NAME=ABEtworks
BUSINESS_SERVICES=website building,CRM,digital marketing,AI tools

# Database
DATABASE_URL=sqlite:///leads.db
```

### API Key Setup

1. **Google Maps API**: Go to [Google Cloud Console](https://console.cloud.google.com/), enable Places API, create an API key.

2. **OpenAI API**: Sign up at [OpenAI Platform](https://platform.openai.com/), generate an API key under API keys section.

3. **Twilio (WhatsApp)**: Create a [Twilio account](https://www.twilio.com/), set up a WhatsApp Sandbox under Messaging > Try it Out > Send a WhatsApp message. Note your Account SID, Auth Token, and sandbox number.

4. **SMTP (Gmail)**: Enable 2-factor auth on your Google account, then create an App Password at [Google App Passwords](https://myaccount.google.com/apppasswords). Use this as `SMTP_PASSWORD`.

## Usage

The agent runs in different modes depending on what you need:

```bash
# Run full pipeline (scrape -> outreach -> nurture)
python -m lead_agent full

# Run specific modes
python -m lead_agent scrape      # Find new leads via Google Maps
python -m lead_agent outreach    # Send initial messages to new leads
python -m lead_agent nurture     # Process scheduled drip campaigns
python -m lead_agent listen      # Start webhook server for incoming messages

# Run in a continuous loop (every 5 minutes)
python -m lead_agent full --loop --interval 300

# Check agent status
python -m lead_agent --status

# Initialize database
python -m lead_agent --init-db

# Verbose logging
python -m lead_agent full -v
```

### Webhook Server (Listen Mode)

When running in `listen` mode, the agent starts a FastAPI server on port 8000 that accepts:

- **WhatsApp messages** at `POST /webhooks/whatsapp` (Twilio webhook format)
- **Email replies** at `POST /webhooks/email` (JSON payload)
- **Health check** at `GET /health`

Configure your Twilio WhatsApp webhook URL to point to: `https://your-domain.com/webhooks/whatsapp`

### Campaign Scheduler

The scheduler respects IST business hours (9 AM - 7 PM, Monday to Saturday) and enforces a daily send limit (default: 50 messages/day).

Drip campaign sequence:
- **Day 1**: Initial outreach
- **Day 3**: Follow-up message
- **Day 7**: Value/discount offer
- **Day 14**: Festival wish (if applicable)

### Festival Calendar

Built-in Indian festival calendar includes:
- Diwali, Holi, Navratri, Dussehra, Ganesh Chaturthi
- Eid ul-Fitr, Christmas, New Year
- Republic Day, Independence Day, Raksha Bandhan

You can add custom events (business anniversary, product launches, etc.) programmatically.

## Template Customization

Message templates are in the `templates/` directory:

```
templates/
  email/
    initial_outreach.html
    follow_up.html
    festival_wish.html
    discount_offer.html
  whatsapp/
    initial_outreach.txt
    follow_up.txt
    festival_wish.txt
    discount_offer.txt
```

Templates use Jinja2 syntax. Available variables:
- `{{ business_name }}` - The lead's business name
- `{{ owner_name }}` - Your business name (ABEtworks)
- `{{ services }}` - Comma-separated list of your services
- `{{ festival_name }}` - Festival name (for festival templates)
- `{{ discount }}` - Discount percentage (for offer templates)

## Running Tests

```bash
# Run all tests
python -m pytest tests/ -v

# Run specific test modules
python -m pytest tests/test_campaigns.py -v
python -m pytest tests/test_agent.py -v
```

## Deployment Suggestions

1. **VPS/Cloud VM**: Run with `--loop` mode via systemd or supervisor for continuous operation.

2. **Webhook hosting**: Use a reverse proxy (nginx/caddy) with HTTPS for the webhook listener. Services like ngrok work for development.

3. **Scheduled runs**: Use cron for periodic scrape/outreach/nurture instead of `--loop`:
   ```cron
   # Run scrape at 9 AM IST daily
   30 3 * * * cd /path/to/project && venv/bin/python -m lead_agent scrape
   # Run outreach at 10 AM IST daily
   30 4 * * * cd /path/to/project && venv/bin/python -m lead_agent outreach
   # Run nurture every 2 hours during business hours
   30 3-13/2 * * * cd /path/to/project && venv/bin/python -m lead_agent nurture
   ```

4. **Database**: For production, switch from SQLite to PostgreSQL by changing `DATABASE_URL` in `.env`.

## Project Structure

```
ai-new-1/
  lead_agent/
    __init__.py
    __main__.py          # python -m lead_agent entry point
    main.py              # CLI parser and main function
    agent.py             # LeadGenAgent orchestrator
    config.py            # Pydantic settings
    knowledge_base.py    # Business knowledge for LLM context
    scraper/
      google_maps.py     # Google Maps Places API scraper
      enricher.py        # Lead enrichment (website analysis)
      search_queries.py  # Query builder for different categories
    outreach/
      email_sender.py    # SMTP email sending
      whatsapp_sender.py # Twilio WhatsApp messaging
      personalizer.py    # Message personalization with lead data
    campaigns/
      festivals.py       # Indian festival calendar
      scheduler.py       # Drip campaign scheduler (IST business hours)
    intelligence/
      intent_classifier.py   # LLM-based intent detection
      auto_responder.py      # Automatic reply generation
      conversation_manager.py # Conversation state tracking
    notifications/
      owner_notifier.py  # Hot lead alerts via email/WhatsApp
    webhooks/
      listener.py        # FastAPI webhook server
    database/
      models.py          # SQLAlchemy models
      store.py           # CRUD operations
  templates/             # Email and WhatsApp message templates
  tests/                 # Pytest test suite
  requirements.txt
  .env.example
```

## License

Proprietary - ABEtworks.in
