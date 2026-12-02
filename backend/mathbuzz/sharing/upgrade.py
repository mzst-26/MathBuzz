#upgrades older course.json data one version at a time, content is never dropped, new fields get defaults
from . import common

#one function per step, key n changes version n to version n plus 1, each gets the data and returns it
upgradeSteps = {}


#the newest schema version this app reads, read at call time so a test can change it
def currentSchema():
    return common.schemaVersion


#bring course data up to the current schema, returns the data and the list of versions it went through
def upgradeCourse(data, fromVersion, steps=None):
    if steps is None:
        steps = upgradeSteps
    target = currentSchema()
    version = fromVersion
    went = []
    while version < target:
        step = steps.get(version)
        if step is None:
            raise common.ShareError(f"This course was made with schema version {fromVersion}, and this app has no "
                                    f"upgrade from version {version}. Ask the sender for a newer export.")
        data = step(data)
        version += 1
        data["schemaVersion"] = version
        went.append(version)
    return data, went
