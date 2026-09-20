"""
Fetches SDE-1 / entry-level software engineering jobs directly from company
career websites (Honeywell, NeoSOFT, and Greenhouse-hosted boards such as
Stripe, Databricks, MongoDB, GitLab, Elastic, Cloudflare).

Each adapter returns jobs in the same dict shape used by job_searcher.py:
{id, title, company, location, link, description, source}

Adding a new company:
- Greenhouse board  -> add {"type": "greenhouse", "board": "<board-token>", ...}
  (board token = the subdomain of their greenhouse board URL, e.g.
  boards.greenhouse.io/<board-token>)
- Oracle Recruiting Cloud site -> add {"type": "oracle_ce", ...} with the
  careers vanity domain, the oraclecloud API host and the siteNumber
  (visible in the career site HTML as data-sitenumber).
"""

import re
import requests
from bs4 import BeautifulSoup
from urllib.parse import quote

from job_searcher import HEADERS, clean_html_text

# ==========================================
# Company configuration
# ==========================================
COMPANIES = [
    # User-requested companies
    {
        "type": "oracle_ce",
        "name": "Honeywell",
        "api_host": "ibqbjb.fa.ocs.oraclecloud.com",
        "site_number": "CX_1",
        "job_url_base": "https://careers.honeywell.com/en/sites/Honeywell/job",
        "country": "India",
        "keywords": ["software engineer", "full stack developer", "sde"],
        "pages_per_keyword": 2,
    },
    {
        "type": "neosoft",
        "name": "NeoSOFT",
        "company_display": "NeoSOFT Technologies",
        "url": "https://careers.neosofttech.com/",
    },
    # Greenhouse-hosted career sites of tech companies hiring SDE-1s in India
    {"type": "greenhouse", "name": "Stripe", "board": "stripe"},
    {"type": "greenhouse", "name": "Databricks", "board": "databricks"},
    {"type": "greenhouse", "name": "MongoDB", "board": "mongodb"},
    {"type": "greenhouse", "name": "GitLab", "board": "gitlab"},
    {"type": "greenhouse", "name": "Elastic", "board": "elastic"},
    {"type": "greenhouse", "name": "Cloudflare", "board": "cloudflare"},
]

MAX_JOBS_PER_COMPANY = 10

# ==========================================
# SDE-1 / entry-level title filtering
# ==========================================
# Titles we skip outright: clearly senior or non-engineering-track wording.
EXCLUDE_TITLE_RE = re.compile(
    r"(\bsenior\b|\bsr\b|\bstaff\b|\bprincipal\b|\barchitect\b|\bmanager\b|"
    r"\bsupervisor\b|\bdirector\b|\bhead\b|\blead\b|\badvanced\b|\bexpert\b|"
    r"\bspecialist\b|\bintern(ship)?\b|"
    r"\b(iv|v|vi|vii)\b|\b(iii|3|4|5)\b|\bl[4-9]\b|\blevel\s*[3-9]\b)",
    re.IGNORECASE,
)

# The role must be an engineering/software one.
DEV_TITLE_RE = re.compile(
    r"(engineer|engr|developer|sde|software|programmer|full[\s-]?stack|fullstack|"
    r"front[\s-]?end|back[\s-]?end)",
    re.IGNORECASE,
)

# Signals that the role is entry level (SDE 1 / Engineer I/II / new grad).
ENTRY_SIGNAL_RE = re.compile(
    r"(\bi\b|\bii\b|\b1\b|\b2\b|entry[\s-]?level|early career|graduate|university|"
    r"campus|fresher|associate|junior|trainee)",
    re.IGNORECASE,
)

# Description signals that an unmarked title is actually entry-level.
ENTRY_DESC_RE = re.compile(
    r"(early career|new grad|university graduate|recent graduate|entry[\s-]?level|"
    r"graduate engineer|fresher|campus hire|0[\s-]?2 years|0[\s]?\+?[\s]?to[\s]?2 years)",
    re.IGNORECASE,
)

