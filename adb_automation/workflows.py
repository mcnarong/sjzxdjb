from __future__ import annotations

from ._bytecode_loader import exec_recovered_module as _exec_recovered_module

_exec_recovered_module(globals(), 'adb_automation\\workflows.pyc')

del _exec_recovered_module

import sys as _sys
from pathlib import Path as _Path
from .adb import RESOURCE_ROOT as _ADB_RESOURCE_ROOT
from .adb import RUNTIME_ROOT as _ADB_RUNTIME_ROOT
from .wait_settings import get_wait_seconds as _wait_seconds
from .balance_monitor import (
    DEFAULT_BALANCE_WARN_WAN, extract_havoc_balance_from_image, format_balance_wan,
    is_balance_low, normalize_balance_warn_wan, save_account_balance,
)
from .qq_account_skip import (
    account_matches_skip, format_skip_summary, load_known_qq_accounts,
    normalize_skip_accounts, save_known_qq_accounts,
)


def _bundle_root():
    bundle_root = getattr(_sys, "_MEIPASS", None)
    return _Path(bundle_root) if bundle_root else _ADB_RESOURCE_ROOT


def _resource_path(name):
    external = _ADB_RUNTIME_ROOT / name
    if external.exists():
        return external
    bundle = _bundle_root()
    if bundle is not None:
        bundled = bundle / name
        if bundled.exists():
            return bundled
    return external


def _refresh_device_profiles_for_onefile():
    global PROJECT_ROOT
    global CUSTOM_PROFILE_PATH
    global DEVICE_PROFILE_DIR
    global DELTA_FORCE_DEVICE_PROFILES
    global DELTA_FORCE_SCREEN
    global DELTA_FORCE_STATIONS
    global DELTA_FORCE_LOBBY_BACK_TAP
    global DELTA_FORCE_DETAIL_BACK_TAP
    global DELTA_FORCE_SETTINGS_TAP
    global DELTA_FORCE_LOGOUT_TAP
    global DELTA_FORCE_LOGOUT_CONFIRM_TAP
    global DELTA_FORCE_LOGIN_AGREEMENT_TAP
    global DELTA_FORCE_ACTION_BUTTON_TAP
    global DELTA_FORCE_REPLENISH_PRICE_TAP
    global QQ_DEVICE_PROFILES

    CUSTOM_PROFILE_PATH = _resource_path("device_profiles.json")
    DEVICE_PROFILE_DIR = _resource_path("device_profiles")
    delta_profiles = _required_profiles("delta_force_profiles", "delta_force")
    qq_profiles = _required_profiles("qq_profiles", "qq")

    DELTA_FORCE_DEVICE_PROFILES = delta_profiles
    DELTA_FORCE_SCREEN = delta_profiles[0]["screen"]
    DELTA_FORCE_STATIONS = delta_profiles[0]["stations"]
    DELTA_FORCE_LOBBY_BACK_TAP = delta_profiles[0]["lobby_back_tap"]
    DELTA_FORCE_DETAIL_BACK_TAP = delta_profiles[0]["detail_back_tap"]
    DELTA_FORCE_SETTINGS_TAP = delta_profiles[0]["settings_tap"]
    DELTA_FORCE_LOGOUT_TAP = delta_profiles[0]["logout_tap"]
    DELTA_FORCE_LOGOUT_CONFIRM_TAP = delta_profiles[0]["logout_confirm_tap"]
    DELTA_FORCE_LOGIN_AGREEMENT_TAP = delta_profiles[0]["login_agreement_tap"]
    DELTA_FORCE_ACTION_BUTTON_TAP = delta_profiles[0]["action_button_tap"]
    DELTA_FORCE_REPLENISH_PRICE_TAP = delta_profiles[0]["replenish_price_tap"]
    QQ_DEVICE_PROFILES = qq_profiles
    PROJECT_ROOT = _ADB_RUNTIME_ROOT


_refresh_device_profiles_for_onefile()
del _refresh_device_profiles_for_onefile


def refresh_device_profiles():
    global PROJECT_ROOT
    global CUSTOM_PROFILE_PATH
    global DEVICE_PROFILE_DIR
    global DELTA_FORCE_DEVICE_PROFILES
    global DELTA_FORCE_SCREEN
    global DELTA_FORCE_STATIONS
    global DELTA_FORCE_LOBBY_BACK_TAP
    global DELTA_FORCE_DETAIL_BACK_TAP
    global DELTA_FORCE_SETTINGS_TAP
    global DELTA_FORCE_LOGOUT_TAP
    global DELTA_FORCE_LOGOUT_CONFIRM_TAP
    global DELTA_FORCE_LOGIN_AGREEMENT_TAP
    global DELTA_FORCE_ACTION_BUTTON_TAP
    global DELTA_FORCE_REPLENISH_PRICE_TAP
    global QQ_DEVICE_PROFILES

    CUSTOM_PROFILE_PATH = _resource_path("device_profiles.json")
    DEVICE_PROFILE_DIR = _resource_path("device_profiles")
    delta_profiles = _required_profiles("delta_force_profiles", "delta_force")
    qq_profiles = _required_profiles("qq_profiles", "qq")

    DELTA_FORCE_DEVICE_PROFILES = delta_profiles
    DELTA_FORCE_SCREEN = delta_profiles[0]["screen"]
    DELTA_FORCE_STATIONS = delta_profiles[0]["stations"]
    DELTA_FORCE_LOBBY_BACK_TAP = delta_profiles[0]["lobby_back_tap"]
    DELTA_FORCE_DETAIL_BACK_TAP = delta_profiles[0]["detail_back_tap"]
    DELTA_FORCE_SETTINGS_TAP = delta_profiles[0]["settings_tap"]
    DELTA_FORCE_LOGOUT_TAP = delta_profiles[0]["logout_tap"]
    DELTA_FORCE_LOGOUT_CONFIRM_TAP = delta_profiles[0]["logout_confirm_tap"]
    DELTA_FORCE_LOGIN_AGREEMENT_TAP = delta_profiles[0]["login_agreement_tap"]
    DELTA_FORCE_ACTION_BUTTON_TAP = delta_profiles[0]["action_button_tap"]
    DELTA_FORCE_REPLENISH_PRICE_TAP = delta_profiles[0]["replenish_price_tap"]
    QQ_DEVICE_PROFILES = qq_profiles
    PROJECT_ROOT = _ADB_RUNTIME_ROOT
    return qq_profiles, delta_profiles


def _set_sleep_after_note(steps, note_part, seconds):
    for step in steps:
        if step.get("action") in {"sleep", "wait"} and note_part in str(step.get("note", "")):
            step["seconds"] = seconds


def _set_sleep_after_previous_note(steps, previous_note_part, seconds):
    previous = None
    for step in steps:
        if (
            previous is not None
            and step.get("action") in {"sleep", "wait"}
            and previous_note_part in str(previous.get("note", ""))
        ):
            step["seconds"] = seconds
            return
        previous = step


def _replace_sleep_after_previous_note_with_step(steps, previous_note_part, replacement):
    previous = None
    for index, step in enumerate(steps):
        if (
            previous is not None
            and step.get("action") in {"sleep", "wait"}
            and previous_note_part in str(previous.get("note", ""))
        ):
            steps[index] = replacement
            return True
        previous = step
    return False


def _replace_sleep_seconds(steps, old_seconds, new_seconds):
    for step in steps:
        if step.get("action") in {"sleep", "wait"} and float(step.get("seconds", step.get("duration", 1))) == float(old_seconds):
            step["seconds"] = new_seconds


def _path_endswith(step, path):
    return str(step.get("path", "")).replace("\\", "/").endswith(path)


def _has_wait_step(steps, note_part):
    return any(
        step.get("action") == "wait_foreground_package" and note_part in str(step.get("note", ""))
        for step in steps
    )


def _ensure_qq_stopped_before_entry(steps):
    """进入游戏前先强停后台 QQ 与残留三角洲进程，清掉 MIUI 小窗和上次崩溃留下的页面。"""
    if not isinstance(steps, list):
        return False
    qq_pkg = globals().get("QQ_PACKAGE", "com.tencent.mobileqq")
    dfm_pkg = globals().get("DELTA_FORCE_PACKAGE", "com.tencent.tmgp.dfm")
    changed = False
    has_qq_stop = any(
        isinstance(step, dict) and step.get("action") == "shell" and step.get("command") == ["am", "force-stop", qq_pkg]
        for step in steps
    )
    has_dfm_stop = any(
        isinstance(step, dict) and step.get("action") == "shell" and step.get("command") == ["am", "force-stop", dfm_pkg]
        for step in steps
    )
    insert_at = 1 if steps and steps[0].get("action") == "key" else 0
    if not has_qq_stop:
        steps.insert(
            insert_at,
            {
                "action": "shell",
                "command": ["am", "force-stop", qq_pkg],
                "allow_dynamic_screen": True,
                "note": "启动游戏前清理后台 QQ 悬浮窗与残留页面",
            },
        )
        insert_at += 1
        changed = True
    if not has_dfm_stop:
        steps.insert(
            insert_at,
            {
                "action": "shell",
                "command": ["am", "force-stop", dfm_pkg],
                "allow_dynamic_screen": True,
                "note": "启动游戏前清理残留三角洲进程（确保从干净登录流程进入）",
            },
        )
        changed = True
    return changed


