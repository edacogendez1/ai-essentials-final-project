
import html
import re

import streamlit as st
import pandas as pd
from datetime import datetime, timezone

from collect_jobs import collect_all_jobs, BASE_DIR as JOBS_BASE_DIR

from classify_jobs import (
    classify_employment_type_with_description,
    classify_seniority_with_description,
    classify_job_categories
)

from job_matching import (
    filter_matching_candidates,
    rank_job_matches,
    warm_job_embeddings
)

from io import BytesIO
from pypdf import PdfReader
from docx import Document


def extract_resume_text(uploaded_file):
    file_bytes = uploaded_file.getvalue()

    if uploaded_file.name.lower().endswith(".pdf"):
        reader = PdfReader(BytesIO(file_bytes))
        text = "\n".join(
            page.extract_text() or ""
            for page in reader.pages
        )

    elif uploaded_file.name.lower().endswith(".docx"):
        document = Document(BytesIO(file_bytes))
        text = "\n".join(
            paragraph.text
            for paragraph in document.paragraphs
        )

    else:
        return ""

    return text.strip()


# ----------------------------------------
# PAGE CONFIGURATION
# ----------------------------------------

st.set_page_config(
    page_title="AI Job Search Assistant",
    layout="wide"
)

# Store student feedback on job recommendations
if "job_feedback" not in st.session_state:
    st.session_state["job_feedback"] = {}

# ----------------------------------------
# WEBSITE STYLING
# ----------------------------------------

st.markdown("""
<style>

    /* Main page background */
    .stApp {
        background-color: #FCFBF8;
    }

    /* Page width and spacing */
    .block-container {
        max-width: 1200px;
        padding-top: 2rem;
        padding-bottom: 3rem;
    }

    /* Headings */
    h1, h2, h3 {
        color: #25352D;
        letter-spacing: -0.5px;
    }

    /* General text */
    p, label {
        color: #374151;
    }

    /* Primary buttons: white text */
    div.stButton > button[kind="primary"],
    div.stButton > button[kind="primary"]:hover,
    div.stButton > button[kind="primary"]:focus {
        color: #FFFFFF !important;
    }

    div.stButton > button[kind="primary"] p,
    div.stButton > button[kind="primary"]:hover p,
    div.stButton > button[kind="primary"]:focus p {
        color: #FFFFFF !important;
    }
    
    /* Bordered containers */
    div[data-testid="stVerticalBlockBorderWrapper"],
    div[data-testid="stVerticalBlockBorderWrapper"] > div,
    div[data-testid="stVerticalBlockBorderWrapper"] > div > div {
        background-color: #FFFFFF !important;
        border-radius: 16px;
    }

    /* Job listing and recommendation cards */
    div[class*="st-key-job-card-"],
    div[data-testid="stVerticalBlockBorderWrapper"]:has(> div[class*="st-key-job-card-"]),
    div[data-testid="stVerticalBlockBorderWrapper"]:has(> div[class*="st-key-job-card-"]) > div > div,
    div[data-testid="stVerticalBlockBorderWrapper"][class*="st-key-job-card-"] > div,
    div[data-testid="stVerticalBlockBorderWrapper"][class*="st-key-job-card-"] > div > div {
        background-color: #FFFFFF !important;
        border-radius: 16px;
    }

    /* Sage-green dropdown backgrounds */
    div[data-testid="stSelectbox"] div[data-baseweb="select"],
    div[data-testid="stSelectbox"] div[data-baseweb="select"] > div,
    div[data-testid="stSelectbox"] div[data-baseweb="select"] > div > div {
        background-color: #EAF1E9 !important;
        border-color: #D5E2D3 !important;
        border-radius: 10px !important;
    }

    /* Dropdown text */
    div[data-testid="stSelectbox"] div[data-baseweb="select"] span {
        color: #25352D !important;
    }

    /* Dropdown icon */
    div[data-testid="stSelectbox"] svg {
        color: #25352D !important;
    }

    /* Text inputs */
    .stTextInput input {
        background-color: #EAF1E9 !important;
        border: 1px solid #D5E2D3 !important;
        border-radius: 10px !important;
        color: #25352D !important;
    }

    /* Input placeholders */
    .stTextInput input::placeholder {
        color: #788A7B !important;
    }

    /* Text input focus */
    .stTextInput input:focus {
        border-color: #47745E !important;
        box-shadow: 0 0 0 1px #47745E !important;
    }

    /* Employment type badge */
    .pill {
        display: inline-block;
        background-color: #E7EFE8;
        color: #355A47;
        padding: 0.25rem 0.65rem;
        border-radius: 999px;
        font-size: 0.8rem;
        font-weight: 600;
    }

    /* Apply button */
    .stLinkButton a[data-testid="stBaseLinkButton-primary"] {
        background-color: #47745E !important;
        border-color: #47745E !important;
        color: #FFFFFF !important;
        border-radius: 12px !important;
    }

    /* White text inside Apply button */
    .stLinkButton a[data-testid="stBaseLinkButton-primary"] p {
        color: #FFFFFF !important;
    }

    /* Apply button hover */
    .stLinkButton a[data-testid="stBaseLinkButton-primary"]:hover {
        background-color: #355A47 !important;
        border-color: #355A47 !important;
        color: #FFFFFF !important;
    }

    /* Active tab styling */
    .stTabs [data-baseweb="tab"][aria-selected="true"] {
        color: #47745E !important;
        border-bottom-color: #47745E !important;
    }

    /* Tab underline */
    .stTabs [data-baseweb="tab-highlight"] {
        background-color: #47745E !important;
    }

    /* Force select dropdowns to match the sage-green inputs */
div[data-testid="stSelectbox"] [data-baseweb="select"] > div,
div[data-testid="stSelectbox"] [data-baseweb="select"] > div > div,
div[data-testid="stSelectbox"] [data-baseweb="select"] [data-baseweb="select"] {
    background: #EAF1E9 !important;
    background-color: #EAF1E9 !important;
}

/* Style Streamlit's newer select control */
.stSelectbox [data-baseweb="select"] {
    background-color: #EAF1E9 !important;
    border-radius: 10px !important;
}
</style>
""", unsafe_allow_html=True)
# ----------------------------------------
# COMPANY LOGOS
# ----------------------------------------

