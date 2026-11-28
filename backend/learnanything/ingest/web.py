#text extraction from html pages and epub books
import ipaddress
import re
import urllib.error
import urllib.parse
import urllib.request
import zipfile
from pathlib import Path

from .markdown import dropDeeper
from .markdown import headingPath
from .units import Extracted
from .units import Unit
from .units import UnsupportedFile

maxEpubBytes = 500 * 1024 * 1024
dropTags = ["script", "style", "noscript", "nav", "footer", "iframe", "svg", "form"]
blockTags = ["h1", "h2", "h3", "h4", "p", "li", "pre", "table", "blockquote"]


#the rows of an html table as markdown
def tableRows(element):
    rows = []
    for tr in element.find_all("tr"):
        cells = []
        for cell in tr.find_all(["td", "th"]):
            cells.append(cell.get_text(" ", strip=True))
        row = " | ".join(cells)
        if row:
            rows.append("| " + row + " |")
    return "\n".join(rows)


#the title of a page and its units
def htmlUnits(html, defaultHeading=""):
    from bs4 import BeautifulSoup

    soup = BeautifulSoup(html, "html.parser")
    for tag in soup(dropTags):
        tag.decompose()
    title = ""
    if soup.title and soup.title.string:
        title = soup.title.string.strip()
    units = []
    stack = {}
    if defaultHeading:
        stack[0] = defaultHeading
    buffer = []
    root = soup.body or soup
    for element in root.find_all(blockTags):
        nested = element.find_parent(["li", "table", "pre", "blockquote"]) is not None
        if nested and element.name not in ("h1", "h2", "h3"):
            continue
        text = element.get_text(" ", strip=True)
        if not text:
            continue
        if element.name in ("h1", "h2", "h3", "h4"):
            if buffer:
                units.append(Unit("\n\n".join(buffer), heading=headingPath(stack), extractor="html"))
                buffer.clear()
            level = int(element.name[1])
            stack[level] = text
            dropDeeper(stack, level)
        elif element.name == "pre":
            buffer.append("```\n" + element.get_text() + "\n```")
        elif element.name == "li":
            buffer.append("- " + text)
        elif element.name == "table":
            buffer.append(tableRows(element))
        else:
            buffer.append(text)
    if buffer:
        units.append(Unit("\n\n".join(buffer), heading=headingPath(stack), extractor="html"))
    return title, units


#read an html file
def readHtml(raw, filename):
    title, units = htmlUnits(raw)
    return Extracted("html", title or Path(filename).stem, 0, units)


#read an epub, one chapter after the other in reading order
def readEpub(path, filename):
    from bs4 import BeautifulSoup

    units = []
    title = Path(filename).stem
    with zipfile.ZipFile(path) as archive:
        names = archive.namelist()
        total = 0
        for info in archive.infolist():
            total += info.file_size
        if total > maxEpubBytes:
            raise UnsupportedFile("This EPUB expands to more than 500 MB.")
        container = archive.read("META-INF/container.xml").decode("utf-8", "replace")
        match = re.search(r'full-path="([^"]+)"', container)
        opfPath = ""
        if match:
            opfPath = match.group(1)
        else:
            for name in names:
                if name.endswith(".opf"):
                    opfPath = name
                    break
        opf = BeautifulSoup(archive.read(opfPath), "html.parser")
        titleTag = opf.find(["dc:title", "title"])
        if titleTag and titleTag.get_text(strip=True):
            title = titleTag.get_text(strip=True)
        base = ""
        if "/" in opfPath:
            base = opfPath.rsplit("/", 1)[0] + "/"
        manifest = {}
        for item in opf.find_all("item"):
            manifest[item.get("id")] = item.get("href")
        chapterNumber = 0
        for ref in opf.find_all("itemref"):
            href = manifest.get(ref.get("idref"))
            if not href:
                continue
            chapterNumber += 1
            name = base + href
            if name not in names:
                continue
            chapterTitle, chapterUnits = htmlUnits(archive.read(name).decode("utf-8", "replace"))
            for unit in chapterUnits:
                unit.page = chapterNumber
                unit.extractor = "epub"
            units.extend(chapterUnits)
    return Extracted("epub", title, 0, units)