def _patch_login_steps(workflow, steps):
    """登录阶段加保险：
    1) 「如果显示登录页则点击 QQ 登录」-> tap_login_qq（等资源校验/登录按钮真正就绪、校验协议勾选、关弹窗再点）；
    2) 「QQ 第一层/第二层授权」-> tap_qq_authorize（等加载、识别“同意”、一键登录恢复）；
    3) 「等待 QQ 授权页打开」-> 挂 recover_qq_open（10 秒没起来就关提示 + 重新点一次）。
    """
    profile = {}
    if hasattr(workflow, "selected_delta_force_profile"):
        try:
            profile = workflow.selected_delta_force_profile() or {}
        except Exception:
            profile = {}
    login_tap = profile.get("login_qq_tap") if isinstance(profile.get("login_qq_tap"), dict) else None
    auth1 = profile.get("qq_authorize_first_tap") if isinstance(profile.get("qq_authorize_first_tap"), dict) else None
    auth2 = profile.get("qq_authorize_second_tap") if isinstance(profile.get("qq_authorize_second_tap"), dict) else None
    start_recover = None
    if login_tap and auth1 and auth2:
        start_recover = {
            "login_tap": dict(login_tap),
            "auth1_tap": dict(auth1),
            "auth2_tap": dict(auth2),
            "qq_wait": _wait_seconds("qq_login_open_timeout"),
            "auth_gap": 1.0,
            "auth1_wait": _wait_seconds("after_first_authorization"),
            "return_timeout": _wait_seconds("qq_login_return_timeout"),
        }
    changed = False
    for step in steps:
        note = str(step.get("note", ""))
        if step.get("action") == "tap" and "点击 QQ 登录" in note:
            step["action"] = "tap_login_qq"
            step["ready_timeout"] = 130.0
            changed = True
        elif step.get("action") == "tap" and ("第一层授权" in note or "第二层授权" in note):
            step["action"] = "tap_qq_authorize"
            step["ready_timeout"] = 10.0
            changed = True
        elif (
            step.get("action") == "wait_foreground_package"
            and "等待 QQ 授权页打开" in note
            and login_tap is not None
        ):
            step["recover_qq_open"] = {
                "first_wait": 10.0,
                "retry_timeout": 20.0,
                "login_tap": dict(login_tap),
            }
            changed = True
        elif step.get("action") == "tap" and "点击开始游戏" in note:
            step["action"] = "tap_delta_force_start_game"
            step["ready_timeout"] = 45.0
            step["allow_dynamic_screen"] = True
            if start_recover is not None:
                step["recover_login"] = dict(start_recover)
            changed = True
    return changed


def _insert_notice_step(steps):
    """在关键节点插入「关闭全屏提示」步骤：遇到就点掉，没遇到就继续。

    这类提示（成长守护弹窗、安全观察期公告）会挡住整个大厅/特勤处，
    不关掉的话后面的点击全是空点；没有提示时该动作只截一张图就返回，不点任何地方。
    """
    anchors = (
        ("after", "wait_foreground_package", "等待 QQ 授权完成并返回三角洲"),
        ("before", "tap", "点击大厅底部特勤处"),
    )
    inserted = 0
    for where, action, note_part in anchors:
        target_index = None
        for index, step in enumerate(steps):
            if step.get("action") != action:
                continue
            if note_part not in str(step.get("note", "")):
                continue
            target_index = index + 1 if where == "after" else index
            break
        if target_index is None:
            continue
        if where == "after":
            already = target_index < len(steps) and steps[target_index].get("action") == "dismiss_blocking_notice"
        else:
            already = target_index > 0 and steps[target_index - 1].get("action") == "dismiss_blocking_notice"
        if already:
            continue
        steps.insert(
            target_index,
            {
                "action": "dismiss_blocking_notice",
                "timeout": 6.0,
                "note": "关闭安全观察期/公告等全屏提示",
                # 三角洲的登录页、模式选择页、大厅背景通常带 CG/动画，
                # 逐帧差分永远“不稳定”。这一步只识别并关闭覆盖层，不需要等画面静止；
                # 不标记的话 capture_verified_screen 会重试 5 次后判失败，直接卡进人工等待。
                "allow_dynamic_screen": True,
            },
        )
        inserted += 1
    return inserted > 0


def _mark_dynamic_entry_steps(steps):
    """给登录后进入大厅的过渡步骤标记“允许动态画面”。

    「点击开始游戏」后的烽火地带模式页、「点击大厅底部特勤处」前的大厅页面
    都可能有持续动画。稳定校验失败不应该阻断流程；点击是否正确由后续的
    特勤处界面校验兜底。
    """
    changed = False
    for step in steps:
        action = str(step.get("action") or "")
        note = str(step.get("note", ""))
        # 识别/校验类动作只读屏、只点自己识别出的弹窗按钮，不需要等画面静止。
        dynamic_action = (
            action == "dismiss_blocking_notice"
            or action.startswith("dismiss_")
            or action.startswith("verify_")
            or action in ("select_delta_force_fenghuo_mode", "ensure_delta_force_login_ready", "tap_delta_force_start_game")
        )
        dynamic_tap = action == "tap" and ("点击开始游戏" in note or "点击大厅底部特勤处" in note)
        if (dynamic_action or dynamic_tap) and not step.get("allow_dynamic_screen"):
            step["allow_dynamic_screen"] = True
            changed = True
    return changed


def _attach_login_recovery(workflow, steps):
    """给「等待 QQ 授权完成并返回三角洲」这一步挂上自救参数。

    QQ 授权偶尔会卡住（点了同意按钮变灰、游戏一直不回来）。挂上坐标和等待时机后，
    wait_foreground_package 到点会自动返回退出、重走一次 QQ 登录和两层授权。
    """
    profile = {}
    if hasattr(workflow, "selected_delta_force_profile"):
        try:
            profile = workflow.selected_delta_force_profile() or {}
        except Exception:
            profile = {}
    login_tap = profile.get("login_qq_tap")
    auth1 = profile.get("qq_authorize_first_tap")
    auth2 = profile.get("qq_authorize_second_tap")
    if not (isinstance(login_tap, dict) and isinstance(auth1, dict) and isinstance(auth2, dict)):
        return False
    config = {
        "first_wait": 18.0,
        "retry_timeout": 30.0,
        "login_tap": dict(login_tap),
        "auth1_tap": dict(auth1),
        "auth2_tap": dict(auth2),
        "qq_wait": _wait_seconds("qq_login_open_timeout"),
        "auth_gap": 1.0,
        "auth1_wait": _wait_seconds("after_first_authorization"),
    }
    for step in steps:
        if step.get("action") == "wait_foreground_package" and "等待 QQ 授权完成并返回三角洲" in str(step.get("note", "")):
            step["recover_login"] = dict(config)
            return True
    return False


def _remove_sleep_after_previous_note(steps, previous_note_part):
    filtered = []
    previous = None
    removed = False
    for step in steps:
        if (
            not removed
            and previous is not None
            and step.get("action") in {"sleep", "wait"}
            and previous_note_part in str(previous.get("note", ""))
        ):
            removed = True
            previous = step
            continue
        filtered.append(step)
        previous = step
    return filtered


def _remove_delta_login_check_and_mode_steps(steps):
    # 预登录态检查与选择烽火模式依赖屏幕识别，误判会导致脚本中断；
    # 去掉后直接按固定顺序执行 QQ 登录和点击开始游戏，点空不算失败。
    removed_actions = {"ensure_delta_force_login_ready", "select_delta_force_fenghuo_mode"}
    return [step for step in steps if str(step.get("action", "")) not in removed_actions]


