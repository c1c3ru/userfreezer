#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""O job release so' pode baixar os artefatos que publica.

Um download-artifact sem nome traz tudo do run, inclusive os pacotes de
laboratorio (x86, offline), e release_metadata.py recusa a lista. Isso so'
apareceria numa tag. Python 3.8+; so' stdlib.
"""
import io
import os
import re
import unittest

WORKFLOW = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                        ".github", "workflows", "build-packages.yml")

PUBLISHED = {
    "deepfreezer-deb",
    "deepfreezer-exe",
    "deepfreezer-exe-win7",
    "deepfreezer-windows-service-scripts",
    "deepfreezer-windows-os-level",
}


def release_job():
    with io.open(WORKFLOW, encoding="utf-8") as stream:
        text = stream.read()
    return re.search(r"^  release:\n(.*?)(?=^  \S|\Z)", text,
                     re.M | re.S).group(1)


class ReleaseArtifactSelectionTests(unittest.TestCase):
    def test_baixa_somente_os_artefatos_publicados(self):
        steps = re.split(r"^      - ", release_job(), flags=re.M)
        downloads = {}
        for step in steps:
            if "actions/download-artifact@" not in step:
                continue
            name = re.search(r"^          name: (\S+)$", step, re.M)
            self.assertIsNotNone(name, "download sem nome traz tudo:\n" + step)
            downloads[name.group(1)] = re.search(
                r"^          path: (\S+)$", step, re.M).group(1)
        self.assertEqual(downloads,
                         {name: "artifacts/" + name for name in PUBLISHED})

    def test_anexos_da_release_saem_dos_artefatos_baixados(self):
        attached = re.findall(r"^            artifacts/([^/\s]+)/",
                              release_job(), re.M)
        self.assertEqual(set(attached), PUBLISHED)


if __name__ == "__main__":
    unittest.main()
