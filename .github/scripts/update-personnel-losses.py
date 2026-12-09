#!/usr/bin/env python3
"""Fetch all aggregate loss categories from the Ukrainian Ministry of Defence daily report."""
import argparse, calendar, html, json, re, sys
from datetime import datetime, timedelta, timezone
from html.parser import HTMLParser
from pathlib import Path
from urllib.request import Request, urlopen

BASE = "https://mod.gov.ua/en/news/total-russian-combat-losses-in-ukraine-as-of-"
SOURCE = "Міністерство оборони України (дані Генерального штабу ЗСУ)"
PATTERNS = {
 "personnel": r"Personnel\s*:\s*approximately\s*([0-9][0-9\s,]*)\s*\(\+\s*([0-9][0-9\s,]*)\)",
 "tanks": r"tanks\s*[‒–-]\s*([0-9][0-9\s,]*)(?:\s*\(\+\s*([0-9][0-9\s,]*)\))?",
 "bbms": r"armored fighting vehicles\s*[‒–-]\s*([0-9][0-9\s,]*)(?:\s*\(\+\s*([0-9][0-9\s,]*)\))?",
 "special_equipment": r"special equipment\s*[‒–-]\s*([0-9][0-9\s,]*)(?:\s*\(\+\s*([0-9][0-9\s,]*)\))?",
 "vehicles": r"vehicles and fuel tanks\s*[‒–-]\s*([0-9][0-9\s,]*)(?:\s*\(\+\s*([0-9][0-9\s,]*)\))?",
 "ground_robots": r"unmanned ground vehicles\s*[‒–-]\s*([0-9][0-9\s,]*)(?:\s*\(\+\s*([0-9][0-9\s,]*)\))?",
 "artillery": r"artillery systems\s*[‒–-]\s*([0-9][0-9\s,]*)(?:\s*\(\+\s*([0-9][0-9\s,]*)\))?",
 "mlrs": r"MLRS\s*[‒–-]\s*([0-9][0-9\s,]*)(?:\s*\(\+\s*([0-9][0-9\s,]*)\))?",
 "air_defense": r"air defense assets\s*[‒–-]\s*([0-9][0-9\s,]*)(?:\s*\(\+\s*([0-9][0-9\s,]*)\))?",
 "aircraft": r"aircraft\s*[‒–-]\s*([0-9][0-9\s,]*)(?:\s*\(\+\s*([0-9][0-9\s,]*)\))?",
 "helicopters": r"helicopters\s*[‒–-]\s*([0-9][0-9\s,]*)(?:\s*\(\+\s*([0-9][0-9\s,]*)\))?",
 "drones": r"UAVs \(operational-tactical level\)\s*[‒–-]\s*([0-9][0-9\s,]*)(?:\s*\(\+\s*([0-9][0-9\s,]*)\))?",
 "cruise_missiles": r"cruise missiles\s*[‒–-]\s*([0-9][0-9\s,]*)(?:\s*\(\+\s*([0-9][0-9\s,]*)\))?",
 "ships": r"warships and boats\s*[‒–-]\s*([0-9][0-9\s,]*)(?:\s*\(\+\s*([0-9][0-9\s,]*)\))?",
 "submarines": r"submarines\s*[‒–-]\s*([0-9][0-9\s,]*)(?:\s*\(\+\s*([0-9][0-9\s,]*)\))?",
}
class Extract(HTMLParser):
 def __init__(self): super().__init__(); self.parts=[]; self.skip=0
 def handle_starttag(self,t,a):
  if t in ("script","style","noscript"): self.skip+=1
 def handle_endtag(self,t):
  if t in ("script","style","noscript") and self.skip: self.skip-=1
 def handle_data(self,d):
  if not self.skip: self.parts.append(d)
def fetch(url):
 req=Request(url,headers={"User-Agent":"Mozilla/5.0 (compatible; LEMBERG-INFO/1.0)","Accept-Language":"en-US,en;q=0.9"})
 with urlopen(req,timeout=35) as r:
  x=Extract(); x.feed(r.read().decode("utf-8","replace"))
  return re.sub(r"\s+"," ",html.unescape(" ".join(x.parts))).strip()
def main():
 ap=argparse.ArgumentParser(); ap.add_argument("--output",required=True); args=ap.parse_args()
 today=datetime.now(timezone.utc).date(); text=None; date=None; url=None; last=None
 for offset in range(3):
  d=today-timedelta(days=offset); slug=f"{calendar.month_name[d.month].lower()}-{d.day}-{d.year}"; candidate=BASE+slug
  try:
   body=fetch(candidate)
   if "Total russian combat losses in Ukraine" not in body: continue
   parsed={}
   for key,pattern in PATTERNS.items():
    m=re.search(pattern,body,re.I)
    if not m: raise RuntimeError("Missing field in MoD report: "+key)
    total=int(re.sub(r"\D","",m.group(1))); delta=int(re.sub(r"\D","",m.group(2))) if m.group(2) else 0
    if total<0 or delta<0: raise RuntimeError("Invalid value: "+key)
    parsed[key]={"total":total,"delta":delta}
   text=body; date=d; url=candidate; break
  except Exception as e: last=e
 if text is None: raise RuntimeError("No complete current MoD report found: "+str(last or "page not published"))
 out=Path(args.output); prev={}
 if out.exists():
  try: prev=json.loads(out.read_text(encoding="utf-8"))
  except Exception: pass
 stamp=date.strftime("%d.%m.%Y")
 history=[x for x in prev.get("history",[]) if isinstance(x,dict) and x.get("date")!=stamp]
 history.append({"date":stamp,"personnel_total":parsed["personnel"]["total"],"daily_change":parsed["personnel"]["delta"],"categories":parsed})
 result={"date":stamp,"personnel_total":parsed["personnel"]["total"],"daily_change":parsed["personnel"]["delta"],"categories":parsed,"source":SOURCE,"source_url":url,"history":history[-365:]}
 out.parent.mkdir(parents=True,exist_ok=True); out.write_text(json.dumps(result,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
 print("Published all "+str(len(parsed))+" aggregate categories for "+stamp)
if __name__=="__main__":
 try: main()
 except Exception as e: print("ERROR: "+str(e),file=sys.stderr); raise