def _patch_fast_waits():
    original_entry = AutomationWorkflow.build_delta_force_entry_steps
    original_exit = AutomationWorkflow.build_delta_force_exit_steps
    original_qq_open = AutomationWorkflow.build_qq_open_account_list_steps
    original_qq_payload = AutomationWorkflow.build_qq_switch_account_payload
    original_station_open = AutomationWorkflow.build_delta_force_station_open_steps
    original_collect = AutomationWorkflow.build_delta_force_collect_steps
    original_produce = AutomationWorkflow.build_delta_force_produce_steps
    original_replenish = AutomationWorkflow.build_delta_force_replenish_steps
    original_delta_payload = AutomationWorkflow.build_delta_force_payload

    def build_delta_force_entry_steps_fast(self):
        steps = original_entry(self)
        steps = _remove_delta_login_check_and_mode_steps(steps)
        _ensure_qq_stopped_before_entry(steps)
        # Keep the shortened route, but leave enough time for slower wireless/UI transitions.
        _set_sleep_after_note(steps, "等待登录页加载", _wait_seconds("launch_game_load"))
        _set_sleep_after_previous_note(steps, "QQ 登录", _wait_seconds("after_qq_login"))
        _set_sleep_after_previous_note(steps, "第一层授权", _wait_seconds("after_first_authorization"))
        _set_sleep_after_previous_note(steps, "第二层授权", _wait_seconds("after_second_authorization"))
        applied_first = _replace_sleep_after_previous_note_with_step(
            steps,
            "QQ 登录",
            {
                "action": "wait_foreground_package",
                "packages": ["com.tencent.mobileqq"],
                "timeout": _wait_seconds("qq_login_open_timeout"),
                "settle_seconds": _wait_seconds("after_qq_login"),
                "allow_dynamic_screen": True,
                "note": "等待 QQ 授权页打开",
            },
        )
        applied_second = _replace_sleep_after_previous_note_with_step(
            steps,
            "第二层授权",
            {
                "action": "wait_foreground_package",
                "packages": ["com.tencent.tmgp.dfm"],
                "timeout": _wait_seconds("qq_login_return_timeout"),
                "settle_seconds": _wait_seconds("after_second_authorization"),
                "allow_dynamic_screen": True,
                "note": "等待 QQ 授权完成并返回三角洲",
            },
        )
        if not (applied_first and applied_second) and not _has_wait_step(steps, "等待 QQ 授权完成并返回三角洲"):
            # 替换是按 note 文案匹配的，原文案一旦变化这里会静默失效，留下日志方便排查。
            self.log("⚠️ 提示: 未找到需要替换为 wait_foreground_package 的等待步骤（文案可能已变化），请检查 workflows 补丁匹配规则。")
        _attach_login_recovery(self, steps)
        _patch_login_steps(self, steps)
        _insert_notice_step(steps)
        _mark_dynamic_entry_steps(steps)
        _set_sleep_after_previous_note(steps, "点击开始游戏", _wait_seconds("after_start_game"))
        _set_sleep_after_previous_note(steps, "特勤处", _wait_seconds("after_special_office"))
        steps = [step for step in steps if step.get("action") != "dismiss_delta_force_lobby_overlay"]
        for step in steps:
            if step.get("action") == "dismiss_delta_force_start_popup":
                step["wait_after"] = _wait_seconds("start_popup_check")
        return steps

    def build_delta_force_exit_steps_fast(self):
        steps = original_exit(self)
        _set_sleep_after_previous_note(steps, "从特勤处返回大厅", _wait_seconds("back_to_lobby"))
        _set_sleep_after_previous_note(steps, "右上角设置", _wait_seconds("open_settings"))
        _set_sleep_after_previous_note(steps, "退出登录", _wait_seconds("logout_confirm"))
        _set_sleep_after_previous_note(steps, "关闭游戏进程", _wait_seconds("close_game_process"))

        replaced = []
        verify_timeout = max(25.0, float(_wait_seconds("login_page_after_logout")))
        for step in steps:
            note = str(step.get("note", ""))
            if step.get("action") in {"sleep", "wait"} and "等待退出登录加载到登录页" in note:
                replaced.append(
                    {
                        "action": "verify_delta_force_logout",
                        "timeout": verify_timeout,
                        "screenshot_path": "captures/gui_logout_05_login_agreement_checked.png",
                        "allow_dynamic_screen": True,
                        "note": "确认退出到三角洲登录页并确保协议已勾选",
                    }
                )
                continue
            if (
                _path_endswith(step, "captures/gui_logout_04_login_page.png")
                or _path_endswith(step, "captures/gui_logout_05_login_agreement_checked.png")
                or "等级解锁预览" in note
                or "等待预览页关闭" in note
                or "勾选登录页协议同意框" in note
                or "等待协议勾选生效" in note
                or _path_endswith(step, "captures/gui_production_after_exit.png")
            ):
                continue
            replaced.append(step)
        steps = _remove_sleep_after_previous_note(replaced, "返回手机桌面")
        return steps

    def build_qq_open_account_list_steps_fast(self, profile=None):
        steps = original_qq_open(self, profile)
        _set_sleep_after_note(steps, "等待 QQ 首页加载", _wait_seconds("qq_home_load"))
        _set_sleep_after_note(steps, "等待安全提醒处理完成", _wait_seconds("qq_security"))
        _set_sleep_after_note(steps, "等待 QQ 设置页打开", _wait_seconds("qq_settings_open"))
        _set_sleep_after_note(steps, "等待账号与安全页打开", _wait_seconds("qq_account_security_open"))
        _set_sleep_after_previous_note(steps, "重置 QQ 当前页面", _wait_seconds("qq_reset"))
        return steps

    def build_qq_switch_account_payload_fast(self, include_select=True):
        payload = original_qq_payload(self, include_select)
        steps = payload.get("steps", [])
        if isinstance(steps, list):
            _set_sleep_after_note(steps, "等待 QQ 完成账号切换", _wait_seconds("qq_switch_complete"))
            _set_sleep_after_note(steps, "等待手机桌面显示", _wait_seconds("phone_home_show"))
        return payload

    def build_delta_force_station_open_steps_fast(self, station):
        steps = original_station_open(self, station)
        _replace_sleep_seconds(steps, 4, _wait_seconds("station_action"))
        return steps

    def build_delta_force_collect_steps_fast(self, station):
        steps = original_collect(self, station)
        _replace_sleep_seconds(steps, 4, _wait_seconds("station_action"))
        return steps

    def build_delta_force_produce_steps_fast(self, screenshot_suffix=None):
        steps = original_produce(self, screenshot_suffix)
        _replace_sleep_seconds(steps, 4, _wait_seconds("station_action"))
        return steps

    def build_delta_force_replenish_steps_fast(self, screenshot_prefix):
        steps = original_replenish(self, screenshot_prefix)
        _replace_sleep_seconds(steps, 4, _wait_seconds("station_action"))
        return steps

    def build_delta_force_payload_fast(self):
        payload = original_delta_payload(self)
        steps = payload.get("steps", [])
        if isinstance(steps, list):
            _ensure_qq_stopped_before_entry(steps)
            _replace_sleep_seconds(steps, 4, _wait_seconds("station_action"))
            _set_sleep_after_note(steps, "等待登录页加载", _wait_seconds("launch_game_load"))
            _set_sleep_after_previous_note(steps, "QQ 登录", _wait_seconds("after_qq_login"))
            _set_sleep_after_previous_note(steps, "第一层授权", _wait_seconds("after_first_authorization"))
            _set_sleep_after_previous_note(steps, "第二层授权", _wait_seconds("after_second_authorization"))
            applied_first = _replace_sleep_after_previous_note_with_step(
                steps,
                "QQ 登录",
                {
                    "action": "wait_foreground_package",
                    "packages": ["com.tencent.mobileqq"],
                    "timeout": _wait_seconds("qq_login_open_timeout"),
                    "settle_seconds": _wait_seconds("after_qq_login"),
                    "allow_dynamic_screen": True,
                    "note": "等待 QQ 授权页打开",
                },
            )
            applied_second = _replace_sleep_after_previous_note_with_step(
                steps,
                "第二层授权",
                {
                    "action": "wait_foreground_package",
                    "packages": ["com.tencent.tmgp.dfm"],
                    "timeout": _wait_seconds("qq_login_return_timeout"),
                    "settle_seconds": _wait_seconds("after_second_authorization"),
                    "allow_dynamic_screen": True,
                    "note": "等待 QQ 授权完成并返回三角洲",
                },
            )
            if not (applied_first and applied_second) and not _has_wait_step(steps, "等待 QQ 授权完成并返回三角洲"):
                self.log("⚠️ 提示: 完整流程脚本里未找到需要替换为 wait_foreground_package 的等待步骤（文案可能已变化），请检查 workflows 补丁匹配规则。")
            _attach_login_recovery(self, steps)
            _patch_login_steps(self, steps)
            _insert_notice_step(steps)
            _mark_dynamic_entry_steps(steps)
            _set_sleep_after_previous_note(steps, "点击开始游戏", _wait_seconds("after_start_game"))
            _set_sleep_after_previous_note(steps, "特勤处", _wait_seconds("after_special_office"))
            _set_sleep_after_previous_note(steps, "从特勤处返回大厅", _wait_seconds("back_to_lobby"))
            _set_sleep_after_previous_note(steps, "右上角设置", _wait_seconds("open_settings"))
            _set_sleep_after_previous_note(steps, "退出登录", _wait_seconds("logout_confirm"))
            _set_sleep_after_previous_note(steps, "关闭游戏进程", _wait_seconds("close_game_process"))
            _set_sleep_after_note(steps, "等待退出登录加载到登录页", _wait_seconds("login_page_after_logout"))
            _set_sleep_after_note(steps, "等待协议勾选生效", _wait_seconds("agreement_effect"))
            for step in steps:
                if step.get("action") == "dismiss_delta_force_start_popup":
                    step["wait_after"] = _wait_seconds("start_popup_check")
        return payload

    AutomationWorkflow.build_delta_force_entry_steps = build_delta_force_entry_steps_fast
    AutomationWorkflow.build_delta_force_exit_steps = build_delta_force_exit_steps_fast
    AutomationWorkflow.build_qq_open_account_list_steps = build_qq_open_account_list_steps_fast
    AutomationWorkflow.build_qq_switch_account_payload = build_qq_switch_account_payload_fast
    AutomationWorkflow.build_delta_force_station_open_steps = build_delta_force_station_open_steps_fast
    AutomationWorkflow.build_delta_force_collect_steps = build_delta_force_collect_steps_fast
    AutomationWorkflow.build_delta_force_produce_steps = build_delta_force_produce_steps_fast
    AutomationWorkflow.build_delta_force_replenish_steps = build_delta_force_replenish_steps_fast
    AutomationWorkflow.build_delta_force_payload = build_delta_force_payload_fast


_patch_fast_waits()
del _patch_fast_waits


def _patch_fast_unattended_runner():
    def runner_without_step_checks(
        self,
        dry_run=False,
        pre_action_screenshots=False,
        stable_screen_before_action=False,
        verify_each_step=None,
    ):
        if verify_each_step is None:
            verify_each_step = False
        runner = ScriptRunner(
            self.client,
            base_dir=PROJECT_ROOT,
            log=self.log,
            dry_run=dry_run,
            should_stop=self.should_stop,
            log_countdown=True,
            pre_action_screenshots=pre_action_screenshots,
            stable_screen_before_action=stable_screen_before_action,
            verify_each_step=verify_each_step,
            manual_intervention=self.manual_intervention,
        )
        runner.selected_delta_force_profile = self.selected_delta_force_profile
        return runner

    AutomationWorkflow._runner = runner_without_step_checks


_patch_fast_unattended_runner()
del _patch_fast_unattended_runner


def _patch_matching_device_profile_preference():
    original_qq = AutomationWorkflow.selected_qq_device_profile
    original_delta = AutomationWorkflow.selected_delta_force_profile

    def prefer_matching_profile(self, selected, kind):
        info = self.current_device_info()
        if info is None:
            return selected
        matched = matching_device_profile(info, "qq" if kind == "qq" else "delta_force")
        if not matched:
            return selected
        profile, source = matched
        if profile.get("key") == selected.get("key"):
            return selected
        label = profile.get("label") or profile.get("key") or "自动匹配坐标"
        self.log(f"当前手机与所选坐标不一致，已自动切换到 {label} ({source})")
        return profile

    def selected_qq_device_profile_safe(self):
        try:
            selected = original_qq(self)
        except Exception:
            selected = {}
        matched = prefer_matching_profile(self, selected, "qq")
        if matched:
            return matched
        return original_qq(self)

    def selected_delta_force_profile_safe(self):
        try:
            selected = original_delta(self)
        except Exception:
            selected = {}
        matched = prefer_matching_profile(self, selected, "delta_force")
        if matched:
            return matched
        return original_delta(self)

    AutomationWorkflow.selected_qq_device_profile = selected_qq_device_profile_safe
    AutomationWorkflow.selected_delta_force_profile = selected_delta_force_profile_safe


