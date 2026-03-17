import streamlit as st

from job_copilot.env import load_dotenv

load_dotenv()

pages = {
    "Job Dashboard": [
        st.Page("job_copilot/ui/dashboard_page.py", title="Job Dashboard", icon="📋", default=True),
    ],
    "Tools": [
        st.Page("job_copilot/ui/adhoc_resume_page.py", title="Ad-Hoc Resume", icon="📄"),
    ],
}

pg = st.navigation(pages)
pg.run()
