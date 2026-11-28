#the list of trusted sites the research step may read
import json
import urllib.parse
from pathlib import Path

listPath = Path(__file__).with_name("allowlist.json")


#the sites of the allow list, an unreadable file gives no sites so nothing is ever fetched
def loadSites(path=None):
    path = path or listPath
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    sites = []
    for item in data.get("sites", []):
        if isinstance(item, dict) and item.get("domain"):
            sites.append(item)
    return sites


#the site entry that covers a host, the host itself or a sub site of it
def siteFor(host, sites):
    host = host.lower().strip(".")
    for site in sites:
        domain = site["domain"].lower()
        if host == domain or host.endswith("." + domain):
            return site
    return None


#the site entry that covers a url or None
def siteOfUrl(url, sites):
    host = urllib.parse.urlsplit(url).hostname or ""
    if not host:
        return None
    return siteFor(host, sites)


#a function that says whether a url is on the list
def allowChecker(sites):

    def check(url):
        return siteOfUrl(url, sites) is not None

    return check