_patch_matching_device_profile_preference()
del _patch_matching_device_profile_preference


def _patch_self_healing_station_inspection():
    global delta_force_special_office_score
    global delta_force_reward_screen_score
    import time as _t
    from .script_runner import delta_force_special_office_score as _sr_so_score
    from .script_runner import delta_force_reward_screen_score as _sr_reward_score
    from .script_runner import delta_force_main_lobby_point as _sr_lobby_point
    from .script_runner import _blocking_overlay_action as _sr_blocking_overlay

    delta_force_special_office_score = _sr_so_score
    delta_force_reward_screen_score = _sr_reward_score

    # 与 script_runner 保持一致：自愈点击用截图百分比，不写死分辨率。
    RECOVER_CLOSE = (0.9, 0.0741)
    RECOVER_BLANK = (0.75, 0.7593)
    RECOVER_ENTRY = (0.425, 0.9556)

    def _safe_sleep(workflow, seconds):
        deadline = _t.monotonic() + float(seconds)
        while _t.monotonic() < deadline:
            if hasattr(workflow, "check_stop_requested"):
                workflow.check_stop_requested()
            _t.sleep(min(0.2, max(0.02, deadline - _t.monotonic())))

    def _tap_fraction(workflow, image_path, fraction):
        try:
            from PIL import Image
            with Image.open(image_path) as image:
                width, height = image.size
        except Exception:
            return False
        workflow.client.tap(round(width * fraction[0]), round(height * fraction[1]))
        return True

    def _not_in_office_reason():
        return getattr(delta_force_special_office_score, "last_reason", "") or "页面特征不符"

    original_inspect = AutomationWorkflow.inspect_delta_force_station

    def inspect_delta_force_station_self_healing(self, station, index, path_prefix, message):
        check_path = PROJECT_ROOT / "captures" / f"{path_prefix}_{index:02d}_{station['key']}.png"
        check_path.parent.mkdir(parents=True, exist_ok=True)
        self.log(f"{station['label']}: {message}")
        self.client.screenshot(check_path)
        self.check_stop_requested()

        score = delta_force_special_office_score(check_path)
        confirmed_by_second_shot = False
        if score is None:
            # 二次确认：无线 ADB 慢或动画掉帧时，单张截图可能恰好是过渡帧。
            # 不确认就动手"自愈"，最坏会把本来正确的页面点乱。
            _safe_sleep(self, 0.8)
            self.client.screenshot(check_path)
            score = delta_force_special_office_score(check_path)
            if score is not None:
                confirmed_by_second_shot = True
                self.log(f"{station['label']}: 首张截图疑似过渡帧，二次截图确认已在特勤处")

        initial_score = score
        if score is None:
            # 覆盖层优先处理：成长守护弹窗 / 安全观察期公告会把整个特勤处挡住，点固定坐标没用。
            kind, point = _sr_blocking_overlay(check_path)
            if point:
                name = "遮挡弹窗" if kind == "dialog" else "全屏公告"
                self.log(f"{station['label']}: 自愈诊断 - 检测到{name}，尝试点击 {point}")
                for _ in range(2):
                    self.client.tap(int(point[0]), int(point[1]))
                    _safe_sleep(self, 1.3)
                    self.client.screenshot(check_path)
                    score = delta_force_special_office_score(check_path)
                    if score is not None:
                        self.log(f"{station['label']}: 已关闭{name}，确认回到特勤处")
                        break
                    kind, point = _sr_blocking_overlay(check_path)
                    if not point:
                        break
                    name = "遮挡弹窗" if kind == "dialog" else "全屏公告"
                    self.log(f"{station['label']}: 自愈诊断 - 还有{name}，继续点击 {point}")

        for attempt in range(3):
            if score is not None:
                break

            # 1. 诊断：是否仍停留在工位制作详情页？
            detail_score = delta_force_station_detail_score(check_path)
            if detail_score is not None:
                self.log(f"{station['label']}: 自愈诊断 - 当前停在制作详情页，点击左上角返回特勤处 (自愈尝试 {attempt + 1}/3)")
                profile = self.selected_delta_force_profile() if hasattr(self, "selected_delta_force_profile") else {}
                detail_back = profile.get("detail_back_tap") or {}
                if detail_back.get("x") is not None and detail_back.get("y") is not None:
                    self.client.tap(int(detail_back["x"]), int(detail_back["y"]))
                else:
                    _tap_fraction(self, check_path, (0.0708, 0.0463))
                _safe_sleep(self, 2.5)
                self.client.screenshot(check_path)
                score = delta_force_special_office_score(check_path)
                continue

            # 2. 诊断：是否停留在奖励动画界面？
            reward_score = delta_force_reward_screen_score(check_path)
            if reward_score is not None:
                self.log(f"{station['label']}: 自愈诊断 - 当前停在奖励动画界面，点击空白处跳过 (自愈尝试 {attempt + 1}/3)")
                _tap_fraction(self, check_path, RECOVER_BLANK)
                _safe_sleep(self, 2.5)
                self.client.screenshot(check_path)
                score = delta_force_special_office_score(check_path)
                continue

            # 3. 只有能"正面确认"在大厅时才点特勤处入口（正面状态导航，避免盲点）。
            lobby_score = _sr_lobby_point(check_path)
            if lobby_score is not None:
                self.log(f"{station['label']}: 自愈诊断 - 已确认在大厅，点击特勤处入口重新进入 (自愈尝试 {attempt + 1}/3)")
                profile = self.selected_delta_force_profile() if hasattr(self, "selected_delta_force_profile") else {}
                spec_tap = profile.get("special_office_tap") or {}
                if spec_tap.get("x") is not None and spec_tap.get("y") is not None:
                    self.client.tap(int(spec_tap["x"]), int(spec_tap["y"]))
                else:
                    _tap_fraction(self, check_path, RECOVER_ENTRY)
                _safe_sleep(self, 3.5)
                self.client.screenshot(check_path)
                score = delta_force_special_office_score(check_path)
                continue

            # 4. 无法确认页面：只做"温和"的关弹窗/点空白，然后重拍确认；仍确认不了就交给循环上限报错。
            self.log(
                f"{station['label']}: 自愈诊断 - 无法确认当前页面（{_not_in_office_reason()}），"
                f"仅尝试关闭弹窗后重新截图确认 (自愈尝试 {attempt + 1}/3)"
            )
            _tap_fraction(self, check_path, RECOVER_CLOSE)
            _safe_sleep(self, 1.0)
            _tap_fraction(self, check_path, RECOVER_BLANK)
            _safe_sleep(self, 1.0)
            self.client.screenshot(check_path)
            score = delta_force_special_office_score(check_path)

        if score is None:
            # 3 次自愈后仍未在特勤处，安全报错
            reason = _not_in_office_reason()
            if delta_force_station_detail_score(check_path):
                raise StepVerificationError(
                    f"{station['label']}: 复查时仍停在制作详情页，未返回特勤处，截图: {check_path}"
                )
            raise StepVerificationError(
                f"{station['label']}: 复查时未识别到三角洲特勤处（{reason}），自愈恢复失败，停止以避免继续点错，截图: {check_path}"
            )

        if initial_score is None and score is not None and not confirmed_by_second_shot:
            self.log(f"{station['label']}: 自愈成功，已回到特勤处（识别分数 {score:.3f}）")
        state = self.classify_delta_force_station(check_path, station)
        self.log(f"{station['label']}: {self.delta_force_state_label(state)}")
        return state

    AutomationWorkflow.inspect_delta_force_station = inspect_delta_force_station_self_healing


_patch_self_healing_station_inspection()
del _patch_self_healing_station_inspection


