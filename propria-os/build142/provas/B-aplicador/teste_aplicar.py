# teste_aplicar.py - prova executavel do aplicar.py (build142, Frente B)
# Roda o aplicar.py REAL corrigido (build142/comp-servicos) com
# raizes temporarias e pacotes tar.gz de mentira:
#  (1) plano com desktop AUSENTE: nada aplica, pendentes/
#      preservado byte a byte, ota.log nomeia o pacote;
#  (2) no boot seguinte o pacote "chega": tudo aplica;
#  (3) sha256 divergente: idem ao (1);
#  (4) 3 boots com o pacote ausente: na 3a a fila vai para
#      pendentes-rejeitados/ com registro; o 4o boot e normal;
#  (5) caminho feliz direto;
#  (6) prova antiga da build140: queda no meio do laco +
#      reexecucao (backup bom nao e refeito) + rollback;
#  (7) versao.txt divergente e (8) versao.txt ausente dentro
#      do pacote: recusam o ciclo inteiro, sem descarte.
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
        membros = []
        if versao is not None:
            membros.append(("versao.txt", versao + "\n"))
        membros.append(("conteudo.txt", conteudo))
        for nome, dados in membros:
            b = dados.encode()
            info = tarfile.TarInfo(nome)
            info.size = len(b)
            t.addfile(info, io.BytesIO(b))


def montar_cenario(comps_plano, pacotes, versao_plano="2"):
    """comps_plano: {nome: versao}; pacotes: {nome: (versao_no_pacote,
    conteudo, sha_forcado_ou_None[, presente])}. Pacote nao presente
    e gerado numa stash fora de pendentes/ (o sha do manifesto e o
    real dele: e o pacote que 'chega' no boot seguinte).
    Devolve (raiz, sis, mod_aplicar, stash)."""
    raiz = tempfile.mkdtemp(prefix="prova-ota142-")
    moddir = os.path.join(raiz, "mod")
    os.makedirs(moddir)
    shutil.copy(os.path.join(FONTE_OTA, "aplicar.py"), moddir)
    shutil.copy(OTA_COMUM, moddir)
    dados = os.path.join(raiz, "dados")
    sis = os.path.join(dados, ".sistema")
    for sub in ("componentes", "anteriores", "pendentes", "manifestos"):
        os.makedirs(os.path.join(sis, sub))
    for nome in comps_plano:
        d = os.path.join(sis, "componentes", nome)
        os.makedirs(d)
        with open(os.path.join(d, "versao.txt"), "w") as f:
            f.write("1.0\n")
        with open(os.path.join(d, "conteudo.txt"), "w") as f:
            f.write("bom-" + nome)
    man_comps = {}
    plano_comps = {}
    stash = {}
    for nome, versao in comps_plano.items():
        espec = pacotes[nome]
        v_pac, conteudo, sha_forcado = espec[0], espec[1], espec[2]
        presente = espec[3] if len(espec) > 3 else True
        arq = nome + ".tar.gz"
        if presente:
            caminho = os.path.join(sis, "pendentes", arq)
        else:
            caminho = os.path.join(raiz, "stash", arq)
            os.makedirs(os.path.dirname(caminho), exist_ok=True)
            stash[nome] = caminho
        fazer_pacote(caminho, v_pac, conteudo)
        with open(caminho, "rb") as f:
            sha_real = sha_bytes(f.read())
        man_comps[nome] = {"arquivo": arq, "versao": versao,
                           "sha256": sha_forcado or sha_real}
        plano_comps[nome] = {"arquivo": arq, "versao": versao}
    plano = {"versao": float(versao_plano), "componentes": plano_comps}
    with open(os.path.join(sis, "pendentes", "pendentes.json"), "w") as f:
        json.dump(plano, f)
    man = {"versao": float(versao_plano), "componentes": man_comps}
    man_bytes = json.dumps(man, sort_keys=True).encode()
    nome_man = ("%g" % float(versao_plano)) + ".json"
    with open(os.path.join(sis, "manifestos", nome_man), "wb") as f:
        f.write(man_bytes)
    with open(os.path.join(sis, "manifestos", "indice.txt"), "w") as f:
        f.write(nome_man + "=" + sha_bytes(man_bytes) + "\n")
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
    return raiz, sis, aplicar, stash