INDIA_LOCATION_RE = re.compile(
    r"(india|bangal|bengaluru|hyderabad|pune|chennai|gurgaon|gurugram|noida|"
    r"mumbai|delhi|kolkata|ahmedabad|remote.*india)",
    re.IGNORECASE,
)


def is_sde1_title(title):
    """True if a job title looks like an entry/junior-level software role."""
    if not title:
        return False
    if EXCLUDE_TITLE_RE.search(title):
        return False
    if not DEV_TITLE_RE.search(title):
        return False
    return bool(ENTRY_SIGNAL_RE.search(title))


def is_entry_level_job(title, description=""):
    """
    True if the job is an entry-level software role, either because the
    title says so (Engineer I/II, SDE 1, Early Career, ...) or because an
    unmarked engineering title has explicit entry-level wording in its
    description (new grad, 0-2 years, ...).
    """
    if not title or EXCLUDE_TITLE_RE.search(title):
        return False
    if not DEV_TITLE_RE.search(title):
        return False
    if ENTRY_SIGNAL_RE.search(title):
        return True
    return bool(ENTRY_DESC_RE.search(description or ""))


# ==========================================
# 1. ORACLE RECRUITING CLOUD (Honeywell)
# ==========================================
ORACLE_EXPAND = (
    "requisitionList.workLocation,requisitionList.otherWorkLocations,"
    "requisitionList.secondaryLocations,flexFieldsFacet.values,"
    "requisitionList.requisitionFlexFields"
)
ORACLE_FACETS = (
    "WORK_LOCATIONS%3BWORKPLACE_TYPES%3BTITLES%3BCATEGORIES%3BORGANIZATIONS%3B"
    "POSTING_DATES%3BFLEX_FIELDS%3BLOCATIONS"
)


def _oracle_ce_url(cfg, keyword, offset, location_facet_id=None):
    finder = (
        f"findReqs;siteNumber={cfg['site_number']},{ORACLE_FACETS},limit=25,"
        f"offset={offset},keyword=%22{quote(keyword)}%22,sortBy=REQ_POSTED_DATE_DESC"
    )
    if location_facet_id:
        finder += f",lastSelectedFacet=LOCATIONS,selectedLocationsFacet={location_facet_id}"
    return (
        f"https://{cfg['api_host']}/hcmRestApi/resources/latest/recruitingCEJobRequisitions"
        f"?onlyData=true&expand={ORACLE_EXPAND}&finder={finder}"
    )


def _resolve_country_facet_id(cfg):
    """
    Finds the internal location facet Id for the configured country
    (e.g. "India") by running one unfiltered keyword search first.
    """
    try:
        res = requests.get(
            _oracle_ce_url(cfg, cfg["keywords"][0], 0),
            headers=HEADERS,
            timeout=20,
        )
        if res.status_code != 200:
            return None
        facets = res.json().get("items", [{}])[0].get("locationsFacet") or []
        for facet in facets:
            if str(facet.get("Name", "")).strip().lower() == cfg["country"].lower():
                return facet.get("Id")
    except Exception as e:
        print(f"[{cfg['name']}] Could not resolve country facet: {e}")
    return None


