# logs.py - diretorio de logs persistente e unificado do Propria OS
# (build111, SPEC-logs.md: pedido do dono em 2026-12-02).
#
# Diretorio: dados/.sistema/logs/ - um arquivo por dia
# (AAAA-MM-DD.log), uma linha por evento:
#   AAAA-MM-DD HH:MM:SS | categoria | origem | evento | detalhe
# Categorias: sessao, desktop, shell, sistema, seguranca.
#
# REGRA DE OURO: o log registra ACOES, nunca CONTEUDO. Quem chama
# passa o NOME da acao (comando, botao, app) - senhas e textos de
# campos nunca chegam aqui; este escritor ainda higieniza os campos
# (sem '|' nem quebras de linha, detalhe truncado).
#
# Este e o UNICO escritor do formato: o shell e o desktop chamam
# 'registrar' via o helper registrar() (modulos/logs.propria no
# shell, wrapper local na sessao do desktop - o padrao da casa) e os
# servicos chamam esta CLI direto. Falhar ao logar NUNCA derruba
# quem chama: toda saida e 0 e todo erro e engolido aqui dentro.
#
# Eventos identicos consecutivos sao COLAPSADOS: a ultima linha do
# dia ganha o sufixo " (repetido xN)" em vez de uma linha nova -
# uma fonte ruidosa em loop nao inunda o diretorio.
#
# Uso:
#   logs.py registrar <categoria> <origem> <evento> <detalhe>
#   logs.py manutencao [--boot]   ancora dias fechados (hash na
#        corrente de eventos), gzip >7 dias, retencao (logs.conf),
#        espelhos (eventos/SSH/apps), resumo mensal no dia 1o (ou
#        quando falta) e a AUTO-EXCLUSAO dos diarios quando uma
#        atualizacao foi APLICADA com sucesso (boot-ok marcado):
#        antes de apagar gera resumo-parcial dos meses sem resumo;
#        os .md nunca sao apagados; o eventos.log fica fora.
#   logs.py resumir AAAA-MM [--parcial]   gera o resumo de um mes
#   logs.py resumo      imprime o resumo mensal mais recente
#   logs.py hoje [n]    ultimas n linhas de hoje
#   logs.py seguranca [n]   linhas de seguranca de hoje
#
# Config: dados/.config/logs.conf (chave=valor):
#   registrar_desktop = sim|nao   (padrao sim)
#   registrar_shell   = sim|nao   (padrao sim)
#   retencao_dias     = 90        (teto sem atualizacao)
import gzip, hashlib, json, os, re, subprocess, sys, time
from datetime import date, timedelta

DADOS = os.environ.get("PROPRIA_BASE_DADOS", "/opt/propria/dados")
SIS = os.path.join(DADOS, ".sistema")
LOGS = os.path.join(SIS, "logs")
CONF = os.path.join(DADOS, ".config", "logs.conf")
ESTADO = os.path.join(LOGS, ".estado.json")
EVENTOS = os.path.join(SIS, "eventos.log")
OTA_LOG = os.path.join(SIS, "ota.log")
AQUI = os.path.dirname(os.path.abspath(__file__))
EVENTO_PY = os.path.join(AQUI, "evento.py")
SEGURANCA_PY = os.path.join(AQUI, "seguranca.py")
VARLOG = os.environ.get("PROPRIA_VARLOG", "/var/log")
TMPAPPS = os.environ.get("PROPRIA_TMPAPPS", "/tmp/apps")
REP = re.compile(r"^(.*) \(repetido ×(\d+)\)$")
DIA_RE = re.compile(r"^(\d{4}-\d{2}-\d{2})\.log(\.gz)?$")


def agora_txt():
    return time.strftime("%Y-%m-%d %H:%M:%S")


def hoje():
    return date.today().isoformat()


def conf():
    c = {"registrar_desktop": "sim", "registrar_shell": "sim",
         "retencao_dias": 90}
    try:
        with open(CONF, encoding="utf-8", errors="replace") as f:
            for linha in f:
                if "=" in linha:
                    k, v = linha.split("=", 1)
                    k, v = k.strip(), v.strip()
                    if k in c:
                        c[k] = v
    except OSError:
        pass
    try:
        c["retencao_dias"] = int(c["retencao_dias"])
    except (TypeError, ValueError):
        c["retencao_dias"] = 90
    return c


