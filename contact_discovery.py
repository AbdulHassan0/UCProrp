"""Opt-in, bounded public business contact lookup for an approved directory match.
No search-engine scraping, guesses, redirects, personal addresses, or bypass.
"""
import http.client
import ipaddress
import socket
import ssl
import time
from urllib.parse import urlsplit
from urllib.robotparser import RobotFileParser
from pilot_engine import domain, match_website, extract_contacts

UA = "RecoveryDeskContactResearch/1.0"

def fetch(url):
    from hygiene_gate import require_operational_data
    require_operational_data()
    domain(url)
    p = urlsplit(url)
    host = p.hostname
    ips = {r[4][0] for r in socket.getaddrinfo(host, 443, type=socket.SOCK_STREAM)}
    if not ips or any(not ipaddress.ip_address(ip).is_global for ip in ips):
        raise ValueError("Private or non-public address blocked")
    ip = sorted(ips)[0]
    class PinnedHTTPS(http.client.HTTPSConnection):
        def connect(self):
            raw = socket.create_connection((ip, 443), timeout=5)
            try:
                self.sock = self._context.wrap_socket(raw, server_hostname=host)
            except BaseException:
                raw.close()
                raise
    conn = PinnedHTTPS(host, timeout=5, context=ssl.create_default_context())
    try:
        path = p.path or "/"
        if p.query:
            path += "?" + p.query
        conn.request("GET", path, headers={"User-Agent": UA, "Accept": "text/html,text/plain", "Accept-Encoding": "identity"})
        res = conn.getresponse()
        if res.status != 200:
            return res.status, ""
        if not res.getheader("Content-Type", "").lower().startswith(("text/html","text/plain","application/xhtml+xml")):
            raise ValueError("Unsupported content")
        body = res.read(250001)
        if len(body) > 250000:
            raise ValueError("Page too large")
        return 200, body.decode("utf-8", errors="replace")
    finally:
        conn.close()

def discover(company, city, directory, permission=False, getter=fetch, wait=time.sleep):
    if permission is not True:
        raise ValueError("Confirm permitted automated access first")
    match = match_website(company, city, directory)
    if not match:
        return {"status": "identity_review", "contacts": []}
    url = match["url"]
    p = urlsplit(url)
    base = "https://" + p.netloc
    code, body = getter(base + "/robots.txt")
    if code not in (200, 404):
        return {"status": "access_blocked", "contacts": []}
    robots = RobotFileParser()
    robots.parse(body.splitlines() if code == 200 else [])
    delay = max(1, robots.crawl_delay(UA) or robots.crawl_delay("*") or 0)
    rate = robots.request_rate(UA) or robots.request_rate("*")
    if rate:
        delay = max(delay, rate.seconds / max(rate.requests, 1))
    if delay > 5:
        return {"status": "manual_review_required", "contacts": []}
    for page in dict.fromkeys([url, base + "/contact", base + "/contact-us", base + "/"]):
        if not robots.can_fetch(UA, page):
            continue
        wait(delay)
        code, body = getter(page)
        if code in (401, 403, 429):
            return {"status": "access_blocked", "contacts": []}
        if code != 200:
            continue
        contacts = extract_contacts(url, page, body, True)
        if contacts:
            return {"status": "found", "contacts": contacts, "identity_evidence": match["evidence"]}
    return {"status": "no_published_contact", "contacts": []}
