"""Rode UMA VEZ no seu computador para autorizar o acesso ao canal.

  pip install google-auth-oauthlib
  python ferramentas/autorizar_youtube.py caminho/para/client_secret.json

Ele abre o navegador; entre com a conta dona do canal e autorize.
No final imprime o YT_REFRESH_TOKEN para cadastrar como segredo no GitHub.
"""
import json
import sys

from google_auth_oauthlib.flow import InstalledAppFlow

ESCOPOS = ["https://www.googleapis.com/auth/youtube.upload", "https://www.googleapis.com/auth/youtube"]

arquivo = sys.argv[1] if len(sys.argv) > 1 else "client_secret.json"
flow = InstalledAppFlow.from_client_secrets_file(arquivo, ESCOPOS)
creds = flow.run_local_server(port=0, access_type="offline", prompt="consent")
dados = json.load(open(arquivo))
dados = dados.get("installed") or dados.get("web")
print("\nCadastre estes 3 segredos no GitHub (Settings > Secrets and variables > Actions):\n")
print("YT_CLIENT_ID     =", dados["client_id"])
print("YT_CLIENT_SECRET =", dados["client_secret"])
print("YT_REFRESH_TOKEN =", creds.refresh_token)