def _patch_robust_station_production():
    """加固工位制造与补齐流程：
    1) 点击槽位/选择制作项后优先认特勤处和制作详情页，最后才判断奖励动画，彻底杜绝详情页误判；
    2) 奖励跳过最多递归 1 次且使用短后缀 _r1，不再无限嵌套导致路径超限报错；
    3) 一键补齐遇到“价格变动提醒”弹窗（标题栏/价格按钮同特征）时自动二次点击确认购买（最多 3 次）；
    4) 补齐后材料仍不足（如资金不足/售罄）记录为本轮跳过，整体复查不再死磕重进。
    """
    original_prod_smart = AutomationWorkflow.run_delta_force_production_smart

    def run_delta_force_production_smart_clean(self):
        self._unreplenishable_stations = set()
        # 文件名跨轮复用，不能按目录修改时间猜测本轮截图。
        self._last_round_balance = None
        self._balance_detail_path = None
        return original_prod_smart(self)

    def _read_round_balance(self, runner, stations, all_busy):
        try:
            path = getattr(self, "_balance_detail_path", None)
            if path is None and all_busy and stations:
                self.check_stop_requested()
                self.log("制作台均在生产，打开首个台子查看仓库余额")
                tap = next(step for step in self.build_delta_force_station_open_steps(stations[0])
                           if step.get("action") == "tap")
                path = PROJECT_ROOT / "captures" / "gui_balance_probe.png"
                runner.run_steps([dict(tap, allow_no_change=True)])
                try:
                    runner.sleep_interruptible(1.5)
                    self.client.screenshot(path)
                finally:
                    self.check_stop_requested()
                    runner.run_steps([{"action": "tap", "xp": 0.068, "yp": 0.046,
                                       "allow_no_change": True, "note": "余额探查后返回特勤处"}])
                    runner.sleep_interruptible(1.2)
            if path is None:
                return
            balance = extract_havoc_balance_from_image(path)
            if not balance:
                self.log("本轮未能识别仓库余额，保留上次记录")
                return
            self._last_round_balance = balance
            self.log(f"当前仓库哈夫币余额: {balance['display']}（原始: {balance['raw_text']}）")
            warn = normalize_balance_warn_wan(getattr(self.options, "balance_warn_wan", None))
            if is_balance_low(balance["amount"], warn):
                self.log(f"⚠️ 低余额预警: 低于 {warn} 万")
        except ScriptCancelled:
            raise
        except Exception as exc:
            self.log(f"本轮余额检查失败，继续主流程: {type(exc).__name__}")

    def _dismiss_reward_and_retry(workflow, runner, station, index, pass_prefix, reward_score, reward_depth):
        workflow.log(f"{station['label']}: 点击槽位后出现领取奖励画面，先关闭奖励再复查，识别分数 {reward_score:.3f}")
        runner.run_steps(
            [
                {
                    "action": "tap",
                    "xp": 0.75,
                    "yp": 0.7593,
                    "allow_no_change": True,
                    "note": "点击空白处跳过奖励画面",
                },
                {"action": "sleep", "seconds": 3},
            ]
        )
        state = workflow.inspect_delta_force_station(
            station, index, f"{pass_prefix}_reward_verify", "领取奖励后复查当前状态"
        )
        if state == "empty":
            if reward_depth < 1:
                workflow.log(f"{station['label']}: 领取奖励后为空闲，继续进入制作")
                return workflow.run_delta_force_station_smart(
                    runner,
                    station,
                    index,
                    pass_prefix=f"{pass_prefix}_r{reward_depth + 1}",
                    _reward_depth=reward_depth + 1,
                )
            workflow.log(f"{station['label']}: 已重试跳过奖励界面，本轮跳过继续制作以避免重复循环")
        return state

    def run_delta_force_station_smart_robust(self, runner, station, index, pass_prefix="gui", _reward_depth=0):
        self.check_stop_requested()
        state = self.inspect_delta_force_station(station, index, f"{pass_prefix}_check", "截图检查当前状态")

        if state == "ready":
            self.log(f"{station['label']}: 检测到可领取，开始领取")
            runner.run_steps(self.build_delta_force_collect_steps(station))
            self.check_stop_requested()
            if self.options.delta_force_screenshots:
                self.client.screenshot(
                    PROJECT_ROOT / "captures" / f"{pass_prefix}_collect_{index:02d}_{station['key']}.png"
                )
            state = self.inspect_delta_force_station(
                station, index, f"{pass_prefix}_recheck", "领取完成，重新截图复查"
            )
            state = self.confirm_delta_force_station_state(
                runner, station, index, f"{pass_prefix}_collect_confirm", "领取后二次复查"
            )

        if state == "busy":
            state = self.confirm_delta_force_station_state(
                runner, station, index, f"{pass_prefix}_busy_confirm", "生产中二次确认"
            )
            if state == "busy":
                self.log(f"{station['label']}: 已在生产，跳过制作")
                return state
            self.log(f"{station['label']}: 二次确认变为 {self.delta_force_state_label(state)}，继续处理")

        if state == "ready":
            self.log(f"{station['label']}: 领取后仍显示可领取，跳过制作以避免误点")
            return state

        self.log(f"{station['label']}: 空闲，进入制作详情")
        runner.run_steps(self.build_delta_force_station_open_steps(station))
        self.check_stop_requested()

        open_path = PROJECT_ROOT / "captures" / f"{pass_prefix}_open_{index:02d}_{station['key']}.png"
        self.log(f"{station['label']}: 点击槽位后检查是否进入制作详情")
        self.client.screenshot(open_path)
        self.check_stop_requested()

        if delta_force_special_office_score(open_path) is not None:
            self.log(f"{station['label']}: 点击槽位后仍停在特勤处，跳过以避免误点其他工位")
            return state

        open_detail_score = delta_force_station_detail_score(open_path)
        if open_detail_score is None:
            reward_score = delta_force_reward_screen_score(open_path)
            if reward_score is not None:
                return _dismiss_reward_and_retry(self, runner, station, index, pass_prefix, reward_score, _reward_depth)
            self.log(f"{station['label']}: 点击槽位后未识别到制作详情页，尝试返回特勤处后跳过，截图: {open_path}")
            runner.run_steps(
                [
                    {
                        "action": "tap",
                        **self.delta_force_tap("detail_back_tap"),
                        "allow_no_change": True,
                        "note": "返回特勤处",
                    },
                    {"action": "sleep", "seconds": 4},
                ]
            )
            return self.inspect_delta_force_station(
                station, index, f"{pass_prefix}_open_skip_verify", "未进入详情，返回后复查当前状态"
            )

        self._balance_detail_path = open_path
        self.log(f"{station['label']}: 已进入制作详情页，识别分数 {open_detail_score:.3f}")
        runner.run_steps(
            [
                {
                    "action": "tap",
                    "xp": 0.2167,
                    "yp": 0.286,
                    "allow_no_change": True,
                    "note": f"选择{station['label']}第一个制作项",
                },
                {"action": "sleep", "seconds": 3},
            ]
        )
        self.check_stop_requested()

        detail_path = PROJECT_ROOT / "captures" / f"{pass_prefix}_detail_{index:02d}_{station['key']}.png"
        self.log(f"{station['label']}: 截图检查材料")
        self.client.screenshot(detail_path)
        self.check_stop_requested()

        if delta_force_special_office_score(detail_path) is not None:
            self.log(f"{station['label']}: 点击槽位后仍停在特勤处，可能只是选中了槽位；跳过以避免误点")
            return state

        detail_score = delta_force_station_detail_score(detail_path)
        if detail_score is None:
            reward_score = delta_force_reward_screen_score(detail_path)
            if reward_score is not None:
                return _dismiss_reward_and_retry(self, runner, station, index, pass_prefix, reward_score, _reward_depth)
            self.log(f"{station['label']}: 点击槽位后未识别到制作详情页，跳过以避免误点，截图: {detail_path}")
            return state

        self._balance_detail_path = detail_path
        self.log(f"{station['label']}: 已选中制作项，详情页识别分数 {detail_score:.3f}")
        needs_replenish = self.delta_force_detail_needs_replenish(detail_path)
        if needs_replenish and not self.options.delta_force_replenish:
            self.log(f"{station['label']}: 材料不足，未勾选一键补齐，跳过制作")
            runner.run_steps(
                [
                    {
                        "action": "tap",
                        **self.delta_force_tap("detail_back_tap"),
                        "note": "返回特勤处",
                    },
                    {"action": "sleep", "seconds": 4},
                ]
            )
            return self.inspect_delta_force_station(
                station, index, f"{pass_prefix}_skip_verify", "跳过后复查当前状态"
            )

        if needs_replenish:
            self.log(f"{station['label']}: 材料不足，执行一键补齐")
            replenish_prefix = f"{pass_prefix}_replenish_{index:02d}_{station['key']}"
            runner.run_steps(self.build_delta_force_replenish_open_steps())
            replenish_list_path = PROJECT_ROOT / "captures" / f"{replenish_prefix}_replenish_list.png"
            self.client.screenshot(replenish_list_path)
            self.log(f"{station['label']}: 一键补齐清单检查截图: {replenish_list_path}")
            replenish_score = self.delta_force_replenish_list_score(replenish_list_path)
            if replenish_score is None:
                if delta_force_station_detail_score(replenish_list_path) is not None:
                    self._balance_detail_path = replenish_list_path
                    self.log(f"{station['label']}: 未出现一键补齐清单，可能按钮已执行生产，返回特勤处复查")
                    runner.run_steps(
                        [
                            {
                                "action": "tap",
                                **self.delta_force_tap("detail_back_tap"),
                                "note": "返回特勤处",
                            },
                            {"action": "sleep", "seconds": 4},
                        ]
                    )
                    return self.inspect_delta_force_station(
                        station, index, f"{pass_prefix}_replenish_open_verify", "补齐清单未出现后复查当前状态"
                    )
                raise StepVerificationError(
                    f"{station['label']}: 点击一键补齐后未识别到补齐清单，停止以避免继续点错，截图: {replenish_list_path}"
                )

            self.log(f"{station['label']}: 已确认一键补齐清单，识别分数 {replenish_score:.3f}")
            runner.run_steps(self.build_delta_force_replenish_confirm_steps(replenish_prefix))
            replenish_check_path = PROJECT_ROOT / "captures" / f"{replenish_prefix}_after_replenish_check.png"
            self.log(f"{station['label']}: 补齐后复查材料")
            self.client.screenshot(replenish_check_path)
            self.check_stop_requested()

            detail_score = delta_force_station_detail_score(replenish_check_path)
            for price_retry in range(3):
                if detail_score is not None or delta_force_special_office_score(replenish_check_path) is not None:
                    break
                modal_score = self.delta_force_replenish_list_score(replenish_check_path)
                if modal_score is None:
                    break
                self.log(
                    f"{station['label']}: 检测到补齐/价格变动确认弹窗（识别分数 {modal_score:.3f}），"
                    f"再次点击价格按钮确认购买 ({price_retry + 1}/3)"
                )
                runner.run_steps(
                    self.build_delta_force_replenish_confirm_steps(f"{replenish_prefix}_p{price_retry + 1}")
                )
                self.client.screenshot(replenish_check_path)
                self.check_stop_requested()
                detail_score = delta_force_station_detail_score(replenish_check_path)

            if delta_force_special_office_score(replenish_check_path) is not None:
                self.log(f"{station['label']}: 补齐后已回到特勤处，直接复查工位状态")
                return self.inspect_delta_force_station(
                    station, index, f"{pass_prefix}_replenish_verify", "补齐后复查当前状态"
                )

            if detail_score is None:
                self.log(f"{station['label']}: 补齐后未识别到制作详情页，尝试关闭一键补齐清单后复查")
                runner.run_steps(
                    [
                        {
                            "action": "tap",
                            "xp": 0.86,
                            "yp": 0.117,
                            "allow_no_change": True,
                            "note": "关闭一键补齐清单",
                        },
                        {"action": "sleep", "seconds": 2},
                    ]
                )
                self.client.screenshot(replenish_check_path)
                self.check_stop_requested()
                if delta_force_special_office_score(replenish_check_path) is not None:
                    self.log(f"{station['label']}: 关闭弹窗后已在特勤处，直接复查工位状态")
                    return self.inspect_delta_force_station(
                        station, index, f"{pass_prefix}_replenish_verify", "补齐后复查当前状态"
                    )
                detail_score = delta_force_station_detail_score(replenish_check_path)
                if detail_score is None:
                    raise StepVerificationError(
                        f"{station['label']}: 补齐后未回到制作详情页，停止以避免继续点错，截图: {replenish_check_path}"
                    )

            self._balance_detail_path = replenish_check_path
            if self.delta_force_detail_needs_replenish(replenish_check_path):
                self.log(f"{station['label']}: 一键补齐后材料仍不足，跳过制作")
                unrep = getattr(self, "_unreplenishable_stations", None)
                if isinstance(unrep, set):
                    unrep.add(station["key"])
                runner.run_steps(
                    [
                        {
                            "action": "tap",
                            **self.delta_force_tap("detail_back_tap"),
                            "note": "返回特勤处",
                        },
                        {"action": "sleep", "seconds": 4},
                    ]
                )
                return self.inspect_delta_force_station(
                    station, index, f"{pass_prefix}_replenish_skip_verify", "补齐失败跳过后复查当前状态"
                )

            self.log(f"{station['label']}: 一键补齐完成，开始生产")
            runner.run_steps(self.build_delta_force_produce_steps(f"{replenish_prefix}_produced"))
            return self.inspect_delta_force_station(
                station, index, f"{pass_prefix}_replenish_verify", "补齐并制作后复查"
            )

        self.log(f"{station['label']}: 材料足够，直接生产")
        suffix = (
            f"{index + 3:02d}_{station['key']}_started"
            if pass_prefix == "gui"
            else f"{pass_prefix}_{index + 3:02d}_{station['key']}_started"
        )
        runner.run_steps(self.build_delta_force_produce_steps(suffix))
        return self.inspect_delta_force_station(
            station, index, f"{pass_prefix}_produce_verify", "制作后复查当前状态"
        )

    def run_delta_force_final_recheck_robust(self, runner, stations):
        self.log("所有勾选台子首轮处理完成，开始整体复查")
        unrep = getattr(self, "_unreplenishable_stations", set())
        all_busy = not unrep
        for index, station in enumerate(stations, start=1):
            self.check_stop_requested()
            if station["key"] in unrep:
                self.log(f"{station['label']}: 首轮补齐后材料仍不足，整体复查跳过重复尝试")
                continue
            state = self.inspect_delta_force_station(station, index, "gui_final_check", "整体复查当前状态")
            if state == "busy":
                self.log(f"{station['label']}: 整体复查为生产中")
                continue
            all_busy = False
            self.log(f"{station['label']}: 整体复查发现 {self.delta_force_state_label(state)}，再处理一次")
            state = self.run_delta_force_station_smart(runner, station, index, pass_prefix="gui_final")
            self.log(f"{station['label']}: 整体复查处理后为 {self.delta_force_state_label(state)}")
        _read_round_balance(self, runner, stations, all_busy)

    AutomationWorkflow.run_delta_force_production_smart = run_delta_force_production_smart_clean
    AutomationWorkflow.run_delta_force_station_smart = run_delta_force_station_smart_robust
    AutomationWorkflow.run_delta_force_final_recheck = run_delta_force_final_recheck_robust


