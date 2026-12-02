#ids and timestamps shared by every package
import time
import uuid


#a short random id for a new row
def newId():
    return uuid.uuid4().hex[:16]


#the time now in seconds
def now():
    return time.time()
