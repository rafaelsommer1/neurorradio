"""Gera o MP3 de cada podcast com o Google Cloud Text-to-Speech.

Roda no GitHub Actions (.github/workflows/podcast.yml). Para cada sessão em
data/sessoes/*.json que tenha `podcast` e ainda não tenha áudio (ou cujo
roteiro mudou), sintetiza cada fala com a voz da apresentadora "a" ou "b",
junta tudo com ffmpeg, publica o MP3 como arquivo da release "audio" do
repositório e registra o endereço em data/audio.json.

Variáveis de ambiente:
  GOOGLE_TTS_API_KEY  (segredo do repositório; obrigatório)
  VOZ_A, VOZ_B        (opcional; nomes de voz do Google, ex.: pt-BR-Chirp3-HD-Kore)
  MAX_EPISODIOS       (opcional; padrão 10 por execução)
  MAX_CARACTERES_MES  (opcional; padrão 900000, abaixo da cota gratuita de 1 milhão das vozes Chirp 3 HD)
  GITHUB_REPOSITORY, GH_TOKEN (fornecidos pelo Actions)
"""
import base64
import hashlib
import json
import os
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
DADOS = RAIZ / "data"
TAG = "audio"
API = "https://texttospeech.googleapis.com/v1/text:synthesize?key="

VOZES = {
    "a": [os.environ.get("VOZ_A") or "pt-BR-Chirp3-HD-Kore", "pt-BR-Neural2-C", "pt-BR-Wavenet-C"],
    "b": [os.environ.get("VOZ_B") or "pt-BR-Chirp3-HD-Charon", "pt-BR-Neural2-B", "pt-BR-Wavenet-B"],
}
voz_ok = {}  # voz "a"/"b" -> nome que funcionou


def sintetizar(texto, voz, chave):
    tentativas = [voz_ok[voz]] if voz in voz_ok else VOZES[voz]
    ultimo_erro = None
    for nome in tentativas:
        corpo = json.dumps({
            "input": {"text": texto},
            "voice": {"languageCode": "pt-BR", "name": nome},
            "audioConfig": {"audioEncoding": "MP3", "sampleRateHertz": 24000},
        }).encode()
        for tentativa in range(4):
            req = urllib.request.Request(API + chave, data=corpo, headers={"Content-Type": "application/json"})
            try:
                with urllib.request.urlopen(req, timeout=120) as r:
                    voz_ok[voz] = nome
                    return base64.b64decode(json.load(r)["audioContent"])
            except urllib.error.HTTPError as e:
                msg = e.read().decode(errors="replace")[:300]
                ultimo_erro = f"{nome}: HTTP {e.code} {msg}"
                if e.code in (429, 500, 503):
                    time.sleep(5 * (tentativa + 1))
                    continue
                break  # voz inválida ou sem permissão: tenta a próxima
    raise RuntimeError(f"Falha ao sintetizar ({voz}): {ultimo_erro}")


def hash_falas(falas):
    return hashlib.sha256(json.dumps(falas, ensure_ascii=False, sort_keys=True).encode()).hexdigest()[:16]


def duracao(mp3):
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(mp3)],
                         capture_output=True, text=True).stdout.strip()
    try:
        return round(float(out))
    except ValueError:
        return None


def montar_mp3(falas, chave, destino):
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        silencio = tmp / "silencio.mp3"
        subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "anullsrc=r=24000:cl=mono", "-t", "0.45",
                        "-c:a", "libmp3lame", "-b:a", "48k", str(silencio)], check=True)
        lista = []
        for i, f in enumerate(falas):
            parte = tmp / f"f{i:03d}.mp3"
            parte.write_bytes(sintetizar(f["texto"], "b" if f.get("voz") == "b" else "a", chave))
            lista += [parte, silencio]
        (tmp / "lista.txt").write_text("".join(f"file '{p}'\n" for p in lista))
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", str(tmp / "lista.txt"),
                        "-ac", "1", "-ar", "24000", "-c:a", "libmp3lame", "-b:a", "48k", str(destino)], check=True)


def gh(*args, check=True):
    return subprocess.run(["gh", *args], check=check, capture_output=True, text=True)


def main():
    chave = os.environ.get("GOOGLE_TTS_API_KEY")
    if not chave:
        print("GOOGLE_TTS_API_KEY não configurada; nada a fazer.")
        return
    repo = os.environ["GITHUB_REPOSITORY"]
    maximo = int(os.environ.get("MAX_EPISODIOS") or 10)
    teto_mes = int(os.environ.get("MAX_CARACTERES_MES") or 900000)
    mes = time.strftime("%Y-%m", time.gmtime())
    mapa_p = DADOS / "audio.json"
    mapa = json.loads(mapa_p.read_text()) if mapa_p.exists() else {}

    if gh("release", "view", TAG, "-R", repo, check=False).returncode != 0:
        gh("release", "create", TAG, "-R", repo, "--title", "Áudios dos podcasts",
           "--notes", "Arquivos MP3 gerados automaticamente. Não apague.")

    feitos = 0
    pendentes = []
    for arq in sorted((DADOS / "sessoes").glob("*.json")):
        s = json.loads(arq.read_text())
        pod = s.get("podcast") or {}
        falas = [f for f in pod.get("falas", []) if f.get("texto")]
        if not falas:
            continue
        h = hash_falas(falas)
        if mapa.get(arq.stem, {}).get("hash") == h:
            continue
        pendentes.append((arq.stem, falas, h))

    uso = mapa.get("_uso", {})
    if uso.get("mes") != mes:
        uso = {"mes": mes, "caracteres": 0}
    print(f"{len(pendentes)} episódios pendentes; gerando até {maximo}. Uso em {mes}: {uso['caracteres']} de {teto_mes} caracteres.")
    for data, falas, h in pendentes[:maximo]:
        n_car = sum(len(f["texto"]) for f in falas)
        if uso["caracteres"] + n_car > teto_mes:
            print(f"Teto mensal atingido ({uso['caracteres']} caracteres); os demais episódios ficam para o próximo mês.")
            break
        with tempfile.TemporaryDirectory() as tmp:
            mp3 = Path(tmp) / f"{data}.mp3"
            print(f"→ {data}: {len(falas)} falas, {sum(len(f['texto']) for f in falas)} caracteres")
            montar_mp3(falas, chave, mp3)
            gh("release", "upload", TAG, str(mp3), "--clobber", "-R", repo)
            mapa[data] = {
                "url": f"https://github.com/{repo}/releases/download/{TAG}/{data}.mp3?h={h}",
                "dur": duracao(mp3),
                "hash": h,
                "vozes": [voz_ok.get("a"), voz_ok.get("b")],
            }
            uso["caracteres"] += n_car
            mapa["_uso"] = uso
            mapa_p.write_text(json.dumps(mapa, ensure_ascii=False, indent=1, sort_keys=True))
            feitos += 1
    print(f"Pronto: {feitos} episódios gerados.")


if __name__ == "__main__":
    try:
        main()
    except Exception as e:  # mostra o erro no log do Actions
        print(f"ERRO: {e}", file=sys.stderr)
        sys.exit(1)