COMPANY_DOMAINS = {
    "Stripe": "stripe.com",
    "Palantir": "palantir.com",
    "Datadog": "datadoghq.com",
    "Airbnb": "airbnb.com",
    "Robinhood": "robinhood.com",
    "Affirm": "affirm.com",
    "DoorDash": "doordash.com",
    "Duolingo - University Recruitment": "duolingo.com",
    "IDEO": "ideo.com",
    "fairlife": "fairlife.com",
    "Figure AI": "figure.ai",
    "Figure": "figure.com",
    "FourKites": "fourkites.com",
    "CAI": "cagents.com",
    "Allegiant Air": "allegiantair.com",
    "Adyen": "adyen.com",
    "Beyond Finance": "beyondfinance.com",
    "Supporting Strategies": "supportingstrategies.com",
    "American Institutes for Research": "air.org",
    "Reformation": "thereformation.com",
    "FAM Brands": "fambrands.com",
    "Twilio": "twilio.com",
    "Anthropic": "anthropic.com",
    "Flexport": "flexport.com",
    "Braze": "braze.com",
    "Extend": "paywithextend.com",
    "Metronome": "metronome.com",
    "The Virtus Solution": "thevirtussolution.com",

    # Technology, Finance & AI
    "Scale AI": "scale.com",
    "Figma": "figma.com",
    "Chime": "chime.com",
    "Cloudflare": "cloudflare.com",
    "Reddit": "reddit.com",
    "Gusto": "gusto.com",
    "Endor Labs": "endorlabs.com",
    "Mercury": "mercury.com",
    "Chainguard": "chainguard.dev",
    "Vercel": "vercel.com",
    "Snorkel AI": "snorkel.ai",
    "Kikoff": "kikoff.com",
    "Customer.io": "customer.io",
    "Labelbox": "labelbox.com",
    "MedElite Group": "medelitegrp.com",
    "xAI": "x.ai",
    "Veeam Software": "veeam.com",
    "Rocket Lab": "rocketlabusa.com",
    "PlayStation Global": "playstation.com",
    "The Specialty Alliance": "thespecialtyalliance.com",
    "SharkNinja": "sharkninja.com",
    "GitLab": "gitlab.com",
    "Precision Medicine Group": "precisionmedicinegrp.com",
    "Voyager Technologies": "voyagertechnologies.com",
    "Praxis Precision Medicines": "praxismedicines.com",
    "Anduril Industries": "anduril.com",

    # Additional Technology & Consumer Companies
    "Databricks": "databricks.com",
    "Dropbox": "dropbox.com",
    "Instacart": "instacart.com",
    "Asana": "asana.com",
    "Discord": "discord.com",
    "Samsara": "samsara.com",
    "Twitch": "twitch.tv",
    "Pinterest": "pinterest.com",
    "MongoDB": "mongodb.com",
    "Elastic": "elastic.co",
    "Peloton": "onepeloton.com",
    "SoFi": "sofi.com",
    "Betterment": "betterment.com",
    "Airtable": "airtable.com",
    "Faire": "faire.com",

    # Final 30 Companies
    "SpaceX": "spacex.com",
    "Carvana": "carvana.com",
    "EquipmentShare": "equipmentshare.com",
    "WPP Media": "wppmedia.com",
    "Capco": "capco.com",
    "Accenture Federal Services": "accenture.com",
    "Coinbase": "coinbase.com",
    "Brex": "brex.com",
    "Axon": "axon.com",
    "Esri": "esri.com",
    "Lucid Motors": "lucidmotors.com",
    "HelloFresh": "hellofresh.com",
    "Okta": "okta.com",
    "Zscaler": "zscaler.com",
    "Nebius": "nebius.com",
    "Waymo": "waymo.com",
    "Toast": "toasttab.com",
    "CoreWeave": "coreweave.com",
    "Verkada": "verkada.com",
    "Relativity Space": "relativityspace.com",
    "Zipline": "flyzipline.com",
    "Monks": "monks.com",
    "One Medical": "onemedical.com",
    "Agoda": "agoda.com",
    "Canonical": "canonical.com",
    "Roblox": "roblox.com",
    "SentinelOne": "sentinelone.com",
    "Coupang": "coupang.com",
    "SumUp": "sumup.com",
    "IMC Trading": "imc.com",
    "Tanius Technology": "tanius.com",
    "Greenland Investment Management": "greenlandim.com",
    "DRW": "drw.com",
    "Point72": "point72.com",
    "Kalshi": "kalshi.com",

    # Trading, Investment, Consulting, Healthcare & Industrial
    "Belvedere Trading": "belvederetrading.com",
    "Maven Securities": "mavensecurities.com",
    "WorldQuant": "worldquant.com",
    "Man Group": "man.com",
    "Bridgewater Associates": "bridgewater.com",
    "Bridgewater - Campus Recruiting": "bridgewater.com",
    "Databento": "databento.com",
    "Gauntlet": "gauntlet.xyz",
    "Chicago Trading Company": "chicagotrading.com",
    "MA Capital": "macapital.com",
    "Optiver - ICML": "optiver.com",
    "Engineers Gate": "www.engineersgate.com",
    "XTX Markets": "xtxmarkets.com",
    "Capstone Investment": "capstoneco.com",
    "GCM Grosvenor": "gcmgrosvenor.com",
    "Pzena Investment Management": "pzena.com",
    "Weiss Asset Management": "weissasset.com",
    "Pantheon Ventures": "pantheon.com",
    "DigitalBridge": "digitalbridge.com",
    "Northmarq": "northmarq.com",
    "Faropoint": "faropoint.com",
    "Bertram Capital": "bertramcapital.com",
    "Galvanize": "galvanize.com",
    "Focus Financial Partners": "focusfinancialpartners.com",
    "The Brattle Group": "brattle.com",
    "BGBx Consulting": "bgbx.com",
    "AMEND Consulting": "amendllc.com",
    "Integra FEC": "integrafec.com",
    "Trace3": "trace3.com",
    "Interbrand": "interbrand.com",
    "Biohub": "czbiohub.org",
    "Adams Clinical": "adamsclinical.com",
    "Precision for Medicine": "precisionformedicine.com",
    "Science 37": "science37.com",
    "Care Access": "careaccess.com",
    "CareDx": "caredx.com",
    "Iterative Health": "iterative.health",
    "Beam Therapeutics": "beamtx.com",
    "Alamar Biosciences": "alamarbio.com",
    "Legend Biotech": "legendbiotech.com",
    "ClinChoice": "clinchoice.com",
    "Headlands Research": "headlandsresearch.com",
    "Axle Research": "axleinfo.com",
    "Kiniksa Pharmaceuticals": "kiniksa.com",
    "PointClickCare": "pointclickcare.com",
    "Avalere Health": "avalerehealth.com",
    "Becker Friedman Institute PREP": "bfi.uchicago.edu",
    "Blue Rose Research": "blueroseresearch.org",
    "Social Finance": "socialfinance.org",
    "84.51 Degrees": "8451.com",
    "dunnhumby": "dunnhumby.com",
    "Hasbro": "hasbro.com",
    "AlphaSense": "alpha-sense.com",
    "Gotion": "gotion.com",
    "LG Energy Solution Arizona": "lgensol.com",
    "ON.energy": "on.energy",
    "Panthalassa": "panthalassa.com",
    "Iovance Biotherapeutics": "iovance.com",
    "Advanced Technology Services": "advancedtech.com",
    "Industrial Electric Manufacturing": "iemfg.com",
}


