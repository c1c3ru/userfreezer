# v0.2.0 — gate de aceite com evidências de VM

**Estado atual:**A prévia de teste humano `v0.2.0-rc.2` é publicada como **prerelease**
com versão Debian `0.2.0~rc2`, sem liberar os requisitos da v0.2.0 estável.
Consulte [roteiro de teste da RC](V020_HUMAN_TEST_PLAN.md); os registros
`verified` só devem ser alterados após as provas reais das VMs.

 todos os quatro critérios documentais estão PENDENTES em
`docs/V020_RELEASE_ACCEPTANCE.json`. A release v0.2.0 não está autorizada.
O check automatizado no job de publicação usa
`packaging/release_acceptance_gate.py`; builds e testes de PR continuam
disponíveis e versões anteriores (como v0.1.13) não são afetadas.

## Critérios de aceite por issue

| Issue | Evidência externa obrigatória antes de marcar verified |
| --- | --- |
| #63 | Ensaio pós-reboot em VM licenciada Windows 7 SP1, hashes dos bytes INTENT/STARTED, boot WMI DMTF, recuperação de falha real, ACL/identidade/cadastro NT e autorização do serviço. Desbloqueio de commit requer revisão independente; artefato experimental não basta. |
| #49 | VM Linux com OverlayFS montado no boot, boot_id anterior/posterior e escrita externa descartada, baseline preservado, ordem de ativação, rollback e exclusões. Diferenciar proteção por diretório de rootfs. |
| #54 | VMs licenciadas para UWF (Windows Enterprise), EWF/FBWF (Windows Embedded 7 quando presente) e VHDX/WinPE nas edições realmente suportadas. Provar boot, filtro ativo, sentinela externa, exclusões, desativação e recuperação. Não testar VHDX de projeto em Win7 comum. |
| #56 | Sessão gráfica real Windows 7 SP1: conta comum sem privilégio, UAC negado/aprovado, Named Pipe e autorização por token, multialvos, overlay personalizado, captura da GUI e operação de descarte com baseline intacto. |

Referências: `docs/WIN7_NT_COMMIT_CRASH_RECOVERY.md`,
`docs/LINUX_OVERLAYFS_VM.md`, `docs/OS_LEVEL_VALIDATION.md`,
`docs/WIN7_MANUAL_TEST.md`, `ui/README.md`.

## Encaminhamento das evidências

1. Fazer snapshot, executar os roteiros nas VMs descartáveis e preservar
   outputs originais em meio independente, com SHA-256 do binário, logs,
   OS/edição/build e informações de reboot reais. Não anexar dados pessoais,
   hashes privados de senha, tokens ou caminhos sensíveis.
2. Em cada issue, comentar o resultado e anexar as provas correspondentes.
   O comentário deve ter URL no formato
   `https://github.com/c1c3ru/userfreezer/issues/63#issuecomment-12345`,
   substituindo a issue e ID pelo comentário real.
3. Após revisão técnica **humana e independente**, alterar a issue
   correspondente no JSON de `pending` para `verified` e inserir uma
   lista das URLs dos comentários de evidência dessa mesma issue. Repita
   em `editions` a URL do teste feito em cada edição.
4. Após as quatro verificadas, registrar `review.approved=true`,
   `review.reviewer` com um identificador de conta GitHub e
   `review.approval_url` apontando para o comentário de aprovação.
5. Abrir PR para revisão das mudanças no JSON com checks e branch de
   release protegidos. Não gerar tag antes do aceite e da conferência
   de binários, changelog, hashes, SPDX e permissões da publicação.

O validador checa apenas esquema, vínculos de URLs e campos esperados;
**não acessa nem autentica os anexos, identidades de aprovadores, sistemas
operacionais ou boot de VM**. Somente proteção de branch, revisão humana e
controle de acesso ao repositório mitigam alterações fraudulentas do
manifesto. Sua função é impedir publicação ACIDENTAL enquanto itens seguem
pendentes, não substituir segurança operacional/criptográfica.

Verificar o gate localmente:

    python3 packaging/release_acceptance_gate.py --version 0.2.0 --record docs/V020_RELEASE_ACCEPTANCE.json

Ele deve retornar código 2 com RELEASE BLOCKED até a revisão de todos
os critérios. A execução para `--version 0.1.13` deve retornar código 0.

## Manifesto schema 2, com edição do Windows

Toda versão estável, inclusive a v0.2.0, usa o schema 2, que lista em
`editions` cada edição do Windows anunciada. O schema 1 não é mais aceito.

```json
"platform": "windows",
"capabilities": ["windows-uwf-ewf-vhdx-protection"],
"editions": [
  {
    "windows_version": "10",
    "edition": "Education",
    "evidence": ["https://github.com/c1c3ru/userfreezer/issues/54#issuecomment-12345"]
  }
]
```

- `windows_version` é `7` (SP1), `10` ou `11`; `edition` é o `EditionID` do
  registro, reconhecido por `packaging/windows/os_detect.py`.
- Em `editions`, cada URL de `evidence` deve constar em `issues` na #54
  para UWF, EWF/FBWF ou VHDX, ou na #150 para o filtro nativo do Windows 7.
  As provas gerais das issues #49, #56 e #63 continuam obrigatórias para
  a v0.2.0 e não servem como prova de proteção de uma edição.
- Use comentários distintos para cada combinação de versão e edição.
  Mesmo quando um relatório reúne vários ensaios, registre um comentário
  por combinação com o resultado correspondente. Repetir uma URL entre
  combinações ou deixar a lista vazia bloqueia a publicação.
- Toda capacidade Windows precisa de ao menos uma edição. Edição
  desconhecida, repetida ou fora da capacidade anunciada é recusada.
- O Windows 7 comum só entra com `windows7-native-volume-filter` (#150); o
  Embedded, só com `windows-uwf-ewf-vhdx-protection`.
- Em releases Linux, `editions` é uma lista vazia.
- A v0.2.0 sempre exige #63, #49, #54 e #56, mesmo que anuncie menos.
- `artifacts` traz o SHA-256 dos binários homologados. O registro atual aponta
  para os da `v0.2.0-rc.2`; atualize-o se o teste usar outro build.

O registro da v0.2.0 começa só com o Windows 10 Education, ainda sem evidência
vinculada. Acrescente outras edições quando forem testadas.

O gate confere os vínculos, não o conteúdo: cabe ao revisor humano confirmar
que o comentário descreve um teste feito naquela edição.

A execução de VM não está disponível no runner GitHub moderno nem nesta
sessão. **Não** fechar issues nem definir `verified` a partir somente de
CI Python Windows 3.8, mocks ou documentação.
