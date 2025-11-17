# Crabs: A Recursive Web Crawler for QA

This project provides a recursive command-line web crawler named "Crabs". It is designed for QA purposes to find and validate links on a website, with control over the path depth of the crawl.

## How it Works

The script takes a starting URL and crawls it based on the specified path depth:

1.  **Recursive Crawling:** It starts at the given URL and recursively finds all unique links.
2.  **Path Depth Control:** The `--depth` argument now controls the maximum number of segments in a URL's path. For example, with `--depth 1`, the crawler can access `example.com/page` but not `example.com/category/page`. A depth of `0` only allows URLs with no path (like the root).
3.  **Domain Scoping:** You can use the `--same-domain` flag to ensure the crawler does not follow links that lead to external websites.
4.  **Link Verification:** For every unique link discovered within the depth limit, it sends an HTTP HEAD request (with a GET fallback) to check its status code.
5.  **Reporting:** After the crawl is complete, it generates a detailed report and a summary, including:
    *   The total number of unique links found.
    *   A distribution of HTTP status codes.
    *   A list of any broken links (4xx or 5xx status codes).

## Dependencies

The script requires the following Python libraries:

*   `requests`
*   `beautifulsoup4`

You can install them using pip:

```bash
pip install -r requirements.txt
```

## Usage

To run the crawler, execute the `main.py` script from your terminal.

**Syntax:**

```bash
python main.py <URL> [--depth <number>] [--same-domain]
```

**Arguments:**

*   `<URL>`: The starting URL to crawl (required).
*   `--depth <number>`: (Optional) Maximum path depth to crawl (number of '/' in URL). Default is `1`.
*   `--same-domain`: (Optional) If set, only crawls links on the same domain as the start URL.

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

