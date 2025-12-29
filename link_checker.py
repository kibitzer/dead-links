"""
Dead Link and Image Checker
===========================

Description:
    This script crawls a target website recursively. It starts at a homepage, finds
    all internal links to other pages on the same site, and queues them for scanning.

    On every page visited, it checks:
    1. Hyperlinks (<a> tags) to ensure they are reachable.
    2. Images (<img> tags) to ensure they are not broken.

    It provides real-time progress in the terminal.

Environment:
    - Python 3.x
    - OS: Linux (or Windows/MacOS)

Dependencies:
    $ pip install requests beautifulsoup4

Usage:
    $ python3 link_checker.py

    You will be prompted to enter a URL.

Output:
    A CSV file named after the domain (e.g., 'example.com_dead_links.csv') containing:
    - Source Page
    - Type (link/image)
    - Broken URL
    - Status Code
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
import urllib3

# Suppress warnings about unverified SSL (since we are disabling verification)
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)


class LinkChecker:
    """
    Main controller class for the crawling and link checking process.
    """

    def __init__(self, start_url):
        """
        Initialize the crawler.

        Args:
            start_url (str): The homepage URL to start crawling.
        """
        self.start_url = start_url

        # Ensure URL has a schema (http/https)
        if not self.start_url.startswith(('http://', 'https://')):
            self.start_url = 'https://' + self.start_url

        # Parse the domain so we don't crawl external websites
        self.domain = urlparse(self.start_url).netloc

        # DYNAMIC FILENAME GENERATION
        # We create the filename based on the domain name.
        self.output_file = f"{self.domain}_dead_links.csv"

        # 'visited_pages' prevents infinite loops by tracking where we have been
        self.visited_pages = set()
        # 'pages_to_visit' is a queue (First-In-First-Out) of internal pages found
        self.pages_to_visit = deque([self.start_url])
        # List to store dictionaries of broken link data
        self.broken_links = []

        # We spoof the User-Agent to look like a standard browser.
        self.headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/115.0.0.0 Safari/537.36',
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8',
            'Accept-Language': 'en-US,en;q=0.5',
            'Connection': 'keep-alive',
            'Upgrade-Insecure-Requests': '1',
        }

    def is_internal(self, url):
        """
        Check if the URL belongs to the target domain or is external.
        """
        return self.domain in urlparse(url).netloc

    def normalize_url(self, url):
        """
        Standardizes URLs to avoid duplicates (removes fragments like #section).
        """
        parsed = urlparse(url)
        return f"{parsed.scheme}://{parsed.netloc}{parsed.path}{'?' + parsed.query if parsed.query else ''}"

    def check_url_status(self, url):
        """
        Attempts to connect to a URL to see if it is alive.
        Returns: (status_code, error_reason)
        """
        try:
            # stream=True downloads only the headers first, saving bandwidth
            # timeout=10 ensures the script doesn't hang forever
            response = requests.get(
                url, headers=self.headers, timeout=10, stream=True, verify=False)
            return response.status_code, response.reason
        except requests.exceptions.RequestException as e:
            return 0, str(e)

    def crawl(self):
        """
        The main execution loop.
        """
        print(f"--- Starting Crawl on {self.start_url} ---")
        print(f"--- Output will be saved to: {self.output_file} ---")

        start_time = time.time()

        try:
            while self.pages_to_visit:
                current_url = self.pages_to_visit.popleft()

                # Normalize and check if visited
                current_url = self.normalize_url(current_url)
                if current_url in self.visited_pages:
                    continue

                self.visited_pages.add(current_url)

                # --- Progress Feedback ---
                print(
                    f"\n[Scanning Page {len(self.visited_pages)}] {current_url}")
                print(f"Queue size: {len(self.pages_to_visit)}")

                try:
                    response = requests.get(
                        current_url, headers=self.headers, timeout=10, verify=False)

                    # Check if we were redirected to a different URL
                    # We normalize the response URL to compare accurately
                    final_url = self.normalize_url(response.url)

                    # If the URL changed significantly (ignoring trailing slashes)
                    if final_url != current_url and final_url.rstrip('/') != current_url.rstrip('/'):
                        print(
                            f"  -> Redirected to {final_url}. Updating base URL.")
                        # We update current_url so that relative links (images/logo.png) are calculated correctly
                        current_url = final_url

                        # If we redirected to a page we already scanned, we can skip parsing to save time
                        if current_url in self.visited_pages:
                            print(
                                "  -> Already scanned this final destination. Skipping.")
                            continue

                        # Add the new destination to visited so we don't do it again
                        self.visited_pages.add(current_url)

                    if response.status_code != 200:
                        print(
                            f"  !- Could not crawl page (Status {response.status_code})")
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
                        href = link['href'].strip()

                        # FILTER: Skip non-http links (javascript, email, phone)
                        # We also skip '#' which usually just jumps to the top of the current page
                        if href.lower().startswith(('javascript:', 'mailto:', 'tel:', '#')):
                            continue

                        full_url = urljoin(current_url, href)
                        page_assets.add(('link', full_url))

                    # Find <img> tags (Images)
                    for img in soup.find_all('img', src=True):
                        full_url = urljoin(current_url, img['src'])
                        page_assets.add(('image', full_url))

                    # 2. Check each asset found on this page
                    total_assets = len(page_assets)
                    for index, (kind, link_url) in enumerate(page_assets, 1):

                        # In-line progress indicator
                        sys.stdout.write(
                            f"\r  -> Checking asset {index}/{total_assets}...")
                        sys.stdout.flush()

                        code, reason = self.check_url_status(link_url)

                        if code >= 400 or code == 0:
                            self.broken_links.append({
                                'source_page': current_url,
                                'type': kind,
                                'broken_url': link_url,
                                'status_code': code,
                                'error': reason
                            })

                        # If it's a valid internal link, queue it
                        if kind == 'link' and self.is_internal(link_url):
                            norm_link = self.normalize_url(link_url)
                            if norm_link not in self.visited_pages and norm_link not in self.pages_to_visit:
                                self.pages_to_visit.append(norm_link)

                except Exception as e:
                    print(f"  !- Error parsing page content: {e}")

        except KeyboardInterrupt:
            print("\n\nStopping early due to user interruption...")

        finally:
            self.save_report()
            duration = time.time() - start_time
            print(f"\n\n--- Finished in {duration:.2f} seconds ---")
            print(f"Total Pages Scanned: {len(self.visited_pages)}")
            print(f"Broken Links Found: {len(self.broken_links)}")

    def save_report(self):
        """
        Writes the list of broken links to the dynamically named CSV file.
        """
        if not self.broken_links:
            print("No broken links found! No file generated.")
            return

        print(f"\nSaving report to {self.output_file}...")
        try:
            with open(self.output_file, 'w', newline='', encoding='utf-8') as f:
                writer = csv.DictWriter(
                    f, fieldnames=['source_page', 'type', 'broken_url', 'status_code', 'error'])
                writer.writeheader()
                writer.writerows(self.broken_links)
            print("Done.")
        except IOError as e:
            print(f"Error writing file: {e}")


if __name__ == "__main__":
    target_url = input("Enter the URL to crawl (e.g., mysite.com): ").strip()
    checker = LinkChecker(target_url)
    checker.crawl()
