#the shared state of one running app, used by the orchestrator and the api


#what every part of the app can reach
class AppContext:

    def __init__(self, settings, db, router, retriever, jobs, scheduler=None, sandbox=None, videos=None,
                 refiner=None, tools=None):
        self.settings = settings
        self.db = db
        self.router = router
        self.retriever = retriever
        self.jobs = jobs
        #the module unit writer, set at start up
        self.scheduler = scheduler
        #the os sandbox that runs exercise code, set at start up
        self.sandbox = sandbox
        #the explainer video maker, set at start up
        self.videos = videos
        #the background improver of written sections, set at start up
        self.refiner = refiner
        #the tools framework service, set at start up
        self.tools = tools
