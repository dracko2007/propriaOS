# teste_aplicar.py - prova executavel do aplicar.py (build140, Frente B)
# Importa o aplicar.py real do staging com raizes temporarias e
# pacotes tar.gz de mentira:
#  (a) queda no meio do laco + reexecucao: o backup da versao boa
#      NAO e sobrescrito; aplicados.txt impede backup duplicado;
#      o rollback restaura a versao boa.
#  (b) sha256 do pacote divergente do manifesto ancorado:
#      recusado, nada extraido/aplicado.
#  (c) versao.txt extraida divergente da declarada no plano:
#      pacote recusado, arvore ativa intocada.
import hashlib, io, json, os, shutil, sys, tarfile, tempfile

BASE = os.path.dirname(os.path.abspath(__file__))
FONTE_OTA = os.path.join(BASE, "..", "..", "comp-servicos", "opt",
                         "propria", "sistema", "ota")
OTA_COMUM = os.path.join(BASE, "..", "..", "..", "overlay", "opt",
                         "propria", "sistema", "ota", "ota_comum.py")
falhas = []


def check(nome, cond):
    print(("PASS " if cond else "FAIL ") + nome)
    if not cond:
        falhas.append(nome)


def sha_bytes(b):
    return hashlib.sha256(b).hexdigest()


def fazer_pacote(caminho, versao, conteudo):
    with tarfile.open(caminho, "w:gz") as t:
        for nome, dados in (("versao.txt", versao + "\n"),
                            ("conteudo.txt", conteudo)):
            b = dados.encode()
            info = tarfile.TarInfo(nome)
            info.size = len(b)
            t.addfile(info, io.BytesIO(b))


def montar_cenario(comps_plano, pacotes, versao_plano="2"):
    """comps_plano: {nome: versao}; pacotes: {nome: (versao_no_pacote,
    conteudo, sha_forcado_ou_None)}. Devolve (raiz, mod_aplicar)."""
    raiz = tempfile.mkdtemp(prefix="prova-ota-")
    moddir = os.path.join(raiz, "mod")
    os.makedirs(moddir)
    shutil.copy(os.path.join(FONTE_OTA, "aplicar.py"), moddir)
    shutil.copy(OTA_COMUM, moddir)
    dados = os.path.join(raiz, "dados")
    sis = os.path.join(dados, ".sistema")
    for sub in ("componentes", "anteriores", "pendentes", "manifestos"):
        os.makedirs(os.path.join(sis, sub))
    # versoes boas ativas
    for nome in comps_plano:
        d = os.path.join(sis, "componentes", nome)
        os.makedirs(d)
        with open(os.path.join(d, "versao.txt"), "w") as f:
            f.write("1.0\n")
        with open(os.path.join(d, "conteudo.txt"), "w") as f:
            f.write("bom-" + nome)
    # pacotes pendentes + plano
    man_comps = {}
    plano_comps = {}
    for nome, versao in comps_plano.items():
        v_pac, conteudo, sha_forcado = pacotes[nome]
        arq = nome + ".tar.gz"
        caminho = os.path.join(sis, "pendentes", arq)
        fazer_pacote(caminho, v_pac, conteudo)
        with open(caminho, "rb") as f:
            sha_real = sha_bytes(f.read())
        man_comps[nome] = {"arquivo": arq, "versao": versao,
                           "sha256": sha_forcado or sha_real}
        plano_comps[nome] = {"arquivo": arq, "versao": versao}
    plano = {"versao": float(versao_plano), "componentes": plano_comps}
    with open(os.path.join(sis, "pendentes", "pendentes.json"), "w") as f:
        json.dump(plano, f)
    # manifesto ancorado + indice (formato real: "N.json=<sha do json>")
    man = {"versao": float(versao_plano), "componentes": man_comps}
    man_bytes = json.dumps(man, sort_keys=True).encode()
    nome_man = ("%g" % float(versao_plano)) + ".json"
    with open(os.path.join(sis, "manifestos", nome_man), "wb") as f:
        f.write(man_bytes)
    with open(os.path.join(sis, "manifestos", "indice.txt"), "w") as f:
        f.write(nome_man + "=" + sha_bytes(man_bytes) + "\n")
    # importar o aplicador com as raizes apontadas para o cenario
    for m in ("aplicar", "ota_comum"):
        sys.modules.pop(m, None)
    sys.path.insert(0, moddir)
    try:
        import ota_comum
        import aplicar
    finally:
        sys.path.remove(moddir)
    ota_comum.DADOS = dados
    ota_comum.SIS = sis
    ota_comum.COMPONENTES = os.path.join(sis, "componentes")
    ota_comum.ANTERIORES = os.path.join(sis, "anteriores")
    ota_comum.PENDENTES = os.path.join(sis, "pendentes")
    ota_comum.LOG = os.path.join(sis, "ota.log")
    ota_comum.CONTADOR = os.path.join(sis, "boots-falhos")
    ota_comum.AGUARDANDO = os.path.join(sis, "aguardando-boot-ok")
    for nome_const in ("DADOS", "SIS", "COMPONENTES", "ANTERIORES",
                       "PENDENTES", "AGUARDANDO"):
        setattr(aplicar, nome_const, getattr(ota_comum, nome_const))
    aplicar.IMAGEM_COMPONENTES = os.path.join(raiz, "imagem-inexistente")
    return raiz, sis, aplicar