def limpo(s, maximo=120):
    s = " ".join(str(s).split()).replace("|", "/")
    return s[:maximo]


class TravaNula:
    def __enter__(self):
        return self

    def __exit__(self, *a):
        pass


class Trava:
    """Trava por diretorio (mesmo padrao do evento.py)."""

    def __init__(self, caminho):
        self.caminho = caminho
        self.ok = False

    def __enter__(self):
        for _ in range(30):
            try:
                os.mkdir(self.caminho)
                self.ok = True
                break
            except FileExistsError:
                time.sleep(0.05)
            except OSError:
                break
        return self

    def __exit__(self, *a):
        if self.ok:
            try:
                os.rmdir(self.caminho)
            except OSError:
                pass


def estado():
    try:
        with open(ESTADO, encoding="utf-8") as f:
            e = json.load(f)
    except (OSError, ValueError):
        e = {}
    e.setdefault("ancorados", {})
    e.setdefault("ota_off", 0)
    e.setdefault("eventos_off", 0)
    e.setdefault("auth", {})
    e.setdefault("apps", {})
    e.setdefault("pendente_apagar", None)
    return e


def salvar_estado(e):
    tmp = ESTADO + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(e, f)
    os.rename(tmp, ESTADO)


def arq_dia(d):
    return os.path.join(LOGS, d + ".log")


def dias_arquivos():
    """[(data_iso, caminho, eh_gz)] ordenado por data."""
    out = []
    try:
        nomes = os.listdir(LOGS)
    except OSError:
        return out
    for n in nomes:
        m = DIA_RE.match(n)
        if m:
            out.append((m.group(1), os.path.join(LOGS, n),
                        bool(m.group(2))))
    out.sort()
    return out


def ler_dia(caminho, gz):
    try:
        if gz:
            with gzip.open(caminho, "rt", encoding="utf-8",
                           errors="replace") as f:
                return f.read()
        with open(caminho, encoding="utf-8", errors="replace") as f:
            return f.read()
    except OSError:
        return ""


def registrar(categoria, origem, evento, detalhe=""):
    """Acrescenta a linha do dia, colapsando repeticoes identicas
    consecutivas. Nunca levanta excecao."""
    try:
        categoria = limpo(categoria, 20)
        origem = limpo(origem, 40)
        evento = limpo(evento, 60)
        detalhe = limpo(detalhe, 120)
        c = conf()
        if categoria == "desktop" and c["registrar_desktop"] == "nao":
            return 0
        if categoria == "shell" and c["registrar_shell"] == "nao":
            return 0
        os.makedirs(LOGS, exist_ok=True)
        d = hoje()
        caminho = arq_dia(d)
        chave = (categoria, origem, evento, detalhe)
        # a manutencao ja segura a trava e marca o ambiente:
        # nao disputar a trava consigo mesma
        trava = TravaNula() if os.environ.get(
            "PROPRIA_LOGS_SEM_TRAVA") else Trava(
            os.path.join(LOGS, ".lock"))
        with trava:
            ultima, ini_ultima = "", -1
            try:
                tam = os.path.getsize(caminho)
            except OSError:
                tam = 0
            if tam > 0:
                with open(caminho, "rb") as f:
                    f.seek(max(0, tam - 8192))
                    bruto = f.read().decode("utf-8", "replace")
                linhas = bruto.split("\n")
                termina_nl = bruto.endswith("\n")
                while linhas and linhas[-1] == "":
                    linhas.pop()
                if linhas:
                    ultima = linhas[-1]
                    ini_ultima = tam - len(ultima.encode("utf-8")) \
                        - (1 if termina_nl else 0)
            nova = None
            if ultima:
                p = ultima.split(" | ")
                if len(p) == 5:
                    m = REP.match(p[4])
                    base, n = (m.group(1), int(m.group(2))) if m \
                        else (p[4], 1)
                    if (p[1], p[2], p[3], base) == chave:
                        nova = "%s | %s | %s | %s | %s (repetido ×%d)" \
                            % (agora_txt(), categoria, origem, evento,
                               base, n + 1)
            with open(caminho, "a", encoding="utf-8") as f:
                pass  # garante o arquivo
            if nova is not None and ini_ultima >= 0:
                with open(caminho, "r+", encoding="utf-8") as f:
                    f.seek(ini_ultima)
                    f.write(nova + "\n")
                    f.truncate()
            else:
                with open(caminho, "a", encoding="utf-8") as f:
                    f.write("%s | %s | %s | %s | %s\n"
                            % (agora_txt(), categoria, origem, evento,
                               detalhe))
    except Exception:
        pass
    return 0