_patch_robust_station_production()
del _patch_robust_station_production



def _patch_resilient_full_automation():
    """多账号零漏号调度与单轮隔离：
    1. 读取并记录每次执行对应的 QQ 昵称与 QQ 号，日志与汇总精确到具体账号；
    2. 某账号在三角洲阶段失败时，按情况自愈重试一次；仍失败也不会原地重复或漏掉后续账号，
       而是推进切换到下一个未执行账号继续跑完其余账户；
    3. QQ 切号阶段失败时，下一轮先补切到未执行账号再进游戏，避免重复跑同一账号；
    4. 多轮无人值守期间不因 600 秒人工暂停挂死整批任务。
    """
    import time as _t

    original_run_full = AutomationWorkflow.run_full_automation

    def _root_cause(exc):
        seen = set()
        current = exc
        while current is not None and id(current) not in seen:
            seen.add(id(current))
            nxt = getattr(current, "__cause__", None) or getattr(current, "__context__", None)
            if nxt is None:
                break
            current = nxt
        return current

    def _is_user_stop(workflow, exc):
        if getattr(workflow, "should_stop", None) and workflow.should_stop():
            return True
        if type(exc).__name__ == "ScriptCancelled":
            return "超时" not in str(exc)
        root = _root_cause(exc)
        return type(root).__name__ == "ScriptCancelled" and "超时" not in str(root)

    def _is_non_retryable_auth_error(exc):
        msg = str(exc)
        markers = ("一键登录", "账密登录", "密码登录", "未登录", "需要验证码", "已被其它设备顶下线", "下线通知")
        return any(m in msg for m in markers)

    def _is_adb_disconnect_error(exc):
        msg = str(exc).lower()
        markers = ("device offline", "device not found", "no devices", "screencap", "无线 adb", "读取前台应用失败", "closed")
        return any(m in msg for m in markers)

    def _try_reconnect_wireless_adb(workflow):
        serial = getattr(workflow.client, "serial", None)
        if not isinstance(serial, str) or not serial.strip():
            return
        try:
            from .wireless_adb import connect_serial, is_wireless_serial

            if not is_wireless_serial(serial):
                return
            workflow.log(f"检测到无线 ADB 异常，尝试重连 {serial.strip()}")
            resolved, msg = connect_serial(serial.strip())
            if resolved:
                workflow.client.serial = resolved
            if msg:
                workflow.log(f"无线 ADB 重连结果: {msg}")
        except Exception as rec_exc:
            workflow.log(f"无线 ADB 重连尝试失败: {rec_exc}")

    def _recover_after_failure(workflow, exc=None, *, stop_dfm=True, stop_qq=True):
        if stop_dfm:
            try:
                dfm_pkg = globals().get("DELTA_FORCE_PACKAGE", "com.tencent.tmgp.dfm")
                workflow.client.shell("am", "force-stop", dfm_pkg, timeout=8)
            except Exception:
                pass
        if stop_qq:
            try:
                qq_pkg = globals().get("QQ_PACKAGE", "com.tencent.mobileqq")
                workflow.client.shell("am", "force-stop", qq_pkg, timeout=8)
            except Exception:
                pass
        if exc is not None and _is_adb_disconnect_error(exc):
            _try_reconnect_wireless_adb(workflow)
        try:
            workflow.client.keyevent("HOME")
        except Exception as exc_home:
            workflow.log(f"回到桌面失败: {exc_home}")
            return
        deadline = _t.monotonic() + 1.5
        while _t.monotonic() < deadline:
            workflow.check_stop_requested()
            _t.sleep(0.2)

    def _log_failure_guidance(workflow, exc, phase, round_index, rounds):
        try:
            for line in build_failure_guidance(
                task="完整流程",
                phase=phase,
                round_index=round_index,
                rounds=rounds,
                exc=exc,
            ):
                workflow.log(line)
            mark_failure_guidance_logged(exc)
        except Exception as log_exc:
            workflow.log(f"失败指引输出失败: {log_exc}")

    def _account_keys(account):
        if not isinstance(account, dict):
            return set()
        keys = set()
        for field in ("key", "qq_id", "label"):
            val = str(account.get(field) or "").strip()
            if val:
                keys.add(val)
        return keys

    def _register_accounts(roster, roster_by_key, accounts):
        for account in accounts:
            if not isinstance(account, dict):
                continue
            key = str(account.get("key") or account.get("label") or "").strip()
            if not key:
                continue
            existing = roster_by_key.get(key)
            if existing is None:
                copy_item = dict(account)
                roster.append(copy_item)
                roster_by_key[key] = copy_item
            elif len(str(account.get("label") or "")) > len(str(existing.get("label") or "")):
                existing.update(account)

    def _prepare_qq_switch_steps(base_steps, exclude_keys, target_key, skip_keys):
        prepared = []
        for step in base_steps:
            if isinstance(step, dict) and step.get("action") == "tap_qq_account_last":
                cloned = dict(step)
                if exclude_keys:
                    cloned["exclude_keys"] = sorted(exclude_keys)
                else:
                    cloned.pop("exclude_keys", None)
                if target_key:
                    cloned["target_key"] = target_key
                else:
                    cloned.pop("target_key", None)
                cloned["skip_keys"] = sorted(skip_keys)
                prepared.append(cloned)
            elif isinstance(step, dict):
                cloned = dict(step)
                if skip_keys:
                    cloned["skip_keys"] = sorted(skip_keys)
                prepared.append(cloned)
            else:
                prepared.append(step)
        return prepared

    def _log_full_flow_summary(
        workflow,
        rounds,
        completed_full,
        df_succeeded,
        account_records,
        roster,
        skip_keys=None,
        warn_wan=DEFAULT_BALANCE_WARN_WAN,
    ):
        balances = {}
        succeeded_labels = []
        failed_details = []
        attempted_keys = set()
        seen_ok_keys = set()
        seen_fail_keys = set()

        for rec in account_records:
            acct = rec.get("account")
            keys = _account_keys(acct)
            attempted_keys.update(keys)
            label = (acct or {}).get("label") or f"第{rec['round']}轮未知账号"
            id_key = (acct or {}).get("key") or label
            balance = rec.get("balance")
            if balance and balance.get("amount") is not None:
                balances[(acct or {}).get("qq_id") or id_key] = (label, balance["amount"])
            if rec.get("df_status") == "succeeded":
                if id_key not in seen_ok_keys:
                    seen_ok_keys.add(id_key)
                    if rec.get("switch_status") == "failed":
                        succeeded_labels.append(f"{label}[收尾切号失败]")
                    else:
                        succeeded_labels.append(label)
            elif rec.get("df_status") == "failed":
                if id_key not in seen_fail_keys:
                    seen_fail_keys.add(id_key)
                    err = str(rec.get("df_error") or "执行失败").splitlines()[0]
                    if len(err) > 80:
                        err = err[:77] + "..."
                    failed_details.append(f"{label}（{err}）")

        missed_accounts = [
            acct for acct in roster if not (_account_keys(acct) & attempted_keys)
            and not (skip_keys and account_matches_skip(acct, skip_keys))
        ]
        workflow.log(
            f"完整流程结束：三角洲成功 {df_succeeded}/{rounds} 轮"
            f"（含完整切号 {completed_full}/{rounds} 轮），"
            f"失败 {len(failed_details)} 个，已知漏掉 {len(missed_accounts)} 个"
        )
        workflow.log(
            f"已执行成功账号({len(succeeded_labels)}): "
            + ("、".join(succeeded_labels) if succeeded_labels else "无")
        )
        if balances:
            entries = [f"{label}={format_balance_wan(amount)}" for label, amount in balances.values()]
            workflow.log(f"账号余额汇总({len(entries)}): " + "、".join(entries))
            low = [label for label, amount in balances.values() if is_balance_low(amount, warn_wan)]
            if low:
                workflow.log(f"⚠️ 低余额预警账号({len(low)}): " + "、".join(low))
        if failed_details:
            workflow.log(f"执行失败账号({len(failed_details)}): " + "；".join(failed_details))
        skipped = [a for a in roster if account_matches_skip(a, skip_keys)]
        if skipped:
            workflow.log(f"已跳过账号({len(skipped)}): " + "、".join(a["label"] for a in skipped))
        if missed_accounts:
            workflow.log(
                f"未执行(漏掉)账号({len(missed_accounts)}): "
                + "、".join(acct["label"] for acct in missed_accounts)
            )
        elif len(account_records) < rounds:
            workflow.log(
                f"未执行(漏掉)轮次: 提前停止，尚有 {rounds - len(account_records)} 个账号轮次未执行"
            )
        else:
            workflow.log("未执行(漏掉)账号(0): 无（全部已识别账号均已尝试）")

    def run_full_automation_resilient(self, dry_run=False):
        options = getattr(self, "options", None)
        smart = bool(getattr(options, "delta_force_smart_check", False))
        skip_keys = set(normalize_skip_accounts(getattr(options, "qq_skip_accounts", [])))
        if dry_run or (not smart and not skip_keys):
            # 预演与无跳过名单的旧脚本模式沿用原实现。
            return original_run_full(self, dry_run)

        self.check_stop_requested()
        known_accounts = load_known_qq_accounts()
        rounds = self.selected_full_flow_rounds()
        qq_payload = self.build_qq_switch_account_payload()
        if skip_keys and not any(s.get("action") == "tap_qq_account_last" for s in qq_payload["steps"]):
            # 配置总数为 1 时旧脚本只有一条 log，仍需按手机实际名单预检。
            qq_payload = self.build_qq_switch_account_payload(include_select=False)
            qq_payload["steps"] = [*qq_payload["steps"], {
                "action": "tap_qq_account_last",
                "open_from_messages": self.qq_open_from_messages_config(self.selected_qq_device_profile()),
            }, {"action": "sleep", "seconds": _wait_seconds("qq_switch_complete")},
                {"action": "finish_qq_switch_to_home"}]
        original_log = self.log
        self.log(f"完整流程轮数: {rounds}")

        # 多轮无人值守隔离模式由调度器兜底，禁用每步 600 秒阻塞人工弹窗
        saved_manual_intervention = getattr(self, "manual_intervention", None)
        if rounds > 1 or skip_keys:
            self.manual_intervention = None

        roster = []
        roster_by_key = {}
        initial_account = None
        current_expected = None
        cycle_attempted = set(skip_keys)
        account_records = []
        completed_full = 0
        df_succeeded = 0
        consecutive_qq_failures = 0
        pending_qq_switch = False
        fatal_exc = None

        def _skip_exclusions():
            keys = set(skip_keys)
            if skip_keys:
                for account in roster:
                    if account_matches_skip(account, skip_keys):
                        keys.update(_account_keys(account))
            return keys

        def _configure_runner(runner, exclude):
            runner._qq_skip_keys = set(skip_keys)
            runner._qq_known_accounts = [dict(a) for a in known_accounts]
            runner._qq_exclude_keys = set(exclude)
            return runner

        def _remember_state(state):
            nonlocal known_accounts
            if not isinstance(state, dict):
                return
            accounts = [state.get("current"), *(state.get("switchable") or [])]
            if any(isinstance(a, dict) for a in accounts):
                _register_accounts(roster, roster_by_key, accounts)
                known_accounts = save_known_qq_accounts(roster) or list(roster)

        def _persist_balance(record):
            account, balance = record.get("account"), record.get("balance")
            if not account or not balance or account_matches_skip(account, skip_keys):
                return
            key = account.get("qq_id") or account.get("key")
            if not key or key == record.get("saved_balance_key"):
                return
            try:
                saved = save_account_balance(account, balance)
                if saved.get(key, {}).get("amount") == balance["amount"]:
                    record["saved_balance_key"] = key
                else:
                    self.log("余额未能写入缓存，继续主流程")
            except Exception as exc:
                self.log(f"余额缓存写入失败，继续主流程: {type(exc).__name__}")

        def _run_delta(record):
            # 智能生产内部自行创建 runner，仅本次调用临时注入名单。
            self._last_round_balance = None
            factory = self._runner
            had_override = "_runner" in vars(self)
            runners = []

            def configured(*args, **kwargs):
                runner = _configure_runner(factory(*args, **kwargs), cycle_attempted | _skip_exclusions())
                runners.append(runner)
                return runner

            self._runner = configured
            try:
                if smart:
                    self.run_delta_force_production_smart()
                else:
                    self.run_delta_force_production()
            finally:
                if had_override:
                    self._runner = factory
                else:
                    del self._runner
                for runner in runners:
                    _remember_state(getattr(runner, "last_qq_account_state", None))
                if self._last_round_balance is not None:
                    record["balance"] = dict(self._last_round_balance)
                    record.pop("saved_balance_key", None)
                    _persist_balance(record)

        def _run_qq_steps(runner, steps):
            try:
                runner.run_steps(steps)
            finally:
                state = getattr(runner, "last_qq_account_state", None)
                _remember_state(state)
            return state

        def _qq_runner(exclude):
            runner = _configure_runner(self._runner(), exclude)
            screen = qq_payload["screen"]
            runner.dry_run_size = (int(screen["dry_run_width"]), int(screen["dry_run_height"]))
            return runner

        def _execute_qq_switch(*, attach_last_record, is_final_round):
            nonlocal initial_account, current_expected
            skipped = _skip_exclusions()
            exclude = cycle_attempted | _account_keys(current_expected) | skipped
            target_key = ""
            if roster and len([a for a in roster if not (_account_keys(a) & exclude)]) == 0:
                if is_final_round and initial_account is not None and not account_matches_skip(initial_account, skip_keys):
                    if skip_keys or not (_account_keys(initial_account) & _account_keys(current_expected)):
                        target_key = str(initial_account.get("key") or "")
                elif not is_final_round:
                    cycle_attempted.clear()
                    cycle_attempted.update(skipped)
                    exclude = _account_keys(current_expected) | skipped

            steps = _prepare_qq_switch_steps(qq_payload["steps"], exclude, target_key, skip_keys)
            qq_state = _run_qq_steps(_qq_runner(exclude), steps)
            if isinstance(qq_state, dict):
                discovered_cur = qq_state.get("current")
                if initial_account is None and isinstance(discovered_cur, dict):
                    initial_account = dict(discovered_cur)
                if isinstance(discovered_cur, dict) and not qq_state.get("switched_during_login"):
                    if attach_last_record and account_records:
                        account_records[-1]["account"] = dict(discovered_cur)
                        _persist_balance(account_records[-1])
                    cycle_attempted.update(_account_keys(discovered_cur))
                    self.log(f"本轮 QQ 账号确认: {discovered_cur['label']}")
                selected_target = qq_state.get("selected_target")
                if isinstance(selected_target, dict):
                    if skip_keys and account_matches_skip(selected_target, skip_keys):
                        raise StepVerificationError("QQ 切换目标在跳过名单中")
                    current_expected = dict(selected_target)
                    self.log(f"已切换到下一待执行账号: {current_expected['label']}")
                elif isinstance(discovered_cur, dict):
                    current_expected = dict(discovered_cur)
            if skip_keys and (not isinstance(qq_state, dict) or not qq_state.get("selected_target")
                              or account_matches_skip(current_expected, skip_keys)):
                raise StepVerificationError("未确认 QQ 已切换至非跳过账号")

        def _preflight():
            nonlocal initial_account, current_expected
            self.log("检查 QQ 跳过名单，先打开账号列表")
            runner = _qq_runner(skip_keys)
            base = qq_payload["steps"]
            select = next(i for i, step in enumerate(base) if step.get("action") == "tap_qq_account_last")
            opening = base[:select]
            try:
                state = _run_qq_steps(runner, _prepare_qq_switch_steps(opening, skip_keys, "", skip_keys))
                if not isinstance(state, dict) or not state.get("current"):
                    probe = dict(base[select])
                    probe["skip_keys"] = sorted(skip_keys)
                    state = runner._qq_account_state(probe)
                    _remember_state(state)
            except StepVerificationError:
                # 若下线时登录面板已显示全部账号都被跳过，无需登录即可收尾。
                blocked = getattr(runner, "_qq_blocked_picker_accounts", None)
                if not blocked or not all(account_matches_skip(a, skip_keys) for a in blocked):
                    raise
                state = {"current": None, "switchable": blocked}
                _remember_state(state)
            discovered_cur = state.get("current") if isinstance(state, dict) else None
            eligible = [a for a in roster if not account_matches_skip(a, skip_keys)]
            effective_rounds = min(rounds, len(eligible)) if roster else rounds
            self.log(f"跳过账号: {format_skip_summary(skip_keys, known_accounts)}；实际轮数: {effective_rounds}")
            if roster and not eligible:
                self.log("所有已识别账号均在跳过名单中，本次完整流程不执行")
                self.client.keyevent("HOME")
                return 0
            if not isinstance(discovered_cur, dict):
                raise StepVerificationError("未识别当前 QQ 账号，无法核对跳过名单")
            if account_matches_skip(discovered_cur, skip_keys):
                exclude = _skip_exclusions()
                _configure_runner(runner, exclude)
                steps = _prepare_qq_switch_steps(base[select:], exclude, "", skip_keys)
                state = _run_qq_steps(runner, steps)
                target = state.get("selected_target") if isinstance(state, dict) else None
                if not isinstance(target, dict) or account_matches_skip(target, skip_keys):
                    raise StepVerificationError("未能切换至跳过名单以外的 QQ 账号")
                current_expected = dict(target)
                self.log(f"当前账号在跳过名单中，已切换到: {target['label']}")
            else:
                current_expected = dict(discovered_cur)
                self.client.keyevent("HOME")
            initial_account = dict(current_expected)
            return effective_rounds

        try:
            # Step 0: 只在有跳过名单时预检，避免第一轮误入游戏。
            if skip_keys:
                rounds = _preflight()
            for round_index in range(1, rounds + 1):
                phase = "QQ 补切账号阶段" if pending_qq_switch else "三角洲阶段"

                def round_log(message, _round_index=round_index, _rounds=rounds, _log=original_log):
                    _log(f"完整流程 {_round_index}/{_rounds}: {message}")

                self.log = round_log
                try:
                    self.check_stop_requested()

                    # Step A: 上一轮如果 QQ 切号失败，本轮先切到下一个未执行账号，绝不原地重复
                    if pending_qq_switch:
                        self.log("上一轮 QQ 切号未完成，先重置 QQ 并切换到下一个未执行账号")
                        try:
                            _execute_qq_switch(
                                attach_last_record=bool(account_records and account_records[-1].get("account") is None),
                                is_final_round=False,
                            )
                            pending_qq_switch = False
                            consecutive_qq_failures = 0
                        except BaseException as exc:
                            if isinstance(exc, KeyboardInterrupt):
                                raise
                            if _is_user_stop(self, exc):
                                self.log(f"本轮已停止阶段: {phase}；收到停止请求，后续轮次不再执行")
                                _log_failure_guidance(self, exc, phase, round_index, rounds)
                                raise
                            if not isinstance(exc, Exception):
                                raise
                            consecutive_qq_failures += 1
                            _log_failure_guidance(self, exc, phase, round_index, rounds)
                            _recover_after_failure(self, exc, stop_dfm=True, stop_qq=True)
                            if consecutive_qq_failures >= 2:
                                self.log("连续两轮 QQ 切换账号失败，停止运行，避免重复执行同一账号")
                                fatal_exc = exc
                                break
                            continue

                    # Step B: 三角洲阶段
                    phase = "三角洲阶段"
                    if isinstance(current_expected, dict):
                        self.log(f"开始三角洲（当前账号: {current_expected['label']}）")
                    else:
                        self.log("开始三角洲（初始当前账号将在本轮识别）")

                    record = {
                        "round": round_index,
                        "account": dict(current_expected) if isinstance(current_expected, dict) else None,
                        "balance": None,
                        "df_status": "failed",
                        "df_error": "",
                        "switch_status": "skipped",
                        "switch_error": "",
                    }
                    account_records.append(record)
                    if isinstance(current_expected, dict):
                        cycle_attempted.update(_account_keys(current_expected))

                    try:
                        _run_delta(record)
                        record["df_status"] = "succeeded"
                        df_succeeded += 1
                    except BaseException as exc:
                        if isinstance(exc, KeyboardInterrupt):
                            raise
                        if _is_user_stop(self, exc):
                            self.log(f"本轮已停止阶段: {phase}；收到停止请求，后续轮次不再执行")
                            _log_failure_guidance(self, exc, phase, round_index, rounds)
                            raise
                        if not isinstance(exc, Exception):
                            raise
                        if _is_non_retryable_auth_error(exc):
                            record["df_error"] = str(_root_cause(exc))
                            self.log(f"本轮账号授权/登录不可自愈，跳过重试直接推进到下一账号: {exc}")
                            _log_failure_guidance(self, exc, phase, round_index, rounds)
                            _recover_after_failure(self, exc, stop_dfm=True, stop_qq=True)
                        else:
                            self.log(f"本轮三角洲阶段首次执行失败，重置后同账号重试一次: {exc}")
                            _log_failure_guidance(self, exc, phase, round_index, rounds)
                            _recover_after_failure(self, exc, stop_dfm=True, stop_qq=True)
                            try:
                                self.check_stop_requested()
                                _run_delta(record)
                                record["df_status"] = "succeeded"
                                record["df_error"] = ""
                                df_succeeded += 1
                                self.log("本轮重跑恢复成功")
                            except BaseException as retry_exc:
                                if isinstance(retry_exc, KeyboardInterrupt):
                                    raise
                                if _is_user_stop(self, retry_exc):
                                    self.log(f"本轮已停止阶段: {phase}；收到停止请求，后续轮次不再执行")
                                    _log_failure_guidance(self, retry_exc, phase, round_index, rounds)
                                    raise
                                if not isinstance(retry_exc, Exception):
                                    raise
                                record["df_error"] = str(_root_cause(retry_exc))
                                self.log(f"本轮重跑仍失败，将在切号阶段识别并跳过到下一个未执行账号: {retry_exc}")
                                _log_failure_guidance(self, retry_exc, phase, round_index, rounds)
                                _recover_after_failure(self, retry_exc, stop_dfm=True, stop_qq=True)

                    # Step C: QQ 切换账号阶段（即使三角洲失败也要执行，以识别当前账号并切换给下一轮）
                    self.check_stop_requested()
                    phase = "QQ 切换账号阶段"
                    self.log("开始 QQ 切换账号")
                    try:
                        _execute_qq_switch(
                            attach_last_record=True,
                            is_final_round=(round_index == rounds),
                        )
                        record["switch_status"] = "succeeded"
                        pending_qq_switch = False
                        consecutive_qq_failures = 0
                        if record["df_status"] == "succeeded":
                            completed_full += 1
                            self.log("本轮完成")
                        else:
                            self.log("本轮三角洲失败，已完成账号识别并切换到下一账号")
                    except BaseException as exc:
                        if isinstance(exc, KeyboardInterrupt):
                            raise
                        if _is_user_stop(self, exc):
                            self.log(f"本轮已停止阶段: {phase}；收到停止请求，后续轮次不再执行")
                            _log_failure_guidance(self, exc, phase, round_index, rounds)
                            raise
                        if not isinstance(exc, Exception):
                            raise
                        record["switch_status"] = "failed"
                        record["switch_error"] = str(_root_cause(exc))
                        pending_qq_switch = True
                        consecutive_qq_failures += 1
                        _log_failure_guidance(self, exc, phase, round_index, rounds)
                        _recover_after_failure(self, exc, stop_dfm=True, stop_qq=True)
                        if round_index == rounds:
                            self.log(f"第 {rounds} 轮三角洲已结束，但收尾 QQ 切号失败: {exc}")
                            break
                        self.log(
                            f"本轮 QQ 切号失败（连续 {consecutive_qq_failures}/2），"
                            "下一轮将先补切账号再运行三角洲"
                        )
                        if consecutive_qq_failures >= 2:
                            self.log("连续两轮 QQ 切换账号失败，停止运行，避免重复执行同一账号")
                            fatal_exc = exc
                            break
                finally:
                    self.log = original_log

            _log_full_flow_summary(
                self,
                rounds=rounds,
                completed_full=completed_full,
                df_succeeded=df_succeeded,
                account_records=account_records,
                roster=roster,
                skip_keys=skip_keys,
                warn_wan=normalize_balance_warn_wan(getattr(options, "balance_warn_wan", None)),
            )
            if fatal_exc is not None:
                raise fatal_exc
        finally:
            self.log = original_log
            self.manual_intervention = saved_manual_intervention

    AutomationWorkflow.run_full_automation = run_full_automation_resilient


