"""
HealthJobsUK job scraper (Playwright-based)

WHY THIS APPROACH:
The site's `_ts` query parameter is a server-issued token tied to a specific
search session. It is NOT a timestamp you can compute or predict - it's only
minted when the search form is submitted the way a real browser does (the
form itself is JS-driven, with cascading Grade / Region / Location dropdowns).

Sending a guessed or missing `_ts` doesn't error out - it silently falls back
to an unfiltered, paginated list of ALL jobs (hundreds of pages), which is
the "random jobs" behaviour you were seeing.

Because of this, plain `requests` calls can't reliably reproduce a filtered
search. This version uses Playwright to actually load the search page, fill
in the real form controls, and click Search - letting the server generate
its own valid `_ts` and cookies, then reusing the resulting "next page" links
(which already carry a valid token) for pagination.

SETUP:
    pip install playwright beautifulsoup4
    playwright install chromium

IMPORTANT:
The exact field labels / button text below are my best reading of the
rendered page content. Since the form is dynamically built, you may need to
adjust the selectors slightly - see the troubleshooting notes at the bottom.
Run once with headless=False to visually confirm each step is behaving as
expected before scaling up.
"""

import json
import time
from bs4 import BeautifulSoup
from playwright.sync_api import sync_playwright, TimeoutError as PlaywrightTimeoutError


class JobScraper:
    BASE_URL = "https://www.healthjobsuk.com"

    # Sector search-page paths. Add more if you need other sectors -
    # visit https://www.healthjobsuk.com/select_sector to find the path
    # for a given sector (it'll redirect to something like /job_search/sN).
    SECTOR_PATHS = {
        "medical_dental": "/job_search/s2",
    }

    USER_AGENT = (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/130.0.0.0 Safari/537.36"
    )

    def __init__(self, sector, grade_labels, region_label="UK",
                 max_pages=None, headless=True, page_delay=1.0):
        """
        sector: key into SECTOR_PATHS (e.g. "medical_dental")
        grade_labels: a single grade label (str) or a list of them - the
                     exact visible option text(s) in the Grade dropdown,
                     e.g. ["Foundation Year 2", "Core Trainee (CT1/2)"].
                     Each grade is searched separately, one after another.
        region_label: the exact visible option text in the Region dropdown
                       (default "UK" - leaves Location as "Any location")
        max_pages: stop after this many result pages per grade (None = all)
        headless: set False the first time you run this, to watch it work
        page_delay: seconds to wait between paginated requests (be polite)
        """
        if sector not in self.SECTOR_PATHS:
            raise ValueError(f"Unknown sector '{sector}'. Add it to SECTOR_PATHS.")
        self.sector_path = self.SECTOR_PATHS[sector]
        self.grade_labels = [grade_labels] if isinstance(grade_labels, str) else list(grade_labels)
        self.region_label = region_label
        self.max_pages = max_pages
        self.headless = headless
        self.page_delay = page_delay

    def _extract_jobs_from_html(self, html):
        soup = BeautifulSoup(html, "html.parser")
        job_list = soup.select_one("#hj-job-list")
        jobs = []

        if not job_list or not job_list.ol:
            return jobs

        for li in job_list.ol.find_all("li", recursive=False):
            a = li.find("a", href=True)
            if not a:
                continue

            def title_of(selector):
                el = a.select_one(selector)
                return el["title"] if el and el.has_attr("title") else None

            jobs.append({
                "url": self.BASE_URL + a["href"],
                "title": title_of(".hj-jobtitle") or "Job title: Not provided",
                "grade": title_of(".hj-grade") or "Grade: Not provided",
                "employer_name": title_of(".hj-employername") or "Employer: Not provided",
                "location": title_of(".hj-locationtown") or "Location: Not provided",
                "speciality": title_of(".hj-primaryspeciality") or "Speciality: Not provided",
                "salary": title_of(".hj-salary") or "Salary: Not provided",
            })

        return jobs

    def _search_grade(self, page, grade_label):
        """Runs one grade's search (assumes page is already on the sector
        search page, fresh/reset) and returns that grade's jobs."""
        jobs = []

        page.get_by_label("Are you looking for a particular grade?").select_option(
            label=grade_label
        )
        page.get_by_label("Region").select_option(label=self.region_label)

        # NOTE: get_by_role("button", name="Search") was ambiguous - two
        # elements matched. The actual control is an <input type="submit">
        # with id="JobSearch.Submit" (dot needs escaping in the CSS locator).
        page.locator("#JobSearch\\.Submit").click()
        page.wait_for_load_state("networkidle")

        page_num = 1
        while True:
            jobs.extend(self._extract_jobs_from_html(page.content()))

            if self.max_pages and page_num >= self.max_pages:
                break

            next_link = page.query_selector('a[title="Next page"]')
            if not next_link:
                break  # no more pages

            next_link.click()
            try:
                page.wait_for_load_state("networkidle", timeout=15000)
            except PlaywrightTimeoutError:
                pass

            time.sleep(self.page_delay)
            page_num += 1

        return jobs

    def _remove_duplicate_jobs(self, jobs, key='url'):
        seen = set()
        unique_jobs = []
        for job in jobs:
            job_key = job.get(key)
            if job_key not in seen:
                seen.add(job_key)
                unique_jobs.append(job)
        return unique_jobs

    def get_jobs(self):
        """Returns a array of jobs in every grade in
        self.grade_labels."""
        jobs = []

        with sync_playwright() as p:
            browser = p.chromium.launch(headless=self.headless)
            page = browser.new_page(user_agent=self.USER_AGENT)

            page.goto(self.BASE_URL + self.sector_path, wait_until="networkidle")

            # Dismiss the cookie consent banner once - it overlays the page
            # and blocks clicks (this was causing the infinite pagination
            # loop, since "Next page" clicks were being silently swallowed).
            # It shouldn't reappear on subsequent navigations this session.
            try:
                page.locator("#onetrust-reject-all-handler").click(timeout=5000)
            except PlaywrightTimeoutError:
                pass  # banner didn't appear (e.g. already dismissed this session)

            for grade_label in self.grade_labels:
                jobs += self._search_grade(page, grade_label)

                # Re-navigate to the fresh search page before the next grade,
                # so filters don't carry over between searches.
                page.goto(self.BASE_URL + self.sector_path, wait_until="networkidle")

            browser.close()

        return self._remove_duplicate_jobs(jobs)

