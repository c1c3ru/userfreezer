# DeepFreezer no Windows

**Duplo clique no `.exe` instala e inicia o serviço.** Ele pede
autorização de administrador (UAC), copia a si mesmo para
`C:\Program Files\DeepFreezer`, registra o serviço com início automático,
inicia e abre o painel. Com o serviço já rodando, só abre o painel; com
ele parado, pede autorização e inicia, sem trocar o `.exe` instalado (para
atualizar a versão, use `uninstall.bat` antes).

É o serviço, rodando no boot, que descarta as mudanças da sessão anterior
e recongela — e só das pastas listadas em `config.json`, que nasce vazio
numa instalação nova. Preencha `targets` e reinicie o serviço.

Quem só quer o passo a passo — baixar, instalar, configurar, iniciar,
testar e desinstalar, numa página só — pode ir direto ao
[INSTALACAO-WINDOWS.md](INSTALACAO-WINDOWS.md). Este README continua
sendo a referência completa, incluindo a proteção a nível de SO.

## Assistente C: + area persistente

A GUI agora sugere C: e volume persistente distinto D:. Exige backup e
consentimento para EXPORTAR PROPOSTA INATIVA; ainda nao aplica UWF via
GUI nem protege Windows 7 comum. No pacote ZIP OS-level ha script
uwf_lab_stage.ps1 para ativacao EXPLICITA em VM Windows 10/11 compativel
com UWF ja presente, e verifica o estado nativo antes/depois de reboot.

Ver [roteiro completo](../../docs/OS_LEVEL_OFFLINE_C_DRIVE_SETUP.md).

## Qual `.exe` baixar

**Prévia
**Ensaio de VM com arquivo na Area de Trabalho:** por padrao, a instalacao
cria `targets: []` e NAO ativa filtro de disco. Arquivos criados pelo
Explorer continuam apos reboot. O painel mostra escolha de sistema,
perfil ou pasta, mas a selecao NAO ativa protecao real do Windows.
Consulte [estado real e escolha de modo](../../docs/WINDOWS_PROTECTION_SCOPE_GUI.md)
e execute `diagnose_protection.ps1` no PowerShell para identificar o modo.

 v0.2.0-rc.2 para avaliação humana:** antes de usar os pacotes
consultar [roteiro de VM da RC](../../docs/V020_HUMAN_TEST_PLAN.md),
confirmar SHA256SUMS e montar snapshot. O Windows 7 SP1 real continua sem
certificação; o `thaw --commit` Windows segue bloqueado por segurança.



São publicados dois, e o nome do arquivo já diz para qual Windows cada
um serve:

| Seu sistema | Baixe |
| --- | --- |
| Windows 11 | `deepfreezer_service_windows-10-11.exe` |
| Windows 10 | `deepfreezer_service_windows-10-11.exe` |
| Windows 8 / 8.1 | `deepfreezer_service_windows-7-8.exe` |
| Windows 7 | `deepfreezer_service_windows-7-8.exe` |

**Não é preciso renomear nada.** O `install_service_exe.ps1` aceita os
dois nomes (e os antigos `deepfreezer_service.exe` /
`deepfreezer_service_win7.exe`, usados até a v0.1.6) e, se os dois
estiverem na mesma pasta, escolhe sozinho pelo número de build do
Windows em que está rodando. O binário instalado em
`C:\Program Files\DeepFreezer` sempre se chama
`deepfreezer_service.exe`, venha de qual arquivo vier, então o
`-Uninstall` funciona igual nos dois casos.

**Por que dois.** O de 10/11 é compilado com Python 3.11, e o Python
deixou de suportar Windows 7 a partir da versão 3.9 (3.8 foi a última
compatível) — nele o processo simplesmente não inicia, independente de
qualquer script. O de 7/8 é o mesmo programa compilado à parte com
Python 3.8. Em Windows 8.1 os dois tendem a funcionar; a tabela manda o
de 7/8 por ser o mais conservador. **O `.exe` de Windows 7/8 nunca foi
validado numa máquina Windows 7 real** — se mesmo assim não iniciar, o
próximo suspeito é o bootloader do PyInstaller (versões recentes também
podem ter deixado de suportar Windows 7), não mais o Python.

