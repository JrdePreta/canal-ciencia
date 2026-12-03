"""Envio para o YouTube via YouTube Data API v3 (agendado com publishAt)."""
import datetime as dt
import random
import time
from zoneinfo import ZoneInfo

import httplib2

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError
from googleapiclient.http import MediaFileUpload

ESCOPOS = ["https://www.googleapis.com/auth/youtube.upload", "https://www.googleapis.com/auth/youtube"]


def servico(client_id, client_secret, refresh_token):
    creds = Credentials(None, refresh_token=refresh_token, token_uri="https://oauth2.googleapis.com/token",
                        client_id=client_id, client_secret=client_secret, scopes=ESCOPOS)
    creds.refresh(Request())
    return build("youtube", "v3", credentials=creds, cache_discovery=False)


def horario_publicacao(hhmm, fuso, agora=None, margem_min=20, dia_minimo=None):
    """Converte 'HH:MM' local para ISO UTC. Se o horário já passou, ou se o dia já tem
    vídeos agendados (dia_minimo), joga para o próximo dia livre."""
    tz = ZoneInfo(fuso)
    agora = agora or dt.datetime.now(tz)
    h, m = map(int, hhmm.split(":"))
    alvo = agora.replace(hour=h, minute=m, second=0, microsecond=0)
    if alvo < agora + dt.timedelta(minutes=margem_min):
        alvo += dt.timedelta(days=1)
    if dia_minimo and alvo.date() < dia_minimo:
        alvo = alvo.replace(year=dia_minimo.year, month=dia_minimo.month, day=dia_minimo.day)
    return alvo.astimezone(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000Z")


def _limpa(t):
    return t.replace("<", "").replace(">", "")


def enviar(yt, arquivo, titulo, descricao, tags, publish_at, categoria="28", thumb=None, idioma_audio="en"):
    corpo = {
        "snippet": {
            "title": _limpa(titulo)[:100],
            "description": _limpa(descricao)[:4900],
            "tags": [t[:30] for t in tags][:15],
            "categoryId": categoria,
            "defaultLanguage": "pt-BR",
            "defaultAudioLanguage": idioma_audio,
        },
        "status": {
            "privacyStatus": "private",
            "publishAt": publish_at,
            "selfDeclaredMadeForKids": False,
            "containsSyntheticMedia": False,
        },
    }
    req = yt.videos().insert(part="snippet,status", body=corpo,
                             media_body=MediaFileUpload(arquivo, chunksize=8 * 1024 * 1024, resumable=True))
    resp, tentativa = None, 0
    while resp is None:
        try:
            _, resp = req.next_chunk(num_retries=3)
        except HttpError as e:
            if e.resp.status in (500, 502, 503, 504) and tentativa < 6:
                tentativa += 1
                time.sleep(2 ** tentativa + random.random())
                continue
            raise
        except (OSError, ConnectionError, httplib2.HttpLib2Error) as e:  # conexão caiu: tenta de novo
            if tentativa < 6:
                tentativa += 1
                print(f"[youtube] conexão interrompida ({e}); tentando de novo...", flush=True)
                time.sleep(2 ** tentativa + random.random())
                continue
            raise
    vid = resp["id"]
    print(f"[youtube] enviado {vid} — publica em {publish_at}")
    if thumb:
        try:
            yt.thumbnails().set(videoId=vid, media_body=MediaFileUpload(thumb)).execute()
        except HttpError as e:
            print(f"[youtube] thumbnail não aplicada (o canal precisa estar verificado por telefone): {e}")
    return vid
