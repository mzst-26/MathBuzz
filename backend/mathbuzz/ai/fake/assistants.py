#the demo mode reply for the assistant pick at blueprint time, the first candidate profile


#the first profile the schema offers, the rules already ranked them
def assistantPick(request):
    schema = request["schema"] or {}
    choices = schema.get("properties", {}).get("profile", {}).get("enum", ["general"])
    return {"profile": choices[0]}


responders = {"AssistantPick": assistantPick}
