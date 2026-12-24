#!/usr/bin/env python3
"""Le os numeros dos Reels (testes do robo e posts antigos) e grava numeros.json. Roda no GitHub Actions.
Visualizacoes exigem a permissao instagram_manage_insights; sem ela, grava so curtidas e comentarios."""
import datetime as dt, json
from post import api

METRICAS = "views,reach,saved,shares,ig_reels_avg_watch_time"
BASICO = "id,caption,timestamp,media_product_type,like_count,comments_count,permalink"
sem_permissao = []

def insights(mid):
    try:
        d = api("GET", f"{mid}/insights", metric=METRICAS)["data"]
    except RuntimeError as e:
        if "permission" in str(e).lower() or '"code":10' in str(e) or '"code":200' in str(e):
            sem_permissao.append(1)
        return {}
    r = {m["name"]: m["values"][0]["value"] for m in d}
    if "ig_reels_avg_watch_time" in r:
        r["assistido_s"] = round(r.pop("ig_reels_avg_watch_time") / 1000, 1)
    return r

def linha(m):
    return {"curtidas": m.get("like_count"), "comentarios": m.get("comments_count"), "link": m.get("permalink")}

def main():
    ig = api("GET", "me", fields="instagram_business_account")["instagram_business_account"]["id"]
    fila = json.load(open("fila.json", encoding="utf-8"))
    testes, ids = [], set()
    for i in fila:
        if not i.get("media_id"):
            continue
        ids.add(i["media_id"])
        try:
            m = api("GET", i["media_id"], fields=BASICO)
        except RuntimeError as e:
            print("sem dados de", i["arquivo"], str(e)[:200])
            m = {}
        testes.append({"id": i["media_id"], "tema": i["video"], "arquivo": i["arquivo"], "postado_em": i["postado_em"],
                       "titulo": i["legenda"].split("\n")[0], **linha(m), **insights(i["media_id"])})
    antigos = []
    for m in api("GET", f"{ig}/media", fields=BASICO, limit=100).get("data", []):
        if m["id"] in ids or m.get("media_product_type") != "REELS":
            continue
        antigos.append({"id": m["id"], "postado_em": m["timestamp"],
                        "titulo": (m.get("caption") or "").split("\n")[0][:90], **linha(m), **insights(m["id"])})
    try:
        limite = api("GET", f"{ig}/content_publishing_limit", fields="config,quota_usage")["data"][0]
    except (RuntimeError, KeyError, IndexError) as e:
        limite = {"erro": str(e)[:200]}
    print("limite:", json.dumps(limite))
    agora = dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")
    json.dump({"atualizado": agora, "ve_visualizacoes": not sem_permissao, "limite": limite, "testes": testes, "antigos": antigos},
              open("numeros.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"testes: {len(testes)} | antigos: {len(antigos)} | visualizacoes: {'nao' if sem_permissao else 'sim'}")

if __name__ == "__main__":
    main()
