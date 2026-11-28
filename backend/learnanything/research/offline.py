#offline references, the kiwix tool searches a downloaded encyclopedia, nothing leaves the machine
import logging

from ..tools.service import toolService

log = logging.getLogger("learnanything.research")
maxArticles = 2


#the zim files the learner downloaded
def zimFiles(ctx):
    folder = ctx.settings.dataDir / "zim"
    names = []
    if folder.is_dir():
        for path in sorted(folder.glob("*.zim")):
            names.append(path.name)
    return names


#the result of one kiwix call or None
async def kiwixCall(ctx, action, template, params):
    service = toolService(ctx)
    job = await service.run("kiwix", action, template, params, wait=True)
    if job.get("status") != "done":
        return None
    artifact = job.get("artifact") or {}
    return artifact.get("result")


#articles found offline as title, path, book and text, a test can set ctx.offlineSearch to replace the tool
async def searchOffline(ctx, query):
    custom = getattr(ctx, "offlineSearch", None)
    if custom is not None:
        return await custom(query)
    found = []
    names = zimFiles(ctx)
    if not names:
        return found
    zim = names[0]
    try:
        result = await kiwixCall(ctx, "search", "searchArticles", {"zim": zim, "query": query[:120], "count": 3})
        if not result:
            return found
        for item in result.get("results", [])[:maxArticles]:
            article = await kiwixCall(ctx, "read", "readArticle", {"zim": zim, "path": item.get("path", "")})
            if article and article.get("text"):
                found.append({"title": article.get("title") or item.get("title", ""), "path": item.get("path", ""),
                              "book": article.get("book", zim), "text": article["text"]})
    except Exception:
        log.debug("offline search failed", exc_info=True)
    return found
