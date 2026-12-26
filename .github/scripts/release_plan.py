#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Decide se este push publica uma release (saida para GITHUB_OUTPUT).

Tag vX.Y.Z criada a mao: publica. Push na main: publica so' se a versao do
VERSION ainda nao tem tag no remoto. Qualquer outro ref: nao publica.
Falha ao consultar o remoto derruba o job, em vez de arriscar republicar.
Python 3.8+; so' stdlib.
"""
import argparse
import os
import subprocess
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                "..", "..", "packaging"))
from release_channel import get_channel  # noqa: E402


def tag_exists(remote, tag):
    # --exit-code: 0 = existe, 2 = nenhum ref encontrado, resto = erro.
    code = subprocess.run(
        ["git", "ls-remote", "--exit-code", "--tags", remote,
         "refs/tags/" + tag],
        stdout=subprocess.DEVNULL, timeout=60).returncode
    if code not in (0, 2):
        raise RuntimeError("git ls-remote falhou (codigo %d)" % code)
    return code == 0


def should_publish(ref, version, remote):
    tag = get_channel(version)["tag"]
    if ref.startswith("refs/tags/v"):
        return True
    if ref != "refs/heads/main":
        return False
    if tag_exists(remote, tag):
        print("%s ja existe: nada a publicar" % tag, file=sys.stderr)
        return False
    print("%s ainda nao existe: publicar" % tag, file=sys.stderr)
    return True


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--ref", required=True)
    ap.add_argument("--version", required=True)
    ap.add_argument("--remote", default="origin")
    args = ap.parse_args(argv)
    publish = should_publish(args.ref, args.version, args.remote)
    print("publish=%s" % ("true" if publish else "false"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
