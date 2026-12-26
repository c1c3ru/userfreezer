#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Instalacao do servico pelo proprio .exe, no duplo clique.

Dois processos: o do duplo clique, sem privilegio, chama
ensure_running(); se faltar algo, ele reabre o mesmo .exe pelo UAC com
--setup-service, e o processo elevado chama setup().

Nada aqui pode rodar antes de StartServiceCtrlDispatcher() devolver
1063: UAC ou caixa de mensagem no caminho do SCM e' o evento 7009
(ver STATUS_SERVICO.md).
"""
import ctypes
import os
import shutil
import time

try:
    import win32service
except ImportError:  # Linux; os testes injetam um duble
    win32service = None

SERVICE_NAME = "DeepFreezer"
# Mesmo destino do install_service_exe.ps1, pro uninstall.bat servir
# igual, e o unico .exe que ui/admin_elevation.py aceita elevar.
INSTALLED_EXE = r"C:\Program Files\DeepFreezer\deepfreezer_service.exe"
START_TIMEOUT = 60
POLL = 0.3

MB_ICONWARNING = 0x30
MB_ICONINFORMATION = 0x40

ERROR_GENERIC = 1
ERROR_ACCESS_DENIED = 5
ERROR_SERVICE_REQUEST_TIMEOUT = 1053
ERROR_SERVICE_ALREADY_RUNNING = 1056
ERROR_SERVICE_DOES_NOT_EXIST = 1060
ERROR_CANCELLED = 1223


def _is_admin():
    return bool(ctypes.windll.shell32.IsUserAnAdmin())


def query_state():
    """Estado do servico no SCM, ou None se nao esta' instalado.
    Funciona sem privilegio de administrador."""
    scm = win32service.OpenSCManager(
        None, None, win32service.SC_MANAGER_CONNECT)
    try:
        try:
            svc = win32service.OpenService(
                scm, SERVICE_NAME, win32service.SERVICE_QUERY_STATUS)
        except Exception as exc:
            if getattr(exc, "winerror", None) == ERROR_SERVICE_DOES_NOT_EXIST:
                return None
            raise
        try:
            return win32service.QueryServiceStatus(svc)[1]
        finally:
            win32service.CloseServiceHandle(svc)
    finally:
        win32service.CloseServiceHandle(scm)


def _install(source_exe, config_path, description):
    os.makedirs(os.path.dirname(INSTALLED_EXE), exist_ok=True)
    os.makedirs(os.path.dirname(config_path), exist_ok=True)
    # O duplo clique pode ter sido no proprio .exe ja' instalado (servico
    # removido, arquivo preservado pelo uninstall).
    if not (os.path.exists(INSTALLED_EXE) and
            os.path.samefile(source_exe, INSTALLED_EXE)):
        shutil.copyfile(source_exe, INSTALLED_EXE)
    if not os.path.exists(config_path):
        with open(config_path, "w", encoding="utf-8") as f:
            f.write('{"targets": []}')

    scm = win32service.OpenSCManager(
        None, None, win32service.SC_MANAGER_CREATE_SERVICE)
    try:
        # Conta None = LocalSystem.
        svc = win32service.CreateService(
            scm, SERVICE_NAME, SERVICE_NAME,
            win32service.SERVICE_ALL_ACCESS,
            win32service.SERVICE_WIN32_OWN_PROCESS,
            win32service.SERVICE_AUTO_START,
            win32service.SERVICE_ERROR_NORMAL,
            '"%s"' % INSTALLED_EXE, None, 0, None, None, None)
        try:
            win32service.ChangeServiceConfig2(
                svc, win32service.SERVICE_CONFIG_DESCRIPTION, description)
        finally:
            win32service.CloseServiceHandle(svc)
    finally:
        win32service.CloseServiceHandle(scm)


def _start():
    scm = win32service.OpenSCManager(
        None, None, win32service.SC_MANAGER_CONNECT)
    try:
        svc = win32service.OpenService(
            scm, SERVICE_NAME,
            win32service.SERVICE_START | win32service.SERVICE_QUERY_STATUS)
        try:
            try:
                win32service.StartService(svc, None)
            except Exception as exc:
                if (getattr(exc, "winerror", None) !=
                        ERROR_SERVICE_ALREADY_RUNNING):
                    raise
            deadline = time.time() + START_TIMEOUT
            while time.time() < deadline:
                if (win32service.QueryServiceStatus(svc)[1] ==
                        win32service.SERVICE_RUNNING):
                    return True
                time.sleep(POLL)
            return False
        finally:
            win32service.CloseServiceHandle(svc)
    finally:
        win32service.CloseServiceHandle(scm)


def setup(source_exe, config_path, description, log):
    """Lado elevado. Instala se preciso, inicia e devolve o codigo de
    saida: 0 so' com o servico Running, senao o codigo de erro do
    Windows. Nao abre janela: quem fala com o usuario e' o processo do
    duplo clique. Um servico ja' instalado nao tem o .exe trocado."""
    try:
        if not _is_admin():
            log.error("--setup-service exige administrador")
            return ERROR_ACCESS_DENIED
        if query_state() is None:
            _install(source_exe, config_path, description)
            log.info("servico instalado em %s", INSTALLED_EXE)
        if not _start():
            log.error("servico nao ficou Running em %ss", START_TIMEOUT)
            return ERROR_SERVICE_REQUEST_TIMEOUT
        log.info("servico em execucao")
        return 0
    except Exception as exc:
        log.exception("falha instalando/iniciando o servico")
        return getattr(exc, "winerror", None) or ERROR_GENERIC


