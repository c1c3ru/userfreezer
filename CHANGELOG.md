# Histórico de mudanças

As versões anteriores à v0.1.6 não têm notas escritas; o que entrou nelas
está nos commits e nos pacotes da página de
[Releases](https://github.com/c1c3ru/userfreezer/releases).

## v0.2.0-rc.2

**Pré-lançamento para testes humanos. NÃO é release estável nem
certificação de proteção de disco.** O serviço continua sem reverter
arquivos criados pelo Explorer ou na Área de Trabalho, como observado no
teste da rc.1. A v0.2.0 estável permanece bloqueada até haver evidências
reais das issues #63, #49, #54 e #56.

### Instalação no Windows com duplo clique

- O duplo clique no `.exe` agora instala e inicia o serviço, pedindo
  autorização de administrador, em vez de só abrir o painel (PR #166).
- Se o serviço já existe e está parado, o duplo clique o inicia; se já
  está rodando, só abre o painel. Se a autorização for recusada ou algo
  falhar, uma mensagem mostra o motivo.
- Numa instalação nova, a lista de pastas começa vazia: preencha
  `targets` em `C:\ProgramData\DeepFreezer\config.json` e reinicie o
  serviço.
- **Quem já tem uma versão instalada precisa desinstalar antes**, com o
  `uninstall.bat`. O duplo clique não troca o `.exe` já instalado. O
  `config.json` é mantido.

### Painel e diagnóstico

- O painel avisa que não protege gravações do Explorer e mostra a edição
  do Windows com a capacidade declarada, sem afirmar que há proteção
  ativa (PRs #144 e #161).
- Novo diálogo "Escolher modo de proteção", que grava apenas uma proposta
  inativa. O agendamento do UWF é experimental, só para VM de
  laboratório, e vem desabilitado (PR #144).
- O painel sinaliza pouco espaço livre no volume do overlay (PR #161).
- Edições e builds desconhecidos do Windows deixam de receber
  recomendação de proteção (PR #159).
- Novo `diagnose_protection.ps1`, somente leitura, no pacote de scripts
  (PR #144).

### O que ainda precisa de teste em máquina real

- A tela de autorização do Windows no duplo clique: o CI instala e inicia
  o serviço num Windows real, mas já roda como administrador.
- O `.exe` de Windows 7/8, que nunca foi executado nesses sistemas.
- `thaw(commit=True)` com operações pendentes no Windows continua
  bloqueado por segurança.

## v0.2.0-rc.1

**Pré-lançamento de testes humanos da v0.2.0. NÃO é release estável nem
certificação de proteção de disco.** O pacote Debian usa a versão
`0.2.0~rc1`, que permite upgrade posterior para `0.2.0`; o identificador
público do GitHub é `v0.2.0-rc.1`. A publicação estável v0.2.0 permanece
bloqueada por `docs/V020_RELEASE_ACCEPTANCE.json` até haver evidências reais
das issues #63, #49, #54 e #56.

### Entregas para avaliação humana

- **#63 NT/Windows:** executor e checkpoints de intenção/progresso nativos
  experimentais, validação de identidade da raiz/overlay, inspeção forense
  e encerramento administrativo append-only sem rearmar commits. O core
  dispõe de `inspect_windows_native_commit_safety()` somente leitura.
  **`thaw(commit=True)` com operações pendentes no Windows permanece
  BLOQUEADO por segurança**. Testar o bloqueio sem adulterar dados reais.
- **#49 Linux:** mecanismo opcional de OverlayFS por diretório e unit systemd
  desabilitada por padrão, com verificador de reboot Linux em duas fases.
  Não protege a raiz do SO nem garante ativação antes de qualquer escritor.
- **#54 VMs:** ferramentas de diagnóstico/dry-run UWF/EWF/FBWF e VHDX/WinPE
  com verificações fail-closed, ainda exigindo provas reais de boot,
  exclusões, rollback e recuperação. Não executar em máquina de produção.
- **#56 UX/IPC:** painel multi-alvo, suporte a overlays personalizados,
  autorização de ações administrativas e exportação de diagnóstico
  anonimizado para revisão. UAC e Named Pipe devem ser verificados em
  sessão gráfica real Windows 7 SP1.
- **Qualidade:** testes Linux e Windows Python 3.8/3.12, builds do serviço
  Windows 7/8 (Python 3.8), Windows 10/11, pacote Debian, scripts de
  instalação, tooling OS-level, hashes SHA-256 e SBOM SPDX no fluxo
  de release. O binário Win7 construído no runner moderno ainda NÃO
  demonstra compatibilidade funcional em Windows 7 SP1 real.

### Testes que precisamos receber

Utilizar VMs descartáveis com snapshots, não uma máquina de uso diário.
Começar pelo pacote apropriado em
`docs/V020_HUMAN_TEST_PLAN.md`, executar os roteiros das issues e anexar
às respectivas issues logs, hashes, versão/edição do SO e screenshots sem
dados pessoais. Para sistemas Windows 7 comum, proteção OS-level por
UWF/VHDX **não deve ser anunciada como suportada**.

**ATENÇÃO:** uma instalação que inicia não significa que o sistema está
protegido de escritas de terceiros. O serviço continua *application-level*
sem filtro de kernel, salvo configuração OS-level explícita e validada
na plataforma adequada. Não confundir estado `healthy` com proteção
integral do disco.

## v0.1.13

**Release intermediária para validação da consolidação v0.2.0.**
Esta versão não fecha as issues #63, #49, #54 e #56. A compilação do
executável Windows 7 usa Python 3.8 no runner moderno; o comportamento
no Windows 7 SP1 real ainda exige teste manual do mantenedor.

### Segurança Windows e engenharia de handles (#63)

- PRs #100, #101 e #103: provas com handles NT relativos de criação
  de diretórios, exclusão de arquivo, renomeação/substituição e
  remoção de diretório vazio sob troca por junction.
- PRs #105 e #106: enumeração e exclusão recursiva com handles NT,
  limites de profundidade/entradas e recusa de reparse points.
- PR #108: protótipo `nt_commit_experimental.py` executa plano
  end-to-end (W/M/F/D) sem pathname fallback, em módulo isolado, e
  relata falhas parciais sem alegar rollback.
- PR #109: 12 rodadas verificáveis de troca de diretório/junction
  executadas em outro processo, com sentinela externa preservada.

**AVISO:** `thaw --commit` com operações pendentes no Windows
**permanece desabilitado por segurança**. O protótipo não é chamado
pelo core, IPC nem pela UI. Para reativar, ainda faltam raiz confiável,
validação de ACL/UNC, auditoria, stress mais amplo e Windows 7 SP1
real, antes de garantir ausência de TOCTOU.

### Linux OS-level por diretório (#49)

- PR #102: `deepfreezer-overlayfs@.service` incluída no .deb,
  **DESABILITADA por padrão**. O administrador deve optar
  explicitamente, inicialmente apenas em VM.
- PR #104: exige ancestrais e alvo root-owned e sem escrita insegura,
  salvo `/tmp` root-owned com sticky bit; evita sobreposição com
  targets do daemon application-level.
- Continua limitado a diretórios permitidos. **Não protege `/` nem
  intercepta gravações anteriores à ativação da unit.** Reboot e
  recuperação de VM não foram comprovados.

### Testes e documentação

- Linux: testes unitários, montagem kernel OverlayFS real e teste da UI
  Tk/Xvfb.
- Windows: Python 3.8/3.12, Named Pipe/serviço, interface Tk e
  testes de segurança nativos. Isso não equivale a Win7 SP1 real.
- Documentação central de conclusão:
  `docs/STATUS_CONSOLIDACAO_V020.md`; roteiro de VM:
  `docs/WIN7_MANUAL_TEST.md`.
- #54 (UWF/EWF/VHDX em VM) e #56 (GUI/UAC Win7) continuam
  pendentes de evidências. Nenhum filtro ou boot é alterado no CI.

## v0.1.12

**Correção de segurança com alteração intencional de comportamento no
Windows:** a operação `thaw(commit=True)` com operações pendentes fica
**desabilitada no Windows** enquanto não existir um backend que garanta
isolamento contra trocas concorrentes de diretórios/junctions. O
journal e o overlay são preservados em caso de recusa; `thaw(commit=False)`
continua disponível. Isso evita aplicar um commit potencialmente
inseguro, mas **não resolve a #63**, que segue aberta.

### Entregas desde v0.1.11

- **#63 / PR #87:** bloqueio fail-closed do commit Windows e testes
  cobrindo preservação da árvore, journal e descarte; UI explica a
  indisponibilidade sem elevar privilégios. Commit Linux continua
  disponível via chamadas relativas a `dir_fd`.
- **#49 / PR #88:** teste real no kernel Linux monta OverlayFS por
  diretório em VM de CI, escreve fora da API via shell e confirma
  que modificações desaparecem após `umount` sem alterar o baseline.
  **Não** é teste de reboot/recuperação do SO inteiro.
- **#53 / PR #89:** integração de Named Pipe com token Windows
  realmente restrito, comprovando que usuário sem SID administrativo
  não consegue executar `freeze`. IPC considerado implementado,
  mas testes Win7 SP1 com UAC permanecem manuais.
- **#56 / PR #90:** autostart da bandeja no perfil do usuário
  (XDG/Linux, HKCU/Windows), testes de segurança da UI e screenshot
  de painel Tk real sob Xvfb no CI. Interface gráfica Windows 7
  precisa de validação pelo mantenedor.
- **#54 / PR #91:** `vm_probe.ps1` passou a exigir prova de boot
  posterior ao preparo antes de declarar escrita externa revertida.
  Também foi corrigida a leitura de linhas do registro em PowerShell
  legado; CI Windows verifica que apagar a sentinela sem reiniciar
  **não** produz falso PASS.

### Compatibilidade e limitações

- Dois executáveis Windows: 10/11 e 7/8 (Python 3.8). A compilação
  Win7 não substitui instalação/teste em Windows 7 SP1 real.
- Windows 7 comum segue sem estratégia OS-level suportada pelo projeto.
  Não executar provisionamento VHDX nessa plataforma.
- Estratégias Windows UWF/EWF/FBWF/VHDX e rollback/boot exigem teste
  em VM com snapshots; o núcleo API permanece *application-level*.
- O modo Linux OverlayFS é opcional por diretório, não protege
  a raiz e não é ativado automaticamente.
- Issues #49, #54, #56 e #63 permanecem abertas até seus demais
  critérios; documentar resultados de VM em
  `docs/WIN7_MANUAL_TEST.md`.

## v0.1.11

**Atualização de segurança do IPC Unix e aviso importante sobre commits Windows.**

### Corrigido

- **#53:** o broker Unix agora recusa diretórios do socket que não sejam
  propriedade do processo servidor, ancestrais simbólicos e diretórios
  graváveis por terceiros sem sticky bit; na finalização, remove apenas
  o inode do socket que ele próprio publicou. Testes cobrem diretório
  inseguro, ancestral simbólico e cenário válido. Compatível com
  Python 3.8 e sem dependências novas.
- **#49 — diagnóstico de OverlayFS Linux:** um diretório comum existente
  não é mais apresentado como `configured` sem montagem; a consulta
  retorna `inactive` até haver uma montagem detectada. Esse ajuste
  elimina falso positivo de proteção, sem substituir ensaio de escrita
  externa e reboot em VM.
- **#63 — aviso de segurança:** um teste de renomeação feito por outro
  processo identificou que os handles Win32 existentes **não impedem,
  por si sós, todas as renomeações concorrentes**. A hipótese de
  proteção completa contra TOCTOU foi retirada da documentação e
  permanece como trabalho aberto na
  [issue #63](https://github.com/c1c3ru/userfreezer/issues/63),
  com teste reproduzível no
  [PR #84](https://github.com/c1c3ru/userfreezer/pull/84).

### Recomendações e limitações

- **Não executar `thaw --commit` em diretórios Windows onde outro
  processo não confiável possa alterar os caminhos simultaneamente.**
  O suporte a esse modelo de adversário NÃO está comprovado. Use
  descarte de overlay ou mantenha o alvo sob controle administrativo
  até que a implementação de commits por handles relativos seguros
  esteja concluída e testada.
- O núcleo continua *application-level*. O modo OS-level por diretório
  Linux é experimental e não é proteção da raiz do SO; os scripts
  Windows de filtro/boot exigem validação em VM e podem não ser
  suportados em todas as edições.
- O executável Windows 7/8 é compilado com Python 3.8, mas o teste
  nativo em Windows 7 SP1 fica a cargo do mantenedor. Builds e CI no
  Windows moderno não substituem essa evidência.
- Os arquivos são publicados com verificações de versão, hashes
  `SHA256SUMS`, metadados SPDX e proveniência do GitHub Actions.
  Use apenas os arquivos desta versão, não renomeie os pacotes da
  v0.1.9.

## v0.1.10

**Release corretiva de v0.1.9.** A tag pública `v0.1.9` foi criada
com versão interna 0.1.8 e pacote Debian incorreto. Esta versão é
reconstruída a partir do código testado, **sem apagar nem reescrever
a tag anterior**. Não use `deepfreezer_0.1.8_all.deb` anunciado como v0.1.9.

### Correções e funcionalidades

- **#52:** resolvidos diretórios implícitos do overlay em `exists`,
  `is_dir`, `iterdir` e exclusões/recriação de ancestrais.
- **#51:** relatório de saúde do enforcement por alvo, com data UTC e
  `healthy/degraded/error`, protegido por permissões/ACL. `Running`
  sozinho não comprova proteção ativa.
- **#63:** commit Windows agora usa handles Win32 para fixar diretórios
  ancestrais durante operações, protegendo contra troca por junction;
  a auditoria de concorrência e o teste Win7 SP1 real ainda são necessários.
- **#53:** IPC administrativo local com credenciais do sistema
  operacional: Unix socket/`SO_PEERCRED` no Linux e Named Pipe com ACL
  e impersonation de token Windows. O serviço valida alvos e comandos,
  e `commit/discard` exigem desafios de uso único.
- **#56:** bandeja e painel multialvos integrados ao IPC; consulta de
  estado, problemas por alvo, mudanças pendentes, tamanho do overlay,
  exportação de diagnóstico e confirmações explícitas. A elevação
  ocorre por UAC ou polkit, sem tornar a janela inteira privilegiada.
- **#49/#54:** ferramentas de inspeção e roteiro manual para testar
  escritas externas e rollback em VM, verificação de falhas nativas de
  UWF/EWF/FBWF. Também há um **modo opcional Linux baseado no OverlayFS
  do kernel**, limitado a diretórios de teste, com upperdir em tmpfs,
  sem ativação automática. **Windows 7 comum não recebe suporte VHDX**;
  somente edições Embedded com filtro existente podem receber EWF/FBWF.
- **#55:** builds versionados verificam testes Windows/Linux (Python
  3.8/3.12), geração de pacote Debian, executáveis distintos Windows,
  instalação real do serviço no CI, hashes SHA-256, SPDX de nível
  artefato, dependências de build fixadas e proveniência do GitHub
  Actions. A publicação recusa sobrescrever tags existentes.

### Segurança, suporte e limitações

- **Escopo efetivo atualmente: application-level.** Sem UWF/EWF/FBWF
  ou outro mecanismo OS-level demonstravelmente ativo, alterações
  feitas diretamente por Explorer, editores e outras aplicações **não**
  são interceptadas pelo núcleo.
- O executável `deepfreezer_service_windows-7-8.exe` é construído
  com Python 3.8 e toolchain legado; **é preciso validar em uma VM
  Windows 7 SP1 real**. Os testes automatizados Windows executam
  em Windows moderno, mesmo com Python 3.8.
- A proteção completa contra todas as corridas de junction/links em
  Windows permanece sujeita a stress tests e revisão na
  [#63](https://github.com/c1c3ru/userfreezer/issues/63).
- **Ações administrativas**: UAC/polkit e direitos do serviço são
  necessários. Não reduzir ACL de `config.json`, overlay ou arquivos
  de serviço para fazer o painel funcionar.
- **Migração**: os overlays têm lock externo e payloads imutáveis.
  Pare serviços antigos antes de atualizar; não faça downgrade com
  operações pendentes. `thaw(commit=True)` continua sem transação
  multi-arquivo: falhas no meio podem produzir commit parcial.
- O painel gráfico, a operação UAC e o comportamento de boot/rollback
  OS-level precisam de ensaios manuais nas VMs alvo antes de uso em
  produção. Consulte `docs/WIN7_MANUAL_TEST.md` e
  `ui/README.md`.
- **#64:** a v0.1.9 inconsistente permanece publicada para auditoria;
  esta v0.1.10 a substitui na distribuição, sem retagging silencioso.

## v0.1.9

Atualização de segurança e recuperação do congelamento em nível de aplicação.
Os serviços continuam gerenciando apenas operações feitas através da API do
DeepFreezer; **esta versão não intercepta gravações externas de outros processos**.

### Corrigido

- **#50 — Configuração no Windows:** o instalador cria `config.json` em
  UTF-8 sem BOM inclusive no PowerShell antigo, e o serviço continua lendo
  arquivos legados que contêm BOM. Mantido o código compatível com Python 3.8.
- **#45 — Lock após encerramento inesperado:** o lock passa a usar travamento
  pelo sistema operacional (`msvcrt.locking` no Windows,
  `fcntl.flock` no Linux), liberado quando o processo termina.
- **#46 — Integridade de escritas repetidas:** cada operação confirmada usa
  payload próprio; o journal aponta para essa versão, sem permitir que
  uma gravação interrompida altere a última versão confirmada. Leitura
  de journals antigos preservada.
- **#47 — Isolamento do commit:** validação dos caminhos, bloqueio de
  symlinks/junctions/reparse points detectados e operações POSIX via
  `dir_fd`/`O_NOFOLLOW` para reduzir escape da árvore protegida.
- **#48 — Descarte do overlay:** erro de remoção deixa de ser ignorado.
  A trava é externa ao diretório de overlay e o marcador
  `<overlay>.discarding` permite continuar a limpeza após interrupção.
- **CI:** corrigido fixture de recuperação de journal após a evolução
  do formato; a suíte foi executada em Windows e Linux com Python
  3.8 e 3.12.

### Compatibilidade e limitações

- **Windows 7/8:** permanece disponível a variante compilada com Python 3.8
  (`deepfreezer_service_windows-7-8.exe`). A suíte passou no runner
  Windows com Python 3.8, mas **o executável ainda não foi testado
  em Windows 7 real/VM**. Validar antes de uso em produção.
- **Segurança Windows:** a troca concorrente de diretórios por junctions
  ainda exige hardening nativo baseado em handles; acompanhamento na
  [issue #63](https://github.com/c1c3ru/userfreezer/issues/63).
- **Mudança de layout:** a trava do núcleo agora fica em
  `<overlay>.lock`, ao lado do overlay, e pode permanecer após
  `thaw()`. Não apague o arquivo de lock enquanto alguma instância
  estiver ativa; não execute versões antiga e nova simultaneamente.
- **Downgrade:** versões antigas do núcleo não interpretam payloads
  versionados novos. Não fazer downgrade com overlay pendente sem
  primeiro documentar/recuperar seu estado.
- **Escopo:** operações `thaw(commit=True)` não implementam transação
  multi-arquivo; um erro de I/O durante commit pode deixar aplicação
  parcial, mesmo quando o erro é corretamente sinalizado.

### Nota de publicação

A tag v0.1.9 foi criada antes de VERSION e deste changelog serem
atualizados, gerando inicialmente o artefato
`deepfreezer_0.1.8_all.deb`. A correção e a retificação da release
estão acompanhadas na [issue #64](https://github.com/c1c3ru/userfreezer/issues/64);
**não renomeie o .deb antigo como se fosse a versão 0.1.9**.

## v0.1.8

Corrige a falha de inicialização do serviço no Windows. Quem viu o
`Start-Service DeepFreezer` falhar com o evento 7009 deve atualizar o
`.exe` e reinstalar; quem já tem o serviço rodando não precisa fazer
nada.

### Corrigido

- **O serviço não iniciava em algumas máquinas Windows 10**, com o evento
  7009 no Visualizador de Eventos ("Tempo limite (30000 ms) atingido ao
  aguardar a conexão do serviço DeepFreezer"), sem traceback do Python e
  sem nada no `deepfreezer.log`. O programa decidia, antes de se
  apresentar ao Windows, se tinha sido aberto com duplo clique, e nessa
  decisão abria uma janela de aviso. Num serviço essa janela abre numa
  área de trabalho invisível: ninguém pode fechá-la, o processo fica
  parado esperando e o Windows desiste em 30 segundos. A decisão
  dependia da variável `SESSIONNAME`, que o serviço herda quando ela
  existe no ambiente de sistema — por isso a falha acontecia em algumas
  máquinas e não em outras. Agora o programa se apresenta ao Windows
  primeiro e só mostra a janela se descobrir, pelo erro que o próprio
  Windows devolve, que ninguém o iniciou como serviço.

### Adicionado

- **7 testes do despacho do serviço Windows**, que rodam em qualquer
  sistema (os módulos do pywin32 são substituídos por dublês) e checam a
  ordem das chamadas. Um deles é o guarda desta regressão: com
  `SESSIONNAME` presente, nenhuma janela pode abrir. Com os anteriores,
  são 70 testes no total.

## v0.1.7

Versão de embalagem: o programa em si não mudou desde a v0.1.6, só o
nome dos arquivos publicados e o caminho de instalação no Windows. Quem
já tem o serviço instalado e funcionando não precisa fazer nada.

### Alterado

- **O nome de cada `.exe` agora diz para qual Windows ele serve.** Eram
  `deepfreezer_service.exe` e `deepfreezer_service_win7.exe`, e não dava
  para saber pelo nome que o primeiro é o de Windows 10 e 11. Passaram a
  ser `deepfreezer_service_windows-10-11.exe` e
  `deepfreezer_service_windows-7-8.exe`. Toda release passa a trazer, no
  fim das notas, uma tabela dizendo qual arquivo baixar para cada
  sistema.
- **Não é mais preciso renomear o `.exe` no Windows 7.** Antes, quem
  usava o binário de Windows 7 tinha que renomeá-lo para
  `deepfreezer_service.exe` antes de instalar. Agora o instalador aceita
  os dois nomes novos e os dois antigos e, se os dois estiverem na mesma
  pasta, escolhe sozinho o certo para o Windows em que está rodando.
  Avisa também quando o `.exe` de 10/11 foi posto num Windows mais
  antigo, em vez de deixar o serviço falhar sem explicação.

## v0.1.6

Versão de correções e testes. Nada muda na forma de usar: quem está na
v0.1.5 pode atualizar sem mexer em configuração nem no overlay já
existente.

### Corrigido

- **Descongelar deixava o alvo travado no Windows.** O `thaw()` apagava a
  pasta do overlay enquanto ainda segurava o arquivo de trava lá dentro.
  No Linux isso passa batido, mas o Windows não deixa apagar arquivo
  aberto, então a pasta sobrava pela metade e, na próxima vez que o mesmo
  alvo era aberto, o programa reclamava de overlay corrompido e só voltava
  a funcionar apagando a sobra na mão. Agora a trava é solta antes de
  apagar.
- **`write('')` e `write('/')` estouravam um erro confuso.** Escrever num
  caminho vazio ou só com a barra escapava da validação e terminava num
  `NotADirectoryError` vindo de dentro do código, sem explicar nada. Agora
  dá a mesma mensagem clara de caminho inválido que os outros comandos já
  davam.

### Adicionado

- **47 testes do núcleo de congelamento**, cobrindo congelar, escrever no
  overlay com o disco intacto, descongelar, gravar as mudanças de verdade
  e recuperar o journal depois de uma queda. Com os testes já existentes
  da detecção de Windows, são 63 no total, e rodam com `python run_tests.py`.
- **Verificação automática a cada envio de código**, rodando essa suíte em
  Linux e Windows, no Python 3.8 e no 3.12, a cada push e a cada pull
  request na `main`.
