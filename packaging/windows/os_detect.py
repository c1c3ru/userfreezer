#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Deteccao de versao/edicao do Windows e escolha da estrategia de
protecao a nivel de SO (write filter nativo, fora do escopo do core
application-level do deepfreezer.py) mais adequada para a maquina.

Uso:
    python os_detect.py            # imprime um JSON com o resultado
    from os_detect import detect_strategy

Estrategias candidatas: uwf, ewf_fbwf e vhdx_diff (experimental).
A classificacao nao instala, consulta ou ativa filtros e nao prova rollback.
Edicao/build desconhecidos ou invalidados retornam unsupported.

Campos: capability_state (potential/unsupported/unknown),
availability_state (unverified/unsupported/unknown) e protection_verified
(sempre False neste detector). Disponibilidade efetiva exige verificacao
separada, autorizada e somente leitura. classify() e' pura.

A leitura de registro ainda exige validacao em Windows real. Consulte a
matriz em docs/OS_LEVEL_VALIDATION.md.
"""
import json
import sys

try:
    import winreg  # so' existe no Windows
except ImportError:
    winreg = None


# EditionID (registro HKLM\SOFTWARE\Microsoft\Windows NT\CurrentVersion)
# -> tem Unified Write Filter nativo (Windows 10/11).
# Fonte: Microsoft Learn, pagina do UWF (Enterprise/Education/IoT
# Enterprise) -- https://learn.microsoft.com/windows/configuration/unified-write-filter/
_WIN10_11_NATIVE_EDITIONS = {
    "Enterprise", "EnterpriseN", "EnterpriseS", "EnterpriseSN",
    "EnterpriseEval", "EnterpriseSEval",  # avaliacao de 90 dias (Evaluation Center)
    "Education", "EducationN",
    "IoTEnterprise", "IoTEnterpriseS", "IoTEnterpriseK", "IoTEnterpriseSK",
}

# EditionID -> tem EWF/FBWF nativo (Windows 7 Embedded Standard /
# POSReady). Lista mais incerta que a do UWF -- varia mais por OEM;
# tratar como ponto de partida, nao como fonte definitiva.
_WIN7_NATIVE_EDITIONS = {
    "Embedded", "EmbeddedStandard", "WindowsEmbeddedStandard",
    "PosReady", "POSReady",
}

# Edicoes cliente conhecidas sem UWF: somente candidatura experimental.
_MODERN_HOME_PRO_EDITIONS = {
    "Core", "CoreN", "CoreSingleLanguage", "CoreCountrySpecific",
    "Professional", "ProfessionalN", "ProfessionalEducation",
    "ProfessionalEducationN", "ProfessionalWorkstation", "ProfessionalWorkstationN",
}
_WIN7_STANDARD_EDITIONS = {
    "Starter", "StarterN", "HomeBasic", "HomeBasicN", "HomePremium", "HomePremiumN",
    "Professional", "ProfessionalN", "Enterprise", "EnterpriseN", "Ultimate", "UltimateN",
}

# Builds publicos conhecidos: nao assumir que um build futuro ou Server
# seja cliente Windows 10/11. Fonte: Microsoft Windows release information.
_WINDOWS_10_BUILDS = {
    10240, 10586, 14393, 15063, 16299, 17134, 17763, 18362, 18363,
    19041, 19042, 19043, 19044, 19045,
}
_WINDOWS_11_BUILDS = {22000, 22621, 22631, 26100, 26200, 26300, 28000}
_KNOWN_BUILDS = {2600: "pre-7", 6000: "pre-7", 6001: "pre-7", 6002: "pre-7",
                 7600: "7", 7601: "7", 9200: "8", 9600: "8.1"}


def _registry_build(value):
    """Accept integer build or decimal ASCII registry string, never coercion."""
    if type(value) is int:
        return value
    if (isinstance(value, str) and value.isascii() and value.isdecimal()
            and len(value) <= 10):
        return int(value)
    return 0


def get_os_info():
    """Le somente metadados do registro. Abertura indisponivel gera erro."""
    if winreg is None:
        raise RuntimeError("get_os_info() so funciona no Windows (winreg indisponivel)")
    key = winreg.OpenKey(
        winreg.HKEY_LOCAL_MACHINE,
        r"SOFTWARE\Microsoft\Windows NT\CurrentVersion")
    try:
        def read(name, default):
            try:
                return winreg.QueryValueEx(key, name)[0]
            except OSError:
                return default
        edition = read("EditionID", "")
        build = _registry_build(read("CurrentBuildNumber", 0))
        product_name = read("ProductName", "")
    finally:
        winreg.CloseKey(key)
    return {"edition": edition if isinstance(edition, str) else "",
            "build": build,
            "product_name": product_name if isinstance(product_name, str) else ""}


def _windows_version_from_build(build):
    if type(build) is not int or build <= 0:
        return "desconhecida"
    if build in _KNOWN_BUILDS:
        return _KNOWN_BUILDS[build]
    if build in _WINDOWS_10_BUILDS:
        return "10"
    if build in _WINDOWS_11_BUILDS:
        return "11"
    return "desconhecida"


def _result(version, edition, strategy, capability_state, reason):
    return {"windows_version": version,
            "edition": edition if isinstance(edition, str) else "",
            "strategy": strategy,
            "reason": reason,
            "capability_state": capability_state,
            "availability_state": "unverified" if capability_state == "potential" else capability_state,
            "protection_verified": False}


def classify(build, edition):
    """Classifica candidatura, nunca disponibilidade real ou protecao ativa."""
    version = _windows_version_from_build(build)
    if version == "desconhecida":
        return _result(version, edition, "unsupported", "unknown",
                       "build desconhecido, ausente ou invalido; nenhuma estrategia indicada")
    if version in ("pre-7", "8", "8.1") or build == 7600:
        return _result(version, edition, "unsupported", "unsupported",
                       "versao fora do escopo Windows 7 SP1/10/11")
    if not isinstance(edition, str) or not edition:
        return _result(version, edition, "unsupported", "unknown",
                       "EditionID ausente ou invalido; nenhuma estrategia indicada")

    if version in ("10", "11"):
        if edition in _WIN10_11_NATIVE_EDITIONS:
            return _result(version, edition, "uwf", "potential",
                           "edicao candidata a UWF; recurso e protecao nao verificados")
        if edition in _MODERN_HOME_PRO_EDITIONS:
            return _result(version, edition, "vhdx_diff", "potential",
                           "edicao cliente candidata apenas a VHDX experimental; disponibilidade nao verificada")
    elif build == 7601:
        if edition in _WIN7_NATIVE_EDITIONS:
            return _result(version, edition, "ewf_fbwf", "potential",
                           "Windows 7 SP1 Embedded candidato a EWF/FBWF; disponibilidade nao verificada")
        if edition in _WIN7_STANDARD_EDITIONS:
            return _result(version, edition, "unsupported", "unsupported",
                           "Windows 7 comum: sem EWF/FBWF e sem suporte ao provisionador VHDX atual")
    return _result(version, edition, "unsupported", "unknown",
                   "EditionID nao reconhecido; nenhuma estrategia indicada")


def detect_strategy():
    try:
        info = get_os_info()
    except (OSError, RuntimeError):
        result = classify(0, "")
        result["reason"] = "metadados do registro indisponiveis; nenhuma estrategia indicada"
        result.update(product_name="", build=0)
        return result
    result = classify(info["build"], info["edition"])
    result["product_name"] = info["product_name"]
    result["build"] = info["build"]
    return result


if __name__ == "__main__":
    print(json.dumps(detect_strategy(), ensure_ascii=False, indent=2))
    sys.exit(0)