def evento_cadeia(texto):
    """Registra um elo na corrente de eventos (evento.py)."""
    try:
        if os.path.isfile(EVENTO_PY):
            subprocess.run([sys.executable, EVENTO_PY, "registrar",
                            texto], capture_output=True, timeout=30)
            return True
    except Exception:
        pass
    return False


def _ler_novos(caminho, off):
    """Le linhas completas novas a partir do offset (bytes)."""
    try:
        tam = os.path.getsize(caminho)
    except OSError:
        return [], off
    if tam < off:
        off = 0
    if tam == off:
        return [], off
    try:
        with open(caminho, "rb") as f:
            f.seek(off)
            bruto = f.read()
    except OSError:
        return [], off
    corte = bruto.rfind(b"\n")
    if corte < 0:
        return [], off
    texto = bruto[:corte].decode("utf-8", "replace")
    return texto.split("\n"), off + corte + 1


def espelho_eventos(e):
    """Corrente de eventos -> log do dia (sessao/seguranca/sistema),
    sem duplicar o que ja nasce registrado na origem."""
    linhas, e["eventos_off"] = _ler_novos(EVENTOS, e["eventos_off"])
    for linha in linhas:
        p = linha.split("|")
        if len(p) != 5:
            continue
        texto = p[2]
        if texto.startswith("login ssh"):
            continue  # o varredor de auth registra com a mesma fonte
        if texto.startswith("logs-dia ") or \
                texto.startswith("logs-apagados"):
            continue  # sao os proprios elos desta manutencao
        if texto.startswith("auditoria ligada"):
            registrar("seguranca", "auditoria", "ligar", "")
        elif texto.startswith("auditoria desligada"):
            registrar("seguranca", "auditoria", "desligar", "")
        elif texto.startswith("atualizacao-aplicada:"):
            registrar("sistema", "atualizar", "aplicada",
                      texto.split(":", 1)[1].strip())
        elif texto.startswith("rollback:"):
            registrar("sistema", "atualizar", "rollback",
                      texto.split(":", 1)[1].strip())
        elif texto == "senha-definida":
            registrar("sessao", "sistema", "senha-definida", "")
        else:
            registrar("sessao", "eventos", "registro", texto)


def varrer_auth(e):
    """Logins SSH aceitos E recusados (dropbear/sshd no syslog) ->
    categoria seguranca. A fonte e a mesma do auditoria-logins.sh,
    mas a varredura e desta manutencao e cobre tambem as recusas,
    que a corrente de eventos nao registra."""
    for nome in ("messages", "auth.log"):
        caminho = os.path.join(VARLOG, nome)
        off = int(e["auth"].get(caminho, 0))
        linhas, novo = _ler_novos(caminho, off)
        e["auth"][caminho] = novo
        for linha in linhas:
            low = linha.lower()
            if "dropbear" not in low and "sshd" not in low:
                continue
            mu = re.search(r"auth succeeded for '([^']*)'", linha)
            if mu:
                mi = re.search(r" from ([0-9a-fA-F.:]+)", linha)
                met = "chave" if "pubkey" in low else "senha"
                registrar("seguranca", "ssh", "login-aceito",
                          "usuario %s (%s) de %s"
                          % (mu.group(1), met,
                             mi.group(1) if mi else "?"))
            elif ("bad password" in low or "nonexistent" in low
                  or "exit before auth" in low or "auth failure" in low
                  or "login attempt" in low):
                mu = re.search(r"for '([^']*)'", linha)
                mi = re.search(r" from ([0-9a-fA-F.:]+)", linha)
                det = "tentativa recusada"
                if mu:
                    det = "usuario " + mu.group(1)
                if mi:
                    det += " de " + mi.group(1)
                registrar("seguranca", "ssh", "login-recusado", det)


