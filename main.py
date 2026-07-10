import json
from datetime import datetime
import time
from urllib.parse import urlsplit
from lib.jobs import JobScraper
from lib.message import send_message
from lib.csv_writer import CSVWriter

if __name__ == '__main__':
    #import values from config.json
    with open('config.json') as f:
        config = json.load(f)
    print(f"{str(datetime.now())} - Starting job scraper with config: {config}")

    #initialize the job scraper with the grades and max_pages from the config
    job_scraper = JobScraper(
        sector=config.get('site_parameters')['sector'],
        grade_labels=config.get('site_parameters')['grade_labels'],
        region_label=config.get('site_parameters')['region_label'],
        max_pages=config.get('max_pages'),
        headless=True,
        page_delay=config.get('page_delay')
    )

    #run the scraper  
    jobs_current = job_scraper.get_jobs()

    heartbeat_interval = config.get('heartbeat_interval', 60)
    last_heartbeat = time.time()

    print(f"{str(datetime.now())} - Starting job scraper loop with heartbeat interval: {heartbeat_interval} seconds")

    while True:
        try:      
            jobs_refreshed = job_scraper.get_jobs()

            jobs_new = []

            #compare the new job list with the previous job list
            def find_new_entries(jobs_new, jobs_old, key='url'):
                def normalize_url(url):
                    return urlsplit(url)._replace(query='').geturl()
                
                old_ids = {normalize_url(job.get(key, '')) for job in jobs_old}
                return [job for job in jobs_new if normalize_url(job.get(key, '')) not in old_ids]

            jobs_new = find_new_entries(jobs_refreshed, jobs_current, 'url')

            jobs_current = jobs_refreshed
            
            if len(jobs_new) > 0:
                print(f"{str(datetime.now())} - Saving and sending message for new jobs found")
                print(json.dumps(jobs_new, indent=4))
                writer = CSVWriter("jobs.csv")
                writer.save(jobs_new)
                send_message(jobs_new, config.get('email-settings'))

        except Exception as e:
            print(f"{str(datetime.now())} - Error occurred: {e}. Retrying...")

        current_time = time.time()
        if current_time - last_heartbeat >= heartbeat_interval:
            print(f"{str(datetime.now())} - Heartbeat")
            last_heartbeat = current_time