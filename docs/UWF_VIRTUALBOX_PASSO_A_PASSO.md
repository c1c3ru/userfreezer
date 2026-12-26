# Testar o congelamento do Windows (UWF) no VirtualBox

Roteiro da [#157](https://github.com/c1c3ru/userfreezer/issues/157). No fim,
você saberá se um arquivo criado no Desktop some ao reiniciar enquanto outro,
guardado em `D:`, permanece.

**Faça tudo dentro da VM, nunca no seu Windows de uso diário.** O UWF descarta
o que for gravado em `C:` e muda configurações do sistema.

O teste usa o UWF, filtro de escrita do próprio Windows. Não é preciso
instalar o serviço DeepFreezer nesta etapa.

## 1. Baixar o Windows de avaliação

Baixe a ISO do **Windows 11 Enterprise** em português (Brasil) no
[Evaluation Center da Microsoft](https://www.microsoft.com/en-us/evalcenter/download-windows-11-enterprise).
É gratuita, vale 90 dias, pede cadastro e não pede chave.

[Home e Pro não têm UWF](https://learn.microsoft.com/windows/configuration/unified-write-filter),
então uma VM com essas edições não serve para este teste.

## 2. Criar a VM

Use o VirtualBox 7 ou mais novo. Em **Máquina > Novo**:

| Opção | Valor |
| --- | --- |
| Imagem ISO | A ISO que você baixou |
| Pular instalação desassistida | Marcado |
| Memória | 4 GB no mínimo; 6 GB se o computador tiver folga |
| Processadores | 2 ou mais |
| EFI | Marcado |
| Disco | 64 GB ou mais, alocado dinamicamente |

Antes de ligar, abra **Configurações > Armazenamento** e acrescente um
**segundo disco rígido** de 10 GB. Ele será o `D:`, que não é congelado.

Ligue a VM e instale o Windows no disco **maior**. Deixe o disco de 10 GB
sem uso durante a instalação.

## 3. Preparar o disco D:

Dentro da VM, clique com o botão direito no menu Iniciar e abra
**Terminal (Administrador)**. Use essa janela em todos os passos seguintes.

O leitor de CD costuma ocupar a letra `D:`. Este comando muda o leitor
para `Z:`:

```powershell
Get-WmiObject Win32_Volume -Filter "DriveType=5 AND DriveLetter='D:'" |
  Set-WmiInstance -Arguments @{ DriveLetter = 'Z:' }
```

Veja os discos. Deve haver um só com `PartitionStyle` igual a `RAW`, de 10 GB:

```powershell
Get-Disk | Format-Table Number, Size, PartitionStyle
```

Se for esse o caso, formate-o como `D:`. Se não for, pare aqui.

```powershell
Get-Disk | Where-Object PartitionStyle -eq 'RAW' |
  Initialize-Disk -PartitionStyle GPT -PassThru |
  New-Partition -UseMaximumSize -DriveLetter D |
  Format-Volume -FileSystem NTFS -NewFileSystemLabel PERSISTENTE
```

## 4. Baixar os scripts e instalar o UWF

```powershell
mkdir D:\uwf, D:\evidencias, C:\DF-Probe
$base = 'https://raw.githubusercontent.com/c1c3ru/userfreezer/main/packaging/windows/os_level'
foreach ($f in 'uwf_lab_stage.ps1', 'vm_probe.ps1') {
  Invoke-WebRequest "$base/$f" -OutFile "D:\uwf\$f" -UseBasicParsing
}
Enable-WindowsOptionalFeature -Online -FeatureName Client-UnifiedWriteFilter -All -NoRestart
Restart-Computer
```

Se o Windows disser que o recurso `Client-UnifiedWriteFilter` não existe,
pare e anote a mensagem: a edição instalada não oferece o UWF.

Depois de reiniciar, abra o Terminal como administrador e confira:

```powershell
Set-ExecutionPolicy -Scope Process Bypass -Force
D:\uwf\uwf_lab_stage.ps1
```

**Esperado:** `UWF STATE: NOT_PROTECTED`.

## 5. Tirar o snapshot

Desligue a VM. No VirtualBox, abra **Snapshots > Criar** e use o nome
`antes-do-uwf`. É para ele que você volta se algo der errado.

## 6. Ativar o congelamento

Ligue a VM e, no Terminal como administrador:

```powershell
Set-ExecutionPolicy -Scope Process Bypass -Force
D:\uwf\uwf_lab_stage.ps1 -Stage -ProtectedVolume C: -PersistentVolume D: `
  -ConfirmDisposableVM -ConfirmBackupSnapshot -ConfirmDiscardWritesAfterReboot
```

**Esperado:** `UWF STATE: PENDING_REBOOT_NOT_PROTECTED_YET`. Se aparecer erro,
não reinicie: anote a mensagem e restaure o snapshot.

```powershell
Restart-Computer
```

## 7. Criar os arquivos de teste

A partir daqui `C:` está congelado. No Terminal como administrador:

```powershell
Set-ExecutionPolicy -Scope Process Bypass -Force
Start-Transcript D:\evidencias\1-antes.txt
D:\uwf\uwf_lab_stage.ps1 -VerifyAfterReboot
uwfmgr.exe get-config
D:\uwf\vm_probe.ps1 -Prepare -ProbeRoot C:\DF-Probe -EvidenceDir D:\evidencias
Stop-Transcript
```

**Esperado:** `UWF STATE: CURRENT_UWF_ENABLED_FOR_C` e `PREPARADO: ...`.

Agora, **com o mouse**, pelo Explorador de Arquivos:

1. No Desktop, crie `teste-congelado.txt`, escreva algo e salve.
2. Em `D:\`, crie `teste-persistente.txt`, escreva algo e salve.

Tire um print com os dois arquivos visíveis. Depois use **Reiniciar**, e não
Desligar.

## 8. Conferir o resultado

```powershell
Set-ExecutionPolicy -Scope Process Bypass -Force
Start-Transcript D:\evidencias\2-depois.txt
D:\uwf\uwf_lab_stage.ps1 -VerifyAfterReboot
D:\uwf\vm_probe.ps1 -VerifyAfterReboot -EvidenceDir D:\evidencias
Test-Path "$([Environment]::GetFolderPath('Desktop'))\teste-congelado.txt"
Test-Path D:\teste-persistente.txt
Stop-Transcript
```

| Verificação | Congelou | Não congelou |
| --- | --- | --- |
| `RESULTADO` | `PASS_marker_descartado` | `FAIL_marker_persistiu` |
| Primeiro `Test-Path` (Desktop) | `False` | `True` |
| Segundo `Test-Path` (`D:`) | `True` | `False` |

## 9. O que enviar

- Os arquivos `1-antes.txt`, `2-depois.txt` e `deepfreezer-probe-result.txt`,
  que estão em `D:\evidencias`.
- O print do passo 7 e outro do Desktop depois de reiniciar.

Confira os arquivos antes de publicar em uma issue: eles mostram o nome do
usuário e o do computador da VM.

## Voltar ao normal

Desligue a VM e restaure o snapshot `antes-do-uwf`. É o caminho mais seguro,
porque [desativar o UWF não religa sozinho](https://learn.microsoft.com/en-us/windows/iot/iot-enterprise/customize/uwf-turnonuwf)
o que ele desligou, como a paginação e a restauração do sistema.

## O que este teste prova

Um resultado positivo mostra que o UWF descarta gravações externas nesta
edição do Windows, nesta VM. Ele não cobre desligamento forçado, overlay cheio,
exclusões, Windows 7, Home ou Pro, e não encerra sozinho as issues #49, #54 e
#157. O roteiro ainda não foi executado em uma VM real.
