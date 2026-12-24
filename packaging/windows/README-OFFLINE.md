# UserFreezer — pacote Windows offline (experimental)

**Atenção:** artefato de CI, não release certificada. Não foi homologado em
Windows 7/8 real, nem comprova congelamento/rollback do sistema operacional.
O serviço é application-level. Este pacote não contém provisionadores UWF,
EWF/FBWF ou VHDX e não ativa proteção de volumes automaticamente.

## Escolha antes de extrair

Confira a edição/versão do Windows e o **tipo de sistema (32 ou 64 bits)**
nas informações do sistema. Escolha somente um ZIP do mesmo build:

| Windows | Tipo do sistema | Sufixo do ZIP |
| --- | --- | --- |
| 10/11 | x64 (64 bits) | `windows-10-11-x64-offline.zip` |
| 7 SP1/8/8.1 | x64 (64 bits) | `windows-7-8-x64-offline.zip` |
| 7 SP1/8/8.1 | x86 (32 bits) | `windows-7-8-x86-offline.zip` |

Não há pacote para ARM ou Windows 10/11 x86 nesta entrega. Se não for
possível confirmar o sistema, não instale. O pacote legado x86 contém o
binário x86 verificado no build, com o nome legado esperado pelo instalador;
o nome do ZIP e `MANIFEST.json` identificam a arquitetura real. Não misture
pastas ou arquivos de variantes diferentes. O binário inclui Python e suas
dependências empacotadas; pré-requisitos do sistema/compatibilidade do
bootloader continuam sujeitos à homologação em VM.

## Integridade e versão

Baixe o ZIP e `SHA256SUMS` da mesma execução GitHub Actions, em uma máquina
conectada, e transfira-os para o laboratório. Antes da extração, compare o
SHA-256 do ZIP com a linha para seu nome em `SHA256SUMS` (o utilitário
`certutil -hashfile "nome-do-pacote.zip" SHA256` pode calcular o hash no Windows).
Após extrair, `MANIFEST.json` contém versão, commit, arquitetura, origem,
tamanho e SHA-256 de cada arquivo. Versão e commit provêm do checkout
confiável do CI; não são extraídos do PE nem autenticados pelo manifesto.
Hashes detectam divergência dos bytes;
não substituem assinatura ou conferência da procedência do download.

## Instalação e painel (somente laboratório descartável)

1. Use snapshot/backup e uma VM de teste correspondente. Confirme versão,
   arquitetura, integridade e espaço antes de instalar. O pacote não faz
   esta verificação automaticamente neste estágio.
2. Extraia a pasta e utilize o `install.bat` existente. A instalação exige
   autorização administrativa do Windows; não há download de dependências
   durante a execução do instalador EXE existente. O serviço é instalado
   com configuração inicial vazia quando ainda não existe configuração.
3. Confira o estado do serviço no gerenciador do Windows. Os scripts
   `show_health.ps1` e `diagnose_protection.ps1` fornecem diagnóstico somente
   leitura. Um serviço em execução não comprova proteção integral.
4. O painel incluído no executável deve ser aberto em sessão de usuário
   comum; as operações administrativas continuam sujeitas à autorização
   do serviço e do sistema. A sessão gráfica real exige homologação.

Não instale por cima de uma instalação existente sem validar o procedimento
com o mantenedor. Não modifique configurações, volumes ou disco durante uma
falha. Preserve logs/configuração e retorne ao snapshot se necessário. O
`uninstall.bat` existente remove o serviço com autorização administrativa,
preservando a instalação/configuração conforme sua implementação; não é
um procedimento de rollback certificado. Atualização, recuperação e UAC real
em todas as arquiteturas são pendências de teste em VM.

Nenhuma destas instruções certifica proteção OS-level. As issues #49, #54,
#150, #155, #156 e #157 conservam seus critérios de aceite específicos.
