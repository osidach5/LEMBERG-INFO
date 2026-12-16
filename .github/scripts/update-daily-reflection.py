#!/usr/bin/env python3
"""Create an original daily reflection from broad themes in Ukrainian news RSS feeds."""
import argparse, hashlib, json, re, sys, urllib.request, xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path
from zoneinfo import ZoneInfo

KYIV=ZoneInfo("Europe/Kyiv")
FEEDS=[
 ("Укрінформ","https://www.ukrinform.ua/rss/block-lastnews"),
 ("Суспільне","https://suspilne.media/rss/all.rss"),
 ("Українська правда","https://www.pravda.com.ua/rss/view_news/"),
 ("УНН","https://unn.ua/rss/news_uk.xml"),
]
THEMES=[
 ("людяність",["волонтер","допомог","підтрим","гуманітар","громад","діти","родин","лікар","медик","евакуац"]),
 ("безпека й відновлення",["віднов","енерг","світл","тепл","інфраструкт","рятуваль","пожеж","безпек","укрит","обстріл","атак","удар"]),
 ("дипломатія та співпраця",["переговор","дипломат","партнер","союзник","єс","нато","угод","саміт","допомог україні"]),
 ("економіка й праця",["економ","бізнес","підприєм","робот","експорт","бюджет","ціни","виробниц","аграр","фермер"]),
 ("освіта й наука",["освіт","університет","школ","наук","дослідж","технолог","інновац","студент"]),
 ("культура й пам’ять",["культур","музей","театр","кіно","книг","мистецтв","спадщин","пам’ят","історі","музик"]),
 ("спорт і досягнення",["спорт","збірн","чемпіон","олімп","перемог","рекорд","турнір"]),
]
QUOTES={
 "людяність":[
  "Сила країни вимірюється не лише великими рішеннями, а й турботою людей одне про одного.",
  "Навіть у складні дні людяність залишається вчинком, який підтримує майбутнє.",
  "Там, де люди допомагають одне одному, народжується витривалість цілої країни."
 ],
 "безпека й відновлення":[
  "Відновлення починається з уважності до людей, щоденної праці та віри в завтрашній день.",
  "Стійкість — це не відсутність труднощів, а здатність берегти одне одного й відбудовувати життя.",
  "Кожен крок до безпеки й відновлення має значення для спільного майбутнього."
 ],
 "дипломатія та співпраця":[
  "Партнерство стає міцним тоді, коли слова підтримки перетворюються на послідовні справи.",
  "Діалог і взаємна повага допомагають шукати рішення навіть у непрості часи.",
  "Спільні зусилля багатьох людей і країн можуть відкривати шлях до надії."
 ],
 "економіка й праця":[
  "Щоденна сумлінна праця створює опору для родин, громад і майбутнього країни.",
  "Розвиток починається з відповідальності, майстерності та поваги до праці кожної людини.",
  "Маленькі корисні справи сьогодні стають міцним підґрунтям для завтра."
 ],
 "освіта й наука":[
  "Знання допомагають бачити можливості там, де виклики здаються надто великими.",
  "Кожне нове відкриття нагадує: майбутнє творять допитливість, навчання й наполегливість.",
  "Освіта дає не готові відповіді на все, а сили шукати мудрі рішення."
 ],
 "культура й пам’ять":[
  "Пам’ять і культура зберігають те, що об’єднує покоління та допомагає знати своє коріння.",
  "Коли ми бережемо мову, традиції й культурну спадщину, ми дбаємо про майбутнє.",
  "Культура нагадує: наша спільна історія складається з голосів і доль багатьох людей."
 ],
 "спорт і досягнення":[
  "Досягнення народжуються з наполегливості, взаємної підтримки й поваги до команди.",
  "Кожен чесний крок уперед — це привід цінувати зусилля, а не лише результат.",
  "Успіх надихає, коли за ним стоять праця, дисципліна та підтримка одне одного."
 ],
 "надія й стійкість":[
  "Навіть коли новин багато й вони різні, важливо залишати місце для добрих справ і надії.",
  "Не все залежить від нас, але щодня ми можемо обирати уважність, доброту й відповідальність.",
  "Майбутнє складається з рішень сьогодні: підтримати, навчитися, подбати, не зупинятися."
 ]
}
def text_of(node):
 return " ".join((x.text or "") for x in node.iter() if x.tag.split("}")[-1] in ("title","description","summary"))
def get_items(url, day):
 req=urllib.request.Request(url,headers={"User-Agent":"LEMBERG-INFO daily reflection/1.0"})
 with urllib.request.urlopen(req,timeout=18) as r: raw=r.read()
 root=ET.fromstring(raw); found=[]
 for item in root.iter():
  if item.tag.split("}")[-1] not in ("item","entry"): continue
  title=" ".join((x.text or "") for x in item if x.tag.split("}")[-1]=="title").strip()
  if not title: continue
  date_text=""
  for x in item:
   if x.tag.split("}")[-1] in ("pubDate","published","updated","date"):
    date_text=x.text or ""; break
  try:
   dt=parsedate_to_datetime(date_text) if "," in date_text else datetime.fromisoformat(date_text.replace("Z","+00:00"))
   if dt.tzinfo is None: dt=dt.replace(tzinfo=timezone.utc)
   if dt.astimezone(KYIV).date()!=day: continue
  except Exception:
   continue
  found.append(title)
 return found
def main():
 p=argparse.ArgumentParser(); p.add_argument("--output",required=True); p.add_argument("--force",action="store_true"); a=p.parse_args()
 now=datetime.now(KYIV)
 # GitHub Actions may start scheduled jobs later than their nominal cron time.
 # Always publish the previous completed Kyiv calendar day; do not skip based on hour.
 day=now.date()-timedelta(days=1)
 titles=[]; used=[]
 for name,url in FEEDS:
  try:
   rows=get_items(url,day)
   if rows: titles.extend(rows); used.append(name)
  except Exception as e: print("Feed unavailable:",name,str(e)[:160])
 counts=[]
 for theme,words in THEMES:
  n=sum(1 for title in titles if any(w in title.lower() for w in words))
  if n: counts.append((n,theme))
 if counts:
  top=max(n for n,_ in counts)
  candidates=[theme for n,theme in counts if n==top]
  theme=sorted(candidates)[int(hashlib.sha256(day.isoformat().encode()).hexdigest()[:8],16)%len(candidates)]
 else: theme="надія й стійкість"
 options=QUOTES[theme]
 choice=int(hashlib.sha256((day.isoformat()+"|"+theme).encode()).hexdigest()[:8],16)%len(options)
 previous=None
 try:
  previous=json.loads(Path("docs/daily-reflection.json").read_text(encoding="utf-8")).get("quote")
 except Exception: pass
 quote=options[choice]
 if len(options)>1 and quote==previous:
  quote=options[(choice+1)%len(options)]
 result={"date":day.strftime("%Y-%m-%d"),"date_uk":day.strftime("%d.%m.%Y"),"quote":quote,"theme":theme,
         "news_items_checked":len(titles),"sources":used,"generated_at":now.isoformat(),
         "note":"Авторська думка за загальними темами заголовків українських новин; не є дослівною цитатою чи повним оглядом усіх подій."}
 out=Path(a.output); out.parent.mkdir(parents=True,exist_ok=True)
 out.write_text(json.dumps(result,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
 print(json.dumps(result,ensure_ascii=False))
if __name__=="__main__":
 try: main()
 except Exception as e: print("ERROR:",e,file=sys.stderr); raise
