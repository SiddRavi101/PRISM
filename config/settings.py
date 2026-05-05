import os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
OUTPUT_DIR = Path(os.getenv("OUTPUT_DIR", BASE_DIR / "output"))
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

CONFIDENCE_THRESHOLD = float(os.getenv("CONFIDENCE_THRESHOLD", "0.65"))
LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO")

FEDERAL_REGISTER_RSS = "https://www.federalregister.gov/documents/search.rss?conditions[term]=cybersecurity"
FEDERAL_REGISTER_API = "https://www.federalregister.gov/api/v1/documents.json"
CISA_ADVISORIES_RSS = "https://www.cisa.gov/cybersecurity-advisories/all.xml"
CISA_NEWS_RSS = "https://www.cisa.gov/news.xml"

NIST_BASELINE_PATH = DATA_DIR / "nist_800_53_rev5.json"
SYSTEMS_PATH = DATA_DIR / "systems.json"

FEDERAL_REGISTER_PARAMS = {
    "conditions[term]": "cybersecurity information security",
    "conditions[type][]": ["RULE", "PRORULE", "NOTICE"],
    "per_page": 20,
    "order": "newest",
    "fields[]": ["title", "abstract", "publication_date", "document_number",
                 "agencies", "full_text_xml_url", "html_url", "pdf_url"],
}
