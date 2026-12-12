#!/usr/bin/env python3
"""Prepare official KernelSU 3.3.2 (UAPI 7) with audited Samsung compatibility."""

import argparse
import hashlib
from pathlib import Path
import subprocess
import sys


KERNELSU_REPOSITORY = "https://github.com/tiann/KernelSU.git"
KERNELSU_REF = "fdd2012b811825045f757d6dc502707558f140f7"
KERNELSU_TAG = "v3.3.2"
UAPI_VERSION = 7
SAMSUNG_PATCH = "kernelsu-samsung-332.patch"
SAMSUNG_PATCH_SHA256 = "db57ef56b06056b2c70db0d2a00ffa224808acf2e634df18ae8e1bd97cd25bae"

PATCHED_TRACKED_FILES = {
    "kernel/Kbuild",
    "kernel/core/init.c",
    "kernel/feature/selinux_hide.c",
    "kernel/feature/sucompat.c",
    "kernel/hook/arm64/patch_memory.c",
    "kernel/hook/arm64/syscall_hook.c",
    "kernel/hook/syscall_hook.h",
    "kernel/hook/syscall_hook_manager.c",
    "kernel/hook/tp_marker.c",
    "kernel/policy/app_profile.c",
    "userspace/ksud/src/cli.rs",
    "userspace/ksud/src/late_load.rs",
    "userspace/ksud/src/module.rs",
    "userspace/ksud/src/restorecon.rs",
    "userspace/ksud/src/soft_reboot.rs",
    "userspace/ksud/src/utils.rs",
}

PATCHED_NEW_FILES = {
    "kernel/compat/samsung_defex.c",
    "kernel/compat/samsung_defex.h",
    "kernel/compat/samsung_kdp.c",
    "kernel/include/ksu_samsung_kdp.h",
}

# Post-patch normalized LF hashes verify the official 3.3.2 base and Samsung
# compatibility layer match the audited patch on every host.
PREPARED_SOURCE_HASHES = {
    "uapi/supercall.h": "574a2c20f2cd82ca82a9d9b5a323e1205d2963803a707d9a63c22ab0523b046f",
    "kernel/manager/pkg_observer.c": "d60870f7cd79e18cbd61ddeb9a9f5010c3a2e166cab25326ffd99dfab13f1dc1",
    "kernel/hook/syscall_hook_manager.c": "9e59af80705d2c5b38cb68d1a5c6b06394aba8610d97a392555a27841e095076",
    "kernel/feature/selinux_hide.c": "e3bbcae7be2a80e242af71450e774c32c32aa556b8d32c386406339dea32f3fa",
    "kernel/Kbuild": "c11ac4e1cd4f9c2cf53519ba1f3a143c2d7e7dab46bc3c7e133a3a26e9c0fefe",
    "kernel/core/init.c": "d2a32dc9b10e622161f5895d752084f0c99a7c18b3d769d5946cf6442abb6003",
    "kernel/compat/samsung_kdp.c": "ce45001ce09378816881a867e89e5f41b2d99ee4215913a85fec110434926fa3",
    "kernel/compat/samsung_defex.c": "78e18605ac864be26b474211fefea2bf12e9ec80e439a039672a93a5a97b7c7d",
    "kernel/compat/samsung_defex.h": "f50410ca28b421ba61f4bf10aca611f50b2ea150b8d0c508fbeb119194f0e387",
    "kernel/include/ksu_samsung_kdp.h": "809573f0ac41b8667334338e1aeb7fb82deaacef29c71629b083350fe3573f3d",
    "userspace/ksud/src/cli.rs": "3b485b3b4d18980e713aa7b0d5b923e39e1bb920f653dd3c996f7492131c13cd",
    "userspace/ksud/src/late_load.rs": "45ef63e3d2c912e5b65f0221ec36967a4806e27965537016d019dd9f733fc487",
    "userspace/ksud/src/module.rs": "c12de5fa6727af3edc19dab46f823bf88b622a918672c3e9651ad966a45223c3",
    "userspace/ksud/src/restorecon.rs": "f203ea8b67d3005869638f9154da4c358b3642d896f0a90d9517b1e6da448153",
    "userspace/ksud/src/soft_reboot.rs": "5e31de1ac1288189a232233e3ca8dd4c783b8bedf0b6e8a15cb5d2e470cf8d54",
    "userspace/ksud/src/utils.rs": "c393425be3b782eefadf649a2b63975c6d81623445a835158a7f2ab04760183d",
}


def git(source: Path, *args: str) -> bytes:
    result = subprocess.run(
        ["git", "-C", str(source), *args], capture_output=True, check=False
    )
    if result.returncode:
        detail = result.stderr.decode("utf-8", errors="replace").strip()
        raise RuntimeError(f"git {' '.join(args)} failed: {detail}")
    return result.stdout


def read_source(source: Path, relative: str) -> str:
    return (source / relative).read_text(encoding="utf-8")


def tracked_changes(source: Path) -> set[str]:
    changes: set[str] = set()
    for args in (("diff", "--name-only", "-z"), ("diff", "--cached", "--name-only", "-z")):
        for entry in git(source, *args).split(b"\0"):
            if entry:
                changes.add(entry.decode("utf-8", errors="replace"))
    return changes


