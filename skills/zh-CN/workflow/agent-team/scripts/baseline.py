#!/usr/bin/env python3
"""Freeze and check a standalone task's SPEC and Design. Standard library only."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
import tempfile
from pathlib import Path


EMPTY_DESIGN = "design_version: 待设计\nspec_version: V1\nspec_sha256: \nverify: \n\nA1 \n"


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def require(ok, message: str) -> None:
    if not ok:
        raise ValueError(message)


def field(text: str, key: str) -> str:
    values = re.findall(rf"^{key}:[ \t]*(.+)$", text, re.M)
    require(len(values) == 1 and values[0].strip(), f"需要唯一非空字段 {key}")
    return values[0].strip()


def criteria(text: str, contract=False) -> set[str]:
    if contract:
        section = re.search(r"^##\s+验收清单\s*$(.*?)(?=^##\s+|\Z)", text, re.M | re.S)
        require(section, "缺少合同验收清单")
        text = section[1]
    ids = re.findall(r"^[ \t]*(?:-[ \t]*\[[ xX]\][ \t]*)?(A[0-9]+)[ \t]+\S.*$", text, re.M)
    require(ids and len(set(ids)) == len(ids), "需要非空且不重复的 A1、A2 等条目")
    return set(ids)


def contract_spec(path: Path, version: str) -> bytes:
    manifest = json.loads(path.read_text(encoding="utf-8"))
    contract, issue = manifest["contract"], manifest["issue"]
    data = (path.parent / contract["path"]).read_bytes()
    require(contract.get("confirmed_at") and digest(data) == contract["sha256"], "合同未确认或已变化")
    meta = dict(run_id=manifest["run_id"], provider=issue["provider"], issue=issue["id"],
                version=contract["version"], sha256=digest(data))
    require(all(meta.values()), "合同身份不完整")
    return (f"spec_version: {version}\ncontract: " + json.dumps(meta, ensure_ascii=False) + "\n\n").encode() + data


def parse_spec(raw: bytes, manifest: Path | None) -> tuple[str, set[str]]:
    text = raw.decode("utf-8-sig").replace("\r\n", "\n")
    v = field(text.split("\n", 1)[0], "spec_version")
    require(re.fullmatch(r"V[1-9][0-9]*", v), "无效 spec_version")
    if manifest:
        require(raw == contract_spec(manifest, v), "本地规格与冻结合同不一致")
    else:
        require(not re.search(r"^contract:", text, re.M), "需要原合同 manifest")
        for key in ("source", "constraints", "authority"):
            field(text, key)
    return v, criteria(text, bool(manifest))


def inspect_pair(root: Path, manifest: Path | None) -> dict:
    spec = (root / "spec.md").read_bytes()
    design = (root / "design.md").read_bytes()
    v, ids = parse_spec(spec, manifest)
    text = design.decode("utf-8-sig").replace("\r\n", "\n")
    d = field(text, "design_version")
    require(re.fullmatch(r"D[1-9][0-9]*", d), "需要有效 D 版本，待设计不能生效")
    require(field(text, "spec_version") == v and field(text, "spec_sha256") == digest(spec),
            "Design 未绑定当前 SPEC")
    require(criteria(text) == ids, "Design 与 SPEC 验收编号不一致")
    field(text, "verify")
    return dict(spec_version=v, design_version=d, spec_sha256=digest(spec), design_sha256=digest(design))


def snapshot(root: Path, key: str) -> Path:
    require(re.fullmatch(r"[a-f0-9]{64}", key), "无效快照标识")
    return root / "snapshots" / key


def archive(root: Path, data: bytes) -> str:
    key = digest(data)
    dest = snapshot(root, key)
    try:
        with dest.open("xb") as out:
            out.write(data)
        dest.chmod(0o444)
    except FileExistsError:
        require(dest.read_bytes() == data, "已有快照损坏")
    return key


def current(root: Path) -> tuple[str, dict]:
    key = (root / "current").read_text(encoding="ascii").strip()
    data = snapshot(root, key).read_bytes()
    require(digest(data) == key, "当前记录损坏")
    state = json.loads(data)
    for name in ("spec_sha256", "design_sha256"):
        require(digest(snapshot(root, state[name]).read_bytes()) == state[name], "历史快照损坏")
    return key, state


def check(root: Path) -> dict:
    key, state = current(root)
    manifest = Path(state["manifest"]) if state["manifest"] else None
    pair = inspect_pair(root, manifest)
    require(all(state[k] == value for k, value in pair.items()), "文件已偏离当前冻结记录")
    require(current(root)[0] == key, "核对期间基线已切换")
    return dict(pair, baseline=key)


def freeze(root: Path, previous: str | None, reason: str, manifest: Path | None) -> dict:
    require(reason.strip(), "需注明决定依据")
    if (root / "current").exists():
        key, old = current(root)
        require(key == previous, "须指定原冻结标识 --previous，不能覆盖其他更新")
        require(bool(old["manifest"]) == bool(manifest), "不得切换合同来源类型")
    else:
        require(previous is None, "找不到原冻结记录")
        old = None
    pair = inspect_pair(root, manifest)
    for name in ("spec_version", "design_version"):
        before = int(old[name][1:]) if old else 0
        require(int(pair[name][1:]) in (before, before + 1), "版本须从 1 起，保持或递增一级")
    if old and pair["spec_version"] != old["spec_version"] and pair["design_version"] == old["design_version"]:
        field((root / "design.md").read_text(encoding="utf-8"), "reuse")
    (root / "snapshots").mkdir(exist_ok=True)
    for name in ("spec", "design"):
        require(archive(root, (root / f"{name}.md").read_bytes()) == pair[name + "_sha256"], "冻结期间文件变化")
    record = dict(pair, previous=previous, reason=reason, manifest=str(manifest) if manifest else None)
    key = archive(root, json.dumps(record, ensure_ascii=False, sort_keys=True).encode())
    with tempfile.NamedTemporaryFile(dir=root, delete=False) as tmp:
        tmp.write(key.encode("ascii"))
    os.replace(tmp.name, root / "current")
    return check(root)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("init", "prepare", "freeze", "check"))
    parser.add_argument("--task", type=Path, required=True)
    parser.add_argument("--manifest", type=Path, help="仅外部合同模式使用")
    parser.add_argument("--previous")
    parser.add_argument("--reason")
    args = parser.parse_args(argv)
    root = args.task.resolve()
    manifest = args.manifest.resolve() if args.manifest else None
    try:
        if args.command == "check":
            result = check(root)
        elif args.command == "freeze":
            lock = root / ".freeze.lock"
            lock.touch(exist_ok=False)
            try:
                result = freeze(root, args.previous, args.reason or "", manifest)
            finally:
                lock.unlink()
        else:
            spec, design = root / "spec.md", root / "design.md"
            if args.command == "init":
                root.mkdir(parents=True, exist_ok=True)
                require(not any(p.exists() for p in (spec, design, root / "current")), "任务已存在")
                data = contract_spec(manifest, "V1") if manifest else (
                    "spec_version: V1\nsource: \nconstraints: \nauthority: \n\nA1 \n").encode()
                with spec.open("xb") as out:
                    out.write(data)
                with design.open("x", encoding="utf-8") as out:
                    out.write(EMPTY_DESIGN)
                result = {"task": str(root), "status": "待设计"}
            else:
                raw = spec.read_bytes()
                v, ids = parse_spec(raw, manifest)
                result = dict(spec_version=v, spec_sha256=digest(raw), criteria=sorted(ids))
                if design.read_text(encoding="utf-8") == EMPTY_DESIGN and not (root / "current").exists():
                    lines = ["design_version: 待设计", f"spec_version: {v}",
                             f"spec_sha256: {digest(raw)}", "verify: ", ""]
                    lines.extend(f"{item} " for item in sorted(ids))
                    pending = "\n".join(lines) + "\n"
                    design.write_text(pending, encoding="utf-8")
        print(json.dumps(result, ensure_ascii=False))
        return 0
    except (OSError, ValueError, TypeError, KeyError, AttributeError) as exc:
        print(f"基线不可用：{exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
