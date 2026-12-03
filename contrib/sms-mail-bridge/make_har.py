"""Make a Carbon Copy HAR locally. Treat its output like a password."""
import argparse
import getpass
import json
from urllib.parse import urlsplit

from relay import PATH


def make_har(url, token):
    target = urlsplit(url)
    if (target.scheme != "https" or not target.hostname or target.path != PATH
            or target.username or target.password or target.query or target.fragment
            or any(c.isspace() for c in url)):
        raise ValueError("Use the HTTPS relay URL ending in " + PATH)
    if len(token) < 32 or not token.isascii() or not token.isprintable() or any(c.isspace() for c in token):
        raise ValueError("Use a random token of at least 32 ASCII characters")
    return {"log": {"version": "1.2", "entries": [{"request": {
        "method": "POST", "url": url, "httpVersion": "HTTP/1.1",
        "headers": [{"name": "Authorization", "value": "Bearer " + token}],
        "queryString": [], "cookies": [], "headersSize": -1, "bodySize": -1,
        "postData": {"mimeType": "application/json",
                     "text": json.dumps({"title": "{{Title}}", "message": "{{Message}}"})},
    }}]}}


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("url")
    args = p.parse_args()
    try:
        result = make_har(args.url, getpass.getpass("Relay token: "))
    except ValueError as exc:
        p.error(str(exc))
    print(json.dumps(result, indent=2))