## Instalando o serviço a partir do `.exe` baixado (sem Python)

Jeito mais simples: baixe o `.exe` da sua versão do Windows (ver a
tabela acima) e dê **duplo clique nele**. A partir daí falta só preencher
o `config.json` e reiniciar o serviço.

Pelos scripts, que instalam sem iniciar: baixe o `.exe`, `install.bat` e `install_service_exe.ps1` da página de
Releases (os scripts estão todos juntos no zip
`deepfreezer-windows-service-scripts.zip`), coloque tudo **na
mesma pasta** e dê **duplo clique em `install.bat`**. Ele pede
elevação (UAC) sozinho e chama `install_service_exe.ps1` com
`-ExecutionPolicy Bypass`, sem precisar abrir PowerShell manualmente
nem lidar com política de execução de script. `uninstall.bat` remove.

Isso existe porque rodar `install_service_exe.ps1` manualmente tem uma
cilada comum do PowerShell: digitar só o nome do script (sem `.\` na
frente) dá "não é reconhecido como cmdlet...", mesmo com o arquivo bem
ali. Se preferir fazer manual mesmo assim, abra o PowerShell **como
Administrador**, entre na pasta (`cd`) e rode:

```
.\install_service_exe.ps1
.\install_service_exe.ps1 -Uninstall
```

## Instalando a partir do código-fonte (Python + pywin32 instalados)

Duas formas de registrar o serviço a partir do repositório clonado —
escolha uma. Ambas pedem PowerShell **elevado** (Administrador).

### 1. pywin32 (serviço nativo)

```
.\install_service_pywin32.ps1
.\install_service_pywin32.ps1 -Uninstall
```

Roda como serviço `DeepFreezer` (classe `win32serviceutil.ServiceFramework`
em `deepfreezer_service.py`), sob a conta `LocalSystem` (`NT AUTHORITY\SYSTEM`).

### 2. NSSM (sem pywin32 na máquina alvo)

Requer o utilitário [NSSM](https://nssm.cc) (`nssm.exe`) no PATH da máquina alvo.
O mesmo `deepfreezer_service.py`/`.exe` roda em modo `--foreground`
(só faz o enforcement e fica residente) e o NSSM cuida do ciclo de
vida do processo.

```
.\install_service_nssm.ps1 -PythonExe "C:\Python312\python.exe"
```

Em todos os casos, o serviço ao iniciar: para cada alvo do config
descarta o overlay da sessão anterior (thaw sem commit), recongela a
árvore e restringe a ACL do overlay (`icacls`) a Administradores e
SYSTEM — ver `harden_acl.ps1` para reaplicar isso manualmente.

**Importante — o que o serviço não faz:** o freezer é *application-level*
(ver "Limite honesto" no README da raiz). "Congelar" aqui é só tirar um
manifesto (hash/tamanho/mtime) da árvore — o serviço nunca move os
arquivos reais nem intercepta gravações do SO. Um arquivo criado direto
pelo Explorer (ou por qualquer outro programa que não passe pela API/CLI
do `deepfreezer.py`) grava direto na árvore real e **não** é descartado
no próximo boot: ele simplesmente vira parte do novo estado "congelado"
no próximo `freeze()`. Só é revertido o que foi escrito através de
`df.write()`/`df.rm()`/`df.mkdirs()` (a API do core). Proteger contra
qualquer gravação, de qualquer processo, exigiria um driver de nível de
kernel (minifilter no Windows, overlayfs no boot no Linux) — fora do
escopo deste core.

## Empacotando com PyInstaller

**Já automatizado** em `.github/workflows/build-packages.yml` (roda
num runner `windows-latest` de verdade — é como este `.exe` foi de
fato buildado, já que este repositório foi desenvolvido num sandbox
Linux): dispare o workflow manualmente (aba Actions → Run workflow) ou
publique uma tag `vX.Y.Z` pra também publicar tudo em Releases. Jobs:
`build-exe` (o `.exe` normal, Python 3.11) e `build-exe-win7` (a
variante Python 3.8) geram os binários; `package-service-scripts` zipa
`install_service_exe.ps1` + `install_service_pywin32.ps1` +
`install_service_nssm.ps1` + `install.bat` + `uninstall.bat` +
`harden_acl.ps1` + este README; `package-os-level` zipa o ferramental
de nível de SO (próxima seção). O job `test-windows-service` pega o
`.exe` e o zip de scripts exatamente como um usuário baixaria, instala
o serviço de verdade, inicia, confirma o enforcement e desinstala —
ver "O que foi e o que não foi verificado" no final deste arquivo.

Pra gerar manualmente numa máquina Windows (PyInstaller não faz
cross-compile a partir de Linux/macOS, então isso não roda daqui):

```
pyinstaller --onefile --noconsole --name deepfreezer_service ^
    --hidden-import win32timezone ^
    --hidden-import deepfreezer ^
    --paths . ^
    packaging\windows\deepfreezer_service.py
```

Rode a partir da raiz do repo (`--paths .`) -- senao o PyInstaller nao
acha `deepfreezer.py` (fica fora de `packaging\windows\`, importado via
`sys.path.insert` em tempo de execucao) e o `.exe` quebra com
`ModuleNotFoundError: No module named 'deepfreezer'` ao rodar. O
`--hidden-import win32timezone` evita um erro comum do PyInstaller
com pywin32. O `.exe` gerado (`dist\deepfreezer_service.exe`) substitui
`python.exe "...\deepfreezer_service.py"` nos comandos acima — tanto
`install` (modo pywin32) quanto `--foreground` (modo NSSM) funcionam
direto no executável.

## Proteção a nível de SO (qualquer gravação, de qualquer programa)

Tudo descrito acima é a proteção *application-level* do core
(`deepfreezer.py`): só reverte gravações feitas pela própria API/CLI,
não uma gravação qualquer do Explorer ou de outro programa (ver
"Limite honesto" no README da raiz). Para proteger a máquina inteira
contra qualquer gravação, a estratégia depende da edição do Windows
instalada, porque nem toda edição tem um write filter nativo:

| Versão | Edições com write filter nativo | Estratégia | Edições sem (Home/Pro) |
|---|---|---|---|
| Windows 11 | Enterprise, Education, IoT Enterprise | `uwf` (Unified Write Filter, via `uwfmgr.exe`) | `vhdx_diff` |
| Windows 10 | Enterprise, Education, IoT Enterprise | `uwf` | `vhdx_diff` |
| Windows 7 SP1 | Embedded Standard, POSReady (quando presentes) | `ewf_fbwf` (candidato) | `unsupported` |

`vhdx_diff` é somente uma candidatura experimental para edições cliente
Home/Pro explicitamente reconhecidas do Windows 10/11; não há indicação
para Windows 7 comum, edições desconhecidas ou builds desconhecidos.
Nenhuma estratégia é considerada disponível ou efetiva por essa classificação.

`packaging/windows/os_detect.py` identifica automaticamente a versão +
edição da máquina e devolve qual estratégia usar:

```
python os_detect.py
```

```json
{
  "windows_version": "11",
  "edition": "Enterprise",
  "strategy": "uwf",
  "reason": "edicao candidata a UWF; recurso e protecao nao verificados",
  "capability_state": "potential",
  "availability_state": "unverified",
  "protection_verified": false,
  "product_name": "Windows 11 Enterprise",
  "build": 22631
}
```

Windows 7 RTM, 8/8.1 e Windows 7 SP1 comum retornam `unsupported`.
Builds ou `EditionID` ausentes, inválidos ou não reconhecidos também
retornam `unsupported`, com estado `unknown` e diagnóstico. Não há
recomendação genérica de VHDX para metadados desconhecidos. A lista
explícita de builds cliente deriva das tabelas oficiais de
[Windows 10](https://learn.microsoft.com/windows/release-health/release-information) e
[Windows 11](https://learn.microsoft.com/windows/release-health/windows11-release-information).
Identificação de build não comprova suporte vigente do fabricante, instalação
do recurso, proteção ativa ou compatibilidade do executável. Veja a matriz em
`docs/OS_LEVEL_VALIDATION.md`.

A orquestração de cada estratégia mora em `packaging/windows/os_level/`
(baixe `deepfreezer-windows-os-level.zip` da página de Releases, ou
clone o repositório):

- `select_strategy.ps1` — roda `os_detect.py` e aponta pro script certo.
- `uwf_setup.ps1` — instala o feature, protege volume, exclui caminhos,
  ativa/desativa o filtro (Windows 10/11 Enterprise/Education/IoT).
- `ewf_fbwf_setup.ps1` — equivalente pro Windows 7 Embedded/POSReady
  (detecta se a imagem tem `ewfmgr.exe` ou `fbwfmgr.exe` e usa o que
  existir).
- `vhdx_diff_setup.ps1` / `vhdx_diff_reset.ps1` — provisiona o boot por
  disco diferencial VHDX (Home/Pro, qualquer versão) e recria o
  diferencial pra "resetar" a máquina.

**Status — o que foi verificado:**

- A lógica de `os_detect.py` e seus contratos de classificação têm 23 testes que
  rodam em qualquer SO, todos passando.
- Os quatro scripts em `os_level/` têm sintaxe validada pelo parser
  real do PowerShell (`[System.Management.Automation.Language.Parser]::ParseFile`,
  via PowerShell 7 instalado no sandbox Linux usado pra desenvolver
  este repo) e a lógica de leitura do JSON + roteamento por estratégia
  em `select_strategy.ps1` foi testada de ponta a ponta (chamando
  `os_detect.py` de verdade e simulando cada valor de `strategy`).
- Os comandos `uwfmgr`/`ewfmgr`/`fbwfmgr`/`diskpart`/`dism`/`bcdboot`
  usados foram conferidos contra a documentação oficial da Microsoft
  (links abaixo), não contra uma execução real.

**Status — o que NÃO foi verificado, porque não há Windows real
disponível pra testar:**

- A leitura de verdade do registro em `get_os_info()` — se os valores
  de `EditionID` batem com o que uma máquina real devolve, principalmente
  nas edições Embedded/POSReady do Windows 7, que variam mais por OEM.
- Se `uwf_setup.ps1`/`ewf_fbwf_setup.ps1` de fato protegem/revertem
  gravações numa máquina real, ponta a ponta.
- `vhdx_diff_setup.ps1`/`vhdx_diff_reset.ps1` inteiros — é a parte mais
  arriscada do projeto (reconfigura o boot; um erro pode deixar a
  máquina sem bootar) e a menos testável sem hardware/VM real. **Nunca
  rode isso numa máquina de produção sem validar antes numa VM
  descartável.**
- `vhdx_diff_reset.ps1` também deixa uma lacuna deliberada: ele recria
  o disco diferencial, mas alguém ainda precisa *rodá-lo* de um
  ambiente de manutenção (WinPE/recuperação) antes de cada boot normal
  — automatizar isso (customizando a imagem do WinRE pra chamar o
  script sozinha) não foi implementado, por ser a etapa de maior risco
  de todo o processo e a menos documentada.

Antes de confiar em qualquer uma dessas estratégias em produção, rode
`python os_detect.py` numa máquina de cada versão/edição alvo pra
conferir o resultado, e teste o script correspondente numa VM
descartável primeiro.

Fontes usadas na implementação:
[UWF feature](https://learn.microsoft.com/en-us/windows/configuration/unified-write-filter/),
[uwfmgr.exe reference](https://learn.microsoft.com/en-us/windows/configuration/unified-write-filter/uwfmgrexe),
[EWF Manager](https://learn.microsoft.com/en-us/previous-versions/windows/embedded/ff794092(v=winembedded.60)),
[Deploy Windows with a VHDX (native boot)](https://learn.microsoft.com/en-us/windows-hardware/manufacture/desktop/deploy-windows-on-a-vhd--native-boot),
[Create vdisk (diskpart)](https://learn.microsoft.com/en-us/previous-versions/windows/it-pro/windows-server-2012-r2-and-2012/gg252579(v=ws.11)).

## O que foi e o que não foi verificado

O **build** dos dois `.exe` (o de Windows 10/11 e o de Windows 7/8, job
`build-exe-win7`) é real: os jobs do workflow rodam num runner Windows
de verdade, instalam pywin32 + PyInstaller e confirmam que o binário
gerado existe e tem um tamanho plausível. Além disso, o job
`test-windows-service` vai um passo além só pro caminho `.exe` +
`install_service_exe.ps1` (o recomendado, via `install.bat`): baixa o
`.exe` e o zip de scripts exatamente como um usuário faria, **instala
o serviço de verdade, inicia com `Start-Service`, confirma que ficou
`Running`, confirma que o enforcement rodou de fato (overlay
`.dfreezer` criado a partir de um alvo real), confere a ACL com
`icacls`, para o serviço e desinstala** — qualquer passo que falhar
quebra o build antes de publicar.

O que isso **não** cobre: o binário do `build-exe-win7` de fato
**iniciar** num Windows 7 real (só sabemos que Python 3.9+ não inicia
nele; não confirmamos que o 3.8 + o bootloader do PyInstaller usado
bastam); os caminhos `install_service_pywin32.ps1` (a partir do
código-fonte) e `install_service_nssm.ps1`, que continuam sem nenhuma
execução real — o sandbox usado pra desenvolver é Linux sem
Python+pywin32/NSSM instaláveis do jeito que a máquina alvo teria (a
lógica de enforcement compartilhada com o Linux foi validada rodando
em Linux, sem `icacls`, e falhou de forma controlada como esperado);
reiniciar a máquina de verdade (o job só inicia o serviço manualmente,
não reproduz o boot); e o `install.bat`/prompt de UAC em si (o runner
do CI já roda elevado, então "pedir elevação sozinho" não é exercido
ali).

Antes de ir para produção, valide numa máquina Windows de verdade (não
CI): `install.bat` de fato sobe o prompt de UAC como esperado;
`install_service_pywin32.ps1` e `install_service_nssm.ps1` também
instalam/iniciam sem erro; reiniciar a máquina e confirmar no log
(`C:\ProgramData\DeepFreezer\deepfreezer.log`) que o enforcement rodou
no boot; tentar acessar o `.dfreezer` logado como usuário padrão (deve
falhar); tentar `Stop-Service DeepFreezer` sem privilégio de
administrador (deve ser negado); e, numa máquina Windows 7 real, que
`deepfreezer_service_windows-7-8.exe` de fato inicia.

## Estado real de enforcement (issue #51)

O status **Running** do Windows Service Control Manager confirma apenas que o
processo está iniciado. Não comprova que todos os diretórios foram congelados.
Após cada tentativa de enforcement, o serviço grava
`C:\\ProgramData\\DeepFreezer\\status.json` com acesso restrito a Administradores
e SYSTEM (ACL aplicada antes da publicação). Como Administrador, rode
`show_health.ps1` do ZIP de instalação, ou consulte diretamente esse JSON.

O snapshot contém `state=healthy|degraded|error`, timestamp UTC e resultado por
alvo, sem senhas. **`healthy` significa apenas que o último ciclo da API foi
aplicado, não que as gravações externas ao aplicativo estejam protegidas.**
Em caso de `error`, consultar `deepfreezer.log` e o Visualizador de Eventos.
A bandeja ainda não é autorizada a comandar o serviço: isso requer IPC seguro
(issue #53). Nenhum teste do CI substitui instalação em Windows 7 SP1 real.

