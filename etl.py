import requests
from bs4 import BeautifulSoup
import time
import random
import json

phones=[]

for page in range(1,6):
    if page==1:
        url="https://www.21vek.by/notebooks/"
    else:
        url=f"https://www.21vek.by/mobile/page:{page}/"

    headers={
        "User-Agent":"Mozilla/5.0 (Linux; Android 16; Pixel 10) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/158.0.0.0 Mobile Safari/537.36",
        "Accept-Language":"ru,en-US;q=0.9,en;q=0.8,tr;q=0.7",
        "Referer":"https://www.google.com/",
        "Connection":"keep-alive",
    }

    time.sleep(random.uniform(2, 4))
    response=requests.get(url,headers=headers)
    soup=BeautifulSoup(response.text, "html.parser")

    table=soup.find_all("div",{"itemprop": "itemListElement"})
    for item in table:
        veri_cek=item.find(attrs={"data-testid":"card-info"}).text.strip()
        fiyat=item.find(attrs={"itemprop": "price"}) 
        if fiyat:
            price = fiyat["content"]
        else:
            price = None
            
        print(veri_cek, price)
        phones.append({
            "model": veri_cek,
            "price": price
        })

with open("notebooks.json", "w", encoding="utf-8") as file:
    json.dump(phones, file, ensure_ascii=False, indent=4)

