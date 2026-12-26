# Infraestrutura agêntica governada — UserFreezer (v1.0.0)

Adaptação do padrão do mantenedor para a issue #151. Escopo: qualidade do desenvolvimento; não altera a proteção do Windows, serviços, volumes ou releases.

## Regras

1. SDD: registre objetivo, escopo, critérios de aceite e riscos na issue; preserve a branch principal.
2. TDD: novos testes são bem-vindos. Demonstre falha inicial e sucesso posterior sem enfraquecer os testes existentes.
3. Antes de editar/remover um teste que já consta em HEAD (inclusive C, PowerShell, shell, smoke e o runner), use o gate local. O motivo explícito deve ter pelo menos 10 caracteres, ser aprovado e persistir no histórico revisável; o override local **não é** aprovação automática.
4. Execute a suíte canônica inteira e compilação antes de declarar conclusão. Registre comando, resultado, testes não executados e limitações. A suíte vazia é rejeitada pelo `run_tests.py`; runner ausente, erro de compilação ou saída não zero bloqueiam o gate.
5. Abra PR, solicite revisão independente e aguarde aprovação humana. Nenhum merge automático. A publicação só sai depois do merge humano de um PR que muda o `VERSION`: esse merge é a autorização da release.

## Uso local (Bash ou Git Bash)

Na raiz do clone:

```bash
bash .agent/hooks/detect-stack.sh
bash .agent/hooks/block-test-edit.sh test_deepfreezer.py
# Apenas depois de aprovação explícita de uma mudança de contrato:
GOVERNED_AGENT_OVERRIDE_REASON='Contrato revisado e aprovado na issue correspondente' \
  bash .agent/hooks/block-test-edit.sh test_deepfreezer.py
bash .agent/hooks/end-of-turn-tests.sh
```

O primeiro check de edição deverá retornar 2 para teste existente sem justificativa. Novos testes e arquivos de produção são permitidos. O comando de fim de turno roda `python -m compileall -q .` e `python run_tests.py -v`, usando o mesmo interpretador. Cada comando tem limite de 280 segundos (ajustável para menos com `verify --timeout-seconds N`); timeout retorna falha auditada, abaixo do limite externo do hook. O launcher procura Python 3 e pode receber `GOVERNED_AGENT_PYTHON` com caminho do interpretador. Logs locais ficam no diretório Git retornado por `git rev-parse --git-path governed-agent/` (`events.jsonl` e `verification.log`); não versionar os logs, que podem conter dados do ambiente.

Windows sem Bash (PowerShell, Cmd ou agente sem integração nativa):

```powershell
python .agent/hooks/governed_agent.py detect
python .agent/hooks/governed_agent.py pre-edit test_deepfreezer.py
python .agent/hooks/governed_agent.py verify
```

O Python 3.8 permanece o piso do projeto. A classificação é baseada em `.agent/test-patterns.conf`. O guard verifica caminhos dentro do clone e ficheiros existentes no HEAD; após commit, os novos testes passam a estar protegidos. O modo automático do Claude Code recebe o caminho da chamada Edit/Write em JSON (ver `.claude/settings.json`); execução manual é obrigatória quando o agente não suporta hooks. Falhas externas ao script (por exemplo, o timeout imposto pelo host ou encerramento forçado do hook) não têm garantia de bloqueio em todas as versões do Claude Code. No PreToolUse, `onFailure: block` está disponível apenas em versões que suportam essa opção; confirme a versão antes de configurá-la. A configuração genérica em `agent-config/settings.json` é documentação, não um mecanismo ativo.

## Integridade em PR e CI

O check `test-integrity` compara a base comum e o HEAD do PR, incluindo modificações, remoções e renomeações (tratadas como remoção/criação) de testes existentes, mesmo que haja mudanças de produção no mesmo PR. Novos testes isolados não requerem justificativa. Quando se altera teste existente, o **último commit** deve conter um trailer explícito:

- `Test-Change: <justificativa detalhada>` para alterações mistas;
- `Test-Only: <justificativa detalhada>` para alterações somente de testes existentes.

O CI aceita ambos os trailers; a escolha coerente com o escopo é verificada pelo revisor. O CI checa presença do trailer; não certifica a qualidade do motivo nem identidade do aprovador. A revisão independente deve validar o conteúdo, incluindo mudanças nos próprios controles e no runner. Executar manualmente após commit também é possível: `python .agent/hooks/governed_agent.py integrity <base> HEAD`. A workflow `governed-agent` complementa, **não substitui**, os workflows `tests` e `build-packages`. Smoke de kernel, GUI e evidências Windows continuam conforme as regras existentes.

### Verificação local antes do push

Na raiz de cada clone, com Bash ou Git Bash e Python 3.8 ou superior, execute uma vez:

```bash
git fetch origin main
bash .agent/hooks/install-pre-push.sh
```

O instalador cria apenas o hook local `pre-push`. Se houver um hook anterior ou
`core.hooksPath` configurado, ele para sem substituir a configuração. Nesse caso,
integre `bash .agent/hooks/run-governed-agent.sh pre-push "$1"` ao hook existente,
preservando a entrada padrão completa para cada verificação e propagando falhas.

O hook valida cada branch enviada pelo SHA informado pelo Git, mesmo que outra
branch esteja aberta. Compara com a cópia local de `<remoto>/main` para cobrir
todo o PR. Atualize a referência com `git fetch origin main` antes do envio e
use um remoto nomeado. Se a base faltar, o envio fica bloqueado. Para atualizações
da própria `main`, usa o SHA anterior informado pelo servidor. Tags e exclusões
de branches ficam fora da verificação. O CI continua validando a base real do PR.

Para evitar o erro do PR #162, deixe uma linha em branco após o corpo da mensagem.
Escreva a justificativa específica em uma linha (mínimo de 10 caracteres) e agrupe
todos os trailers no bloco final, sem linhas vazias entre eles. Exemplo:

```text
Ajustar a verificação dos builds Windows

Test-Change: O novo build x86 também inclui o painel administrativo.
Co-Authored-By: Nome <nome@example.org>
```

Para conferir o último commit, rode `git log -1 --format=%B | git interpret-trailers --parse`.
Se o Git omitir a justificativa, corrija a mensagem com `git commit --amend` antes
do primeiro envio ou use um novo commit de justificativa se já publicou a branch.
Valide novamente com `python .agent/hooks/governed_agent.py integrity origin/main HEAD`.

## Limites e governança administrativa

- Hooks reduzem erros acidentais, não são uma fronteira de segurança: alterações por shell, ferramentas sem integração, mudanças na configuração ou o histórico exigem revisão e CI. O gate não comprova que nenhum teste foi enfraquecido.
- Não há aprovação por simples presença de trailer. Revisor independente e mantenedor autorizam alterações sensíveis. Não editar testes para mascarar resultados.
- Recomenda-se configurar proteção de `main`, checks obrigatórios (matriz `tests` e `test-integrity`), revisão independente e restrição de push direto. Essa configuração é administrativa e não é aplicada por esta entrega.
- Fim de turno com dependência ausente ou falha é bloqueado. Se o ambiente impedir execução, registrar status **pendente**; não declarar conclusão. Em caso de falha persistente, interrompa manualmente a sessão e registre pendência; jamais declare o turno aprovado. Quando o agente não implementa `Stop`, executar o check manualmente antes do encerramento.
- Nenhum teste local ou CI moderno comprova por si só boot/rollback em Windows 7/10/11; não alterar os aceites #49/#54/#63/#56/#150.