def espelho_apps(e):
    """Erros novos dos /tmp/apps/*.log -> categoria sistema
    (origem app-<slug>, evento erro)."""
    try:
        nomes = sorted(os.listdir(TMPAPPS))
    except OSError:
        return
    for nome in nomes:
        if not nome.endswith(".log"):
            continue
        caminho = os.path.join(TMPAPPS, nome)
        off = int(e["apps"].get(caminho, 0))
        linhas, novo = _ler_novos(caminho, off)
        e["apps"][caminho] = novo
        slug = nome[:-4]
        n = 0
        for linha in linhas:
            if "erro" in linha.lower() and n < 50:
                registrar("sistema", "app-" + slug, "erro",
                          limpo(linha, 100))
                n += 1


def ancorar(e):
    """Cada dia fechado ganha um elo na corrente de eventos com o
    sha256 do conteudo do dia (a prova sobrevive ao gzip e ate a
    auto-exclusao: o hash fica na corrente, que nao se apaga)."""
    d = hoje()
    for data, caminho, gz in dias_arquivos():
        if data >= d or data in e["ancorados"]:
            continue
        conteudo = ler_dia(caminho, gz)
        h = hashlib.sha256(conteudo.encode("utf-8")).hexdigest()
        if evento_cadeia("logs-dia %s sha256=%s" % (data, h)):
            e["ancorados"][data] = h


def gerar_resumo(ano_mes, parcial=False, datas=None):
    """Gera logs/resumo[-parcial]-AAAA-MM.md a partir dos arquivos
    diarios do mes (ou so das datas dadas). Retorna o caminho."""
    arquivos = [(dt, c, g) for dt, c, g in dias_arquivos()
                if dt.startswith(ano_mes)
                and (datas is None or dt in datas)]
    if not arquivos:
        return None
    linhas = []
    for _, c, g in arquivos:
        linhas.extend(ler_dia(c, g).split("\n"))
    tot_cat, tot_app, erros, seg, ota = {}, {}, {}, [], []
    total = 0
    for linha in linhas:
        p = linha.split(" | ")
        if len(p) != 5:
            continue
        total += 1
        _, cat, orig, ev, det = p
        tot_cat[cat] = tot_cat.get(cat, 0) + 1
        if cat == "desktop":
            tot_app[orig] = tot_app.get(orig, 0) + 1
        if "erro" in ev.lower():
            k = (orig, ev)
            erros[k] = erros.get(k, 0) + 1
        if cat == "seguranca":
            seg.append(linha)
        if cat == "sistema" and orig == "atualizar":
            ota.append(linha)
    # Vigilancia de seguranca: o veredito usa o estado na data do
    # resumo (a comparacao e dos pacotes instalados com o secdb).
    avisos, fonte = [], "indisponivel"
    try:
        if os.path.isfile(SEGURANCA_PY):
            r = subprocess.run([sys.executable, SEGURANCA_PY],
                               capture_output=True, text=True,
                               timeout=180)
            for l in r.stdout.split("\n"):
                if l.startswith("AVISO "):
                    avisos.append(l[6:])
                elif l.startswith("SECDB-FONTE"):
                    fonte = l[12:].strip()
                elif l.strip() == "NENHUM-AVISO":
                    fonte = "ok"
    except Exception:
        pass
    if avisos:
        veredito = "sim"
    elif fonte == "indisponivel":
        veredito = "indefinido (vigilancia indisponivel)"
    else:
        veredito = "nao"
    uso = 0
    try:
        for n in os.listdir(LOGS):
            uso += os.path.getsize(os.path.join(LOGS, n))
    except OSError:
        pass
    md = []
    md.append("# Resumo de logs - %s%s"
              % (ano_mes, " (parcial)" if parcial else ""))
    md.append("")
    md.append("Gerado em %s. Periodo coberto: %s a %s (%d arquivo(s) "
              "diario(s), %d eventos)."
              % (agora_txt(), arquivos[0][0], arquivos[-1][0],
                 len(arquivos), total))
    md.append("")
    md.append("## Totais por categoria")
    for cat in sorted(tot_cat):
        md.append("- %s: %d" % (cat, tot_cat[cat]))
    md.append("")
    md.append("## Atividade por app/origem do desktop")
    if tot_app:
        for orig in sorted(tot_app, key=lambda o: -tot_app[o]):
            md.append("- %s: %d" % (orig, tot_app[orig]))
    else:
        md.append("- (nenhuma registrada)")
    md.append("")
    md.append("## Erros recorrentes (top 10)")
    if erros:
        for (orig, ev), n in sorted(erros.items(),
                                    key=lambda kv: -kv[1])[:10]:
            md.append("- %s | %s: %d" % (orig, ev, n))
    else:
        md.append("- (nenhum erro registrado)")
    md.append("")
    md.append("## Seguranca (todos os eventos do periodo)")
    if seg:
        for l in seg:
            md.append("- " + l)
    else:
        md.append("- (nenhum evento de seguranca)")
    md.append("")
    md.append("## Vigilancia de seguranca (pacotes x secdb Alpine)")
    md.append("Fonte do secdb: %s. Estado na data deste resumo." % fonte)
    if avisos:
        for a in avisos:
            md.append("- AVISO " + a)
    else:
        md.append("- nenhum pacote com CVE conhecida")
    md.append("")
    md.append("**Atualizacao de seguranca recomendada: %s**" % veredito)
    md.append("")
    md.append("## Atualizacoes OTA no periodo")
    if ota:
        for l in ota:
            md.append("- " + l)
    else:
        md.append("- (nenhuma registrada nos logs)")
    md.append("")
    md.append("## Disco")
    md.append("- Diretorio de logs: %d bytes em disco agora." % uso)
    md.append("")
    nome = "resumo-%s%s.md" % ("parcial-" if parcial else "", ano_mes)
    caminho = os.path.join(LOGS, nome)
    with open(caminho, "w", encoding="utf-8") as f:
        f.write("\n".join(md))
    return caminho


