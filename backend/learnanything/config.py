#runtime settings, environment LA_ variables win over config.toml, which wins over the defaults here
import os
import tomllib
from pathlib import Path


projectRoot = Path(__file__).resolve().parents[2]
#the setting names used in config.toml and LA_ variables, they stay snake case, with the attribute each one fills
settingKeys = {
    "data_dir": "dataDir",
    "host": "host",
    "port": "port",
    "provider": "provider",
    "ollama_url": "ollamaUrl",
    "openai_base_url": "openaiBaseUrl",
    "openai_api_key": "openaiApiKey",
    "num_ctx": "numCtx",
    "think_for_structured": "thinkForStructured",
    "max_upload_mb": "maxUploadMb",
    "max_pages": "maxPages",
    "extract_timeout_s": "extractTimeoutS",
    "extractor": "extractor",
    "open_browser": "openBrowser",
    "fake_llm": "fakeLlm",
    "section_parallel": "sectionParallel",
}
#the model roles, auto picks the best installed model from ai/catalog.py when the app starts
roleNames = ("tutor", "fast", "vision", "embed")
#hosts the app may listen on, it has no accounts so it never listens on the network
localHosts = ("127.0.0.1", "localhost", "::1")


#the model chosen for each role
class ModelRoles:

    def __init__(self):
        #teaching, explanations and lesson writing where quality matters most
        self.tutor = "auto"
        #classification, grading and json where speed matters most
        self.fast = "auto"
        #reading images, scans and slides
        self.vision = "auto"
        #text embeddings for search
        self.embed = "auto"


#every setting of the app with its default
class Settings:

    def __init__(self):
        self.dataDir = projectRoot / "data"
        self.host = "127.0.0.1"
        self.port = 8765
        #ollama, or openai for any server with the openai api such as LM Studio or llama.cpp
        self.provider = "ollama"
        self.ollamaUrl = "http://127.0.0.1:11434"
        self.openaiBaseUrl = "http://127.0.0.1:1234/v1"
        self.openaiApiKey = ""
        self.models = ModelRoles()
        #the context window asked from the runtime, bigger costs more memory
        self.numCtx = 16384
        #thinking traces are off for structured calls to keep them fast
        self.thinkForStructured = False
        self.maxUploadMb = 200
        self.maxPages = 2000
        self.extractTimeoutS = 600
        #auto uses the built in extractors, docling uses Docling when it is installed
        self.extractor = "auto"
        self.openBrowser = True
        #tests and the demo use the fake model instead of a real runtime
        self.fakeLlm = False
        #module building writes one section at a time, 2 lets a big machine write two at once
        self.sectionParallel = 1

    #the database file
    def dbPath(self):
        return self.dataDir / "learn-anything.db"

    #the folder for uploaded files
    def uploadsDir(self):
        return self.dataDir / "uploads"



#turn a text from a file or the environment into the type of the current value
def coerce(value, current):
    if isinstance(current, bool):
        return value.strip().lower() in ("1", "true", "yes", "on")
    if isinstance(current, int):
        return int(value)
    if isinstance(current, Path):
        return Path(value).expanduser()
    return value


#read config.toml into the settings
def applyFile(settings, path):
    if not path.exists():
        return
    data = tomllib.loads(path.read_text("utf-8"))
    models = data.get("models")
    if isinstance(models, dict):
        for role in models:
            if hasattr(settings.models, role):
                setattr(settings.models, role, str(models[role]))
    for key in settingKeys:
        if key in data:
            name = settingKeys[key]
            setattr(settings, name, coerce(str(data[key]), getattr(settings, name)))


#read the LA_ environment variables into the settings
def applyEnvironment(settings, env):
    for role in roleNames:
        value = env.get(f"LA_MODEL_{role.upper()}")
        if value:
            setattr(settings.models, role, value)
    for key in settingKeys:
        envName = f"LA_{key.upper()}"
        if envName in env:
            name = settingKeys[key]
            setattr(settings, name, coerce(env[envName], getattr(settings, name)))


#build the settings from defaults, config.toml and the environment
def loadSettings(configFile=None, env=None):
    if env is None:
        env = dict(os.environ)
    settings = Settings()
    path = configFile
    if path is None:
        path = Path(env.get("LA_CONFIG", projectRoot / "config.toml"))
    applyFile(settings, path)
    applyEnvironment(settings, env)
    if not settings.dataDir.is_absolute():
        settings.dataDir = (projectRoot / settings.dataDir).resolve()
    #binding to the network would show private learning data to anyone, tunnel with ssh instead
    if settings.host not in localHosts:
        settings.host = "127.0.0.1"
    return settings