def untracked_files(source: Path) -> set[str]:
    files: set[str] = set()
    for entry in git(source, "ls-files", "--others", "--exclude-standard", "-z").split(b"\0"):
        if entry:
            files.add(entry.decode("utf-8", errors="replace"))
    return files


def validate_clean_scope(source: Path, allow_patched: bool) -> None:
    tracked = tracked_changes(source)
    untracked = untracked_files(source)
    if allow_patched:
        tracked -= PATCHED_TRACKED_FILES
        untracked -= PATCHED_NEW_FILES
    unexpected = sorted(tracked | untracked)
    if unexpected:
        raise RuntimeError(
            "Refusing modified or untracked KernelSU source outside audited patch: "
            + ", ".join(unexpected)
        )


def prepare(source: Path) -> None:
    source = source.resolve(strict=True)
    root = Path(git(source, "rev-parse", "--show-toplevel").decode().strip()).resolve()
    if source != root:
        raise RuntimeError("Pass the KernelSU repository root, not a subdirectory")
    actual_ref = git(source, "rev-parse", "HEAD").decode().strip()
    if actual_ref != KERNELSU_REF:
        raise RuntimeError(f"Expected KernelSU HEAD {KERNELSU_REF}, found {actual_ref}")

    patch_path = Path(__file__).resolve().parent / "patches" / SAMSUNG_PATCH
    patch_bytes = patch_path.read_bytes()
    patch_digest = hashlib.sha256(patch_bytes).hexdigest()
    if patch_digest != SAMSUNG_PATCH_SHA256:
        raise RuntimeError(
            f"Audited patch digest mismatch for {SAMSUNG_PATCH}: {patch_digest}"
        )

    tracked = tracked_changes(source)
    untracked = untracked_files(source)
    if not tracked and not untracked:
        git(source, "apply", "--check", str(patch_path))
        git(source, "apply", str(patch_path))
        action = "applied"
    else:
        validate_clean_scope(source, allow_patched=True)
        action = "already applied"

    validate_clean_scope(source, allow_patched=True)
    for relative, expected_digest in PREPARED_SOURCE_HASHES.items():
        digest = hashlib.sha256(read_source(source, relative).encode("utf-8")).hexdigest()
        if digest != expected_digest:
            raise RuntimeError(f"Prepared source contract does not match: {relative}")

    required = {
        "uapi/supercall.h": (
            "KERNEL_SU_UAPI_VERSION = 7;",
            "KSU_IOCTL_LOOKUP_SYMBOLS",
            "KSU_IOCTL_GET_UID_POLICY_SNAPSHOT",
            "KSU_IOCTL_GET_UID_POLICY_EVENT_FD",
        ),
        "kernel/supercall/supercall.c": ("[ksu_driver_su]", "ksu_install_su_fd"),
        "kernel/supercall/dispatch.c": (
            "case EVENT_SERVICES:",
            "KSU_IOCTL_LOOKUP_SYMBOLS",
            "KSU_IOCTL_GET_UID_POLICY_SNAPSHOT",
            "KSU_IOCTL_GET_UID_POLICY_EVENT_FD",
        ),
        "userspace/ksud/src/ksucalls.rs": ("pub fn report_services()", "SU_DRIVER_FD_NAME"),
        "uapi/app_profile.h": ("#define KSU_APP_PROFILE_VER 4",),
        "kernel/hook/syscall_hook_manager.c": (
            "CONFIG_KSU_RKP_NO_PATCH_TEXT",
            "rkp_setresuid_hook_init",
            "rkp_sucompat_execve_kprobe",
        ),
        "kernel/feature/selinux_hide.c": (
            "CONFIG_KSU_RKP_NO_PATCH_TEXT",
            "sel_hide_inode_setxattr_kprobe",
        ),
        "kernel/Kbuild": (
            "-DCONFIG_KSU_RKP_NO_PATCH_TEXT=1",
            "-DCONFIG_KSU_SAMSUNG_KDP=1",
            "-DCONFIG_KSU_SAMSUNG_DEFEX=1",
        ),
        "kernel/manager/pkg_observer.c": ("task_work_add(", "TWA_RESUME"),
        "userspace/ksud/src/cli.rs": ("ro_partitions: _ro_partitions", "utils::set_partitions_ro()"),
        "userspace/ksud/src/late_load.rs": (
            "utils::stage_daemon_from(stage_from)",
            "utils::finish_install(None)",
            "crate::hot_install::clean_trash()",
        ),
    }
    for relative, markers in required.items():
        text = read_source(source, relative)
        if any(marker not in text for marker in markers):
            raise RuntimeError(f"Missing required UAPI 7 / Samsung source support in {relative}")

    print(f"KernelSU source: {KERNELSU_REPOSITORY} ({KERNELSU_TAG}) @ {actual_ref}")
    print(f"KernelSU UAPI: {UAPI_VERSION}; Samsung compatibility patch {action} ({SAMSUNG_PATCH})")
    print("Manager installation observer: upstream 3.3.2 native task_work")
    print("Samsung build flags: KDP, DEFEX, RKP_NO_PATCH_TEXT")
    print("Rebuild ksud and every embedded kernelsu.ko from this prepared source.")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="KernelSU repository root")
    args = parser.parse_args()
    try:
        prepare(args.source)
    except (OSError, RuntimeError, UnicodeError) as error:
        print(f"prepare-kernelsu: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