def get_company_logo(company):
    if not company:
        return None

    company_clean = str(company).strip().lower()

    domain = next(
        (
            domain
            for name, domain in COMPANY_DOMAINS.items()
            if name.strip().lower() == company_clean
        ),
        None
    )

    if domain:
        return (
            f"https://www.google.com/s2/favicons"
            f"?domain={domain}&sz=128"
        )

    return None


def render_company_logo(company):
    """Show the company logo, or an initials badge when none exists."""
    logo_url = get_company_logo(company)

    if logo_url:
        st.image(logo_url, width=48)
        return

    words = [
        word for word in re.split(r"[\s\-]+", str(company).strip())
        if word and word[0].isalnum()
    ]
    initials = html.escape("".join(word[0] for word in words[:2]).upper() or "?")

    st.markdown(
        f"""
        <div style="width:48px;height:48px;border-radius:10px;
                    background-color:#EAF1E9;color:#47745E;
                    display:flex;align-items:center;justify-content:center;
                    font-weight:700;font-size:18px;">
            {initials}
        </div>
        """,
        unsafe_allow_html=True
    )


# ----------------------------------------
# LIVE JOB DATA
# ----------------------------------------

def companies_file_version():
    # Changes whenever companies.csv is edited, so the cache below
    # refetches instead of showing stale results/errors.
    return (JOBS_BASE_DIR / "companies.csv").stat().st_mtime


