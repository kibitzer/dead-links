import sys
import csv
import time
import requests
from bs4 import BeautifulSoup
from urllib.parse import urlparse, urljoin
from collections import deque

class LinkChecker:
    def __init__(self, start_url, output_file='dead_links_report.csv'):
        self.start_url = start_url
        if not self.start_url.startswith(('http://', 'https://')):
            self.start_url = 'https://' + self.start_url

        self.domain = urlparse(self.start_url).netloc
        self.output_file = output_file

        # Sets to keep track of what we've done
        self.visited_pages = set()
        self.pages_to_visit = deque([self.start_url])
        self.broken_links = []

        # Fake user agent to prevent 403 Forbidden errors from security firewalls
        self.headers = {
            'User-Agent': 'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
        }

    def is_internal(self, url):
        """Check if the URL belongs to the same domain."""
        return self.domain in urlparse(url).netloc

    def normalize_url(self, url):
        """Strip fragments (#) from URL to avoid visiting the same page twice."""
        parsed = urlparse(url)
        return f"{parsed.scheme}://{parsed.netloc}{parsed.path}{'?' + parsed.query if parsed.query else ''}"

    def check_url_status(self, url):
        """
        Checks the status of a URL.
        Returns: (status_code, reason/error)
        """
        try:
            # We use stream=True to avoid downloading the whole file just to check header
            # We verify=False to ignore SSL certificate errors (optional)
            response = requests.get(url, headers=self.headers, timeout=5, stream=True)
            return response.status_code, response.reason
        except requests.exceptions.RequestException as e:
            return 0, str(e)

    def crawl(self):
        print(f"--- Starting Crawl on {self.start_url} ---")
        print(f"--- Output will be saved to {self.output_file} ---")

        start_time = time.time()

        try:
            while self.pages_to_visit:
                current_url = self.pages_to_visit.popleft()

                # Normalize and check if visited
                current_url = self.normalize_url(current_url)
                if current_url in self.visited_pages:
                    continue

                self.visited_pages.add(current_url)

                # Progress Update
                print(f"\n[Scanning Page {len(self.visited_pages)}] {current_url}")
                print(f"Queue size: {len(self.pages_to_visit)}")

                try:
                    response = requests.get(current_url, headers=self.headers, timeout=10)
                    if response.status_code != 200:
                        print(f"  !- Could not crawl page (Status {response.status_code})")
                        continue

                    soup = BeautifulSoup(response.text, 'html.parser')

                    # 1. Gather all unique links and images on this page
                    page_links = set()

                    # Find <a> tags (Hyperlinks)
                    for link in soup.find_all('a', href=True):
                        full_url = urljoin(current_url, link['href'])
                        page_links.add(('link', full_url))

                    # Find <img> tags (Images)
                    for img in soup.find_all('img', src=True):
                        full_url = urljoin(current_url, img['src'])
                        page_links.add(('image', full_url))

                    # 2. Check each link found on this page
                    total_assets = len(page_links)
                    for index, (kind, link_url) in enumerate(page_links, 1):
                        # Simple progress indicator for the current page
                        sys.stdout.write(f"\r  -> Checking asset {index}/{total_assets}...")
                        sys.stdout.flush()

                        # Check if broken
                        code, reason = self.check_url_status(link_url)

                        if code >= 400 or code == 0:
                            # It's dead
                            self.broken_links.append({
                                'source_page': current_url,
                                'type': kind,
                                'broken_url': link_url,
                                'status_code': code,
                                'error': reason
                            })

                        # If it's an internal link, add to queue to crawl later
                        if kind == 'link' and self.is_internal(link_url):
                            norm_link = self.normalize_url(link_url)
                            if norm_link not in self.visited_pages and norm_link not in self.pages_to_visit:
                                self.pages_to_visit.append(norm_link)

                except Exception as e:
                    print(f"  !- Error parsing page: {e}")

        except KeyboardInterrupt:
            print("\n\nStopping early due to user interruption...")

        finally:
            self.save_report()
            duration = time.time() - start_time
            print(f"\n\n--- Finished in {duration:.2f} seconds ---")
            print(f"Total Pages Scanned: {len(self.visited_pages)}")
            print(f"Broken Links Found: {len(self.broken_links)}")

    def save_report(self):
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

if __name__ == "__main__":
    target_url = input("Enter the URL to crawl (e.g., mysite.com): ").strip()
    checker = LinkChecker(target_url)
    checker.crawl()
