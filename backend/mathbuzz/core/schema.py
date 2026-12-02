#checks data against json schema dicts, fills defaults and builds error texts
import copy

import jsonschema

#the json schema version every schema in the app uses
validatorClass = jsonschema.Draft202012Validator
#the longest error message kept, a bad value can be huge
maxMessage = 200
#keys that only help people and are left out of what the model sees
compactDrop = ("default", "$comment")


#turn one jsonschema error into a plain dict with a location list and a message
def errorItem(error):
    loc = []
    for part in error.absolute_path:
        loc.append(part)
    message = error.message
    if len(message) > maxMessage:
        message = message[:maxMessage] + "..."
    return {"loc": loc, "msg": message}


#sort key for errors so the same data always gives the same order
def errorOrder(item):
    parts = []
    for part in item["loc"]:
        parts.append(str(part))
    return ".".join(parts) + " " + item["msg"]


#check data against a schema, return the clean data and a list of errors
def validate(schema, data):
    validator = validatorClass(schema)
    errors = []
    for error in validator.iter_errors(data):
        errors.append(errorItem(error))
    if len(errors) > 0:
        errors.sort(key=errorOrder)
        return None, errors
    clean = cleanValue(schema, data)
    return clean, []


#true when data fits a schema
def isValid(schema, data):
    validator = validatorClass(schema)
    return validator.is_valid(data)


#copy a value keeping only declared properties and filling defaults
def cleanValue(schema, value):
    if not isinstance(schema, dict):
        return copy.deepcopy(value)
    #a value with choices is cleaned by the first choice it fits
    for key in ("anyOf", "oneOf"):
        if key in schema:
            for branch in schema[key]:
                if isValid(branch, value):
                    return cleanValue(branch, value)
    if isinstance(value, dict):
        return cleanObject(schema, value)
    if isinstance(value, list):
        return cleanList(schema, value)
    return copy.deepcopy(value)


#clean an object, extra keys are dropped unless the schema allows them
def cleanObject(schema, value):
    properties = schema.get("properties")
    if properties is None:
        return copy.deepcopy(value)
    clean = {}
    for name in properties:
        part = properties[name]
        if name in value:
            clean[name] = cleanValue(part, value[name])
        elif isinstance(part, dict) and "default" in part:
            clean[name] = copy.deepcopy(part["default"])
    extra = schema.get("additionalProperties", None)
    if extra is True or isinstance(extra, dict):
        for name in value:
            if name in properties:
                continue
            clean[name] = cleanValue(extra, value[name])
    return clean


#clean each item of a list
def cleanList(schema, value):
    itemSchema = schema.get("items")
    clean = []
    for item in value:
        clean.append(cleanValue(itemSchema, item))
    return clean


#one line per error, used for repair messages and logs
def errorText(errors, limit=6):
    parts = []
    for item in errors[:limit]:
        names = []
        for part in item["loc"]:
            names.append(str(part))
        where = ".".join(names)
        if where == "":
            parts.append(item["msg"])
        else:
            parts.append(f"{where}: {item['msg']}")
    return "; ".join(parts)


#copy a schema without defaults and without the titles of inner parts
def compact(schema):
    return compactNode(schema, True)


#the work of compact for one part of a schema
def compactNode(node, top):
    if isinstance(node, list):
        items = []
        for item in node:
            items.append(compactNode(item, False))
        return items
    if not isinstance(node, dict):
        return node
    out = {}
    for key in node:
        value = node[key]
        if key in compactDrop:
            continue
        if key == "title" and not top and isinstance(value, str):
            continue
        if key == "properties" and isinstance(value, dict):
            #a property may itself be called title so names are copied as they are
            props = {}
            for name in value:
                props[name] = compactNode(value[name], False)
            out[key] = props
        else:
            out[key] = compactNode(value, False)
    return out


#the constraint words of one schema node, like 2-5 items or one of a, b
def constraintText(node):
    parts = []
    if "minItems" in node or "maxItems" in node:
        low = node.get("minItems", 0)
        high = node.get("maxItems", "")
        parts.append(f"{low}-{high} items")
    if "minLength" in node:
        parts.append(f"at least {node['minLength']} characters")
    if "minimum" in node or "maximum" in node:
        parts.append(f"number {node.get('minimum', '')}..{node.get('maximum', '')}")
    if "enum" in node:
        values = []
        for v in node["enum"]:
            values.append(str(v))
        parts.append("one of " + "|".join(values))
    return parts


#the lines of the guide for one node and everything under it
def guideLines(node, path, lines, depth):
    if not isinstance(node, dict) or depth > 8:
        return
    if path:
        parts = constraintText(node)
        if "description" in node:
            parts.append(str(node["description"]))
        if parts:
            lines.append(f"{path}: " + "; ".join(parts))
    properties = node.get("properties")
    if isinstance(properties, dict):
        for name in properties:
            sub = name
            if path:
                sub = f"{path}.{name}"
            guideLines(properties[name], sub, lines, depth + 1)
    if "items" in node:
        guideLines(node["items"], path + "[]", lines, depth + 1)
    for key in ("anyOf", "oneOf"):
        if key in node:
            for branch in node[key]:
                guideLines(branch, path, lines, depth + 1)


#a short plain text field guide of a schema, one line per field with a description, choices or limits
def schemaGuide(schema):
    lines = []
    required = schema.get("required") or []
    if required:
        lines.append("Required keys: " + ", ".join(required))
    guideLines(schema, "", lines, 0)
    return "\n".join(lines)