@st.cache_data(ttl=21600, show_spinner=False)
def load_live_jobs(companies_version):
    jobs, errors = collect_all_jobs()
    last_updated = datetime.now(timezone.utc)

    return pd.DataFrame(jobs), errors, last_updated


# ----------------------------------------
# CACHED JOB CLASSIFICATION
# ----------------------------------------

@st.cache_data(show_spinner="Classifying job opportunities...")
def classify_all_jobs(jobs_df):

    jobs_df = jobs_df.copy().fillna("")

    jobs_df["employment_type"] = [
        classify_employment_type_with_description(title, description)
        for title, description in zip(
            jobs_df["job_title"], jobs_df["description"]
        )
    ]

    jobs_df["seniority_level"] = [
        classify_seniority_with_description(title, description)
        for title, description in zip(
            jobs_df["job_title"], jobs_df["description"]
        )
    ]

    jobs_df["job_categories"] = [
        classify_job_categories(title, description)
        for title, description in zip(
            jobs_df["job_title"], jobs_df["description"]
        )
    ]

    return jobs_df

# ----------------------------------------
# HOMEPAGE HEADER
# ----------------------------------------

st.title("Find your next opportunity")

st.write(
    "Explore job opportunities, discover positions that "
    "match your experience, and take the next step "
    "in your career."
)

st.caption("AI Job Search Assistant | Eda & Yuvraj")

st.divider()

# ----------------------------------------
# MAIN NAVIGATION
# ----------------------------------------

explore_tab, profile_tab, matches_tab = st.tabs(
    ["Explore Jobs", "My Profile", "AI Matches"],
    key="main_tab",
    on_change="rerun"
)

# ========================================
# TAB 1 — EXPLORE JOBS
# ========================================

