import requests
from bs4 import BeautifulSoup
from urllib.parse import urljoin, urlparse
import argparse
import sys
from collections import Counter, deque
import threading
import concurrent.futures
import os
import csv
from datetime import datetime
import time

from selenium import webdriver
from selenium.webdriver.chrome.options import Options as ChromeOptions
from selenium.webdriver.common.by import By
from selenium.common.exceptions import WebDriverException, TimeoutException, NoSuchElementException

thread_local = threading.local()
all_drivers = []
drivers_lock = threading.Lock()

def get_webdriver():
    if not hasattr(thread_local, 'driver'):
        try:
            options = ChromeOptions()
            options.add_argument("--headless")
            options.add_argument("--disable-gpu")
            options.add_argument("--no-sandbox")
            options.add_argument('log-level=3')
            options.add_argument("--disable-dev-shm-usage")
            driver = webdriver.Chrome(options=options)
            driver.set_page_load_timeout(15)
            thread_local.driver = driver
            with drivers_lock:
                all_drivers.append(driver)
        except WebDriverException as e:
            print("Error: WebDriver not found. Please install chromedriver and ensure it's in your PATH.", file=sys.stderr)
            print(f"Details: {e}", file=sys.stderr)
            return None
    return thread_local.driver

def get_session():
    if not hasattr(thread_local, "session"):
        thread_local.session = requests.Session()
        thread_local.session.headers.update({
            'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/123.0.0.0 Safari/537.36'
        })
    return thread_local.session

def get_all_links(url, session):
    unique_links = set()
    try:
        response = session.get(url, timeout=10)
        response.raise_for_status()
        soup = BeautifulSoup(response.text, 'html.parser')
        for a_tag in soup.find_all('a', href=True):
            href = a_tag['href']
            if href.startswith(('mailto:', 'tel:')):
                continue
            absolute_url = urljoin(url, href)
            parsed_url = urlparse(absolute_url)
            if parsed_url.scheme in ['http', 'https']:
                clean_url = parsed_url._replace(fragment="").geturl()
                unique_links.add(clean_url)
    except requests.exceptions.RequestException as e:
        print(f"Error fetching {url}: {e}", file=sys.stderr)
    return unique_links

def get_path_depth(url):
    path = urlparse(url).path
    return len([segment for segment in path.split('/') if segment])

def get_domain_root(netloc):
    parts = netloc.split('.')
    if len(parts) >= 2:
        return parts[-2]
    return netloc

def crawl_recursive(start_url, max_path_depth, same_domain):
    start_netloc = urlparse(start_url).netloc
    start_domain_root = get_domain_root(start_netloc)
    urls_to_visit = deque([(start_url, start_url)])
    all_found_links_with_sources = {start_url: start_url}
    visited_urls = set([start_url])
    skipped_links = []

    session = get_session()
    while urls_to_visit:
        current_url, source_url = urls_to_visit.popleft()

        path_depth = get_path_depth(current_url)
        if path_depth > max_path_depth:
            print(f"Skipping [Path Depth > {max_path_depth}]: {current_url}")
            skipped_links.append((current_url, path_depth))
            continue

        print(f"Crawling [Path Depth {path_depth}]: {current_url}")
        
        new_links = get_all_links(current_url, session)

        for link in new_links:
            if link not in visited_urls:
                visited_urls.add(link)
                if same_domain:
                    link_netloc = urlparse(link).netloc
                    link_domain_root = get_domain_root(link_netloc)
                    if link_domain_root != start_domain_root:
                        skipped_links.append((link, -1))
                        continue
                
                urls_to_visit.append((link, current_url))
                if link not in all_found_links_with_sources:
                    all_found_links_with_sources[link] = current_url
    return all_found_links_with_sources, skipped_links

def check_url_status_selenium(url_to_check, source_url):
    driver = get_webdriver()
    if driver is None:
        return url_to_check, "Error: WebDriver not available"

    try:
        driver.get(source_url)
        time.sleep(1)
        try:
            link_element = driver.find_element(By.XPATH, f'//a[@href="{url_to_check}"]')
        except NoSuchElementException:
            link_element = driver.find_element(By.PARTIAL_LINK_TEXT, url_to_check.split('/')[-1] or url_to_check.split('/')[-2])

        main_window = driver.current_window_handle
        link_element.click()
        time.sleep(2)

        new_window = [window for window in driver.window_handles if window != main_window]
        if new_window:
            driver.switch_to.window(new_window[0])
        
        title = driver.title.lower()
        status = 404 if "404" in title or "not found" in title or "page not found" in title else 200
        
        if new_window:
            driver.close()
            driver.switch_to.window(main_window)

        return url_to_check, status
    except (WebDriverException, NoSuchElementException):
        try:
            driver.get(url_to_check)
            title = driver.title.lower()
            status = 404 if "404" in title or "not found" in title or "page not found" in title else 200
            return url_to_check, status
        except WebDriverException as e2:
            return url_to_check, f"Error: {e2.__class__.__name__}"

