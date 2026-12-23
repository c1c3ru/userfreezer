# UserFreezer — regras de trabalho agêntico

Adote `GOVERNED-AGENT.md` em cada tarefa deste repositório.

- Trabalhe em branch isolada; nunca faça merge, release ou altere permissões sem autorização do mantenedor.
- Preserve testes existentes. Antes de editar/remover um, execute `.agent/hooks/block-test-edit.sh <caminho>`; se houver motivo aprovado, registre-o conforme a especificação. Novos testes de regressão são permitidos e devem demonstrar o RED antes da implementação.
- Antes de encerrar uma tarefa como concluída, execute `.agent/hooks/end-of-turn-tests.sh` (ou `python .agent/hooks/governed_agent.py verify` em Windows sem Bash). Não trate falha, ausência de runner ou teste não executado como aprovação.
- Preserve a matriz CI atual e os gates de release. Não confunda saúde da aplicação, proteção OS-level e teste de VM.
- Solicite revisão independente do diff e registre evidências, limitações e aprovação humana antes de merge.
- Os hooks locais não substituem revisão nem proteção de branch. Não altere testes, runner ou controles para obter sucesso artificial.
