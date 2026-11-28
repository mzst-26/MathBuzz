#one video at a time, oldest request first, beside the unit scheduler, interrupted jobs resume after a restart
import asyncio
import logging

from ...db import now
from .adapter import Recipes
from .maker import VideoMaker

log = logging.getLogger("learnanything.videos")
running = ("queued", "planning", "writing")


#the background worker of the videos
class VideoScheduler:

    def __init__(self, ctx, recipes=None):
        self.ctx = ctx
        self.maker = VideoMaker(ctx, recipes)
        self.wake = asyncio.Event()
        self.task = None
        self.job = None
        self.stopping = False
        self.busy = None

    #jobs interrupted by a shutdown go back to the queue and resume after their last finished scene
    def recover(self):
        db = self.ctx.db
        db.execute("UPDATE video_scenes SET status='planned' WHERE status='writing'")
        db.execute("UPDATE videos SET status='queued', message='Resuming after a restart…', updated_at=? "
                   "WHERE status IN ('planning','writing')", (now(),))

    def start(self):
        self.recover()
        self.task = asyncio.create_task(self.loop())

    async def stop(self):
        self.stopping = True
        for t in (self.job, self.task):
            if t:
                t.cancel()
        for t in (self.job, self.task):
            if t:
                try:
                    await t
                except (asyncio.CancelledError, Exception):
                    pass

    def kick(self):
        self.wake.set()

    def cancel(self, videoId):
        if self.busy == videoId and self.job and not self.job.done():
            self.job.cancel()

    #the oldest queued video
    def pick(self):
        return self.ctx.db.one("SELECT id FROM videos WHERE status='queued' ORDER BY created_at LIMIT 1")

    #wait for a kick, at most fifteen seconds
    async def sleep(self):
        self.wake.clear()
        try:
            await asyncio.wait_for(self.wake.wait(), timeout=15)
        except asyncio.TimeoutError:
            pass

    async def loop(self):
        while True:
            row = self.pick()
            if row is None:
                await self.sleep()
                continue
            self.busy = row["id"]
            self.job = asyncio.create_task(self.maker.run(row["id"]))
            try:
                await self.job
            except asyncio.CancelledError:
                if self.stopping:
                    raise
                #the student cancelled this video, its status is already cancelled, carry on with the queue
            finally:
                self.busy = None
                self.job = None
                self.markStuck(row["id"])

    #a job that returned without finishing must not spin, it is marked failed
    def markStuck(self, videoId):
        status = self.ctx.db.one("SELECT status FROM videos WHERE id=?", (videoId,))
        if status and status["status"] in running and not self.stopping:
            self.ctx.db.execute("UPDATE videos SET status='failed', error='Stopped unexpectedly', updated_at=? "
                                "WHERE id=?", (now(), videoId))
