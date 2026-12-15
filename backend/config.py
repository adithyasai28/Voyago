import os
from dotenv import load_dotenv

load_dotenv()

# --- Airports ---
AIRPORTS = ["HYD", "BOM", "DEL", "MAA", "BLR", "CCU"]
DOMESTIC_NE_ARRIVALS = ["GAU", "IXB", "IXS", "IXU", "DMU"]

# --- SerpAPI ---
SERPAPI_KEY = os.getenv("SERPAPI_KEY", "")

# --- LLM ---
LLM_PROVIDER = os.getenv("LLM_PROVIDER", "ollama")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "codegemma:7b")
OLLAMA_HOST  = os.getenv("OLLAMA_HOST", "http://localhost:11434")

# DeepSeek / OpenAI fallback
LLM_API_URL = os.getenv("LLM_API_URL", "https://api.deepseek.com/v1")
LLM_MODEL   = os.getenv("LLM_MODEL", "deepseek-chat")
LLM_API_KEY = os.getenv("LLM_API_KEY", "")

# --- Database ---
DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./deals.db")

# --- Scheduler ---
CRON_HOUR   = int(os.getenv("CRON_HOUR", "6"))
CRON_MINUTE = int(os.getenv("CRON_MINUTE", "0"))

# --- Rule-based thresholds ---
DEAL_PRICE_RATIO = float(os.getenv("DEAL_PRICE_RATIO", "0.60"))
MAX_LAYOVER_MINS = int(os.getenv("MAX_LAYOVER_MINS", "480"))
TRUSTED_AIRLINES = [a.strip() for a in os.getenv(
    "TRUSTED_AIRLINES",
    "IndiGo,Air India,Vistara,Akasa Air,SpiceJet,Go First"
).split(",")]

# --- Langfuse (observability) ---
LANGFUSE_PUBLIC_KEY = os.getenv("LANGFUSE_PUBLIC_KEY", "")
LANGFUSE_SECRET_KEY = os.getenv("LANGFUSE_SECRET_KEY", "")
LANGFUSE_HOST       = os.getenv("LANGFUSE_HOST", "https://cloud.langfuse.com")

# --- Destination countries (for country-picker feature) ---
# Maps country name → {airports, emoji, region}
COUNTRY_DESTINATIONS: dict = {
    "Thailand":      {"airports": ["BKK", "HKT", "CNX"], "emoji": "🇹🇭", "region": "international"},
    "UAE":           {"airports": ["DXB", "AUH", "SHJ"], "emoji": "🇦🇪", "region": "international"},
    "Singapore":     {"airports": ["SIN"],               "emoji": "🇸🇬", "region": "international"},
    "Malaysia":      {"airports": ["KUL"],               "emoji": "🇲🇾", "region": "international"},
    "Qatar":         {"airports": ["DOH"],               "emoji": "🇶🇦", "region": "international"},
    "UK":            {"airports": ["LHR", "LGW"],        "emoji": "🇬🇧", "region": "international"},
    "France":        {"airports": ["CDG"],               "emoji": "🇫🇷", "region": "international"},
    "Germany":       {"airports": ["FRA", "MUC"],        "emoji": "🇩🇪", "region": "international"},
    "Japan":         {"airports": ["NRT", "KIX"],        "emoji": "🇯🇵", "region": "international"},
    "Hong Kong":     {"airports": ["HKG"],               "emoji": "🇭🇰", "region": "international"},
    "Australia":     {"airports": ["SYD", "MEL"],        "emoji": "🇦🇺", "region": "international"},
    "USA":           {"airports": ["JFK", "LAX", "ORD"], "emoji": "🇺🇸", "region": "international"},
    "Sri Lanka":     {"airports": ["CMB"],               "emoji": "🇱🇰", "region": "international"},
    "Nepal":         {"airports": ["KTM"],               "emoji": "🇳🇵", "region": "international"},
    "NE India":      {"airports": ["GAU", "IXB", "IXS"], "emoji": "🇮🇳", "region": "domestic_ne"},
}