def ler(sis, *partes):
    with open(os.path.join(sis, *partes)) as f:
        return f.read()


def snapshot_pendentes(sis):
    base = os.path.join(sis, "pendentes")
    snap = {}
    for dirpath, _dirs, arquivos in os.walk(base):
        for a in arquivos:
            p = os.path.join(dirpath, a)
            with open(p, "rb") as f:
                snap[os.path.relpath(p, base)] = f.read()
    return snap


def tentativas(sis):
    caminho = os.path.join(sis, "ota-tentativas")
    if not os.path.isfile(caminho):
        return None
    with open(caminho) as f:
        return json.load(f)


# ---------- (1) desktop ausente: nada aplica, fila intacta ----------
raiz, sis, aplicar, stash = montar_cenario(
    {"apps": "2.0", "desktop": "2.0"},
    {"apps": ("2.0", "novo-apps", None),
     "desktop": ("2.0", "novo-desktop", None, False)})
antes = snapshot_pendentes(sis)
aplicar.aplicar_pendentes()
check("1a apps NAO foi aplicado",
      ler(sis, "componentes", "apps", "conteudo.txt") == "bom-apps")
check("1b desktop NAO foi aplicado",
      ler(sis, "componentes", "desktop", "conteudo.txt") == "bom-desktop")
check("1c versoes ativas continuam 1.0",
      ler(sis, "componentes", "apps", "versao.txt").strip() == "1.0"
      and ler(sis, "componentes", "desktop", "versao.txt").strip() == "1.0")
check("1d nenhum backup foi feito",
      not os.path.exists(os.path.join(sis, "anteriores", "apps"))
      and not os.path.exists(os.path.join(sis, "anteriores", "desktop")))
check("1e pendentes/ preservado byte a byte",
      snapshot_pendentes(sis) == antes)
log1 = ler(sis, "ota.log")
check("1f ota.log nomeia o pacote ausente e o motivo",
      "pacote pendente nao encontrado" in log1
      and "desktop.tar.gz" in log1 and "nada aplicado" in log1)
check("1g contador de tentativas = 1 (fora de pendentes/)",
      (tentativas(sis) or {}).get("n") == 1)
check("1h nenhum aguardando-boot-ok gravado",
      not os.path.exists(os.path.join(sis, "aguardando-boot-ok")))

# ---------- (2) boot seguinte: o pacote chegou, tudo aplica ----------
shutil.copy(stash["desktop"],
            os.path.join(sis, "pendentes", "desktop.tar.gz"))
aplicar.aplicar_pendentes()
check("2a apps aplicado",
      ler(sis, "componentes", "apps", "conteudo.txt") == "novo-apps")
check("2b desktop aplicado",
      ler(sis, "componentes", "desktop", "conteudo.txt") == "novo-desktop")
check("2c versoes ativas sao 2.0",
      ler(sis, "componentes", "apps", "versao.txt").strip() == "2.0"
      and ler(sis, "componentes", "desktop", "versao.txt").strip() == "2.0")
check("2d backups guardam as versoes boas",
      ler(sis, "anteriores", "apps", "conteudo.txt") == "bom-apps"
      and ler(sis, "anteriores", "desktop", "conteudo.txt") == "bom-desktop")
check("2e pendentes/ removido no fim do ciclo feliz",
      not os.path.isdir(os.path.join(sis, "pendentes")))
aguard = ler(sis, "aguardando-boot-ok")
check("2f aguardando-boot-ok com os dois componentes",
      "apps 2.0" in aguard and "desktop 2.0" in aguard)
check("2g contador de tentativas zerado apos o sucesso",
      tentativas(sis) is None)
shutil.rmtree(raiz)

