"""
Appends scraped job results to a CSV file.

Expects data in the shape returned by JobScraper.get_jobs():
    {
        "Foundation Year 2": [ {url, title, grade, employer_name, ...}, ... ],
        "Junior Clinical Fellow": [ ... ],
        ...
    }

Each job becomes one CSV row with 'date', 'time', and 'filter' (the grade
name / dict key) prepended, followed by whatever fields the job dict itself
contains - so if you add/remove fields in the scraper later, this adapts
without code changes.

USAGE:
    from job_csv_writer import JobCSVWriter

    writer = JobCSVWriter("jobs.csv")
    writer.save(jobs_by_grade)   # call this each time you scrape - it appends
"""

import csv
import os
from datetime import datetime


class CSVWriter:
    def __init__(self, csv_path="jobs.csv"):
        self.csv_path = csv_path

    def _existing_fieldnames(self):
        """Returns the header row of the CSV if it already exists, else None."""
        if not os.path.exists(self.csv_path):
            return None
        with open(self.csv_path, "r", newline="", encoding="utf-8") as f:
            header = next(csv.reader(f), None)
        return header

    def _collect_fieldnames(self, jobs):
        """Builds an ordered, de-duplicated list of columns: date/time/filter
        first, then every key seen across all job dicts (in first-seen order)."""
        fieldnames = ["date", "time", "filter"]
        seen = set(fieldnames)
        for job in jobs:
            for key in job.keys():
                if key not in seen:
                    fieldnames.append(key)
                    seen.add(key)
        return fieldnames

    def _rewrite_with_new_header(self, new_fieldnames):
        """If a later run introduces a field the existing CSV doesn't have,
        this reads all existing rows and rewrites the file with the wider
        header, leaving old rows' new columns blank."""
        with open(self.csv_path, "r", newline="", encoding="utf-8") as f:
            rows = list(csv.DictReader(f))

        with open(self.csv_path, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=new_fieldnames)
            writer.writeheader()
            writer.writerows(rows)

    def save(self, jobs):
        """
        jobs_by_grade: dict of {filter_name: [job_dict, job_dict, ...]}

        Creates the CSV (with header) on first call if it doesn't exist yet.
        On every call, appends one row per job, stamped with the current
        date/time and the filter (grade) name it came from.
        """
        now = datetime.now()
        date_str = now.strftime("%Y-%m-%d")
        time_str = now.strftime("%H:%M:%S")

        new_fieldnames = self._collect_fieldnames(jobs)
        existing_fieldnames = self._existing_fieldnames()

        if existing_fieldnames is None:
            fieldnames = new_fieldnames
            write_header = True
        else:
            # Keep the existing column order, just tack on any brand-new
            # columns this batch introduced.
            fieldnames = existing_fieldnames + [
                f for f in new_fieldnames if f not in existing_fieldnames
            ]
            write_header = False
            if fieldnames != existing_fieldnames:
                self._rewrite_with_new_header(fieldnames)

        with open(self.csv_path, "a", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames, extrasaction="ignore")
            if write_header:
                writer.writeheader()

            for job in jobs:
                row = {"date": date_str, "time": time_str, "filter": ""}
                row.update(job)
                writer.writerow(row)

        return self.csv_path


if __name__ == "__main__":
    # Quick smoke test with a small sample - run this file directly to see
    # it create jobs.csv with a couple of rows.
    sample_jobs = [
        {
            "url": "https://www.healthjobsuk.com/job/example-1",
            "title": "Job title: Example Role",
            "grade": "Grade: Band 4 to 5",
            "employer_name": "Employer: Example NHS Trust",
            "location": "Location: Example City",
            "speciality": "Speciality: Example",
            "salary": "Salary: £30,000 per annum",
        },{
            "url": "https://www.healthjobsuk.com/job/example-2",
            "title": "Job title: Another Example Role",
            "grade": "Grade: Core Trainee (CT1/2)",
            "employer_name": "Employer: Another Trust",
            "location": "Location: Another City",
            "speciality": "Speciality: Another",
            "salary": "Salary: £54,499 per annum",
        }
    ]

    writer = CSVWriter("jobs_test.csv")
    path = writer.save(sample_jobs)
    print(f"Saved {len(sample_jobs)} rows to {path}")