with explore_tab:

    st.header("Explore Opportunities")
    st.caption("Find positions aligned with your career goals.")

    try:

        with st.spinner("Loading job opportunities..."):
            jobs_df, collection_errors, last_updated = load_live_jobs(companies_file_version())

        if collection_errors:
            st.warning(
                "Some employer job boards could not be retrieved. "
                "Results may be incomplete."
            )
            with st.expander("View API errors"):
                for error in collection_errors:
                    st.write(error)

        if jobs_df.empty:
            st.info("No job postings are available right now.")

        
        else:
            jobs_df = classify_all_jobs(jobs_df)

            # Pre-compute AI match embeddings in the background
            warm_job_embeddings(jobs_df)

            st.caption(
                f"{len(jobs_df):,} available jobs across "
                f"{jobs_df['company'].nunique()} companies"
                "  |  Last updated: "
                + last_updated.strftime("%B %d, %Y at %I:%M %p UTC")
            )

            st.write("")

            # LEFT: Filters   RIGHT: Job listings
            filter_col, results_col = st.columns(
                [1, 2.3],
                gap="large"
            )

            # --------------------------------
            # LEFT FILTER PANEL
            # --------------------------------

            with filter_col:
                with st.container(border=True):

                    st.subheader("Filters")

                    companies = ["All Companies"] + sorted(
                        jobs_df["company"].unique().tolist()
                    )

                    selected_company = st.selectbox(
                        "Company",
                        companies,
                        key="job_search_company"
                    )

                    selected_category = st.selectbox(
                        "Job Category (estimated)",
                        [
                            "All Categories",
                            "Finance",
                            "Accounting",
                            "Investment Banking",
                            "Asset Management",
                            "Consulting",
                            "Strategy",
                            "Economics",
                            "Research",
                            "Software Engineering",
                            "Artificial Intelligence & Machine Learning",
                            "Data Science",
                            "Data Analytics",
                            "Cybersecurity",
                            "Information Technology",
                            "Marketing",
                            "Sales",
                            "Business Development",
                            "Operations",
                            "Supply Chain & Logistics",
                            "Human Resources",
                            "Healthcare",
                            "Legal & Compliance",
                            "Design",
                            "Communications & Public Relations",
                            "Uncategorized"
                        ],
                        key="job_search_category"
                    )

                    selected_employment = st.selectbox(
                        "Employment Type (estimated)",
                        [
                            "Full-time",
                            "Part-time",
                            "Internship",
                            "Contract",
                            "All Types"
                        ],
                        key="job_search_employment"
                    )

                    selected_seniority = st.selectbox(
                        "Seniority Level (estimated)",
                        [
                            "All Levels",
                            "Intern",
                            "Entry-level",
                            "Mid-level",
                            "Senior",
                            "Manager",
                            "Director/Executive",
                            "Level not specified"
                        ],
                        key="job_search_seniority"
                    )

                    location_search = st.text_input(
                        "Location",
                        placeholder="Any location",
                        key="job_search_location"
                    )

                    keyword_search = st.text_input(
                        "Job Title or Keyword",
                        placeholder="Search positions",
                        key="job_search_keyword"
                    )

            # --------------------------------
            # APPLY FILTERS
            # --------------------------------

            filtered_jobs = jobs_df.copy()

            if selected_company != "All Companies":
                filtered_jobs = filtered_jobs[
                    filtered_jobs["company"] == selected_company
                ]

            # Filter by job category
            if selected_category != "All Categories":
                filtered_jobs = filtered_jobs[
                    filtered_jobs["job_categories"].apply(
                        lambda categories: selected_category in categories
                    )
                ]

            if selected_employment != "All Types":
                filtered_jobs = filtered_jobs[
                    filtered_jobs["employment_type"]
                    == selected_employment
                ]

            if selected_seniority != "All Levels":
                seniority_value = (
                    "Unknown"
                    if selected_seniority == "Level not specified"
                    else selected_seniority
                )

                filtered_jobs = filtered_jobs[
                    filtered_jobs["seniority_level"]
                    == seniority_value
                ]


            if location_search:
                filtered_jobs = filtered_jobs[
                    filtered_jobs["location"].str.contains(
                        location_search,
                        case=False,
                        regex=False
                    )
                ]

            if keyword_search:
                title_matches = (
                    filtered_jobs["job_title"].str.contains(
                        keyword_search,
                        case=False,
                        regex=False
                    )
                )

                description_matches = (
                    filtered_jobs["description"].str.contains(
                        keyword_search,
                        case=False,
                        regex=False
                    )
                )

                filtered_jobs = filtered_jobs[
                    title_matches | description_matches
                ]

            # --------------------------------
            # RIGHT JOB RESULTS PANEL
            # --------------------------------

            with results_col:

                heading_col, count_col = st.columns([2, 1])

                with heading_col:
                    st.subheader("Job Opportunities")

                with count_col:
                    st.caption(
                        f"{len(filtered_jobs):,} results"
                    )

                if filtered_jobs.empty:
                    st.info(
                        "No jobs match your filters. "
                        "Try broadening your search."
                    )


                # Reset pagination when search filters change
                current_filters = (
                    selected_company,
                    selected_category,
                    selected_employment,
                    selected_seniority,
                    location_search,
                    keyword_search
                )

                if st.session_state.get("previous_job_filters") != current_filters:
                    st.session_state.job_results_page = 1
                    st.session_state.previous_job_filters = current_filters


                # Pagination
                jobs_per_page = 20

                total_pages = max(
                    1,
                    (len(filtered_jobs) + jobs_per_page - 1)
                    // jobs_per_page
                )

                # Keep the selected page within the available range
                if "job_results_page" not in st.session_state:
                    st.session_state.job_results_page = 1

                st.session_state.job_results_page = min(
                    st.session_state.job_results_page,
                    total_pages
                )

                previous_col, page_col, next_col = st.columns([1, 2, 1])

                with previous_col:
                    if st.button(
                        "← Previous",
                        disabled=st.session_state.job_results_page == 1
                    ):
                        st.session_state.job_results_page -= 1
                        st.rerun()

                with page_col:
                    st.markdown(
                        f"**Page {st.session_state.job_results_page} "
                        f"of {total_pages}**"
                    )

                with next_col:
                    if st.button(
                        "Next →",
                        disabled=st.session_state.job_results_page == total_pages
                    ):
                        st.session_state.job_results_page += 1
                        st.rerun()

                page = st.session_state.job_results_page

                start_index = (page - 1) * jobs_per_page
                end_index = start_index + jobs_per_page

                page_jobs = filtered_jobs.iloc[
                    start_index:end_index
                ]


                # Compact job cards
                for position, (_, job) in enumerate(page_jobs.iterrows(), start=start_index):

                    with st.container(border=True, key=f"job-card-listing-{position}"):

                        logo_col, details_col = st.columns(
                            [1, 6],
                            gap="medium",
                            vertical_alignment="center"
                        )

                        with logo_col:
                            render_company_logo(job["company"])

                        with details_col:
                            company_name = str(job["company"]).strip()
                            job_title = str(job["job_title"]).strip(" *")
                            location = str(job["location"]).strip()

                            st.markdown(f"### {company_name}")
                            st.markdown(f"**{job_title}**")
                            st.caption(f"📍 {location}")

                            
                            # Display employment type and seniority
                            badges = (
                                f'<span class="pill">{job["employment_type"]}</span> '
                                f'<span class="pill">'
                                f'{job["seniority_level"] if job["seniority_level"] != "Unknown" else "Level not specified"}'
                                f'</span> '
                            )

                            # Add job category badges
                            for category in job["job_categories"]:
                                if category != "Uncategorized":
                                    badges += f'<span class="pill">{category}</span> '

                            st.markdown(
                                badges,
                                unsafe_allow_html=True
                            )



                        # Actions below the job details
                        description_col, apply_col = st.columns(
                            [2, 1],
                            vertical_alignment="center"
                        )

                        with description_col:
                            with st.expander("View details"):
                                st.write(job["description"])

                        with apply_col:
                            if str(job["job_url"]).startswith(
                                ("https://", "http://")
                            ):
                                st.link_button(
                                    "Apply",
                                    job["job_url"],
                                    type="primary"
                                )

    except Exception as error:
        st.error("Unable to load job postings.")
        st.exception(error)