def _elevate(exe):
    """Reabre o .exe pelo UAC e espera. Levanta winerror 1223 se o
    usuario recusar."""
    import win32api
    import win32con
    import win32event
    import win32process
    from win32com.shell import shell, shellcon

    process = shell.ShellExecuteEx(
        fMask=shellcon.SEE_MASK_NOCLOSEPROCESS,
        lpVerb="runas", lpFile=exe, lpParameters="--setup-service",
        lpDirectory=os.path.dirname(exe),
        nShow=win32con.SW_HIDE)["hProcess"]
    try:
        win32event.WaitForSingleObject(process, win32event.INFINITE)
        return win32process.GetExitCodeProcess(process)
    finally:
        win32api.CloseHandle(process)


def _describe(code):
    if code == ERROR_GENERIC or not hasattr(ctypes, "FormatError"):
        return "codigo %d" % code
    return "%s (codigo %d)" % (ctypes.FormatError(code).strip(), code)


def ensure_running(exe, config_path, msgbox, log):
    """Lado do duplo clique. Nunca levanta: o painel abre de todo jeito,
    e qualquer falha e' dita ao usuario."""
    title = "DeepFreezer"
    try:
        state = query_state()
        if state in (win32service.SERVICE_RUNNING,
                     win32service.SERVICE_START_PENDING):
            return
        code = _elevate(exe)
    except Exception as exc:
        code = getattr(exc, "winerror", None) or ERROR_GENERIC
        log.warning("instalacao pelo duplo clique nao concluida: %s", exc)

    if code == 0:
        msgbox(
            "O servico DeepFreezer esta em execucao e vai iniciar sozinho "
            "com o Windows.\n\n"
            "Ele so' cuida das pastas listadas em:\n  %s\n\n"
            "Numa instalacao nova essa lista esta vazia. Preencha \"targets\" "
            "e reinicie o servico.\n\n"
            "Arquivos gravados pelo Explorer ou por outros programas NAO "
            "sao desfeitos." % config_path,
            title=title, icon=MB_ICONINFORMATION)
    elif code == ERROR_CANCELLED:
        msgbox(
            "A autorizacao de administrador foi cancelada, entao o servico "
            "nao foi instalado nem iniciado.\n\n"
            "Para tentar de novo, de duplo clique no .exe e responda Sim.",
            title=title, icon=MB_ICONWARNING)
    else:
        msgbox(
            "Nao foi possivel instalar ou iniciar o servico: %s.\n\n"
            "Detalhes em C:\\ProgramData\\DeepFreezer\\deepfreezer.log"
            % _describe(code),
            title=title, icon=MB_ICONWARNING)
