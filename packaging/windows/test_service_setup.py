#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Duplo clique no .exe instala e inicia o servico (service_setup).

Rodam em qualquer SO: o win32service e' um duble com um SCM em memoria.
A instalacao de verdade, num Windows real, e' exercitada pelo job
test-windows-service do build-packages.yml.
"""
import json
import logging
import os
import sys
import tempfile
import types
import unittest
from unittest import mock

AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.dirname(os.path.dirname(AQUI))
for _p in (AQUI, RAIZ):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import service_setup  # noqa: E402
import test_deepfreezer_service as base  # noqa: E402

ErroWin32 = base.ErroWin32


class FakeSCM(object):
    """O minimo do win32service, com no maximo um servico registrado."""
    SC_MANAGER_CONNECT = 1
    SC_MANAGER_CREATE_SERVICE = 2
    SERVICE_QUERY_STATUS = 4
    SERVICE_START = 16
    SERVICE_ALL_ACCESS = 0xF01FF
    SERVICE_WIN32_OWN_PROCESS = 16
    SERVICE_AUTO_START = 2
    SERVICE_ERROR_NORMAL = 1
    SERVICE_CONFIG_DESCRIPTION = 1
    SERVICE_STOPPED = 1
    SERVICE_START_PENDING = 2
    SERVICE_RUNNING = 4

    def __init__(self, state=None, start_error=None, after_start=4):
        self.state = state
        self.start_error = start_error
        self.after_start = after_start
        self.created = None
        self.starts = 0

    def OpenSCManager(self, *a):
        return "scm"

    def OpenService(self, scm, name, access):
        if self.state is None:
            raise ErroWin32(1060)
        return "svc"

    def CreateService(self, *a):
        self.created = a
        self.state = self.SERVICE_STOPPED
        return "svc"

    def ChangeServiceConfig2(self, *a):
        pass

    def StartService(self, handle, args):
        self.starts += 1
        if self.start_error is not None:
            raise self.start_error
        self.state = self.after_start

    def QueryServiceStatus(self, handle):
        return (16, self.state, 0, 0, 0, 0, 0)

    def CloseServiceHandle(self, handle):
        pass


class SetupTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.source = os.path.join(tmp.name, "baixado.exe")
        with open(self.source, "wb") as f:
            f.write(b"novo")
        self.exe = os.path.join(tmp.name, "Program Files", "DF", "svc.exe")
        self.config = os.path.join(tmp.name, "ProgramData", "config.json")
        self.log = logging.getLogger("teste-setup")
        self.log.addHandler(logging.NullHandler())
        self.log.propagate = False
        for name, value in (("INSTALLED_EXE", self.exe),
                            ("START_TIMEOUT", 0.05), ("POLL", 0.01)):
            p = mock.patch.object(service_setup, name, value)
            p.start()
            self.addCleanup(p.stop)

    def usa(self, scm, admin=True):
        for name, value in (("win32service", scm),
                            ("_is_admin", lambda: admin)):
            p = mock.patch.object(service_setup, name, value)
            p.start()
            self.addCleanup(p.stop)
        return scm

    def roda(self):
        return service_setup.setup(self.source, self.config, "descricao", self.log)

    def test_primeira_vez_copia_registra_e_inicia(self):
        scm = self.usa(FakeSCM())
        self.assertEqual(self.roda(), 0)
        with open(self.exe, "rb") as f:
            self.assertEqual(f.read(), b"novo")
        with open(self.config, "rb") as f:
            self.assertEqual(json.loads(f.read().decode("ascii")), {"targets": []})
        self.assertEqual(scm.state, scm.SERVICE_RUNNING)
        self.assertIn(scm.SERVICE_AUTO_START, scm.created)
        # Entre aspas: o caminho real tem espaco ("Program Files").
        self.assertIn('"%s"' % self.exe, scm.created)

    def test_config_existente_e_preservada(self):
        self.usa(FakeSCM())
        os.makedirs(os.path.dirname(self.config))
        with open(self.config, "w") as f:
            f.write('{"targets": [{"target": "C:\\\\lab"}]}')
        self.assertEqual(self.roda(), 0)
        with open(self.config) as f:
            self.assertIn("lab", f.read())

    def test_servico_parado_so_inicia_sem_trocar_o_exe(self):
        scm = self.usa(FakeSCM(state=FakeSCM.SERVICE_STOPPED))
        self.assertEqual(self.roda(), 0)
        self.assertIsNone(scm.created)
        self.assertEqual(scm.starts, 1)
        self.assertFalse(os.path.exists(self.exe))

    def test_servico_ja_iniciado_nao_e_erro(self):
        self.usa(FakeSCM(state=FakeSCM.SERVICE_RUNNING,
                         start_error=ErroWin32(1056)))
        self.assertEqual(self.roda(), 0)

    def test_sem_administrador_nao_toca_em_nada(self):
        scm = self.usa(FakeSCM(), admin=False)
        self.assertEqual(self.roda(), service_setup.ERROR_ACCESS_DENIED)
        self.assertIsNone(scm.created)
        self.assertFalse(os.path.exists(self.exe))

    def test_falha_do_windows_vira_codigo_de_saida(self):
        self.usa(FakeSCM(start_error=ErroWin32(1058)))
        self.assertEqual(self.roda(), 1058)

    def test_servico_que_nao_fica_running_nao_e_sucesso(self):
        self.usa(FakeSCM(after_start=FakeSCM.SERVICE_STOPPED))
        self.assertNotEqual(self.roda(), 0)


class DuploCliqueTests(unittest.TestCase):
    """ensure_running(): o lado sem privilegio, que abre o UAC."""

    def usa(self, state, elevate):
        self.avisos = []
        for name, value in (("win32service", FakeSCM(state=state)),
                            ("_elevate", elevate)):
            p = mock.patch.object(service_setup, name, value)
            p.start()
            self.addCleanup(p.stop)
        service_setup.ensure_running(
            "x.exe", "config.json", lambda *a, **k: self.avisos.append(a[0]),
            logging.getLogger("teste-setup"))

    def test_servico_rodando_nao_pede_uac(self):
        elevate = mock.Mock()
        self.usa(FakeSCM.SERVICE_RUNNING, elevate)
        elevate.assert_not_called()
        self.assertEqual(self.avisos, [])

    def test_nao_instalado_pede_uac_e_avisa_que_falta_a_pasta(self):
        elevate = mock.Mock(return_value=0)
        self.usa(None, elevate)
        elevate.assert_called_once_with("x.exe")
        self.assertIn("config.json", self.avisos[0])

    def test_uac_recusado_explica_que_nada_foi_instalado(self):
        self.usa(None, mock.Mock(side_effect=ErroWin32(1223)))
        self.assertEqual(len(self.avisos), 1)
        self.assertIn("cancelada", self.avisos[0])

    def test_falha_na_instalacao_nunca_diz_que_instalou(self):
        self.usa(None, mock.Mock(return_value=1058))
        self.assertIn("1058", self.avisos[0])


class DespachoComSetupTests(unittest.TestCase):
    """A ordem importa: nada de setup nem UAC antes do SCM (evento 7009)."""

    def carrega(self, frozen=True, **kwargs):
        self.chamadas = []
        modulos = base._dubles(self.chamadas, **kwargs)
        modulos["service_setup"] = types.SimpleNamespace(
            ensure_running=lambda *a: self.chamadas.append("ensure_running"),
            setup=lambda *a: self.chamadas.append("setup") or 7)
        p = mock.patch.dict(sys.modules, modulos)
        p.start()
        self.addCleanup(p.stop)
        sys.modules.pop("deepfreezer_service", None)
        import deepfreezer_service as svc
        svc._setup_logging = lambda: logging.getLogger("teste-setup")
        svc._msgbox = lambda *a, **k: None
        svc._launch_admin_panel = (
            lambda: self.chamadas.append("painel") or 0)
        for alvo, nome, valor in ((sys, "frozen", frozen),
                                  (sys, "argv", ["svc.exe"])):
            p = mock.patch.object(alvo, nome, valor, create=True)
            p.start()
            self.addCleanup(p.stop)
        return svc

    def test_scm_nunca_passa_pelo_setup(self):
        self.assertEqual(self.carrega().main(), 0)
        self.assertNotIn("ensure_running", self.chamadas)

    def test_duplo_clique_instala_e_depois_abre_o_painel(self):
        svc = self.carrega(erro_do_dispatcher=ErroWin32(1063))
        self.assertEqual(svc.main(), 0)
        self.assertEqual(self.chamadas[-3:], [
            "StartServiceCtrlDispatcher", "ensure_running", "painel"])

    def test_rodando_do_codigo_fonte_nao_instala(self):
        svc = self.carrega(frozen=False, erro_do_dispatcher=ErroWin32(1063))
        svc.main()
        self.assertNotIn("ensure_running", self.chamadas)

    def test_flag_elevada_devolve_o_codigo_do_setup(self):
        svc = self.carrega()
        sys.argv.append("--setup-service")
        self.assertEqual(svc.main(), 7)
        self.assertEqual(self.chamadas, ["setup"])


if __name__ == "__main__":
    unittest.main()
