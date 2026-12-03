#the json schemas of tool.json and of the template cards in templates/<id>.json
idPattern = "^[a-z][a-zA-Z0-9]{1,40}$"
costNames = ["fast", "medium", "slow"]
wordList = {"type": "array", "items": {"type": "string", "minLength": 1, "maxLength": 60}, "maxItems": 80}

commandSchema = {
    "type": "object",
    "properties": {
        "name": {"type": "string", "pattern": "^[A-Za-z0-9._-]{1,60}$"},
        "paths": {"type": "array", "items": {"type": "string"}, "default": []},
        "versionArgs": {"type": "array", "items": {"type": "string"}, "default": ["--version"]},
        "pattern": {"type": "string", "default": "([0-9]+[.][0-9.]+)"},
    },
    "required": ["name"],
}

pythonModuleSchema = {
    "type": "object",
    "properties": {
        "module": {"type": "string", "pattern": "^[A-Za-z_][A-Za-z0-9_.]{0,60}$"},
        "dist": {"type": "string", "default": ""},
    },
    "required": ["module"],
}

#a browser tool names the files its vendored bundle needs, relative to the web folder
browserSchema = {
    "type": "object",
    "properties": {
        "package": {"type": "string", "pattern": "^[@a-z0-9][a-z0-9@/._-]{0,80}$"},
        "files": {"type": "array", "items": {"type": "string", "pattern": "^[A-Za-z0-9@_][A-Za-z0-9@._/-]{0,200}$"},
                  "minItems": 1, "maxItems": 10},
        #the name of its chunk in the prebuilt interface, web/dist/assets/<built>-<hash>.js
        "built": {"type": "string", "pattern": "^[A-Za-z0-9][A-Za-z0-9_]{0,60}$"},
    },
    "required": ["package", "files"],
}

actionSchema = {
    "type": "object",
    "properties": {
        "id": {"type": "string", "pattern": idPattern},
        "summary": {"type": "string", "minLength": 1, "maxLength": 120},
        "keywords": wordList,
        "outputs": wordList,
        "cost": {"type": "string", "enum": costNames},
        "finalCost": {"type": "string", "enum": costNames},
        "templates": {"type": "array", "items": {"type": "string", "pattern": idPattern}, "minItems": 1},
    },
    "required": ["id", "summary", "keywords", "outputs", "templates"],
}

toolSchema = {
    "title": "ToolManifest",
    "type": "object",
    "properties": {
        "id": {"type": "string", "pattern": idPattern},
        "name": {"type": "string", "minLength": 1, "maxLength": 60},
        "licence": {"type": "string", "minLength": 1, "maxLength": 60},
        "homepage": {"type": "string", "pattern": "^https://"},
        "summary": {"type": "string", "minLength": 1, "maxLength": 120},
        "adds": {"type": "string", "minLength": 1, "maxLength": 400},
        "detect": {
            "type": "object",
            "properties": {
                "commands": {"type": "array", "items": commandSchema, "default": []},
                "python": {"type": "array", "items": pythonModuleSchema, "default": []},
            },
        },
        "install": {
            "type": "object",
            "properties": {
                "mac": {"type": "string"},
                "linux": {"type": "string"},
                "notes": {"type": "string", "default": ""},
            },
            "required": ["mac", "linux"],
        },
        "cost": {"type": "string", "enum": costNames},
        "sandbox": {"type": "string", "enum": ["required", "preferred", "none"]},
        "heavy": {"type": "boolean", "default": False},
        "runsIn": {"type": "string", "enum": ["server", "browser"], "default": "server"},
        "browser": browserSchema,
        "subjects": wordList,
        "keywords": wordList,
        "outputs": wordList,
        "actions": {"type": "array", "items": actionSchema, "minItems": 1},
    },
    "required": ["id", "name", "licence", "homepage", "summary", "adds", "detect", "install", "cost", "sandbox",
                 "subjects", "keywords", "outputs", "actions"],
    #a browser tool must say which bundle files it needs
    "if": {"properties": {"runsIn": {"const": "browser"}}, "required": ["runsIn"]},
    "then": {"required": ["browser"]},
}

templateCardSchema = {
    "title": "TemplateCard",
    "type": "object",
    "properties": {
        "id": {"type": "string", "pattern": idPattern},
        "file": {"type": "string", "pattern": "^[A-Za-z0-9_.-]{1,80}$"},
        "title": {"type": "string", "minLength": 1, "maxLength": 80},
        "summary": {"type": "string", "minLength": 1, "maxLength": 200},
        "use": {"type": "string", "minLength": 1, "maxLength": 300},
        "keywords": wordList,
        "version": {"type": "integer", "minimum": 1},
        "outputs": {"type": "array", "items": {"type": "string"}, "default": []},
        "schema": {"type": "object"},
        "example": {"type": "object"},
    },
    "required": ["id", "file", "title", "summary", "use", "keywords", "version", "schema", "example"],
}
