#web research from the trusted sites only, each page is fetched through ingest/web.py and stored as a document
import asyncio
import json
import logging
import urllib.parse

from ..ingest.web import WebRefused
from ..ingest.web import pageUnits
from ..ingest.web import webGet
from .allow import allowChecker
from .allow import siteOfUrl
from .store import storeUnits

log = logging.getLogger("learnanything.research")
maxPages = 3


#the fetch function of the app, a test can set ctx.webFetcher to replace it
def fetcherOf(ctx):
    custom = getattr(ctx, "webFetcher", None)
    if custom is not None:
        return custom
    return webGet


#call a fetcher without blocking the app, a fetcher is a plain function
async def fetchAsync(fetcher, url, isAllowed, accept):
    return await asyncio.to_thread(fetcher, url, isAllowed, accept)


#addresses to read, search pages of allowed sites first, then addresses the model named that are allowed
async def candidateUrls(ctx, query, suggested, sites):
    isAllowed = allowChecker(sites)
    fetcher = fetcherOf(ctx)
    urls = []
    for site in sites:
        template = site.get("search")
        if not template:
            continue
        searchUrl = template.replace("{q}", urllib.parse.quote(query[:120]))
        try:
            reply = await fetchAsync(fetcher, searchUrl, isAllowed, "json")
            data = json.loads(reply["text"])
            for url in data[3][:2]:
                urls.append(url)
        except (WebRefused, ValueError, IndexError, KeyError, TypeError):
            log.debug("web search failed", exc_info=True)
    for url in suggested:
        if isAllowed(url) and url not in urls:
            urls.append(url)
    return urls[:maxPages * 2]


#read pages and store them, returns the source records, a refused or unreadable page is skipped
async def researchWeb(ctx, spaceId, query, suggested, sites):
    isAllowed = allowChecker(sites)
    fetcher = fetcherOf(ctx)
    found = []
    urls = await candidateUrls(ctx, query, suggested, sites)
    for url in urls:
        if len(found) >= maxPages:
            break
        try:
            page = await fetchAsync(fetcher, url, isAllowed, "page")
            if not isAllowed(page["url"]):
                continue
            title, units = pageUnits(page["text"], page["url"], page.get("contentType", "text/html"))
        except (WebRefused, KeyError, ValueError):
            log.debug("page skipped", exc_info=True)
            continue
        site = siteOfUrl(page["url"], sites) or {}
        details = {"kind": "web", "url": page["url"], "trust": site.get("trust", "uncertain"),
                   "label": site.get("label", ""), "site": site.get("name", "")}
        docId = await storeUnits(ctx, spaceId, title, units, details)
        if docId:
            found.append(docId)
    return found
