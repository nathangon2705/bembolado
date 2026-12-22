"""Posta o proximo video da fila no Instagram (API oficial). Sem dependencias."""
import json, os, sys, time, urllib.error, urllib.parse, urllib.request
API = os.environ.get('IG_API', 'https://graph.instagram.com/v27.0')
CONTA = 'bem.bolado3d'
ESPERA = float(os.environ.get('ESPERA', '20'))
AQUI = os.path.dirname(os.path.abspath(__file__))
TOKEN = os.environ.get('IG_TOKEN', '').strip()
MIDIA = os.environ.get('MIDIA_URL', '').rstrip('/')
TESTE = os.environ.get('TESTE', '') == 'true'

def arq(n): return os.path.join(AQUI, n)
def ler(n):
    with open(arq(n), encoding='utf8') as f: return json.load(f)

def api(metodo, caminho, **p):
    corpo = urllib.parse.urlencode(p)
    url = f'{API}/{caminho}' + (f'?{corpo}' if metodo == 'GET' and corpo else '')
    r = urllib.request.Request(url, method=metodo, data=corpo.encode() if metodo == 'POST' else None, headers={'Authorization': f'Bearer {TOKEN}'})
    try:
        with urllib.request.urlopen(r, timeout=120) as x: return json.load(x)
    except urllib.error.HTTPError as e:
        sys.exit(f'O Instagram recusou ({e.code}): {e.read().decode(errors="replace")[:600]}')

def no_ar(url):
    try:
        with urllib.request.urlopen(urllib.request.Request(url, method='HEAD'), timeout=60) as x: ok = x.status == 200
    except Exception as e: sys.exit(f'O arquivo nao abriu na internet: {url} ({e})')
    if not ok: sys.exit(f'O arquivo nao abriu na internet: {url}')

def guardar(feitos):
    with open(arq('postados.json'), 'w', encoding='utf8') as f: json.dump(sorted(feitos), f)

def main():
    if not TOKEN: sys.exit('Falta o segredo IG_TOKEN.')
    fila, feitos = ler('fila.json'), set(ler('postados.json'))
    eu = api('GET', 'me', fields='user_id,username')
    if eu.get('username') != CONTA: sys.exit(f'A chave e de outra conta: {eu.get("username")}')
    # Se um post saiu mas o registro falhou, a legenda ja esta no perfil: nao repete.
    recentes = {(m.get('caption') or '').strip().split('\n')[0].strip() for m in api('GET', f'{eu["user_id"]}/media', fields='caption', limit=50).get('data', [])}
    prox = None
    for v in fila:
        if v['n'] in feitos: continue
        if v['legenda'].split('\n')[0].strip() in recentes:
            print(f'Video {v["n"]} ja esta no perfil, pulando.'); feitos.add(v['n']); continue
        prox = v; break
    if not TESTE: guardar(feitos)
    if not prox: print('Fila vazia: todos os videos ja foram postados.'); return
    video, capa = f'{MIDIA}/{prox["video"]}', f'{MIDIA}/{prox["capa"]}'
    no_ar(video); no_ar(capa)
    print(f'Proximo: Video {prox["n"]} - {prox["titulo"]}')
    if TESTE: print('TESTE OK: chave, conta e arquivos certos. Nada foi postado.'); return
    c = api('POST', f'{eu["user_id"]}/media', media_type='REELS', video_url=video, cover_url=capa, caption=prox['legenda'], share_to_feed='true')['id']
    for _ in range(45):
        s = api('GET', c, fields='status_code,status')
        if s['status_code'] == 'FINISHED': break
        if s['status_code'] in ('ERROR', 'EXPIRED'): sys.exit(f'O Instagram nao processou o video: {s}')
        time.sleep(ESPERA)
    else: sys.exit('O Instagram demorou demais. Tenta de novo no proximo horario.')
    m = api('POST', f'{eu["user_id"]}/media_publish', creation_id=c)
    feitos.add(prox['n']); guardar(feitos)
    print(f'POSTADO: Video {prox["n"]} (id {m["id"]}). Faltam {len([v for v in fila if v["n"] not in feitos])}.')

if __name__ == '__main__': main()
