# SPDX-License-Identifier: GPL-3.0-only
"""Review public Jenkins build inputs without storing them in CLI defaults."""
import re
from datetime import date, datetime, time
from urllib.parse import urlencode
from controller import Problem

FIELDS = "parameterDefinitions[name,type,_class,choices,required,isRequired,multiSelect,multiSelectDelimiter,defaultParameterValue[value],format]"
TREE = "name,buildable,color,inQueue,property["+FIELDS+"],actions["+FIELDS+"]"
MISSING = object()
EXAMPLES = {"integer":"42", "number":"3.14", "date":"2026-12-29",
            "time":"14:30:00", "datetime":"2026-12-29T14:30:00",
            "timestamp":"2026-12-29T14:30:00Z"}
TYPES = {"string":"string","text":"text","boolean":"boolean","bool":"boolean",
         "choice":"choice","singlechoice":"choice","multichoice":"multi","multiselect":"multi",
         "multiplechoice":"multi","int":"integer","long":"integer","float":"number",
         "double":"number","decimal":"number","file":"file", **{k:k for k in EXAMPLES}}


def definitions(state):
    result = {}
    for group in ("property","actions"):
        for item in state.get(group) or []:
            if not isinstance(item,dict):
                continue
            if "parameterDefinitions" not in item and item.get("_class","").endswith("ParametersDefinitionProperty"):
                raise Problem("Jenkins omitted parameter metadata. Check job read access.")
            for field in item.get("parameterDefinitions") or []:
                name = field.get("name","")
                if not re.fullmatch(r"[\w. /-]+",name) or (name in result and field!=result[name]):
                    raise Problem("Invalid or conflicting Jenkins parameter definitions.")
                result[name]=field
    return list(result.values())


def field_type(field):
    name=field["name"]
    raw=(field.get("type") or field.get("_class","")).split(".")[-1].lower()
    raw=raw.removesuffix("parameterdefinition").removesuffix("parameter")
    if re.search(r"password|secret|credential|token|private.?key|api.?key",name+" "+raw,re.I):
        raise Problem("Sensitive parameter detected. Use Jenkins Build with Parameters directly.")
    kind=TYPES.get(raw)
    if field.get("multiSelect") is True and kind=="choice":
        kind="multi"
    if not kind:
        raise Problem(f"{name} needs a plugin-specific form. Use Jenkins Build with Parameters.")
    return kind


def validate(kind,value,field):
    if value=="" and not (field.get("required") or field.get("isRequired")) and kind in ("string","text"):
        return value
    if not value.strip():
        raise ValueError
    if kind=="integer" and not re.fullmatch(r"[+-]?\d+",value):
        raise ValueError
    if kind=="number" and not re.fullmatch(r"[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?",value):
        raise ValueError
    if kind=="boolean":
        return {"y":"true","yes":"true","true":"true","n":"false","no":"false","false":"false"}[value.lower()]
    if kind in ("choice","multi"):
        delimiter=field.get("multiSelectDelimiter") or ","
        selected=value.split(delimiter) if kind=="multi" else [value]
        if any(v not in field["choices"] for v in selected):
            raise ValueError
    if kind in ("date","time","datetime","timestamp"):
        pattern=field.get("format")
        if pattern:
            fmt=pattern.replace("'T'","T")
            for source,target in (("yyyy","%Y"),("MM","%m"),("dd","%d"),("HH","%H"),("mm","%M"),("ss","%S")):
                fmt=fmt.replace(source,target)
            datetime.strptime(value,fmt)
            return value
        if kind in ("datetime","timestamp") and not re.search(r"[T ]\d\d:",value):
            raise ValueError
        {"date":date,"time":time}.get(kind,datetime).fromisoformat(value)
    return value


def prepare(state,ask):
    rows=[]
    for field in definitions(state):
        kind=field_type(field)
        name=field["name"]
        choices=field.get("choices")
        if kind in ("choice","multi") and (not isinstance(choices,list) or not choices or
                not all(isinstance(v,str) and v.isprintable() for v in choices)):
            raise Problem(f"{name} has dynamic choices. Use the Jenkins form.")
        default=(field.get("defaultParameterValue") or {}).get("value")
        if isinstance(default,list) and kind=="multi":
            default=(field.get("multiSelectDelimiter") or ",").join(map(str,default))
        if default is None or kind=="file" or (default=="" and field.get("required") is not False and field.get("isRequired") is not False):
            default=MISSING
        else:
            try:
                default=validate(kind,str(default),field)
            except (ValueError,KeyError):
                default=MISSING
        rows.append((field,kind,default))
    if not rows:
        print("No declared parameters. Standard build.")
        return "build",b"","application/x-www-form-urlencoded"
    print("Public build values only. ! cancels. Enter keeps the displayed default. /empty clears an optional string.")
    for f,k,d in rows:
        print(f["name"],k,"|",repr(d) if d is not MISSING else "input needed")
    defaults=all(d is not MISSING for _,_,d in rows) and ask(
        "Use these defaults for this build? [y/N] > ").strip().lower() in ("y","yes")
    values=[]
    files=[]
    for field,kind,default in rows:
        name=field["name"]
        if defaults:
            values.append((name,default))
            continue
        if kind=="file":
            print("Choose a public file for",name)
            files.append(name)
            continue
        hint=kind
        if kind in EXAMPLES:
            hint+=(" format "+ascii(field["format"])) if field.get("format") else " e.g. "+EXAMPLES[kind]
        if kind=="boolean":
            hint+=" y/n"
        if kind in ("choice","multi"):
            for i,v in enumerate(field["choices"],1):
                print(i,v)
            hint+=" numbers e.g. 1,3" if kind=="multi" else " number"
        while True:
            if kind=="text":
                from text_editor import edit
                value=edit(name,"" if default is MISSING else default)
            else:
                suffix="" if default is MISSING else " ["+repr(default)+"]"
                value=ask(f"{name} ({hint}){suffix} > ")
            if value is None or value=="!":
                raise Problem("Cancelled before submission.")
            try:
                if value=="" and default is not MISSING and kind!="text":
                    value=default
                elif kind in ("choice","multi"):
                    indices=[int(x.strip()) for x in value.split(",")]
                    if (kind=="choice" and len(indices)!=1) or any(i<1 or i>len(field["choices"]) for i in indices):
                        raise ValueError
                    value=(field.get("multiSelectDelimiter") or ",").join(field["choices"][i-1] for i in dict.fromkeys(indices))
                elif value=="/empty" and kind in ("string","text"):
                    value=""
                elif value=="" and default is MISSING:
                    raise ValueError
                values.append((name,validate(kind,value,field)))
                break
            except (ValueError,KeyError):
                print("Invalid value. Enter",hint,"or ! to cancel.")
    print("Review public parameters",ascii(dict(values)))
    if files:
        from explorer import multipart
        body,mime=multipart(values,files)
        return "buildWithParameters",body,mime
    return "buildWithParameters",urlencode(values).encode(),"application/x-www-form-urlencoded"
