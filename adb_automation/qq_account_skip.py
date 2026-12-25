"""QQ 账号标识与本地名单。缓存只保存展示/匹配字段，不保存 UI 和登录信息。"""
from __future__ import annotations

import json
import re
import tempfile
from pathlib import Path

from .adb import RUNTIME_ROOT

KNOWN_QQ_ACCOUNTS_PATH = RUNTIME_ROOT / "qq_accounts_cache.json"


def normalize_skip_accounts(raw) -> list[str]:
    if isinstance(raw, str):
        raw = re.split(r"[,，;；\r\n]+", raw)
    if not isinstance(raw, (list, tuple, set, frozenset)):
        return []
    return list(dict.fromkeys(s for item in raw if item is not None and (s := str(item).strip())))


def _field(account, name):
    return str(account.get(name) or "").strip()


def _merge_accounts(accounts):
    if not isinstance(accounts, (list, tuple)):
        return []
    merged = []
    for row in accounts:
        if not isinstance(row, dict):
            continue
        number = _field(row, "qq_id")
        key = _field(row, "key") or number
        if not key:
            continue
        name, label = _field(row, "nickname"), _field(row, "label")
        old = next((a for a in merged if (number and a["qq_id"] == number) or a["key"] == key), None)
        if old is None:
            old = {}
            merged.append(old)
        key = _field(row, "key") or old.get("key") or number
        number = number or old.get("qq_id", "")
        name = name or old.get("nickname", "")
        if name and number:
            label = f"{name}({number})"
        elif not label or label == key:
            label = old.get("label") or name or number or key
        old.update(qq_id=number, nickname=name, label=label, key=key)
    return merged


def load_known_qq_accounts(path=None) -> list[dict]:
    try:
        text = Path(path or KNOWN_QQ_ACCOUNTS_PATH).read_text(encoding="utf-8-sig")
        return _merge_accounts(json.loads(text))
    except (OSError, ValueError, TypeError, RecursionError):
        return []


def save_known_qq_accounts(accounts, path=None) -> list[dict]:
    """合并历史与新识别的账号；磁盘不可写时仍返回内存名单。"""
    merged = _merge_accounts(load_known_qq_accounts(path) + _merge_accounts(accounts))
    temp = None
    try:
        dest = Path(path or KNOWN_QQ_ACCOUNTS_PATH)
        dest.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=dest.parent,
                                         prefix=dest.name + ".", suffix=".tmp", delete=False) as out:
            temp = Path(out.name)
            json.dump(merged, out, ensure_ascii=False, indent=2)
        temp.replace(dest)
    except (OSError, ValueError, TypeError):
        if temp:
            try:
                temp.unlink(missing_ok=True)
            except OSError:
                pass
    return merged


def account_matches_skip(account, skip_keys) -> bool:
    if not isinstance(account, dict):
        return False
    keys = set(normalize_skip_accounts(skip_keys))
    if any(_field(account, k) in keys for k in ("key", "qq_id", "label")):
        return True
    name = _field(account, "nickname")
    return name in keys and not name.isdigit() and not re.search(r"[（(].*[）)]$", name)


def nickname_matches_skip_unambiguously(nickname, skip_keys, known_accounts=None) -> bool:
    name = str(nickname or "").strip()
    keys = normalize_skip_accounts(skip_keys)
    if not name or not keys:
        return False
    if name in keys:
        return True
    if known_accounts is None:
        known_accounts = load_known_qq_accounts()
    matches = [a for a in known_accounts if isinstance(a, dict) and _field(a, "nickname") == name]
    return bool(matches) and all(account_matches_skip(a, keys) for a in matches)


def format_skip_summary(skip_keys, known_accounts=None) -> str:
    keys = normalize_skip_accounts(skip_keys)
    if not keys:
        return "无"
    accounts = _merge_accounts(load_known_qq_accounts() if known_accounts is None else known_accounts)
    labels = []
    for key in keys:
        labels.extend([a["label"] for a in accounts if account_matches_skip(a, [key])] or [key])
    return "、".join(dict.fromkeys(labels))
