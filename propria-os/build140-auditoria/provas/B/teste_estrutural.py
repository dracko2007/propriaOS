# teste_estrutural.py - prova estrutural do atualizador.propria
# (build140, Frente B). O .propria nao executa aqui sem o motor
# grafico, entao a prova le o arquivo e confere, na ordem textual
# e no conteudo:
#  1.5  a ancora conclui ANTES de pendentes.json ser gravado e o
#       except do worker remove PEND/ (rmtree ignore_errors);
#  3.10 a ancora do indice escreve indice.txt.tmp + fsync +
#       rename sobre o final (sem append direto);
#  3.3  a guarda anti-downgrade existe e roda antes do plano;
#  2.20 o modo verificar roda guarda + conferir_cadeia antes do
#       OK_VER;
#  2.19 o rollback manual e por troca de arvore (mv), sem cp -a,
#       e apaga aguardando-boot-ok e boots-falhos no mesmo passo;
#  extra: o worker Python embutido COMPILA (compile() do fonte
#       extraido das linhas codigo = codigo + "...").
import ast, os, re, sys

BASE = os.path.dirname(os.path.abspath(__file__))
ARQ = os.path.join(BASE, "..", "..", "comp-apps", "opt", "propria",
                   "apps", "atualizador.propria")
with open(ARQ) as f:
    texto = f.read()
falhas = []


def check(nome, cond):
    print(("PASS " if cond else "FAIL ") + nome)
    if not cond:
        falhas.append(nome)


# --- 1.5: ancora antes de pendentes.json; rmtree no except ---
i_ancora = texto.find("for (vt, sm, src) in elos: ancorar(vt, sm, src)")
i_pend = texto.find("json.dump(plano, open(PEND+'/pendentes.json', 'w'))")
check("1.5a ancora (ancorar elos) aparece no worker", i_ancora > 0)
check("1.5b pendentes.json gravado DEPOIS da ancora",
      0 < i_ancora < i_pend)
i_exc = texto.find("except Exception as e:")
seg_exc = texto[i_exc:i_exc + 200] if i_exc > 0 else ""
check("1.5c except do worker faz shutil.rmtree(PEND, ignore_errors=True)",
      "shutil.rmtree(PEND, ignore_errors=True)" in seg_exc)

# --- 3.10: ancora atomica tmp + fsync + rename ---
i_def_ancorar = texto.find("def ancorar(vt, soma, src):")
seg_anc = texto[i_def_ancorar:i_def_ancorar + 700] if i_def_ancorar > 0 else ""
check("3.10a ancorar escreve em indice.txt.tmp (p+'.tmp')",
      "tmp_i = p+'.tmp'" in seg_anc)
check("3.10b ancorar faz fsync antes do rename",
      "os.fsync(f.fileno())" in seg_anc
      and "os.rename(tmp_i, p)" in seg_anc
      and seg_anc.find("os.fsync") < seg_anc.find("os.rename(tmp_i, p)"))
check("3.10c nenhum append direto no indice restante",
      "open(SIS+'/manifestos/indice.txt', 'a')" not in texto)

# --- 3.3: guarda anti-downgrade antes de montar o plano ---
check("3.3a guarda_versao definida", "def guarda_versao(man, alvo_sha):" in texto)
check("3.3b guarda recusa versao menor que a maior ancorada",
      "Downgrade recusado" in texto and "maior = max(float(k[:-5])" in texto)
i_guarda = texto.find("guarda_versao(man, alvo_sha)\\n")
i_guarda = texto.find("  guarda_versao(man, alvo_sha)")
i_plano = texto.find("plano = {'versao': man.get('versao')")
check("3.3c guarda chamada ANTES de montar o plano",
      0 < i_guarda < i_plano)

# --- 2.20: verificar confere a cadeia antes do OK_VER ---
i_ver = texto.find("if modo == 'verificar':")
seg_ver = texto[i_ver:i_ver + 320] if i_ver > 0 else ""
check("2.20a verificar chama guarda_versao e conferir_cadeia",
      "guarda_versao(man, alvo_sha); conferir_cadeia(repo, man, alvo_sha)"
      in seg_ver)
check("2.20b conferencia vem antes do OK_VER no verificar",
      0 < seg_ver.find("conferir_cadeia") < seg_ver.find("OK_VER"))

# --- 2.19: rollback manual por troca de arvore ---
i_rb = texto.find("funcao confirmar_rollback()")
seg_rb = texto[i_rb:i_rb + 2200] if i_rb > 0 else ""
check("2.19a rollback manual usa mv (troca de arvore)",
      "mv \\\"$SIS/componentes/$n\\\" \\\"$SIS/componentes/$n.descarte\\\""
      in seg_rb
      and "mv \\\"$d\\\" \\\"$SIS/componentes/$n\\\"" in seg_rb)
check("2.19b rollback manual nao usa mais cp -a (merge)",
      "cp -a" not in seg_rb)
check("2.19c rollback apaga aguardando-boot-ok e boots-falhos no mesmo passo",
      "rm -f $SIS/aguardando-boot-ok $SIS/boots-falhos" in seg_rb)

# --- extra: worker Python embutido compila ---
partes = []
for linha in texto.splitlines():
    m = re.match(r'\s*codigo = codigo \+ ("(?:[^"\\]|\\.)*")\s*$', linha)
    if m:
        partes.append(ast.literal_eval(m.group(1)))
        continue
    m = re.match(r'\s*codigo = ("(?:[^"\\]|\\.)*")\s*$', linha)
    if m:
        partes.append(ast.literal_eval(m.group(1)))
worker = "".join(partes)
try:
    compile(worker, "ota-ui-worker.py", "exec")
    check("extra worker Python embutido compila (compile())", True)
except SyntaxError as e:
    check("extra worker Python embutido compila (compile()): %s" % e, False)
# a ordem dentro do worker compilado e a mesma conferida acima
check("extra ordem no worker compilado: ancorar < pendentes.json",
      0 < worker.find("ancorar(vt, sm, src)")
      < worker.find("json.dump(plano"))

print("RESULTADO estrutural: " + ("FAIL" if falhas else "PASS"))
sys.exit(1 if falhas else 0)