def main():
    parser = argparse.ArgumentParser(description="Crabs: A recursive web crawler for QA.")
    parser.add_argument("url", help="The starting URL to crawl.")
    parser.add_argument("--depth", type=int, default=1, help="Maximum path depth to crawl.")
    parser.add_argument("--same-domain", action="store_true", help="Only crawl links on the same domain root.")
    parser.add_argument("--workers", type=int, default=5, help="Number of parallel workers. High numbers may cause issues.")
    args = parser.parse_args()

    start_url = args.url
    print(f"Crabs is crawling: {start_url} with path depth limit {args.depth}\n")

    reports_dir = "raports"
    os.makedirs(reports_dir, exist_ok=True)

    found_links_with_sources, skipped_links = crawl_recursive(start_url, args.depth, args.same_domain)

    if not found_links_with_sources:
        print(f"No links found starting from {start_url}.")
        return

    print("\nChecking status codes for all found links using Selenium...")
    results = []
    try:
        with concurrent.futures.ThreadPoolExecutor(max_workers=args.workers) as executor:
            if get_webdriver() is None:
                sys.exit(1)

            future_to_url = {
                executor.submit(check_url_status_selenium, url, source):
                url 
                for url, source in found_links_with_sources.items()
            }
            for future in concurrent.futures.as_completed(future_to_url):
                url = future_to_url[future]
                try:
                    _, status = future.result()
                    results.append((url, status))
                    print(f"  {status}: {url}")
                except Exception as exc:
                    results.append((url, f"Error: {exc}"))
                    print(f"  Error checking {url}: {exc}")
    finally:
        print("\nClosing all WebDrivers...")
        with drivers_lock:
            for driver in all_drivers:
                try:
                    driver.quit()
                except WebDriverException:
                    pass

    status_counts = Counter(status for _, status in results)
    broken_links = [(url, status) for url, status in results if status != 200]
    sorted_status_items = sorted(status_counts.items(), key=lambda item: str(item[0]))

    print("\n--- Crabs Report ---")
    print(f"Crawled from: {start_url}")
    print(f"Max Path Depth: {args.depth}")
    print(f"Same Domain Only: {args.same_domain}")
    print(f"Total unique links found: {len(found_links_with_sources)}")
    print(f"Total links skipped: {len(skipped_links)}")
    
    print("\n--- Crabs Summary ---")
    print(f"Total unique links checked: {len(found_links_with_sources)}")
    print("\nStatus Code Distribution:")
    for status_code, count in sorted_status_items:
        print(f"  {status_code}: {count} links")

    if broken_links:
        print("\nBroken Links (4xx/5xx errors or bad titles):")
        for url, status in broken_links:
            print(f"  {status}: {url}")

    if skipped_links:
        print("\nSkipped Links:")
        for url, depth in skipped_links:
            if depth == -1:
                print(f"  [Domain] {url}")
            else:
                print(f"  [Depth {depth}] {url}")

    if broken_links:
        domain = urlparse(start_url).netloc
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        report_filename = os.path.join(reports_dir, f"broken_links_{domain}_{timestamp}.csv")

        with open(report_filename, 'w', newline='', encoding='utf-8') as f:
            writer = csv.writer(f)
            writer.writerow(['Broken Link URL', 'Status', 'Found on Page'])
            for url, status in broken_links:
                source_url = found_links_with_sources.get(url, "N/A")
                writer.writerow([url, status, source_url])
        
        print(f"\nCSV report for broken links saved to: {report_filename}")

        with open(report_filename, 'a', newline='', encoding='utf-8') as f:
            f.write("\n\n")
            f.write("--- Crabs Report ---\n")
            f.write(f"Crawled from: {start_url}\n")
            f.write(f"Max Path Depth: {args.depth}\n")
            f.write(f"Same Domain Only: {args.same_domain}\n")
            f.write(f"Total unique links found: {len(found_links_with_sources)}\n")
            f.write(f"Total links skipped: {len(skipped_links)}\n\n")
            f.write("--- Crabs Summary ---\n")
            f.write(f"Total unique links checked: {len(found_links_with_sources)}\n\n")
            f.write("Status Code Distribution:\n")
            for status_code, count in sorted_status_items:
                f.write(f"  {status_code}: {count} links\n")
            
            if skipped_links:
                f.write("\nSkipped Links:\n")
                for url, depth in skipped_links:
                    if depth == -1:
                        f.write(f"  [Domain] {url}\n")
                    else:
                        f.write(f"  [Depth {depth}] {url}\n")
    else:
        print("\nNo broken links found.")

if __name__ == "__main__":
    main()