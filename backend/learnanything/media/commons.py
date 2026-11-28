#open licensed pictures from Wikimedia Commons, only when the learner switched web lookups on
import json
import re
import urllib.parse
import urllib.request

from ..ingest.web import StopRedirect
from ..ingest.web import WebRefused
from ..ingest.web import checkUrl
from ..ingest.web import requestOnce
from .library import isOpenLicence
from .library import saveItem

apiUrl = "https://commons.wikimedia.org/w/api.php"
allowedHosts = ["commons.wikimedia.org", "upload.wikimedia.org"]
imageTypes = ("image/png", "image/jpeg", "image/svg+xml", "image/webp")


#only the two Commons hosts are ever fetched
def commonsOnly(url):
    host = urllib.parse.urlsplit(url).hostname or ""
    return host in allowedHosts


#the plain text of a metadata field that may hold html
def plain(meta, key):
    value = (meta.get(key) or {}).get("value") or ""
    return re.sub(r"<[^>]+>", "", str(value)).strip()


#one fetch with the fixed Commons checks, a test can pass its own fetch
def fetchBytes(url, accept, fetch=None):
    if fetch is not None:
        return fetch(url)
    checkUrl(url, commonsOnly)
    opener = urllib.request.build_opener(StopRedirect())
    status, second, mediaType, body = requestOnce(url, accept, opener)
    if status != 200:
        raise WebRefused("Commons redirected.")
    return mediaType, body


#pictures on Commons that match a query and carry an open licence
def searchCommons(query, most=6, fetch=None):
    params = {"action": "query", "format": "json", "generator": "search", "gsrnamespace": "6",
              "gsrsearch": "filetype:bitmap|drawing " + query[:100], "gsrlimit": str(most * 2),
              "prop": "imageinfo", "iiprop": "url|extmetadata|mime", "iiurlwidth": "900"}
    url = apiUrl + "?" + urllib.parse.urlencode(params)
    mediaType, body = fetchBytes(url, "application/json", fetch)
    try:
        data = json.loads(body.decode("utf-8"))
    except ValueError:
        return []
    pages = (data.get("query") or {}).get("pages") or {}
    out = []
    for key in pages:
        page = pages[key]
        info = (page.get("imageinfo") or [{}])[0]
        meta = info.get("extmetadata") or {}
        licence = plain(meta, "LicenseShortName")
        thumb = info.get("thumburl") or ""
        if not isOpenLicence(licence) or not commonsOnly(thumb):
            continue
        artist = plain(meta, "Artist") or "Unknown author"
        title = re.sub(r"^File:|\.[a-z]+$", "", page.get("title", ""), flags=re.I)
        out.append({"title": title, "thumb": thumb, "licence": licence,
                    "credit": f"{artist[:120]}, {licence}, via Wikimedia Commons",
                    "source": info.get("descriptionurl") or thumb})
        if len(out) >= most:
            break
    return out


#download one Commons result into the local library so lessons work offline
def saveCommons(settings, found, tags, fetch=None):
    mediaType, body = fetchBytes(found["thumb"], "image/*", fetch)
    if mediaType not in imageTypes:
        return None
    return saveItem(settings, body, mediaType, found["title"], found["credit"], found["licence"], found["source"], tags)
