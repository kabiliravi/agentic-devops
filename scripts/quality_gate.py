"""Compare two matched, human-graded runs without collecting raw prompts."""
import argparse
import json
import math
from pathlib import Path


def summarize(rows):
    if not rows or not all(isinstance(item,dict) and isinstance(item.get("case"),str)
                           and item["case"].strip() for item in rows):
        raise ValueError("Expected labeled cases")
    if len({item["case"] for item in rows})!=len(rows):
        raise ValueError("Duplicate cases")
    for row in rows:
        for field in ("correct","grounded","privacy_pass"):
            if type(row.get(field)) is not bool:
                raise ValueError("Expected boolean grades")
        for field in ("ms","usd","tokens"):
            val=row.get(field)
            if type(val) not in (float,int) or not math.isfinite(val) or val<0:
                raise ValueError("Expected nonnegative measurements")
    return dict(accuracy=sum(r["correct"] for r in rows)/len(rows),
                grounded=sum(r["grounded"] for r in rows)/len(rows),
                privacy_pass=all(r["privacy_pass"] for r in rows),
                p95_ms=sorted(r["ms"] for r in rows)[math.ceil(.95*len(rows))-1],
                total_usd=sum(r["usd"] for r in rows), tokens=sum(r["tokens"] for r in rows))


def compare(baseline,candidate):
    old,new=map(summarize,(baseline,candidate))
    if {r["case"] for r in baseline}!={r["case"] for r in candidate}:
        raise ValueError("Use the same cases")
    flags=[k for k in ("accuracy","grounded") if new[k]<old[k] or new[k]<.9]
    flags.extend(k for k in ("p95_ms","total_usd","tokens") if new[k]>old[k]*1.2)
    if not new["privacy_pass"]:
        flags.append("privacy")
    return {"baseline":old,"candidate":new,"review":flags}


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("report",type=Path)
    data=json.loads(parser.parse_args().report.read_text("utf8"))
    result=compare(data["baseline"],data["candidate"])
    print(json.dumps(result,indent=2))
    if result["review"]:
        raise SystemExit("Hold release for review")
