#!/usr/bin/env python3
"""Baixa midias dos posts do proprio perfil (atalhos em CODIGOS) para a pasta midias/."""
import os, urllib.request
from post import api

CODIGOS = os.environ["CODIGOS"].split()
CAMPOS = "id,permalink,media_type,media_url,children{media_type,media_url}"

ig = api("GET", "me", fields="instagram_business_account")["instagram_business_account"]["id"]
r = api("GET", f"{ig}/media", fields=CAMPOS, limit=100)
os.makedirs("midias", exist_ok=True)
achados = 0
for m in r.get("data", []):
    cod = m["permalink"].rstrip("/").split("/")[-1]
    fotos = [c for c in m.get("children", {}).get("data", [])] or [m]
    if cod not in CODIGOS and m["media_type"] == "VIDEO":
        continue
    for n, c in enumerate(fotos[:4]):
        if not c.get("media_url") or (c["media_type"] == "VIDEO" and cod not in CODIGOS):
            continue
        ext = "mp4" if c["media_type"] == "VIDEO" else "jpg"
        urllib.request.urlretrieve(c["media_url"], f"midias/{cod}-{n}.{ext}")
        achados += 1
    if achados > 45:
        break
print("midias:", achados)
