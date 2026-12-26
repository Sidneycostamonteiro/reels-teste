#!/usr/bin/env python3
"""Posta UM Reel de teste por execucao (so para nao seguidores). Roda no GitHub Actions.
--simular mostra o que seria postado, sem falar com a Meta nem com o GitHub."""
import datetime as dt, json, os, subprocess, sys, time, urllib.error, urllib.parse, urllib.request

GRAPH = "https://graph.facebook.com/" + os.environ.get("GRAPH_VERSION", "v24.0")
REPO = os.environ.get("GITHUB_REPOSITORY", "")
HOJE = (dt.datetime.now(dt.timezone.utc) - dt.timedelta(hours=3)).date().isoformat()
MINIMO = 16   # avisa quando restarem menos que isto (2 dias de postagem)

def sh(*args, check=True, cwd=None):
    return subprocess.run(args, check=check, cwd=cwd, capture_output=True, text=True).stdout

def api(metodo, caminho, **campos):
    campos["access_token"] = os.environ["IG_TOKEN"]
    dados = urllib.parse.urlencode(campos)
    url = f"{GRAPH}/{caminho}" + ("?" + dados if metodo == "GET" else "")
    req = urllib.request.Request(url, data=None if metodo == "GET" else dados.encode(), method=metodo)
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        # nunca imprime a URL: ela leva o token
        raise RuntimeError(f"Meta {e.code}: {e.read().decode(errors='replace')[:500]}") from None

def avisar(titulo, texto):
    """Abre um aviso (issue) no repositorio, uma vez so enquanto estiver aberto."""
    abertos = json.loads(sh("gh", "issue", "list", "--state", "open", "--json", "title") or "[]")
    if all(a["title"] != titulo for a in abertos):
        sh("gh", "issue", "create", "--title", titulo, "--body", texto)

def escolher(fila):
    pend = [i for i in fila if i["status"] == "pendente" and i["data"] <= HOJE]
    if not pend:
        return None
    feitos = sorted((i for i in fila if i.get("postado_em")), key=lambda i: i["postado_em"])
    ultimo = feitos[-1]["video"] if feitos else None
    outros = [i for i in pend if i["video"] != ultimo]     # reveza os videos
    return (outros or pend)[0]

def salvar(fila, msg):
    json.dump(fila, open("fila.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    sh("git", "add", "fila.json")
    sh("git", "commit", "-m", msg)
    sh("git", "pull", "--rebase")
    sh("git", "push")

def apagar_video(nome):
    """Remove o .mp4 do branch videos sem deixar historico."""
    sh("git", "fetch", "--depth=1", "origin", "videos")
    sh("git", "worktree", "add", "--detach", "_v", "FETCH_HEAD")
    base = sh("git", "rev-parse", "FETCH_HEAD").strip()
    sh("git", "checkout", "--orphan", "novo", cwd="_v")
    sh("git", "rm", "-q", "--cached", "--ignore-unmatch", nome, cwd="_v")
    if os.path.exists(os.path.join("_v", nome)):
        os.remove(os.path.join("_v", nome))
    sh("git", "commit", "-q", "--allow-empty", "-m", "fila de videos", cwd="_v")
    sh("git", "push", f"--force-with-lease=videos:{base}", "origin", "HEAD:videos", cwd="_v")

def main():
    simular = "--simular" in sys.argv
    fila = json.load(open("fila.json", encoding="utf-8"))
    item = escolher(fila)
    pendentes = sum(i["status"] == "pendente" for i in fila)
    if simular:
        print("postaria:", item["arquivo"] if item else "nada", "| pendentes:", pendentes)
        return
    try:
        ig = api("GET", "me", fields="instagram_business_account")["instagram_business_account"]["id"]
    except Exception as e:
        avisar("Token do Instagram com problema", f"A postagem parou. Gere um token novo.\n\n{e}")
        raise
    if pendentes - bool(item) < MINIMO:
        avisar("Fila de Reels acabando", f"Restam {pendentes - bool(item)} videos pendentes. Envie mais.")
    if not item:
        return
    nome = item["arquivo"]
    sh("git", "fetch", "--depth=1", "origin", "videos")
    open(nome, "wb").write(subprocess.run(["git", "show", f"FETCH_HEAD:{nome}"], check=True, capture_output=True).stdout)
    sh("gh", "release", "create", "fila", "--title", "fila", "--notes", "videos aguardando postagem", check=False)
    sh("gh", "release", "upload", "fila", nome, "--clobber")
    try:
        cont = api("POST", f"{ig}/media", media_type="REELS", caption=item["legenda"], share_to_feed="false",
                   is_ai_generated="true",   # rotulo "Informacoes sobre IA" (pedido do Sid em 26/12)
                   video_url=f"https://github.com/{REPO}/releases/download/fila/{nome}",
                   trial_params=json.dumps({"graduation_strategy": "MANUAL"}))["id"]
        for _ in range(40):
            estado = api("GET", cont, fields="status_code,status")
            if estado["status_code"] == "FINISHED":
                break
            if estado["status_code"] in ("ERROR", "EXPIRED"):
                raise RuntimeError(f"processamento: {estado.get('status')}")
            time.sleep(15)
        else:
            raise RuntimeError("a Meta nao terminou de processar em 10 minutos")
        media = api("POST", f"{ig}/media_publish", creation_id=cont)["id"]
    except Exception as e:
        item["status"] = "erro"
        item["erro"] = str(e)[:300]
        salvar(fila, f"erro: {nome}")
        avisar("Erro ao postar um Reel de teste", f"{nome}\n\n{e}")
        raise
    item.update(status="postado", media_id=media, postado_em=dt.datetime.now(dt.timezone.utc).isoformat())
    salvar(fila, f"postado: {nome}")
    sh("gh", "release", "delete-asset", "fila", nome, "--yes", check=False)
    os.remove(nome)
    apagar_video(nome)

if __name__ == "__main__":
    main()