if __name__ == "__main__":
    scraper = JobScraper(
        sector="medical_dental",
        grade_labels=[
            "Foundation Year 2",
            "Junior Clinical Fellow",
            "Local Appointment nodal point 1 (MT01)",
            "Local Appointment nodal point 2 (MT02)",
            "Core Trainee (CT1/2)"
        ],
        region_label="UK",
        max_pages=5,
        headless=True,   # watch it run first time - flip to True once confirmed
        page_delay=1.5,
    )

    jobs_by_grade = scraper.get_jobs()
    print(json.dumps(jobs_by_grade, indent=4))

    total = sum(len(jobs) for jobs in jobs_by_grade.values())
    print(f"\nTotal jobs scraped across all grades: {total}")
    for grade, jobs in jobs_by_grade.items():
        print(f"  {grade}: {len(jobs)}")

    # --- Troubleshooting notes ---
    # If get_by_label(...) raises a "strict mode violation" or can't find
    # the element:
    #   1. Run with headless=False and use `page.pause()` right after
    #      page.goto(...) to open the Playwright Inspector and click around.
    #   2. Right-click the dropdown in DevTools -> Inspect, and swap the
    #      get_by_label(...) call for page.locator("select#the-actual-id")
    #      or page.locator("select[name='...']") once you see the real
    #      attributes.
    #   3. Same idea for the Search button and the "Next page" link if the
    #      title text differs from what's used here.