# ========================================
# TAB 2 — AI MATCHES
# ========================================

with matches_tab:

    st.header("Personalized Job Recommendations")

    resume_text = st.session_state.get("resume_text", "")

    if resume_text:
        st.success("Your resume is ready for AI matching.")
    else:
        st.warning(
            "Please upload your resume in My Profile "
            "before generating recommendations."
        )

    st.write(
        "Our AI model compares your resume with job "
        "descriptions and ranks opportunities based on "
        "semantic similarity and your career preferences."
    )

    # Generate recommendations only when requested
    if st.button(
        "Find My Matches",
        type="primary",
        disabled=not bool(resume_text)
    ):

        preferred_categories = st.session_state.get(
            "profile_categories", []
        )

        preferred_employment = st.session_state.get(
            "profile_employment", "Full-time"
        )

        preferred_seniority = st.session_state.get(
            "profile_seniority", "All Levels"
        )

        preferred_location = st.session_state.get(
            "profile_location", ""
        )

        try:
            with st.spinner("Finding your best job matches..."):

                # Load live jobs using existing cache
                jobs_df, errors, last_updated = load_live_jobs(companies_file_version())

                # Use cached job classifications
                jobs_df = classify_all_jobs(jobs_df)

    
                # Filter by career preferences
                candidates = filter_matching_candidates(
                    jobs_df=jobs_df,
                    preferred_categories=preferred_categories,
                    preferred_employment=preferred_employment,
                    preferred_seniority=preferred_seniority,
                    preferred_location=preferred_location
                )

                candidate_count = len(candidates)


                # Rank remaining jobs using AI
                matches = rank_job_matches(
                    resume_text,
                    candidates,
                    top_n=10,
                    feedback=st.session_state["job_feedback"]
                )

                # Save results across Streamlit reruns
                st.session_state["ai_matches"] = matches
                st.session_state["ai_candidate_count"] = candidate_count
                st.session_state["ai_match_preferences"] = (
                    tuple(preferred_categories),
                    preferred_employment,
                    preferred_seniority,
                    preferred_location
)

        
        except Exception as error:
            st.error("Unable to generate job recommendations.")
            st.exception(error)


    # Clear recommendations if career preferences change
    current_preferences = (
        tuple(st.session_state.get("profile_categories", [])),
        st.session_state.get("profile_employment", "Full-time"),
        st.session_state.get("profile_seniority", "All Levels"),
        st.session_state.get("profile_location", "")
    )

    saved_preferences = st.session_state.get("ai_match_preferences")

    if saved_preferences != current_preferences:
        st.session_state.pop("ai_matches", None)
        st.session_state.pop("ai_candidate_count", None)
        st.session_state.pop("ai_match_preferences", None)

    # Display previously saved recommendations
    matches = st.session_state.get("ai_matches")
    candidate_count = st.session_state.get("ai_candidate_count", 0)

    if matches is not None:

        st.caption(
            f"{candidate_count:,} jobs matched your preferences."
        )

        if matches.empty:
            st.info(
                "No jobs match your current preferences. "
                "Try broadening your selections in My Profile."
            )

        else:
            st.subheader("Your Top Job Matches")

            for rank, (_, job) in enumerate(matches.iterrows(), start=1):

                with st.container(border=True, key=f"job-card-match-{rank}"):

                    rank_col, logo_col, details_col = st.columns(
                        [0.6, 1, 6],
                        gap="medium",
                        vertical_alignment="center"
                    )

                    with rank_col:
                        st.markdown(f"### #{rank}")

                    with logo_col:
                        render_company_logo(job["company"])

                    with details_col:
                        company_name = str(job["company"]).strip()
                        job_title = str(job["job_title"]).strip(" *")
                        location = str(job["location"]).strip()

                        st.markdown(f"### {company_name}")
                        st.markdown(f"**{job_title}**")
                        st.caption(f"📍 {location}")

          
                    if "final_score" in job.index:
                        match_score = max(0.0, min(1.0, float(job["final_score"])))
                        match_percentage = match_score * 100

                        st.markdown(
                            f"**Personalized Match Score: {match_percentage:.1f}%**"
                        )

                        st.progress(match_score)
                    else:
                        st.markdown(
                            f"**Hybrid Match Score:** {job['hybrid_score']:.3f}"
                        )

                        st.caption(
                            f"Semantic Similarity: {job['match_score']:.3f} | "
                            f"Skills Overlap: {job['skills_score']:.3f}"
                        )

                    description_col, apply_col = st.columns(
                        [3, 1],
                        vertical_alignment="center"
                    )

                    with description_col:
                        with st.expander("View Job Description"):
                            st.write(job["description"])

                    with apply_col:
                        if str(job["job_url"]).startswith(
                            ("https://", "http://")
                        ):
                            st.link_button(
                                "Apply",
                                job["job_url"],
                                type="primary"
                            )

                    # Feedback buttons for each recommended job
                    job_key = f"{job['ats']}_{job['company']}_{job['job_id']}"

                    interested_col, not_interested_col = st.columns(2)

                    with interested_col:
                        if st.button("👍 Interested", key=f"like_{job_key}"):
                            st.session_state["job_feedback"][job_key] = 1

                    with not_interested_col:
                        if st.button("👎 Not Interested", key=f"dislike_{job_key}"):
                            st.session_state["job_feedback"][job_key] = -1

                    # Show the student's current feedback
                    saved_feedback = st.session_state["job_feedback"].get(job_key)

                    if saved_feedback == 1:
                        st.caption("✓ Marked as Interested")
                    elif saved_feedback == -1:
                        st.caption("✓ Marked as Not Interested")



