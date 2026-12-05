# Roteiro do aceite build124 (guest a122 @ v22 → v23 pelo pop-up)

Pré: repo124 servido em http://10.0.2.2:8077 (host), guest de pé.

1. Reiniciar o guest (para o `atualizar verificar` do boot enxergar o repo):
   - QMP system_reset ou fechar/abrir pelo vm123.sh.
2. Login no greeter (clique no campo de senha → digitar teste122 → Enter).
3. Esperar o pop-up "Atualização disponível — v23" → screenshot.
4. Clicar **Sim** → janela de PROGRESSO (screenshot: fase + barra).
5. Esperar o fim → janela final "Atualização baixada" com
   **Reiniciar agora** / **Fechar** (screenshot).
6. Clicar **Reiniciar agora** → confirmação → **Confirmar**.
7. Guest reinicia e aplica; login de novo; conferir via SSH:
   indice.txt tem 23.json=919a364d…; versoes ativas 9.4.22/9.3.20/9.4.12.
8. Frente 1: abrir Configurações → Drivers (screenshot: ÁUDIO honesto —
   no guest QEMU a placa é analógica: FUNCIONANDO de verdade);
   bandeja → painel Som (screenshot: volume funcional, sem "Sem placa").
   Bluetooth: Configurações → Instalar bluetooth → esperar; ler
   dados/.sistema/drivers-bt.log via SSH; status depois de ~2 min.
9. Frente 2/4: abrir a IA (mascote):
   - conversa com balões (perguntar algo curto; screenshot);
   - maximizar a janela (botão do quadro) → screenshot com a conversa
     ocupando a janela toda (layout segue o tamanho);
   - Copiar conversa → no Terminal gráfico: 
     python3 /opt/propria/sistema/ia/ia_janela.py colar | head
     (confere o texto copiado);
   - Modelos: tela com instalados + sugeridos + link (screenshot);
   - Baixar o Qwen3-0.6B (639 MB) pela tela (progresso; screenshot);
   - Usar o 1.7B de volta / trocar entre instalados (screenshot);
   - Procurar: importar um .gguf de teste em Downloads (cópia do 0.6B
     com outro nome) → "Usar agora"; importar um .txt renomeado .gguf
     → recusa educada (screenshots).
10. Guardar todas as provas em build124/aceite/provas/.

## Adendo (fechamento, 2026-12-04)
- 41-52: Frente 2 (balões/cópia pelo botão) e Frente 4 (modelos, download
  real 0.6B, troca, Procurar válido/inválido) — ver NOTAS-124.md.
- 53: progresso do download de modelo iniciado pela tela de Modelos
  (correção do bug da tela).
- 60-63: Frente 3 fixture v24 — pop-up, tela final [Reiniciar agora]/
  [Fechar], confirmação, aplicação (ota.log 13:20:57, servicos 9.4.23).
- 64-67: fixture v25 — janela de progresso do download da atualização
  (barra indeterminada animada, provas 65/66) e tela final; fechada com
  [Fechar], v25 pendente no guest (teste).
- Pacote final: v23 manifesto 1eb03db4 (assinatura verificada), staging
  github-ota/v23/ com walk link manifesto-22 byte-exato (bdeb3ff3).
