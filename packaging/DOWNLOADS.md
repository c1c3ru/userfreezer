## Qual arquivo baixar

| Seu sistema | Baixe |
| --- | --- |
| Windows 11 | `deepfreezer_service_windows-10-11.exe` |
| Windows 10 | `deepfreezer_service_windows-10-11.exe` |
| Windows 8 / 8.1 | `deepfreezer_service_windows-7-8.exe` |
| Windows 7 | `deepfreezer_service_windows-7-8.exe` |
| Linux (Debian/Ubuntu) | `deepfreezer_<versão>_all.deb` |

Nos dois casos de Windows, dê duplo clique no `.exe`: ele pede
autorização de administrador, instala o serviço e o inicia. Depois,
escolha as pastas em `C:\ProgramData\DeepFreezer\config.json` e reinicie
o serviço.

Para instalar sem iniciar, ou para desinstalar, baixe também
`deepfreezer-windows-service-scripts.zip`, extraia na **mesma pasta** do
`.exe` e dê duplo clique em `install.bat`. Não é preciso renomear nada: o
instalador reconhece os dois nomes e, se os dois estiverem na pasta,
escolhe sozinho o certo para a versão do Windows em que está rodando.

Por que dois `.exe`: o de Windows 10/11 é compilado com Python 3.11 e
**não inicia no Windows 7**, porque o Python deixou de suportar esse
sistema a partir da versão 3.9. O de Windows 7/8 é o mesmo programa
compilado com Python 3.8, a última versão compatível. Em Windows 8.1 os
dois tendem a funcionar; a tabela manda o 7/8 por ser o mais
conservador.

O `deepfreezer-windows-os-level.zip` é separado e opcional: são os
scripts de proteção a nível de sistema operacional (UWF, EWF/FBWF, disco
diferencial VHDX), não o serviço.

**Validação:** o caminho de Windows 10/11 (`.exe` +
`install_service_exe.ps1`) é testado a cada build num runner Windows
real — instala, inicia, confirma o congelamento e desinstala. O `.exe` de
Windows 7/8 é compilado e conferido no CI, mas **nunca foi executado numa
máquina Windows 7 de verdade**; se ele não iniciar, o suspeito é o
bootloader do PyInstaller, não o Python.

### Windows 7/8 de 32 bits (x86) — ainda não publicado em Releases (#155)

`deepfreezer_service_windows-7-8.exe` acima é compilado num runner
`windows-latest`, que é x64: num Windows 7/8 **de 32 bits** de verdade
(comum em hardware dessa geração), esse `.exe` simplesmente não executa
— o sistema operacional recusa carregar um binário de 64 bits, não é um
bug corrigível em tempo de execução. Existe agora um job de CI separado
(`build-exe-win7-x86`) que compila uma versão x86 com as mesmas
dependências fixadas (`pywin32==306`, `pyinstaller==5.13.2`, que
publicam wheel `win32` para Python 3.8) e confere no próprio runner que
o binário gerado é mesmo PE32, não PE32+.

Esse artefato **não está anexado a nenhuma release publicada** ainda:
só existe como artifact de uma execução do workflow `build-packages`
(baixável por 90 dias na aba Actions do commit correspondente). Juntar
isso à publicação oficial em `release_acceptance_gate.py`/`release_metadata.py`
e ao job `release` fica para depois, porque aquele caminho só é
exercitado de verdade numa tag publicada — não há como validar essa
integração por aqui. Também não há deteção automática de arquitetura em
`install_service_exe.ps1` ainda: quem tiver certeza de estar num Windows
de 32 bits precisa baixar e renomear manualmente por enquanto.

### Pacotes offline unificados de laboratório (#156)

O job `package-windows-offline` do workflow `build-packages` reúne os
executáveis existentes e os scripts de instalação/diagnóstico em três ZIPs
independentes: Windows 10/11 x64, Windows 7/8 x64 e Windows 7/8 x86. O
artefato `userfreezer-windows-offline-ci` inclui `SHA256SUMS` e cada ZIP inclui
`MANIFEST.json` com versão, commit, inventário e hashes. Leia
[README-OFFLINE.md](windows/README-OFFLINE.md). Esta primeira etapa não
publica anexos de release, não altera o instalador nem automatiza a seleção
por SO/arquitetura. Os pacotes são experimentais: instalação, upgrades,
recuperação e interface em Windows legado exigem VM real. Nenhum script de
proteção de volumes é incluído.
