"""
Dead Link and Image Checker
===========================

Description:
    This script crawls a target website recursively. It starts at a homepage, finds
    all internal links to other pages on the same site, and queues them for scanning.

    On every page visited, it checks:
    1. Hyperlinks (<a> tags) to ensure they are reachable.
    2. Images (<img> tags) to ensure they are not broken.

    It provides real-time progress in the terminal and saves a CSV report
    of any dead links or broken images found.

Environment:
    - Python 3.x
    - OS: Linux (or Windows/MacOS)

Dependencies:
    You must install the following libraries before running:
    $ pip install requests beautifulsoup4

Usage:
    Run the script from the terminal:
    $ python3 link_checker.py

    You will be prompted to enter a URL.

Output:
    A file named 'dead_links_report.csv' containing:
    - Source Page (where the link was found)
    - Type (link vs image)
    - Broken URL
    - Status Code (e.g., 404, 500)
    - Error Message

Author: Google Gemini Pro 3
Date: Dec 2025
"""

import sys
import csv
import time
import requests
from bs4 import BeautifulSoup
from urllib.parse import urlparse, urljoin
from collections import deque

class LinkChecker:
    """
    Main controller class for the crawling and link checking process.
    """

    def __init__(self, start_url, output_file='dead_links_report.csv'):
        """
        Initialize the crawler with a starting URL and output configuration.

        Args:
            start_url (str): The homepage URL to start crawling.
            output_file (str): The filename for the CSV report.
        """
        self.start_url = start_url

        # Ensure URL has a schema (http/https)
        if not self.start_url.startswith(('http://', 'https://')):
            self.start_url = 'https://' + self.start_url

        # Parse the domain so we don't crawl external websites (e.g., don't crawl Google from your site)
        self.domain = urlparse(self.start_url).netloc
        self.output_file = output_file

        # 'visited_pages' prevents infinite loops by tracking where we have been
        self.visited_pages = set()
        # 'pages_to_visit' is a queue (First-In-First-Out) of internal pages found
        self.pages_to_visit = deque([self.start_url])
        # List to store dictionaries of broken link data
        self.broken_links = []

        # We spoof the User-Agent to look like a standard browser (Chrome on Linux).
        # This prevents security firewalls from blocking our script immediately.
        self.headers = {
            'User-Agent': 'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
        }

    def is_internal(self, url):
        """
        Check if the URL belongs to the target domain or is external.

        Returns:
            bool: True if internal, False if external.
        """
        return self.domain in urlparse(url).netloc

    def normalize_url(self, url):
        """
        Standardizes URLs to avoid duplicates.
        Specifically, it removes 'fragments' (the part after #) because
        site.com/page#section is the same http request as site.com/page.
        """
        parsed = urlparse(url)
        return f"{parsed.scheme}://{parsed.netloc}{parsed.path}{'?' + parsed.query if parsed.query else ''}"

    def check_url_status(self, url):
        """
        Attempts to connect to a URL to see if it is alive.

        Args:
            url (str): The link or image address to check.

        Returns:
            tuple: (status_code, error_reason)
                   e.g., (200, 'OK') or (404, 'Not Found')
        """
        try:
            # stream=True downloads only the headers first, saving bandwidth/time
            # timeout=5 ensures the script doesn't hang forever on a bad server
            response = requests.get(url, headers=self.headers, timeout=5, stream=True)
            return response.status_code, response.reason
        except requests.exceptions.RequestException as e:
            # Captures DNS errors, connection refused errors, etc.
            return 0, str(e)

    def crawl(self):
        """
        The main execution loop.
        1. Pops a URL from the queue.
        2. Downloads the HTML.
        3. Parses for links and images.
        4. Checks validity of all assets.
        5. Adds new internal links to the queue.
        """
        print(f"--- Starting Crawl on {self.start_url} ---")
        print(f"--- Output will be saved to {self.output_file} ---")

        start_time = time.time()

        try:
            while self.pages_to_visit:
                current_url = self.pages_to_visit.popleft()

                # Normalize and skip if already scanned
                current_url = self.normalize_url(current_url)
                if current_url in self.visited_pages:
                    continue

                self.visited_pages.add(current_url)

                # --- Progress Feedback ---
                print(f"\n[Scanning Page {len(self.visited_pages)}] {current_url}")
                print(f"Queue size: {len(self.pages_to_visit)}")

                try:
                    # Request the page content
                    response = requests.get(current_url, headers=self.headers, timeout=10)

                    # If the page itself is broken, skip parsing it
                    if response.status_code != 200:
                        print(f"  !- Could not crawl page (Status {response.status_code})")
                        self.broken_links.append({
                            'source_page': 'Crawler Root',
                            'type': 'page',
                            'broken_url': current_url,
                            'status_code': response.status_code,
                            'error': response.reason
                        })
                        continue

                    soup = BeautifulSoup(response.text, 'html.parser')

                    # 1. Gather all unique links and images on this page
                    page_assets = set()

                    # Find <a> tags (Hyperlinks)
                    for link in soup.find_all('a', href=True):
                        # urljoin handles relative links (e.g., turning "/about" into "http://site.com/about")
                        full_url = urljoin(current_url, link['href'])
                        page_assets.add(('link', full_url))

                    # Find <img> tags (Images)
                    for img in soup.find_all('img', src=True):
                        full_url = urljoin(current_url, img['src'])
                        page_assets.add(('image', full_url))

                    # 2. Check each asset found on this page
                    total_assets = len(page_assets)
                    for index, (kind, link_url) in enumerate(page_assets, 1):

                        # In-line progress indicator (overwrites previous line in terminal)
                        sys.stdout.write(f"\r  -> Checking asset {index}/{total_assets}...")
                        sys.stdout.flush()

                        # Perform the connection check
                        code, reason = self.check_url_status(link_url)

                        # Logic: Status codes 400+ are errors. Code 0 is a connection exception.
                        if code >= 400 or code == 0:
                            self.broken_links.append({
                                'source_page': current_url,
                                'type': kind,
                                'broken_url': link_url,
                                'status_code': code,
                                'error': reason
                            })

                        # If it's a valid link AND internal, queue it for future crawling
                        if kind == 'link' and self.is_internal(link_url):
                            norm_link = self.normalize_url(link_url)
                            if norm_link not in self.visited_pages and norm_link not in self.pages_to_visit:
                                self.pages_to_visit.append(norm_link)

                except Exception as e:
                    print(f"  !- Error parsing page content: {e}")

        except KeyboardInterrupt:
            # Handles Ctrl+C gracefully so we can still save work done so far
            print("\n\nStopping early due to user interruption...")

        finally:
            # This block always runs, even if the script crashes or stops
            self.save_report()
            duration = time.time() - start_time
            print(f"\n\n--- Finished in {duration:.2f} seconds ---")
            print(f"Total Pages Scanned: {len(self.visited_pages)}")
            print(f"Broken Links Found: {len(self.broken_links)}")

    def save_report(self):
        """
        Writes the list of broken links to a CSV file.
        """
        if not self.broken_links:
            print("No broken links found! No file generated.")
            return

        print(f"\nSaving report to {self.output_file}...")
        try:
            with open(self.output_file, 'w', newline='', encoding='utf-8') as f:
                writer = csv.DictWriter(f, fieldnames=['source_page', 'type', 'broken_url', 'status_code', 'error'])
                writer.writeheader()
                writer.writerows(self.broken_links)
            print("Done.")
        except IOError as e:
            print(f"Error writing file: {e}")

# Entry point of the script
if __name__ == "__main__":
    target_url = input("Enter the URL to crawl (e.g., mysite.com): ").strip()
    checker = LinkChecker(target_url)
    checker.crawl()
