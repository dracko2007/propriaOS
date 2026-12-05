import hashlib, json, os, shutil, subprocess, sys, urllib.request
ST = '/opt/propria/dados/.sistema/tmp-ota/ota-ui-status.txt'
DADOS = '/opt/propria/dados'
SIS = DADOS + '/.sistema'
TMP = SIS + '/tmp-ota'
PEND = SIS + '/pendentes'
def st(m):
  open(ST, 'w').write(m + '\n')
def baixar(repo, arq, dst):
  if repo.startswith('/'): shutil.copyfile(repo.rstrip('/') + '/' + arq, dst)
  elif repo.startswith('file://'): shutil.copyfile(repo[7:].rstrip('/') + '/' + arq, dst)
  else: urllib.request.urlretrieve(repo.rstrip('/') + '/' + arq, dst)
def sha(p):
  h=hashlib.sha256()
  with open(p,'rb') as f:
    for b in iter(lambda:f.read(65536),b''): h.update(b)
  return h.hexdigest()
try:
  modo, repo = sys.argv[1], sys.argv[2]
  os.makedirs(TMP, exist_ok=True)
  st('RUN:Baixando manifesto e assinatura...')
  baixar(repo, 'manifesto.json', TMP+'/manifesto.json')
  baixar(repo, 'manifesto.json.sig', TMP+'/manifesto.json.sig')
  v = subprocess.run(['openssl','pkeyutl','-verify','-pubin','-inkey','/opt/propria/sistema/chave-publica.pem','-rawin','-in',TMP+'/manifesto.json','-sigfile',TMP+'/manifesto.json.sig'], capture_output=True, text=True)
  if 'Verified Successfully' not in (v.stdout + v.stderr): raise RuntimeError('Assinatura Ed25519 INVALIDA')
  man = json.load(open(TMP+'/manifesto.json'))
  if modo == 'verificar':
    st('OK_VER:Manifesto v'+str(man.get('versao'))+' verificado (Ed25519 OK).'); sys.exit(0)
  plano = {'versao': man.get('versao'), 'componentes': {}}
  for nome, info in man.get('componentes', {}).items():
    p_d = SIS+'/componentes/'+nome+'/versao.txt'
    p_i = '/opt/propria/componentes/'+nome+'/versao.txt'
    cur = open(p_d).read().strip() if os.path.exists(p_d) else (open(p_i).read().strip() if os.path.exists(p_i) else '')
    if info['versao'] != cur:
      st('RUN:Baixando '+nome+' '+info['versao']+'...')
      dst = TMP + '/' + info['arquivo']
      baixar(repo, info['arquivo'], dst)
      if sha(dst) != info['sha256']: raise RuntimeError('SHA-256 invalido para '+info['arquivo'])
      plano['componentes'][nome] = {'arquivo': info['arquivo'], 'versao': info['versao']}
  if not plano['componentes']:
    st('OK_PREP:Todos os componentes ja estao atualizados.'); sys.exit(0)
  if os.path.exists(PEND): shutil.rmtree(PEND)
  os.makedirs(PEND, exist_ok=True)
  for nome, info in plano['componentes'].items():
    shutil.copyfile(TMP+'/'+info['arquivo'], PEND+'/'+info['arquivo'])
  json.dump(plano, open(PEND+'/pendentes.json', 'w'))
  os.makedirs(SIS+'/manifestos', exist_ok=True)
  shutil.copyfile(TMP+'/manifesto.json', SIS+'/manifestos/'+str(man['versao'])+'.json')
  open(SIS+'/manifestos/indice.txt', 'a').write(str(man['versao'])+'.json='+sha(TMP+'/manifesto.json')+'\n')
  st('OK_PREP:Pronto! '+str(len(plano['componentes']))+' componente(s) preparados p/ o proximo boot.')
except Exception as e:
  st('ERR:' + str(e))