# ---------- (3) sha256 divergente: idem ao (1) ----------
raiz, sis, aplicar, _stash = montar_cenario(
    {"apps": "2.0", "desktop": "2.0"},
    {"apps": ("2.0", "novo-apps", None),
     "desktop": ("2.0", "novo-desktop", "0" * 64)})
antes = snapshot_pendentes(sis)
aplicar.aplicar_pendentes()
check("3a apps NAO foi aplicado",
      ler(sis, "componentes", "apps", "conteudo.txt") == "bom-apps")
check("3b desktop NAO foi aplicado",
      ler(sis, "componentes", "desktop", "conteudo.txt") == "bom-desktop")
check("3c nenhum backup foi feito",
      not os.path.exists(os.path.join(sis, "anteriores", "apps"))
      and not os.path.exists(os.path.join(sis, "anteriores", "desktop")))
check("3d pendentes/ preservado byte a byte",
      snapshot_pendentes(sis) == antes)
log3 = ler(sis, "ota.log")
check("3e ota.log nomeia o pacote e a divergencia de sha",
      "DIVERGENCIA" in log3 and "desktop.tar.gz" in log3
      and "sha256" in log3)
check("3f contador de tentativas = 1",
      (tentativas(sis) or {}).get("n") == 1)
shutil.rmtree(raiz)

# ---------- (4) teto de 3 tentativas: fila posta de lado ----------
raiz, sis, aplicar, _stash = montar_cenario(
    {"apps": "2.0", "desktop": "2.0"},
    {"apps": ("2.0", "novo-apps", None),
     "desktop": ("2.0", "novo-desktop", None, False)})
aplicar.aplicar_pendentes()
check("4a boot 1: pendentes/ ainda no lugar",
      os.path.isdir(os.path.join(sis, "pendentes")))
aplicar.aplicar_pendentes()
check("4b boot 2: pendentes/ ainda no lugar, contador = 2",
      os.path.isdir(os.path.join(sis, "pendentes"))
      and (tentativas(sis) or {}).get("n") == 2)
aplicar.aplicar_pendentes()
rej = os.path.join(sis, "pendentes-rejeitados")
check("4c boot 3: pendentes/ saiu do lugar",
      not os.path.isdir(os.path.join(sis, "pendentes")))
check("4d fila inteira esta em pendentes-rejeitados/",
      os.path.isfile(os.path.join(rej, "pendentes.json"))
      and os.path.isfile(os.path.join(rej, "apps.tar.gz")))
log4 = ler(sis, "ota.log")
check("4e ota.log registra motivo e destino da rejeicao",
      "pendentes rejeitados" in log4 and "pendentes-rejeitados" in log4
      and "pacote pendente nao encontrado" in log4)
check("4f contador zerado apos a rejeicao", tentativas(sis) is None)
check("4g nada foi aplicado nos 3 boots",
      ler(sis, "componentes", "apps", "conteudo.txt") == "bom-apps"
      and ler(sis, "componentes", "desktop", "conteudo.txt") == "bom-desktop")
aplicar.dados_montados = lambda: True
rc = aplicar.main()
check("4h 4o boot (main) normal, sem pendentes: rc=0", rc == 0)
check("4i 4o boot nao recria pendentes nem mexe nos componentes",
      not os.path.isdir(os.path.join(sis, "pendentes"))
      and ler(sis, "componentes", "apps", "conteudo.txt") == "bom-apps")
shutil.rmtree(raiz)

# ---------- (5) caminho feliz direto ----------
raiz, sis, aplicar, _stash = montar_cenario(
    {"apps": "2.0", "desktop": "2.0"},
    {"apps": ("2.0", "novo-apps", None),
     "desktop": ("2.0", "novo-desktop", None)})
aplicar.aplicar_pendentes()
check("5a tudo aplicado de uma vez",
      ler(sis, "componentes", "apps", "conteudo.txt") == "novo-apps"
      and ler(sis, "componentes", "desktop", "conteudo.txt") == "novo-desktop")
check("5b pendentes/ removido e aguardando-boot-ok gravado",
      not os.path.isdir(os.path.join(sis, "pendentes"))
      and os.path.isfile(os.path.join(sis, "aguardando-boot-ok")))
