"""Writes sample-offers.json. The offers are invented for testing, marked sample: true."""
import json, pathlib
F = [("jablka","Jablká","ovocie-zelenina"),("banany","Banány","ovocie-zelenina"),("zemiaky","Zemiaky","ovocie-zelenina"),
("kuracie-prsia","Kuracie prsia","maso-udeniny"),("sunka","Šunka","maso-udeniny"),("maslo","Maslo","mliecne-vajcia"),
("vajcia","Vajcia","mliecne-vajcia"),("mlieko","Mlieko","mliecne-vajcia"),("chlieb","Chlieb","pecivo"),("rozky","Rožky","pecivo"),
("muka","Múka","trvanlive"),("cukor","Cukor","trvanlive"),("mineralna-voda","Minerálna voda","napoje"),("kava","Káva","napoje"),("cokolada","Čokoláda","ostatne")]
G = [("ovocie-zelenina","Ovocie a zelenina"),("maso-udeniny","Mäso a údeniny"),("mliecne-vajcia","Mliečne výrobky a vajcia"),
("pecivo","Pečivo"),("trvanlive","Trvanlivé potraviny"),("napoje","Nápoje"),("ostatne","Ostatné")]
S = [("lidl","Lidl"),("kaufland","Kaufland"),("billa","Billa"),("coop","COOP Jednota"),("fresh","Fresh"),("tesco","Tesco"),("milk-agro","Milk-Agro")]
offers = []
def o(shop,name,food,price,size,up=None,per=None,brand=None,old=None,frm="2026-12-21",to="2026-12-31",card=False,coupon=False,mn=None,hist=None,calc=False,leaf=True,foods=None):
    fs = foods or [food]
    offers.append(dict(id=f"s{len(offers)+1:03}",shop=shop,name=name,brand=brand,size=size,foods=fs,group=dict((f[0],f[2]) for f in F)[fs[0]],
      price=price,originalPrice=old,discountPct=round((1-price/old)*100) if old else None,
      unitPrice={"price":up,"per":per} if up else None,unitPriceSource=("calculated" if calc else "source") if up else None,
      validFrom=frm,validTo=to,conditions=dict(card=card,coupon=coupon,minPieces=mn),history=hist,
      leafletUrl=f"https://kdejeakcia.sk/obchod/{shop}" if leaf else None,
      picture=None,source="kdejeakcia.sk",someStores=False,conditionsSure=True,about=None))
H=lambda d,p:{"direction":d,"previousPrice":p,"previousValidTo":"2026-12-06"}
o("lidl","Maslo","maslo",1.05,"250 g",4.2,"kg","Ukážka",1.39,hist=H("lower",1.29))
o("kaufland","Maslo 82 %","maslo",.89,"200 g",4.45,"kg",old=1.89,calc=True,to="2026-12-24")
o("billa","Tradičné maslo 82 %","maslo",1.59,"250 g",6.36,"kg",old=2.49,mn=2)
o("coop","Maslo tradičné","maslo",1.35,"250 g",5.4,"kg",hist=H("higher",1.19))
o("fresh","Maslo čerstvé","maslo",.99,"250 g",3.96,"kg",card=True)
o("lidl","Maslo výberové s veľmi dlhým názvom na skúšku zalomenia riadkov","maslo",2.19,None,leaf=False)
o("billa","Maslo na budúci týždeň","maslo",1.29,"250 g",5.16,"kg",frm="2026-12-28",to="2027-01-03")
o("coop","Maslo po platnosti","maslo",.79,"250 g",3.16,"kg",frm="2026-12-10",to="2026-12-20")
for i,(sh,p) in enumerate([("lidl",.99),("kaufland",1.09),("billa",1.19),("coop",1.29),("fresh",1.15)]):
    o(sh,"Jablká červené","jablka",p,"1 kg",p,"kg",old=1.69 if i%2 else None)
    o(sh,"Banány","banany",round(p+.1,2),"1 kg",round(p+.1,2),"kg")
    o(sh,"Zemiaky konzumné neskoré","zemiaky",round(p+1,2),"2 kg",round((p+1)/2,2),"kg",calc=True)
o("lidl","Kuracie prsia","kuracie-prsia",5.49,"1 kg",5.49,"kg",old=7.29)
o("kaufland","Kuracie prsné rezne","kuracie-prsia",5.99,"1 kg",5.99,"kg",card=True)
o("coop","Šunka výberová","sunka",1.49,"100 g",14.9,"kg",hist=H("same",1.49))
o("lidl","Vajcia M, podstielkový chov","vajcia",1.99,"10 ks",.2,"ks",calc=True)
o("billa","Vajcia L","vajcia",4.49,"30 ks",.15,"ks",calc=True,coupon=True)
o("lidl","Mlieko polotučné 1,5 %","mlieko",.79,"1 l",.79,"l",mn=6)
o("fresh","Mlieko plnotučné 3,5 %","mlieko",.95,"1 l",.95,"l")
o("coop","Chlieb pšenično-ražný","chlieb",1.79,"900 g",1.99,"kg")
o("kaufland","Rožok štandard","rozky",.09,"40 g",2.25,"kg",calc=True)
o("billa","Rožky, balenie","rozky",.79,"6 ks",.13,"ks",calc=True)
o("kaufland","Múka hladká T650","muka",.45,"1 kg",.45,"kg")
o("lidl","Cukor kryštálový","cukor",.79,"1 kg",.79,"kg",old=1.09,hist=H("lower",.95))
o("billa","Minerálna voda jemne perlivá","mineralna-voda",3.49,"6 × 1,5 l",.39,"l",calc=True)
o("coop","Káva mletá","kava",2.99,"250 g",11.96,"kg",old=4.49)
o("fresh","Mliečna čokoláda","cokolada",.99,"100 g",9.9,"kg")
out=dict(schemaVersion=1,sample=True,lastUpdate="2026-12-24T06:00:00Z",source=dict(name="kdejeakcia.sk",url="https://kdejeakcia.sk"),
 sources=[dict(name="kdejeakcia.sk",url="https://kdejeakcia.sk")],
 shops=[dict(id=a,name=b,offerCount=sum(x["shop"]==a for x in offers)) for a,b in S],groups=[dict(id=a,name=b) for a,b in G],
 foods=[dict(id=a,name=b,group=c) for a,b,c in F],offers=offers)
p=pathlib.Path(__file__).with_name("sample-offers.json");p.write_text(json.dumps(out,ensure_ascii=False,indent=1)+"\n",encoding="utf-8",newline="\n")
