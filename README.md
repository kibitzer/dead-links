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
