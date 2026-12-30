#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Fail-closed DOCUMENTARY acceptance gate for publishing stable releases.

Only accepts reviewer-curated issue-comment evidence links recorded in the
repository. This is NOT cryptographic verification of a VM, signatures, UAC
or rollback. Publishing still requires human review of the linked evidence
and protected release permissions.
"""
import argparse
import json
import os
import re
import sys

# Single source of truth for Windows versions/EditionIDs (#152).
sys.path.insert(0, os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "windows"))
from os_detect import classify

# v0.2.0 always needs these, whatever capabilities its manifest announces.
REQUIRED = ("63", "49", "54", "56")
MAX_RECORD_BYTES = 32 * 1024
_REVIEWER = re.compile(r"[A-Za-z0-9-]{1,39}\Z")
_RC_VERSION = re.compile(
    r"(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)~rc([1-9]\d*)\Z")

# Versions already published before this gate existed. They keep the old
# "not applicable" pass-through so history is never retroactively blocked;
# every OTHER version (including every future one) is fail-closed by
# default unless validate_release_acceptance() clears it (#153).
_PRE_GATE_VERSIONS = frozenset({"0.1.13"})

# Capability name -> issues whose real-evidence `verified` state is
# required before a release may announce that capability. A release only
# needs to clear the issues for what it actually declares in
# `capabilities`; adding a new capability (e.g. the #150 Windows 7 native
# filter driver) never retroactively gates releases that do not claim it.
# See docs/STATUS_CONSOLIDACAO_V020.md (#49/#54/#56/#63) and #150/#157.
CAPABILITY_ISSUES = {
    "linux-overlayfs-protection": ("49",),
    "windows-uwf-ewf-vhdx-protection": ("49", "54", "56", "63"),
    "windows7-native-volume-filter": ("150",),
}
_CAPABILITY_PLATFORM = {
    "linux-overlayfs-protection": "linux",
    "windows-uwf-ewf-vhdx-protection": "windows",
    "windows7-native-volume-filter": "windows",
}
# Only protection trials certify an edition. Other release requirements
# (Linux boot, Windows GUI, crash recovery) remain mandatory separately.
_EDITION_PROOF_ISSUE = {
    "windows-uwf-ewf-vhdx-protection": "54",
    "windows7-native-volume-filter": "150",
}
# One known client build per supported version, only to reuse classify().
_EDITION_BUILDS = {"7": 7601, "10": 19045, "11": 26100}
MAX_EDITIONS = 64
_CAPABILITY_NAME = re.compile(r"[a-z][a-z0-9]*(-[a-z0-9]+)*\Z")
_PLATFORM_NAME = re.compile(r"(windows|linux)\Z")
_SHA256 = re.compile(r"[0-9a-f]{64}\Z")
_ARTIFACT_ID = re.compile(r"[A-Za-z0-9_.-]{1,128}\Z")


def _comment_url(value, issue):
    if not isinstance(value, str):
        return False
    pattern = (r"https://github\.com/c1c3ru/userfreezer/issues/" +
               re.escape(issue) + r"#issuecomment-[1-9][0-9]*\Z")
    return re.fullmatch(pattern, value) is not None


def required_issues_for(capabilities):
    """Issues (sorted, deduplicated) gating every capability named.

    Rejects anything not in CAPABILITY_ISSUES: a manifest can only ever
    narrow what it must prove, never invent a capability this gate does
    not know how to hold evidence for.
    """
    if not isinstance(capabilities, list) or not capabilities:
        raise ValueError("lista de capacidades anunciadas vazia ou invalida")
    if len(capabilities) != len(set(capabilities)):
        raise ValueError("capacidades duplicadas no manifesto")
    required = set()
    for capability in capabilities:
        if not isinstance(capability, str) or capability not in CAPABILITY_ISSUES:
            raise ValueError("capacidade anunciada desconhecida: %r" % (capability,))
        required.update(CAPABILITY_ISSUES[capability])
    return tuple(sorted(required, key=int))


def _capability_for_edition(version, edition):
    """The only capability that can cover this Windows version/EditionID."""
    if (not isinstance(version, str) or version not in _EDITION_BUILDS or
            not isinstance(edition, str)):
        raise ValueError("versao/edicao do Windows invalida")
    result = classify(_EDITION_BUILDS[version], edition)
    if result["capability_state"] == "potential":
        return "windows-uwf-ewf-vhdx-protection"
    if result["capability_state"] == "unsupported" and version == "7":
        return "windows7-native-volume-filter"
    raise ValueError("edicao do Windows desconhecida: %s/%s" % (version, edition))


def _unproven_editions(record):
    """Check announced Windows editions; return those without evidence (#153).

    Each edition needs its own comments from the relevant protection trial.
    Linux-only releases declare an empty list.
    """
    editions = record["editions"]
    if not isinstance(editions, list) or len(editions) > MAX_EDITIONS:
        raise ValueError("lista de edicoes do Windows invalida")
    seen, covered, unproven = set(), set(), []
    evidence_owner = {}
    for entry in editions:
        if not isinstance(entry, dict) or set(entry) != {
                "windows_version", "edition", "evidence"}:
            raise ValueError("entrada de edicao invalida")
        version, edition = entry["windows_version"], entry["edition"]
        capability = _capability_for_edition(version, edition)
        label = "%s/%s" % (version, edition)
        if capability not in record["capabilities"]:
            raise ValueError(
                "edicao %s fora das capacidades anunciadas" % label)
        if label in seen:
            raise ValueError("edicao %s duplicada" % label)
        seen.add(label)
        covered.add(capability)
        evidence = entry["evidence"]
        if (not isinstance(evidence, list) or
                not all(isinstance(v, str) for v in evidence) or
                len(evidence) != len(set(evidence))):
            raise ValueError("lista de evidencias invalida na edicao %s" % label)
        issue = _EDITION_PROOF_ISSUE[capability]
        recorded = record["issues"][issue]["evidence"]
        for url in evidence:
            if url not in recorded:
                raise ValueError(
                    "evidencia da edicao %s nao registrada na issue #%s" %
                    (label, issue))
            if url in evidence_owner:
                raise ValueError(
                    "evidencia reutilizada entre edicoes %s e %s" %
                    (evidence_owner[url], label))
            evidence_owner[url] = label
        if not evidence:
            unproven.append("edition " + label)
    for capability in record["capabilities"]:
        if (_CAPABILITY_PLATFORM[capability] == "windows" and
                capability not in covered):
            raise ValueError("capacidade %s sem edicao do Windows" % capability)
    return unproven


def validate_release_acceptance(record):
    """Fail-closed, capability-scoped acceptance gate (schema 2, #153).

    The issues that must be `verified` with external evidence are derived
    from the `capabilities` the manifest itself announces. A release that
    does not claim a capability is never gated on that capability's issue
    (e.g. #150 only blocks a release that actually declares
    "windows7-native-volume-filter"). Every Windows edition
    announced must also link evidence collected on that edition.
    """
    if not isinstance(record, dict) or set(record) != {
            "schema", "version", "platform", "capabilities", "editions",
            "issues", "review", "artifacts"}:
        raise ValueError("manifesto de aceite v2 invalido")
    if type(record["schema"]) is not int or record["schema"] != 2:
        raise ValueError("schema de aceite divergente")
    if not isinstance(record["version"], str) or not record["version"]:
        raise ValueError("versao de release invalida")
    platform_name = record["platform"]
    if (not isinstance(platform_name, str) or
            _PLATFORM_NAME.fullmatch(platform_name) is None):
        raise ValueError("plataforma anunciada invalida")
    for capability in record["capabilities"]:
        if (not isinstance(capability, str) or
                _CAPABILITY_NAME.fullmatch(capability) is None):
            raise ValueError("formato de capacidade invalido")
    required = required_issues_for(record["capabilities"])
    if any(_CAPABILITY_PLATFORM[capability] != platform_name
           for capability in record["capabilities"]):
        raise ValueError("capacidade nao corresponde a plataforma anunciada")
    if record["version"] == "0.2.0" and not set(REQUIRED) <= set(required):
        raise ValueError("a v0.2.0 exige as issues #63 #49 #54 #56")
    issues = record["issues"]
    if not isinstance(issues, dict) or set(issues) != set(required):
        raise ValueError(
            "conjunto de issues nao corresponde as capacidades anunciadas")
    blocked = []
    for issue in required:
        value = issues[issue]
        if not isinstance(value, dict) or set(value) != {"state", "evidence"}:
            raise ValueError("estado da issue #%s invalido" % issue)
        state = value["state"]
        evidence = value["evidence"]
        if state not in ("pending", "verified"):
            raise ValueError("estado de evidencias nao permitido #%s" % issue)
        if (not isinstance(evidence, list) or len(evidence) > 12 or
                len(evidence) != len(set(str(v) for v in evidence))):
            raise ValueError("lista de evidencias invalida #%s" % issue)
        if not all(_comment_url(v, issue) for v in evidence):
            raise ValueError(
                "URLs de evidencias nao correspondem a issue #%s" % issue)
        if state != "verified" or not evidence:
            blocked.append(issue)
    blocked.extend(_unproven_editions(record))
    review = record["review"]
    if not isinstance(review, dict) or set(review) != {
            "approved", "reviewer", "approval_url"}:
        raise ValueError("revisao de release invalida")
    if type(review["approved"]) is not bool:
        raise ValueError("aprovacao deve ser boolean")
    if review["approved"]:
        if (not isinstance(review["reviewer"], str) or
                _REVIEWER.fullmatch(review["reviewer"]) is None or
                not any(_comment_url(review["approval_url"], issue)
                        for issue in required)):
            raise ValueError("aprovacao/revisor de release sem referencia")
    elif review["reviewer"] is not None or review["approval_url"] is not None:
        raise ValueError("revisao pendente nao pode simular aprovacao")
    if not review["approved"]:
        blocked.append("review")
    artifacts = record["artifacts"]
    if not isinstance(artifacts, list) or not artifacts:
        raise ValueError("trilha de artefatos ausente")
    seen_ids = set()
    for artifact in artifacts:
        if not isinstance(artifact, dict) or set(artifact) != {"id", "sha256"}:
            raise ValueError("entrada de artefato invalida")
        artifact_id, digest = artifact["id"], artifact["sha256"]
        if (not isinstance(artifact_id, str) or
                _ARTIFACT_ID.fullmatch(artifact_id) is None):
            raise ValueError("identificador de artefato invalido")
        if artifact_id in seen_ids:
            raise ValueError("identificador de artefato duplicado")
        seen_ids.add(artifact_id)
        if not isinstance(digest, str) or _SHA256.fullmatch(digest) is None:
            raise ValueError("hash sha256 de artefato invalido")
    return blocked


def read_manifest(path):
    with open(path, "rb") as stream:
        raw = stream.read(MAX_RECORD_BYTES + 1)
    if not raw or len(raw) > MAX_RECORD_BYTES:
        raise ValueError("manifesto de aceite ausente ou extenso")
    def unique(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError("campo JSON duplicado")
            result[key] = value
        return result
    try:
        data = json.loads(raw.decode("utf-8"), object_pairs_hook=unique)
    except (UnicodeError, ValueError) as exc:
        raise ValueError("manifesto JSON invalido") from exc
    return data


def main(argv=None):
    """Validate the manifest of the version being published.

    #153: the old gate only ever checked the literal string "0.2.0" and
    returned 0 ("not applicable") for anything else, including every
    future version that had never been given a manifest. That is a
    silent bypass, not a decision that the release is safe. Now only the
    one version already shipped before this gate existed (0.1.13) and
    non-certifying ~rcN previews keep that pass-through; every other
    version must clear a schema-2 manifest whose own declared version
    matches, or it is fail-closed BLOCKED. Schema 1 had no Windows edition
    and is no longer accepted.
    """
    parser = argparse.ArgumentParser()
    parser.add_argument("--version", required=True)
    parser.add_argument("--record", required=True)
    args = parser.parse_args(argv)
    if (_RC_VERSION.fullmatch(args.version) is not None or
            args.version in _PRE_GATE_VERSIONS):
        print("Acceptance gate not applicable to %s "
              "(pre-gate release or non-certifying preview)" % args.version)
        return 0
    try:
        record = read_manifest(args.record)
        pending = validate_release_acceptance(record)
        if record["version"] != args.version:
            raise ValueError("manifesto nao corresponde a versao publicada")
    except (OSError, ValueError, TypeError) as exc:
        print("RELEASE BLOCKED: invalid acceptance record: %s" % exc,
              file=sys.stderr)
        return 2
    if pending:
        print("RELEASE BLOCKED: pending real VM/UAC approval evidence: %s" %
              ", ".join(pending), file=sys.stderr)
        return 2
    print("Documentary acceptance recorded for %s. Manual proof review "
          "and GitHub permissions remain mandatory." % args.version)
    return 0


if __name__ == "__main__":
    sys.exit(main())