check("5c backups das versoes boas em anteriores/",
      ler(sis, "anteriores", "apps", "conteudo.txt") == "bom-apps"
      and ler(sis, "anteriores", "desktop", "conteudo.txt") == "bom-desktop")
check("5d sem contador de tentativas", tentativas(sis) is None)
shutil.rmtree(raiz)

# ---------- (6) prova da build140: queda no meio do laco ----------
raiz, sis, aplicar, _stash = montar_cenario(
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
    check("6a queda simulada levantou excecao", False)
except RuntimeError:
    check("6a queda simulada levantou excecao", True)
finally:
    aplicar.os.rename = rename_real
check("6b compA foi trocado antes da queda",
      ler(sis, "componentes", "compA", "conteudo.txt") == "novo-compA")
check("6c backup de compA e a versao BOA",
      ler(sis, "anteriores", "compA", "conteudo.txt") == "bom-compA")
marcados = ler(sis, "pendentes", "aplicados.txt")
check("6d aplicados.txt marca compA (e nao compB)",
      "compA" in marcados and "compB" not in marcados)
check("6e pendentes.json sobreviveu a queda",
      os.path.isfile(os.path.join(sis, "pendentes", "pendentes.json")))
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
check("6f reexecucao concluiu compB",
      ler(sis, "componentes", "compB", "conteudo.txt") == "novo-compB")
check("6g backup de compA NAO foi refeito na reexecucao",
      os.path.join(sis, "anteriores", "compA") not in copias)
check("6h backup de compA continua sendo a versao BOA",
      ler(sis, "anteriores", "compA", "conteudo.txt") == "bom-compA")
aplicar.fazer_rollback()
check("6i rollback restaura compA bom",
      ler(sis, "componentes", "compA", "conteudo.txt") == "bom-compA")
check("6j rollback restaura compB bom",
      ler(sis, "componentes", "compB", "conteudo.txt") == "bom-compB")
shutil.rmtree(raiz)

# ---------- (7) versao.txt divergente dentro do pacote ----------
raiz, sis, aplicar, _stash = montar_cenario(
    {"apps": "2.0", "desktop": "2.0"},
    {"apps": ("2.0", "novo-apps", None),
     "desktop": ("9.9.9", "novo-desktop", None)})
antes = snapshot_pendentes(sis)
aplicar.aplicar_pendentes()
check("7a nada aplicado com versao.txt divergente",
      ler(sis, "componentes", "apps", "conteudo.txt") == "bom-apps"
      and ler(sis, "componentes", "desktop", "conteudo.txt") == "bom-desktop")
check("7b pendentes/ preservado byte a byte",
      snapshot_pendentes(sis) == antes)
check("7c divergencia de versao no ota.log, nomeando o componente",
      "DIVERGENCIA" in ler(sis, "ota.log")
      and "versao.txt de desktop" in ler(sis, "ota.log"))
shutil.rmtree(raiz)

# ---------- (8) versao.txt ausente dentro do pacote ----------
raiz, sis, aplicar, _stash = montar_cenario(
    {"apps": "2.0", "desktop": "2.0"},
    {"apps": ("2.0", "novo-apps", None),
     "desktop": (None, "novo-desktop", None)})
antes = snapshot_pendentes(sis)
aplicar.aplicar_pendentes()
check("8a nada aplicado com versao.txt ausente",
      ler(sis, "componentes", "apps", "conteudo.txt") == "bom-apps"
      and ler(sis, "componentes", "desktop", "conteudo.txt") == "bom-desktop")
check("8b pendentes/ preservado byte a byte",
      snapshot_pendentes(sis) == antes)
check("8c erro de versao.txt ausente no ota.log, nomeando o componente",
      "pacote de desktop sem versao.txt" in ler(sis, "ota.log"))
shutil.rmtree(raiz)

print("RESULTADO aplicar.py build142: " + ("FAIL" if falhas else "PASS"))
sys.exit(1 if falhas else 0)