def ler(sis, *partes):
    with open(os.path.join(sis, *partes)) as f:
        return f.read()


# ---------- (a) queda no meio do laco + reexecucao + rollback ----------
raiz, sis, aplicar = montar_cenario(
    {"compA": "2.0", "compB": "2.0"},
    {"compA": ("2.0", "novo-compA", None),
     "compB": ("2.0", "novo-compB", None)})
rename_real = os.rename
chamadas = {"n": 0}


def rename_falho(src, dst):
    chamadas["n"] += 1
    if chamadas["n"] == 2:
        raise RuntimeError("queda simulada apos o 1o componente")
    return rename_real(src, dst)


aplicar.os.rename = rename_falho
try:
    aplicar.aplicar_pendentes()
    check("a1 queda simulada levantou excecao", False)
except RuntimeError:
    check("a1 queda simulada levantou excecao", True)
finally:
    aplicar.os.rename = rename_real
check("a2 compA foi trocado antes da queda",
      ler(sis, "componentes", "compA", "conteudo.txt") == "novo-compA")
check("a3 backup de compA e a versao BOA",
      ler(sis, "anteriores", "compA", "conteudo.txt") == "bom-compA")
marcados = ler(sis, "pendentes", "aplicados.txt")
check("a4 aplicados.txt marca compA (e nao compB)",
      "compA" in marcados and "compB" not in marcados)
check("a5 pendentes.json sobreviveu a queda",
      os.path.isfile(os.path.join(sis, "pendentes", "pendentes.json")))

# reexecucao: contar backups refeitos
copias = []
copiar_real = aplicar.copiar_arvore


def copiar_contando(origem, destino):
    copias.append(destino)
    return copiar_real(origem, destino)


aplicar.copiar_arvore = copiar_contando
try:
    aplicar.aplicar_pendentes()
finally:
    aplicar.copiar_arvore = copiar_real
check("a6 reexecucao concluiu compB",
      ler(sis, "componentes", "compB", "conteudo.txt") == "novo-compB")
check("a7 backup de compA NAO foi refeito na reexecucao",
      os.path.join(sis, "anteriores", "compA") not in copias)
check("a8 backup de compA continua sendo a versao BOA",
      ler(sis, "anteriores", "compA", "conteudo.txt") == "bom-compA")
aplicar.fazer_rollback()
check("a9 rollback restaura compA bom",
      ler(sis, "componentes", "compA", "conteudo.txt") == "bom-compA")
check("a10 rollback restaura compB bom",
      ler(sis, "componentes", "compB", "conteudo.txt") == "bom-compB")
shutil.rmtree(raiz)

# ---------- (b) sha256 divergente do indice/manifesto ancorado ----------
raiz, sis, aplicar = montar_cenario(
    {"compA": "2.0"},
    {"compA": ("2.0", "novo-compA", "0" * 64)})
aplicar.aplicar_pendentes()
check("b1 pacote com sha divergente NAO foi aplicado",
      ler(sis, "componentes", "compA", "conteudo.txt") == "bom-compA")
check("b2 nenhum backup foi feito no cenario divergente",
      not os.path.exists(os.path.join(sis, "anteriores", "compA")))
check("b3 divergencia registrada no ota.log",
      "DIVERGENCIA" in ler(sis, "ota.log"))
shutil.rmtree(raiz)

# ---------- (c) versao.txt divergente do plano ----------
raiz, sis, aplicar = montar_cenario(
    {"compA": "2.0"},
    {"compA": ("9.9.9", "novo-compA", None)})
aplicar.aplicar_pendentes()
check("c1 pacote com versao.txt divergente NAO foi aplicado",
      ler(sis, "componentes", "compA", "conteudo.txt") == "bom-compA")
check("c2 versao ativa continua 1.0",
      ler(sis, "componentes", "compA", "versao.txt").strip() == "1.0")
check("c3 divergencia de versao registrada no ota.log",
      "DIVERGENCIA" in ler(sis, "ota.log"))
shutil.rmtree(raiz)

print("RESULTADO aplicar.py: " + ("FAIL" if falhas else "PASS"))
sys.exit(1 if falhas else 0)