#the most bytes of one fetched page
maxPageBytes = 2 * 1024 * 1024
#seconds before a fetch gives up
fetchTimeoutS = 10
#the most redirects followed, every one is checked against the allow list again
maxRedirects = 3
pageTypes = ("text/html", "application/xhtml+xml", "text/plain")
jsonTypes = ("application/json", "text/json")


#raised when a page may not be fetched or is not usable, the text is safe to show
class WebRefused(ValueError):
    pass


#a redirect is never followed by urllib itself, the loop below checks each one
class StopRedirect(urllib.request.HTTPRedirectHandler):

    #rule 0: urllib calls this method name
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


#true when the host is an address instead of a name
def isAddress(host):
    try:
        ipaddress.ip_address(host.strip("[]"))
        return True
    except ValueError:
        return False


#check one url before any request, only plain https to an allowed host name
def checkUrl(url, isAllowed):
    parts = urllib.parse.urlsplit(url)
    if parts.scheme != "https":
        raise WebRefused("Only https addresses are used.")
    if parts.username or parts.password:
        raise WebRefused("Addresses with a login are not used.")
    host = (parts.hostname or "").lower()
    if not host or isAddress(host):
        raise WebRefused("Only named sites are used.")
    if parts.port not in (None, 443):
        raise WebRefused("Only the normal https port is used.")
    if not isAllowed(url):
        raise WebRefused("This site is not on the list of trusted sites.")
    return parts


#the text of a reply body using the charset it names
def decodeBody(body, contentType):
    match = re.search(r"charset=([A-Za-z0-9_-]+)", contentType)
    charset = "utf-8"
    if match:
        charset = match.group(1)
    try:
        return body.decode(charset, "replace")
    except LookupError:
        return body.decode("utf-8", "replace")


#one request, returns the status, the location header, the media type and the body
def requestOnce(url, accept, opener):
    headers = {"User-Agent": "LearnAnything-research/1", "Accept": accept}
    req = urllib.request.Request(url, headers=headers, method="GET")
    try:
        reply = opener.open(req, timeout=fetchTimeoutS)
    except urllib.error.HTTPError as error:
        if error.code in (301, 302, 303, 307, 308):
            return error.code, error.headers.get("Location", ""), "", b""
        raise WebRefused(f"The site answered with an error ({error.code}).")
    except (urllib.error.URLError, OSError, ValueError):
        raise WebRefused("The site could not be reached.")
    with reply:
        mediaType = (reply.headers.get("Content-Type") or "").split(";")[0].strip().lower()
        declared = reply.headers.get("Content-Length")
        if declared and declared.isdigit() and int(declared) > maxPageBytes:
            raise WebRefused("The page is too large.")
        body = reply.read(maxPageBytes + 1)
        fullType = reply.headers.get("Content-Type") or ""
    if len(body) > maxPageBytes:
        raise WebRefused("The page is too large.")
    return 200, fullType, mediaType, body


#fetch one allowed page, accept is page or json, redirects stay on the allow list, size and time are limited
def webGet(url, isAllowed, accept="page"):
    opener = urllib.request.build_opener(StopRedirect())
    allowedTypes = pageTypes
    header = "text/html,text/plain;q=0.8"
    if accept == "json":
        allowedTypes = jsonTypes
        header = "application/json"
    current = url
    for hop in range(maxRedirects + 1):
        checkUrl(current, isAllowed)
        status, second, mediaType, body = requestOnce(current, header, opener)
        if status == 200:
            if mediaType not in allowedTypes:
                raise WebRefused("The page is not a type that can be read.")
            return {"url": current, "contentType": mediaType, "text": decodeBody(body, second)}
        if not second:
            raise WebRefused("The site sent a redirect without a place to go.")
        current = urllib.parse.urljoin(current, second)
    raise WebRefused("The site redirected too many times.")


#the title and the units of a fetched page, scripts and navigation are dropped
def pageUnits(text, url, contentType="text/html"):
    if contentType == "text/plain":
        name = urllib.parse.urlsplit(url).hostname or url
        return name, [Unit(text.strip(), extractor="text")]
    title, units = htmlUnits(text)
    if not title:
        title = urllib.parse.urlsplit(url).hostname or url
    return title, units
