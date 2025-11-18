# Crabs: A Recursive Web Crawler for QA

This project provides a recursive command-line web crawler named "Crabs". It is designed for QA purposes to find and validate links on a website, with control over the path depth of the crawl.

## How it Works

The script takes a starting URL and crawls it based on the specified path depth:

1.  **Recursive Crawling:** It starts at the given URL and recursively finds all unique links using the `requests` library for speed.
2.  **Path Depth Control:** The `--depth` argument controls the maximum number of segments in a URL's path. For example, with `--depth 1`, the crawler can access `example.com/page` but not `example.com/category/page`.
3.  **Domain Scoping:** The `--same-domain` flag uses a heuristic to keep the crawler on the same root domain. For example, `selleo.pl` and `selleo.com` are considered the same domain root (`selleo`).
4.  **Link Verification:** For every unique link discovered, the script uses **Selenium** to control a headless Chrome browser. This allows it to:
    *   Correctly follow redirects, including those implemented with JavaScript.
    *   Verify the final status of a page by checking the page title for common error messages (like "404 Not Found"), providing a more accurate result than a simple HTTP status code check.
5.  **Reporting:** After the crawl is complete, it generates a detailed report and a summary, including:
    *   The total number of unique links found.
    *   A distribution of final link statuses (e.g., 200 for OK, 404 for broken).
    *   A list of any broken links.
    *   A CSV report of all broken links, including the page where they were found.

## Dependencies

The script requires the following Python libraries:

*   `requests`
*   `beautifulsoup4`
*   `selenium`

You can install them using pip:

```bash
pip install -r requirements.txt
```

**Additionally, you must have Google Chrome and `chromedriver` installed.** The version of `chromedriver` must match your Chrome version. Please ensure the `chromedriver` executable is in your system's PATH.

## Usage

To run the crawler, execute the `main.py` script from your terminal.

**Syntax:**

```bash
python main.py <URL> [--depth <number>] [--same-domain] [--workers <number>]
```

**Arguments:**

*   `<URL>`: The starting URL to crawl (required).
*   `--depth <number>`: (Optional) Maximum path depth to crawl (number of '/' in URL). Default is `1`.
*   `--same-domain`: (Optional) If set, only crawls links on the same domain root (e.g. 'selleo.pl' and 'selleo.com' are considered same).
*   `--workers <number>`: (Optional) Number of parallel workers for checking links. Default is 10.

**Example:**

This will crawl `example.com` for all pages up to 2 levels deep in the URL path, staying on the same domain:

```bash
python main.py https://example.com --depth 2 --same-domain
```

## Example Output

The script will print its progress, followed by a final summary report.

```
Crabs is crawling: https://example.com with path depth limit 2

Crawling [Path Depth 0]: https://example.com
Crawling [Path Depth 1]: https://example.com/page1
Crawling [Path Depth 2]: https://example.com/category/page2
Skipping [Path Depth > 2]: https://example.com/category/page2/subpage
...
Checking status codes for all found links...
  200: https://example.com/
  200: https://example.com/page1
  200: https://example.com/category/page2
  404: https://example.com/nosuchpage

--- Crabs Report ---
Crawled from: https://example.com
Max Path Depth: 2
Same Domain Only: True
Total unique links found: 4

--- Crabs Summary ---
Total unique links checked: 4

Status Code Distribution:
  200: 3 links
  404: 1 links

Broken Links (4xx/5xx errors):
  404: https://example.com/nosuchpage
```