def apagar_por_atualizacao(e):
    """Auto-exclusao (decisao do dono): atualizacao APLICADA com
    sucesso (boot-ok marcado pelo shell) apaga os diarios antigos.
    Salvaguardas da SPEC: resumo-parcial antes, .md nunca, o
    eventos.log fora, o apagamento registrado."""
    linhas, e["ota_off"] = _ler_novos(OTA_LOG, e["ota_off"])
    for linha in linhas:
        if "atualizacao aplicada (" in linha:
            e["pendente_apagar"] = {
                "para": linha.split("(", 1)[1].split(")")[0]}
        elif "ROLLBACK executado" in linha:
            e["pendente_apagar"] = None
    pend = e["pendente_apagar"]
    if not pend:
        return
    if os.path.exists(os.path.join(SIS, "aguardando-boot-ok")):
        return  # shell ainda nao marcou boot-ok: espera
    try:
        with open(os.path.join(SIS, "boots-falhos")) as f:
            if f.read().strip() != "0":
                return
    except OSError:
        return
    d = hoje()
    antigos = [(dt, c) for dt, c, _ in dias_arquivos() if dt < d]
    if antigos:
        meses = sorted({dt[:7] for dt, _ in antigos})
        for mes in meses:
            if not os.path.exists(os.path.join(
                    LOGS, "resumo-%s.md" % mes)) and not os.path.exists(
                    os.path.join(LOGS, "resumo-parcial-%s.md" % mes)):
                gerar_resumo(mes, parcial=True,
                             datas={dt for dt, _ in antigos
                                    if dt.startswith(mes)})
        for _, c in antigos:
            try:
                os.remove(c)
            except OSError:
                pass
        evento_cadeia("logs-apagados: atualizacao-para-%s "
                      "(%d arquivos diarios)" % (pend["para"],
                                                  len(antigos)))
        registrar("sistema", "atualizar", "logs-apagados",
                  "atualizacao-para-" + pend["para"])
    e["pendente_apagar"] = None


