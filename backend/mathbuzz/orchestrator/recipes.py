#scene recipes on the server, this file joins the catalogue, calc, validate and fit files and runs the real kit check
import json
import shutil
import subprocess

from . import recipe_calc
from . import recipe_catalogue
from . import recipe_fit
from . import recipe_validate
from .recipe_calc import computedNumbers
from .recipe_calc import evalExpr
from .recipe_calc import fillPlaceholders
from .recipe_calc import placeholderPattern
from .recipe_calc import placeholderValues
from .recipe_calc import recipeValues
from .recipe_calc import spokenNum
from .recipe_catalogue import artNames
from .recipe_catalogue import catalogue
from .recipe_catalogue import catalogueText
from .recipe_catalogue import dataFolder
from .recipe_catalogue import exampleBank
from .recipe_catalogue import examplesFor
from .recipe_catalogue import families
from .recipe_catalogue import findArt
from .recipe_catalogue import nearestExamples
from .recipe_catalogue import nearestPlans
from .recipe_catalogue import recipe
from .recipe_catalogue import recipeCard
from .recipe_catalogue import recipeIds
from .recipe_catalogue import sameTopic
from .recipe_catalogue import slotSchema
from .recipe_catalogue import styleExamples
from .recipe_catalogue import stylePlans
from .recipe_catalogue import topicOverlap
from .recipe_catalogue import webFolder
from .recipe_fit import allowedRecipes
from .recipe_fit import contentFeatures
from .recipe_fit import genericRecipes
from .recipe_fit import hasEquation
from .recipe_fit import precondition
from .recipe_validate import spokenLines
from .recipe_validate import texIssue
from .recipe_validate import texSizeIssue
from .recipe_validate import unfilledPlaceholders
from .recipe_validate import validateSlots

nodeScript = webFolder / "scripts" / "check-scene.mjs"


#true when node and the web sources are here so the real kit can check a scene
def nodeAvailable():
    return bool(shutil.which("node")) and nodeScript.exists()


#run the real fillRecipe and compile of the kit under node, none when it could not run
def nodeCheck(recipeId, slots, timeout=15.0):
    node = shutil.which("node")
    if not node or not nodeScript.exists():
        return None
    request = json.dumps({"recipe": recipeId, "slots": slots})
    #the kit runs with no network, no shell and a clean environment, the input comes on stdin only
    env = {"PATH": "/usr/bin:/bin", "NODE_OPTIONS": ""}
    try:
        p = subprocess.run([node, str(nodeScript)], input=request, capture_output=True, text=True, timeout=timeout,
                           cwd=str(webFolder), check=False, env=env)
        if p.returncode not in (0, 1):
            return None
        out = json.loads(p.stdout or "{}")
    except (OSError, subprocess.SubprocessError, ValueError):
        return None
    issues = []
    for x in out.get("issues", []):
        issues.append(str(x)[:300])
    return issues[:30]