# ========================================
# TAB 3 — MY PROFILE
# ========================================

with profile_tab:

    st.header("My Profile")

    st.write(
        "Tell us about your background and career "
        "preferences to prepare for personalized matching."
    )

    st.subheader("Resume")

    uploaded_resume = st.file_uploader(
        "Upload your resume",
        type=["pdf", "docx"],
        key="profile_resume"
    )

    
    if uploaded_resume is not None:
        try:
            resume_text = extract_resume_text(uploaded_resume)

            
            if resume_text:
                is_new_resume = (
                    st.session_state.get("resume_text") != resume_text
                )

                st.session_state["resume_text"] = resume_text

                if is_new_resume:
                    st.session_state.pop("ai_matches", None)
                    st.session_state.pop("ai_candidate_count", None)
                    st.session_state["job_feedback"] = {}
                    st.rerun()

                st.success("Resume uploaded and text extracted successfully.")
                st.caption(f"Extracted {len(resume_text):,} characters.")
            else:
                st.session_state.pop("resume_text", None)
                st.session_state.pop("ai_matches", None)
                st.session_state.pop("ai_candidate_count", None)
                st.warning(
                    "We couldn't extract readable text from this resume."
                )

        except Exception:
            st.session_state.pop("resume_text", None)
            st.session_state.pop("ai_matches", None)
            st.session_state.pop("ai_candidate_count", None)
            st.error(
                "We couldn't read this file. Please upload a valid PDF or DOCX."
            )
    else:
        st.session_state.pop("resume_text", None)
        st.session_state.pop("ai_matches", None)
        st.session_state.pop("ai_candidate_count", None)


    st.divider()

    st.subheader("Career Preferences")



    if "previous_industries" not in st.session_state:
        st.session_state["previous_industries"] = ["All Industries"]

    def update_industry_selection():
        selected = st.session_state["profile_categories"]
        previous = st.session_state["previous_industries"]

        if "All Industries" in selected and len(selected) > 1:
            if "All Industries" not in previous:
                selected = ["All Industries"]
            else:
                selected = [
                    category for category in selected
                    if category != "All Industries"
                ]

        st.session_state["profile_categories"] = selected
        st.session_state["previous_industries"] = selected.copy()

    preferred_categories = st.multiselect(
        "Preferred Job Categories",
        [
            "All Industries",
            "Finance",
            "Accounting",
            "Investment Banking",
            "Asset Management",
            "Consulting",
            "Strategy",
            "Economics",
            "Research",
            "Software Engineering",
            "Artificial Intelligence & Machine Learning",
            "Data Science",
            "Data Analytics",
            "Cybersecurity",
            "Information Technology",
            "Marketing",
            "Sales",
            "Business Development",
            "Operations",
            "Supply Chain & Logistics",
            "Human Resources",
            "Healthcare",
            "Legal & Compliance",
            "Design",
            "Communications & Public Relations"
        ],
        default=["All Industries"],
        placeholder="Select your career interests",
        help="Select multiple categories to personalize your job recommendations.",
        key="profile_categories",
        on_change=update_industry_selection
    )


    preferred_location = st.text_input(
        "Preferred Location",
        placeholder="Chicago, New York, Remote",
        key="profile_location"
    )

    preferred_employment = st.selectbox(
        "Preferred Employment Type",
        [
            "Full-time",
            "Internship",
            "Part-time",
            "Contract"
        ],
        key="profile_employment"
    )

    preferred_seniority = st.selectbox(
        "Preferred Seniority Level",
        [
            "All Levels",
            "Intern",
            "Entry-level",
            "Mid-level",
            "Senior",
            "Manager",
            "Director/Executive"
        ],
        key="profile_seniority"
    )

    st.write("")

    st.button(
        "Find My AI Matches →",
        type="primary",
        on_click=lambda: st.session_state.update(
            {"main_tab": "AI Matches"}
        ),
        disabled=not bool(st.session_state.get("resume_text"))
    )


# ----------------------------------------
# FOOTER
# ----------------------------------------

st.divider()

st.caption(
    "AI Essentials Final Project | Eda & Yuvraj"
)