def manutencao(boot=False):
    try:
        os.makedirs(LOGS, exist_ok=True)
        os.environ["PROPRIA_LOGS_SEM_TRAVA"] = "1"
        e = estado()
        with Trava(os.path.join(LOGS, ".lock")):
            if boot:
                registrar("sessao", "sistema", "boot", "")
            espelho_eventos(e)
            varrer_auth(e)
            espelho_apps(e)
            ancorar(e)
            apagar_por_atualizacao(e)
            # gzip de dias com mais de 7 dias
            d = date.today()
            for data, caminho, gz in dias_arquivos():
                if gz:
                    continue
                try:
                    dd = date.fromisoformat(data)
                except ValueError:
                    continue
                if (d - dd).days > 7:
                    destino = caminho + ".gz"
                    with open(caminho, "rb") as f_in, \
                            gzip.open(destino, "wb") as f_out:
                        f_out.writelines(f_in)
                    os.remove(caminho)
            # retencao (teto sem atualizacao)
            ret = conf()["retencao_dias"]
            removidos = 0
            for data, caminho, _ in dias_arquivos():
                try:
                    dd = date.fromisoformat(data)
                except ValueError:
                    continue
                if (d - dd).days > ret:
                    try:
                        os.remove(caminho)
                        removidos += 1
                    except OSError:
                        pass
            if removidos:
                evento_cadeia("logs-retencao: %d arquivos com mais "
                              "de %d dias" % (removidos, ret))
                registrar("sistema", "logs", "retencao",
                          "%d arquivo(s) com mais de %d dias"
                          % (removidos, ret))
            # resumo mensal: dia 1o, ou quando o do mes passado falta
            primeiro = d.replace(day=1)
            anterior = primeiro - timedelta(days=1)
            mes_ant = anterior.isoformat()[:7]
            if not os.path.exists(os.path.join(
                    LOGS, "resumo-%s.md" % mes_ant)):
                gerar_resumo(mes_ant)
            salvar_estado(e)
    except Exception:
        pass
    return 0


def cmd_resumo():
    try:
        nomes = [n for n in os.listdir(LOGS)
                 if n.startswith("resumo-") and n.endswith(".md")]
    except OSError:
        nomes = []
    if not nomes:
        print("Nenhum resumo mensal gerado ainda.")
        print("O resumo do mes passado nasce no dia 1o (ou na "
              "primeira manutencao sem ele).")
        print("Para ver o dia de hoje: logs hoje")
        return 0
    # o mais recente pelo mes; no mesmo mes, o completo vence o parcial
    def chave(n):
        m = re.match(r"^resumo-(parcial-)?(\d{4}-\d{2})\.md$", n)
        if not m:
            return ("", 0)
        return (m.group(2), 0 if m.group(1) else 1)
    melhor = max(nomes, key=chave)
    with open(os.path.join(LOGS, melhor), encoding="utf-8",
              errors="replace") as f:
        sys.stdout.write(f.read())
    return 0


def cmd_lista(filtro=None, n=60):
    caminho = arq_dia(hoje())
    try:
        with open(caminho, encoding="utf-8", errors="replace") as f:
            linhas = [l.rstrip("\n") for l in f if l.strip()]
    except OSError:
        linhas = []
    if filtro:
        linhas = [l for l in linhas
                  if len(l.split(" | ")) == 5
                  and l.split(" | ")[1] == filtro]
    if not linhas:
        print("Sem registros%s hoje." % (" de " + filtro if filtro
                                         else ""))
        return 0
    for l in linhas[-n:]:
        print(l)
    return 0


def main():
    if len(sys.argv) < 2:
        print("uso: logs.py registrar|manutencao|resumir|resumo|"
              "hoje|seguranca")
        return 0
    cmd = sys.argv[1]
    if cmd == "registrar":
        a = sys.argv[2:] + ["", "", "", ""]
        return registrar(a[0], a[1], a[2], a[3])
    if cmd == "manutencao":
        return manutencao(boot="--boot" in sys.argv)
    if cmd == "resumir":
        parcial = "--parcial" in sys.argv
        caminho = gerar_resumo(sys.argv[2], parcial=parcial)
        print(caminho if caminho else "sem arquivos diarios no mes")
        return 0
    if cmd == "resumo":
        return cmd_resumo()
    if cmd == "hoje":
        n = int(sys.argv[2]) if len(sys.argv) > 2 else 60
        return cmd_lista(None, n)
    if cmd == "seguranca":
        n = int(sys.argv[2]) if len(sys.argv) > 2 else 60
        return cmd_lista("seguranca", n)
    print("comando desconhecido: " + cmd)
    return 0


if __name__ == "__main__":
    sys.exit(main())
