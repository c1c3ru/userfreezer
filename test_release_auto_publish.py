#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Publicacao automatica: merge com VERSION sem tag publica; o resto nao.

Python 3.8+; so' stdlib (os casos de tag usam o git local).
"""
import io
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.abspath(__file__))
SCRIPT = os.path.join(ROOT, ".github", "scripts", "release_plan.py")
WORKFLOW = os.path.join(ROOT, ".github", "workflows", "build-packages.yml")


@unittest.skipIf(shutil.which("git") is None, "git ausente")
class ReleasePlanTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.remote = os.path.join(tmp.name, "remote")
        self.git("init", "-q", self.remote)
        self.git("-C", self.remote, "-c", "user.name=t",
                 "-c", "user.email=t@example.invalid",
                 "commit", "-q", "--allow-empty", "--no-gpg-sign", "-m", "x")

    def git(self, *args):
        subprocess.run(["git"] + list(args), check=True, timeout=30)

    def plan(self, ref, version="0.2.0~rc2", remote=None):
        return subprocess.run(
            [sys.executable, SCRIPT, "--ref", ref, "--version", version,
             "--remote", remote or self.remote],
            stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            universal_newlines=True, timeout=60)

    def assertPlan(self, result, expected):
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout, "publish=%s\n" % expected)

    def test_main_com_versao_sem_tag_publica(self):
        # Uma tag de outra versao nao conta como a versao atual.
        self.git("-C", self.remote, "tag", "v0.2.0-rc.1")
        self.assertPlan(self.plan("refs/heads/main"), "true")

    def test_main_com_versao_ja_marcada_nao_republica(self):
        self.git("-C", self.remote, "tag", "v0.2.0-rc.2")
        self.assertPlan(self.plan("refs/heads/main"), "false")

    def test_tag_criada_a_mao_continua_publicando(self):
        self.git("-C", self.remote, "tag", "v0.2.0-rc.2")
        self.assertPlan(self.plan("refs/tags/v0.2.0-rc.2"), "true")

    def test_outros_refs_nunca_publicam(self):
        for ref in ("refs/heads/feature", "refs/pull/1/merge",
                    "refs/heads/main2"):
            with self.subTest(ref=ref):
                self.assertPlan(self.plan(ref), "false")

    def test_falha_ao_consultar_o_remoto_nao_vira_publicacao(self):
        result = self.plan("refs/heads/main",
                           remote=os.path.join(self.remote, "ausente"))
        self.assertNotEqual(result.returncode, 0)
        self.assertNotIn("publish=", result.stdout)

    def test_versao_invalida_derruba_o_plano(self):
        result = self.plan("refs/heads/main", version="0.2.0-dev")
        self.assertNotEqual(result.returncode, 0)
        self.assertNotIn("publish=", result.stdout)


class WorkflowWiringTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with io.open(WORKFLOW, encoding="utf-8") as stream:
            cls.text = stream.read()

    def job(self, name):
        return re.search(r"^  %s:\n(.*?)(?=^  \S|\Z)" % re.escape(name),
                         self.text, re.M | re.S).group(1)

    def needs(self, name):
        found = re.search(r"^    needs: \[(.*)\]$", self.job(name), re.M)
        return {item.strip() for item in found.group(1).split(",")}

    def test_push_na_main_so_dispara_quando_version_muda(self):
        self.assertIn("  push:\n    branches: [main]\n    paths: [VERSION]\n",
                      self.text)

    def test_release_obedece_ao_plano(self):
        self.assertIn("release-plan", self.needs("release"))
        self.assertIn(
            "\n    if: needs.release-plan.outputs.publish == 'true'\n",
            self.job("release"))

    def test_plano_so_roda_em_push_e_depois_de_testes_e_builds(self):
        self.assertIn("\n    if: github.event_name == 'push'\n",
                      self.job("release-plan"))
        self.assertEqual(self.needs("release-plan"),
                         self.needs("release") - {"release-plan"})


if __name__ == "__main__":
    unittest.main()
