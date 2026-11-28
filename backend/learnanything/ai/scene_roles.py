#prompts for scene visuals on unit pages, pick a recipe and then fill its slots, two small calls per picture
import json

from ..orchestrator import recipes
from .fence import fence
from .fence import untrustedRule
from .providers import ChatMessage

spokenRules = ("Spoken lines (say fields) are read aloud by a voice and shown as captions: full sentences in plain "
               "UK English, starting with a capital letter and ending with a full stop or question mark, one or two "
               "sentences each. Write maths as spoken words (\"epsilon\", \"Q of a\", \"one over N\", "
               "\"equals\"), never symbols. Text slots are short labels shown on the picture: respect their lengths. "
               "Numbers are plain numbers like 0.5. Picture names are everyday nouns (robot, coin, house, light bulb).")


#the schema of the pick call, the recipe is an enum of the recipes that fit the step, all of them by default
def pickSchema(allowed=None):
    ids = recipes.recipeIds()
    if allowed:
        ids = list(allowed)
    return {"title": "ScenePick", "type": "object", "additionalProperties": False, "required": ["recipe"],
            "properties": {"recipe": {"enum": ids}}}


#the step as the model reads it, fenced as data
def stepText(moduleTitle, heading, stepTitle, picture, text):
    body = (f"Module: {moduleTitle}\nSection: {heading}\nStep: {stepTitle}\nThe picture should show: {picture}\n"
            f"What the step teaches:\n{text[:1200]}")
    return fence(body, "STEP")[0]


#the messages of the pick call
def pickMessages(moduleTitle, heading, stepTitle, picture, text, allowed=None):
    system = ("You choose the designed scene (recipe) that best shows one idea in a lesson. Each recipe is a tested "
              "animated picture; pick the one whose description fits what the picture should show. Prefer a specific "
              "recipe over key-point. Only the recipes that fit this step's content are listed (a numbers recipe "
              "needs those numbers in the step). The recipes:\n"
              + recipes.catalogueText(short=True, ids=allowed) + "\n" + untrustedRule)
    user = stepText(moduleTitle, heading, stepTitle, picture, text) + "\n\nPick the recipe."
    return [ChatMessage("system", system), ChatMessage("user", user)]


#the messages of the fill call, with the nearest filled example of the recipe as a style guide
def fillMessages(recipeId, moduleTitle, heading, stepTitle, picture, text):
    ex = recipes.nearestExamples(recipeId, f"{heading} {stepTitle} {picture} {text[:400]}", 1)
    example = ""
    if ex:
        example = ("\nA good filled example of this recipe from another lesson (adapt the style, not the content):\n"
                   + json.dumps(ex[0]["slots"], ensure_ascii=False)[:2500])
    system = ("You fill the slots of one designed scene for a lesson. The layout, pictures' places, animation and "
              "every calculation are fixed in code: you only choose what it says. Teach exactly what the step "
              "teaches, with its own example and numbers where it has them.\n"
              + recipes.recipeCard(recipeId) + "\n" + spokenRules + example + "\n" + untrustedRule)
    user = (stepText(moduleTitle, heading, stepTitle, picture, text)
            + f"\n\nRecipe: {recipeId}\nFill the scene.")
    return [ChatMessage("system", system), ChatMessage("user", user)]
