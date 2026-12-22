"""Posta o proximo video da fila no Instagram (API oficial). Sem dependencias."""
import datetime as dt, json, os, sys, time, urllib.error, urllib.parse, urllib.request
CONTA = 'bem.bolado3d'
ESPERA = float(os.environ.get('ESPERA', '20'))
AQUI = os.path.dirname(os.path.abspath(__file__))
TOKEN = os.environ.get('IG_TOKEN', '').strip()
# Chave "IG..." = login do Instagram; as outras = login unificado da Meta (host diferente)
DIRETO = TOKEN.startswith('IG')
API = os.environ.get('IG_API') or f'https://graph.{"instagram" if DIRETO else "facebook"}.com/v27.0'
MIDIA = os.environ.get('MIDIA_URL', '').rstrip('/')
TESTE = os.environ.get('TESTE', '') == 'true'
AGENDADO = os.environ.get('EVENTO', '') == 'schedule'
HORARIOS, TOLERANCIA = (9, 13, 19), dt.timedelta(hours=3)   # Brasilia
BRT = dt.timezone(dt.timedelta(hours=-3))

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

def conta():
    if DIRETO:
        eu = api('GET', 'me', fields='user_id,username')
        contas = [{'id': eu.get('user_id'), 'username': eu.get('username')}]
    else: contas = api('GET', 'me/assigned_instagram_accounts', fields='id,username').get('data', [])
    for c in contas:
        if c.get('username') == CONTA: return c['id']
    sys.exit(f'A chave nao da acesso a @{CONTA}. Contas da chave: {[c.get("username") for c in contas]}')

def no_ar(url):
    try:
        with urllib.request.urlopen(urllib.request.Request(url, method='HEAD'), timeout=60) as x: ok = x.status == 200
    except Exception as e: sys.exit(f'O arquivo nao abriu na internet: {url} ({e})')
    if not ok: sys.exit(f'O arquivo nao abriu na internet: {url}')

def guardar(feitos):
    with open(arq('postados.json'), 'w', encoding='utf8') as f: json.dump(sorted(feitos), f)

def deve_postar(agora, posts):
    """O GitHub atrasa ou pula horarios: ha varias tentativas, e so a primeira de cada horario posta."""
    agora = agora.astimezone(BRT)
    for h in HORARIOS:
        inicio = agora.replace(hour=h, minute=0, second=0, microsecond=0)
        if inicio <= agora < inicio + TOLERANCIA: return not any(p >= inicio for p in posts)
    return False

def main():
    if not TOKEN: sys.exit('Falta o segredo IG_TOKEN.')
    fila, feitos = ler('fila.json'), set(ler('postados.json'))
    ig = conta()
    # Se um post saiu mas o registro falhou, a legenda ja esta no perfil: nao repete.
    linha = lambda t: (t or '').strip().split('\n')[0].strip()
    perfil = api('GET', f'{ig}/media', fields='caption,timestamp', limit=50).get('data', [])
    recentes = {linha(m.get('caption')) for m in perfil}
    if AGENDADO:
        nossas = {linha(v['legenda']) for v in fila}
        posts = [dt.datetime.strptime(m['timestamp'], '%Y-%m-%dT%H:%M:%S%z') for m in perfil if linha(m.get('caption')) in nossas]
        if not deve_postar(dt.datetime.now(dt.timezone.utc), posts):
            print('Este horario ja teve post (ou nao e hora de postar). Nada a fazer.'); return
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
    c = api('POST', f'{ig}/media', media_type='REELS', video_url=video, cover_url=capa, caption=prox['legenda'], share_to_feed='true')['id']
    for _ in range(45):
        s = api('GET', c, fields='status_code,status')
        if s['status_code'] == 'FINISHED': break
        if s['status_code'] in ('ERROR', 'EXPIRED'): sys.exit(f'O Instagram nao processou o video: {s}')
        time.sleep(ESPERA)
    else: sys.exit('O Instagram demorou demais. Tenta de novo no proximo horario.')
    m = api('POST', f'{ig}/media_publish', creation_id=c)
    feitos.add(prox['n']); guardar(feitos)
    print(f'POSTADO: Video {prox["n"]} (id {m["id"]}). Faltam {len([v for v in fila if v["n"] not in feitos])}.')

if __name__ == '__main__': main()