def fetch_oracle_ce_jobs(cfg):
    """Fetches entry-level engineering jobs from an Oracle Recruiting Cloud site."""
    print(f"[{cfg['name']}] Fetching from company career site (Oracle CE)...")
    jobs = []
    seen_ids = set()

    facet_id = _resolve_country_facet_id(cfg)
    if facet_id:
        print(f"[{cfg['name']}] Location facet for {cfg['country']}: {facet_id}")

    for keyword in cfg["keywords"]:
        for page in range(cfg.get("pages_per_keyword", 2)):
            try:
                offset = page * 25
                res = requests.get(
                    _oracle_ce_url(cfg, keyword, offset, facet_id),
                    headers=HEADERS,
                    timeout=20,
                )
                if res.status_code != 200:
                    continue
                requisitions = (
                    res.json().get("items", [{}])[0].get("requisitionList") or []
                )
                if not requisitions:
                    break

                for req in requisitions:
                    req_id = str(req.get("Id", ""))
                    title = req.get("Title", "")
                    location = req.get("PrimaryLocation", "")
                    country_code = req.get("PrimaryLocationCountry", "")
                    short_desc = clean_html_text(req.get("ShortDescriptionStr", ""))

                    if req_id in seen_ids:
                        continue
                    if not is_entry_level_job(title, short_desc):
                        continue
                    # Country check as a safety net even when facet-filtered
                    if facet_id and country_code and country_code != "IN":
                        continue
                    if not facet_id and not INDIA_LOCATION_RE.search(location):
                        # Without the facet we only keep the target country
                        continue

                    seen_ids.add(req_id)
                    posted = req.get("PostedDate", "")
                    description = (
                        f"{title} at {cfg['name']} ({location}). "
                        f"Posted: {posted}.\n\n{short_desc}"
                    )
                    jobs.append({
                        "id": f"{cfg['name'].lower()}_{req_id}",
                        "title": title,
                        "company": cfg["name"],
                        "location": location,
                        "link": f"{cfg['job_url_base']}/{req_id}/",
                        "description": description[:3500],
                        "source": cfg["name"],
                    })
                    if len(jobs) >= MAX_JOBS_PER_COMPANY:
                        break
                if len(jobs) >= MAX_JOBS_PER_COMPANY:
                    break
            except Exception as e:
                print(f"[{cfg['name']}] Error on keyword '{keyword}' page {page}: {e}")
        if len(jobs) >= MAX_JOBS_PER_COMPANY:
            break

    print(f"[{cfg['name']}] Found {len(jobs)} entry-level jobs.")
    return jobs


# ==========================================
# 2. NEOSOFT (careers.neosofttech.com)
# ==========================================
NEOSOFT_ROLE_RE = re.compile(
    r"(developer|engineer|full[\s-]?stack|front[\s-]?end|back[\s-]?end|"
    r"react|angular|vue|\.net|dotnet|node|python|java|mean|mern)",
    re.IGNORECASE,
)

# Candidate-stack keywords used to rank NeoSOFT role families so the most
# relevant (React, .NET, full-stack) are kept within the per-company cap.
NEOSOFT_PRIORITY_RE = re.compile(
    r"(react|\.net|dotnet|full[\s-]?stack|mern|mean|front[\s-]?end|javascript)",
    re.IGNORECASE,
)


def fetch_neosoft_jobs(cfg):
    """
    NeoSOFT's careers portal lists current hiring by role family (e.g.
    "ASP.NET CORE / Full-Stack Developer (2-8 Years)") grouped under
    technology categories. We scrape those role families and let the AI
    evaluator judge experience fit.
    """
    print("[NeoSOFT] Fetching role families from careers portal...")
    all_roles = []
    try:
        res = requests.get(cfg["url"], headers=HEADERS, timeout=20)
        if res.status_code != 200:
            print(f"[NeoSOFT] Failed with status {res.status_code}")
            return []

        soup = BeautifulSoup(res.text, "html.parser")
        for heading in soup.find_all("h5"):
            category = heading.get_text(strip=True)
            if not category:
                continue
            list_elem = heading.find_next("ul")
            if not list_elem:
                continue
            for li in list_elem.find_all("li"):
                role = li.get_text(strip=True)
                if not role or not NEOSOFT_ROLE_RE.search(role):
                    continue
                # Skip senior-track role families (Lead/Architect/Manager)
                # unless the role itself carries an entry-level signal.
                if EXCLUDE_TITLE_RE.search(role) and not ENTRY_SIGNAL_RE.search(role):
                    continue
                all_roles.append((role, category))
    except Exception as e:
        print(f"[NeoSOFT] Error fetching careers portal: {e}")
        return []

    # Rank so candidate-stack roles (React, .NET, full-stack, MERN) come
    # first and survive the per-company cap.
    all_roles.sort(
        key=lambda rc: (0 if NEOSOFT_PRIORITY_RE.search(rc[0]) else 1, rc[0])
    )

    jobs = []
    for role, category in all_roles:
        slug = re.sub(r"[^a-z0-9]+", "-", role.lower()).strip("-")
        jobs.append({
            "id": f"neosoft_{slug[:60]}",
            "title": role,
            "company": cfg.get("company_display", cfg["name"]),
            "location": "India (Multiple Offices)",
            # Anchor links keep each role family unique for the tracker
            "link": f"{cfg['url']}#{slug[:40]}",
            "description": (
                f"NeoSOFT Technologies is currently hiring for: {role} "
                f"(Technology area: {category}). Apply directly via the "
                f"NeoSOFT careers portal. NeoSOFT is an ISO 27001:2013 "
                f"certified global IT consulting company."
            ),
            "source": "NeoSOFT",
        })
        if len(jobs) >= MAX_JOBS_PER_COMPANY:
            break

    print(f"[NeoSOFT] Found {len(jobs)} relevant role families "
          f"(of {len(all_roles)} dev roles).")
    return jobs


