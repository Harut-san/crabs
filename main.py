import requests
from bs4 import BeautifulSoup
from urllib.parse import urljoin, urlparse
import argparse
import sys
from collections import Counter, deque

def get_all_links(url, session):
    """
    Fetches a URL using a session, parses its HTML, and extracts all unique absolute links.
    """
    unique_links = set()
    try:
        response = session.get(url, timeout=10)
        response.raise_for_status()
        soup = BeautifulSoup(response.text, 'html.parser')

        for a_tag in soup.find_all('a', href=True):
            href = a_tag['href']
            absolute_url = urljoin(url, href)
            parsed_url = urlparse(absolute_url)
            if parsed_url.scheme in ['http', 'https']:
                clean_url = parsed_url._replace(fragment="").geturl()
                unique_links.add(clean_url)
    except requests.exceptions.RequestException as e:
        print(f"Error fetching {url}: {e}", file=sys.stderr)
    return unique_links

def get_path_depth(url):
    """Calculates the depth of a URL's path."""
    path = urlparse(url).path
    # Count non-empty segments in the path
    return len([segment for segment in path.split('/') if segment])

def crawl_recursive(start_url, max_path_depth, same_domain):
    """
    Recursively crawls web pages, respecting a URL path depth limit.
    """
    start_domain = urlparse(start_url).netloc
    urls_to_visit = deque([start_url])
    all_found_links = set()
    visited_urls = set()
    
    with requests.Session() as session:
        while urls_to_visit:
            current_url = urls_to_visit.popleft()

            if current_url in visited_urls:
                continue

            path_depth = get_path_depth(current_url)
            if path_depth > max_path_depth:
                print(f"Skipping [Path Depth > {max_path_depth}]: {current_url}")
                continue

            print(f"Crawling [Path Depth {path_depth}]: {current_url}")
            visited_urls.add(current_url)
            all_found_links.add(current_url)
            
            new_links = get_all_links(current_url, session)
            
            for link in new_links:
                if link not in visited_urls:
                    if same_domain and urlparse(link).netloc != start_domain:
                        continue
                    urls_to_visit.append(link)

    return all_found_links

def check_url_status(url, session):
    """
    Checks the HTTP status code of a given URL using a HEAD request.
    """
    try:
        response = session.head(url, timeout=10, allow_redirects=True)
        return url, response.status_code
    except requests.exceptions.RequestException:
        try:
            response = session.get(url, timeout=10, allow_redirects=True)
            return url, response.status_code
        except requests.exceptions.RequestException as e:
            return url, f"Error: {e}"

def main():
    parser = argparse.ArgumentParser(description="Crabs: A recursive web crawler for QA.")
    parser.add_argument("url", help="The starting URL to crawl.")
    parser.add_argument("--depth", type=int, default=1, help="Maximum path depth to crawl (number of '/' in URL). Default is 1.")
    parser.add_argument("--same-domain", action="store_true", help="Only crawl links on the same domain as the start URL.")
    args = parser.parse_args()

    start_url = args.url
    print(f"Crabs is crawling: {start_url} with path depth limit {args.depth}\n")

    found_links = crawl_recursive(start_url, args.depth, args.same_domain)

    if not found_links:
        print(f"No links found starting from {start_url}.")
        return

    print("\nChecking status codes for all found links...")
    results = []
    with requests.Session() as session:
        for link in sorted(list(found_links)):
            url, status = check_url_status(link, session)
            results.append((url, status))
            print(f"  {status}: {url}")

    print("\n--- Crabs Report ---")
    print(f"Crawled from: {start_url}")
    print(f"Max Path Depth: {args.depth}")
    print(f"Same Domain Only: {args.same_domain}")
    print(f"Total unique links found: {len(found_links)}")
    
    print("\n--- Crabs Summary ---")
    status_counts = Counter(status for _, status in results)
    broken_links = [(url, status) for url, status in results if isinstance(status, int) and 400 <= status < 600]

    print(f"Total unique links checked: {len(found_links)}")
    print("\nStatus Code Distribution:")
    for status_code, count in sorted(status_counts.items()):
        print(f"  {status_code}: {count} links")

    if broken_links:
        print("\nBroken Links (4xx/5xx errors):")
        for url, status in broken_links:
            print(f"  {status}: {url}")
    else:
        print("\nNo broken links (4xx/5xx errors) found.")

if __name__ == "__main__":
    main()
