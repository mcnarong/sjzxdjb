from __future__ import annotations

from ._bytecode_loader import exec_recovered_module as _exec_recovered_module

_exec_recovered_module(globals(), 'adb_automation\\failure_guidance.pyc')

del _exec_recovered_module

from .adb import RUNTIME_ROOT as _ADB_RUNTIME_ROOT


PROJECT_ROOT = _ADB_RUNTIME_ROOT


def _patch_classify_prefers_root_cause():
    """让失败提示按"最内层真实原因"分类。

    原来的逻辑只要异常链里出现 ScriptCancelled / "脚本已停止"，就一律提示
    "收到停止请求"。但实际上：等待超时等错误在 GUI 里被包装成 ScriptCancelled
    之后，也会命中这条规则，于是日志会误报成"用户点了停止"。
    """
    global _classify
    original = _classify

    def _classify_prefer_specific(chain, combined):
        text_all = " | ".join(str(exc) for exc in chain) or combined
        if "等待超时" in text_all:
            return FailureKind(
                reason="页面等待超时：规定时间内没有等到预期页面（例如 QQ 授权后游戏一直没回来）。",
                checks=(
                    "手机上当前停在哪个页面（看最近截图）",
                    "QQ 授权页是否卡住不动，或网络很慢",
                    "无线 ADB 是否掉线、手机是否锁屏",
                ),
                fix="多数情况脚本会自动返回并重新授权；若仍失败，手动退回游戏重新登录后再跑。",
                code="step_check",
            )
        kind = original(chain, combined)
        if getattr(kind, "code", "") != "cancelled":
            return kind
        others = [exc for exc in chain if type(exc).__name__ != "ScriptCancelled"]
        if not others:
            return kind
        text = " | ".join(str(exc) for exc in others) or combined
        return original(others, text)

    _classify = _classify_prefer_specific


_patch_classify_prefers_root_cause()
del _patch_classify_prefers_root_cause