_patch_resilient_full_automation()
del _patch_resilient_full_automation


def _patch_qq_skip_options():
    original_init = WorkflowOptions.__init__
    original_from_config = WorkflowOptions.from_config.__func__
    original_to_config = WorkflowOptions.to_config

    def init(self, *args, qq_skip_accounts=None, balance_warn_wan=DEFAULT_BALANCE_WARN_WAN, **kwargs):
        original_init(self, *args, **kwargs)
        self.qq_skip_accounts = normalize_skip_accounts(qq_skip_accounts)
        self.balance_warn_wan = normalize_balance_warn_wan(balance_warn_wan)

    @classmethod
    def from_config(cls, value):
        options = original_from_config(cls, value)
        if isinstance(value, dict):
            options.qq_skip_accounts = normalize_skip_accounts(value.get("qq_skip_accounts"))
            options.balance_warn_wan = normalize_balance_warn_wan(value.get("balance_warn_wan"))
        return options

    def to_config(self):
        config = original_to_config(self)
        config["qq_skip_accounts"] = normalize_skip_accounts(getattr(self, "qq_skip_accounts", []))
        config["balance_warn_wan"] = normalize_balance_warn_wan(getattr(self, "balance_warn_wan", None))
        return config

    WorkflowOptions.__init__ = init
    WorkflowOptions.from_config = from_config
    WorkflowOptions.to_config = to_config


_patch_qq_skip_options()
del _patch_qq_skip_options