# ==========================================
# 3. GREENHOUSE BOARDS (Stripe, Databricks, ...)
# ==========================================
def fetch_greenhouse_jobs(cfg):
    """Fetches India-based entry-level jobs from a Greenhouse job board."""
    print(f"[{cfg['name']}] Fetching from Greenhouse board '{cfg['board']}'...")
    jobs = []
    try:
        res = requests.get(
            f"https://boards-api.greenhouse.io/v1/boards/{cfg['board']}/jobs?content=true",
            headers=HEADERS,
            timeout=30,
        )
        if res.status_code != 200:
            print(f"[{cfg['name']}] Greenhouse board failed with status {res.status_code}")
            return []

        for item in res.json().get("jobs", []):
            title = item.get("title", "")
            desc = clean_html_text(item.get("content", ""))

            # Location: check primary location and all offices for India
            location = (item.get("location") or {}).get("name", "")
            offices = item.get("offices") or []
            office_names = [o.get("name", "") for o in offices] + [location]
            if not any(INDIA_LOCATION_RE.search(n) for n in office_names if n):
                continue
            if not is_entry_level_job(title, desc):
                continue

            updated = (item.get("updated_at") or "")[:10]
            description = (
                f"{title} at {cfg['name']} ({location}). "
                f"Last updated: {updated}.\n\n{desc}"
            )
            jobs.append({
                "id": f"{cfg['board']}_{item.get('id')}",
                "title": title,
                "company": cfg["name"],
                "location": location or "India",
                "link": item.get("absolute_url"),
                "description": description[:3500],
                "source": cfg["name"],
            })
            if len(jobs) >= MAX_JOBS_PER_COMPANY:
                break

        print(f"[{cfg['name']}] Found {len(jobs)} India entry-level jobs.")
    except Exception as e:
        print(f"[{cfg['name']}] Error fetching Greenhouse board: {e}")
    return jobs


# ==========================================
# AGGREGATOR
# ==========================================
ADAPTERS = {
    "oracle_ce": fetch_oracle_ce_jobs,
    "neosoft": fetch_neosoft_jobs,
    "greenhouse": fetch_greenhouse_jobs,
}


def fetch_company_career_jobs():
    """
    Queries all configured company career sites for SDE-1 / entry-level
    software engineering roles (Honeywell, NeoSOFT, Stripe, Databricks,
    MongoDB, GitLab, Elastic, Cloudflare).
    """
    print("========================================")
    print("Searching Company Career Websites...")
    print("========================================")

    all_jobs = []
    for cfg in COMPANIES:
        adapter = ADAPTERS.get(cfg["type"])
        if not adapter:
            print(f"[{cfg.get('name')}] Unknown adapter type '{cfg['type']}', skipping.")
            continue
        try:
            all_jobs.extend(adapter(cfg))
        except Exception as e:
            print(f"[{cfg.get('name')}] Adapter failed: {e}")

    print(f"Company career sites total: {len(all_jobs)} jobs.")
    return all_jobs
