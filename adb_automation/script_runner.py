from __future__ import annotations

from ._bytecode_loader import exec_recovered_module as _exec_recovered_module

_exec_recovered_module(globals(), 'adb_automation\\script_runner.pyc')

del _exec_recovered_module

from pathlib import Path as _Path
import re as _re
import time as _time
import xml.etree.ElementTree as _ET
from .adb import RESOURCE_ROOT as _ADB_RESOURCE_ROOT
from .adb import RUNTIME_ROOT as _ADB_RUNTIME_ROOT


PROJECT_ROOT = _ADB_RUNTIME_ROOT


def _patch_fast_qq_finish_to_home():
    original_run_file = ScriptRunner.run_file

    def finish_qq_switch_to_home_fast(self):
        if not getattr(self, "dry_run", False):
            xml_text = _qq_ui_dump_xml(self, "/sdcard/codex_qq_after_switch.xml")
            if xml_text:
                cancel_pt = None
                try:
                    cancel_pt = _qq_security_prompt_cancel_point(xml_text)
                except Exception:
                    cancel_pt = None
                if cancel_pt is not None:
                    self.log("QQ 切号后检测到安全提醒，先点击取消")
                    self.client.tap(int(cancel_pt[0]), int(cancel_pt[1]))
                    _time.sleep(1.0)
                else:
                    try:
                        nodes = _ui_nodes(xml_text)
                    except Exception:
                        nodes = []
                    joined = " | ".join(label for node in nodes if (label := _node_label(node)))
                    if any(marker in joined for marker in _QQ_OFFLINE_MARKERS):
                        for node in nodes:
                            lbl = _node_label(node)
                            if lbl and any(k in lbl for k in ("确定", "我知道了", "知道了")):
                                bounds = _parse_bounds(str(node.attrib.get("bounds", "")))
                                if bounds is not None:
                                    cx, cy = (bounds[0] + bounds[2]) // 2, (bounds[1] + bounds[3]) // 2
                                    self.log(f"QQ 切号后检测到下线通知，先点击确认关闭 ({cx},{cy})")
                                    self.client.tap(cx, cy)
                                    _time.sleep(1.0)
                                    break
        self.log("QQ 切号完成，直接返回手机桌面")
        self.client.keyevent("HOME")

    def run_file_with_bundle_fallback(self, script_path):
        path = _Path(script_path)
        if not path.is_absolute():
            runtime_path = _ADB_RUNTIME_ROOT / path
            resource_path = _ADB_RESOURCE_ROOT / path
            path = resource_path if resource_path.exists() and not runtime_path.exists() else runtime_path
        return original_run_file(self, path)

    ScriptRunner._finish_qq_switch_to_home = finish_qq_switch_to_home_fast
    ScriptRunner.run_file = run_file_with_bundle_fallback


_patch_fast_qq_finish_to_home()
del _patch_fast_qq_finish_to_home


def _foreground_package(client):
    package, _error = _foreground_package_ex(client)
    return package


def _foreground_package_ex(client):
    """返回 (前台包名, 最后一次设备查询错误)。

    与旧版的区别：查询失败时把错误带出来，让上层可以区分
    "页面还没到" 和 "设备根本连不上"（无线 ADB 掉线时快速失败而不是干等超时）。
    """
    patterns = (
        r"\bu\d+\s+([A-Za-z0-9_.]+)/[A-Za-z0-9_.$]+",
        r"\b([A-Za-z0-9_.]+)/[A-Za-z0-9_.$]+",
    )
    last_error = ""
    for command in (("dumpsys", "window"), ("dumpsys", "activity", "activities")):
        try:
            text = client.shell(*command, timeout=6)
        except Exception as exc:
            last_error = f"{' '.join(command)}: {exc}"
            continue
        lines = [
            line
            for line in str(text).splitlines()
            if any(token in line for token in ("mCurrentFocus", "mFocusedApp", "topResumedActivity", "mResumedActivity"))
        ]
        for line in lines:
            for pattern in patterns:
                match = _re.search(pattern, line)
                if match:
                    return match.group(1), ""
    return "", last_error


def _wait_for_package_poll(runner, packages, timeout, poll_seconds=0.8):
    """轮询前台包，命中返回包名，超时返回空字符串。"""
    deadline = _time.monotonic() + max(1.0, float(timeout))
    while _time.monotonic() < deadline:
        runner.check_cancelled()
        current, _error = _foreground_package_ex(runner.client)
        if current in packages:
            return current
        runner.sleep_interruptible(poll_seconds)
    return ""


def _tap_step_point(client, point):
    """按步骤里的 x/y 点击，坐标缺失时返回 False。"""
    if not isinstance(point, dict):
        return False
    x, y = point.get("x"), point.get("y")
    if x is None or y is None:
        return False
    client.tap(int(x), int(y))
    return True


def delta_force_login_page_point(image_path):
    """识别三角洲登录页，返回 QQ 登录按钮中心点；不是登录页返回 None。

    为什么需要它：第一轮 QQ 切号时如果手机弹出“下线通知”，QQ 会掉线，
    第二轮 `am start` 拉起的其实是登录页，而不是已登录的大厅。此时脚本继续
    按大厅坐标点击，会一路点到“校验特勤处”才失败，日志里看起来像“第二遍必卡”。

    特征（2400x1080 实测）：y 约 0.72~0.82 有一条横带，里面并排两个等宽深色
    胶囊按钮（微信登录 / QQ登录），中间有窄缝，按钮内部极暗且有白色文字。
    大厅、特勤处、制作详情页都不会命中这组组合特征。
    """
    try:
        with Image.open(image_path) as image:
            shot = image.convert("RGB")
            width, height = shot.size
            pixels = shot.load()
    except Exception:
        return None
    if width < height:
        return None

    min_w = width * 0.10
    max_w = width * 0.20
    x_lo, x_hi = int(width * 0.30), int(width * 0.70)

    for y in range(int(height * 0.72), int(height * 0.82), 2):
        runs = []
        start = None
        for x in range(x_lo, x_hi, 2):
            r, g, b = pixels[x, y]
            dark = r < 70 and g < 70 and b < 85
            if dark and start is None:
                start = x
            elif not dark and start is not None:
                if x - start > min_w:
                    runs.append((start, x))
                start = None
        if start is not None and x_hi - start > min_w:
            runs.append((start, x_hi))
        if len(runs) != 2:
            continue
        (l1, r1), (l2, r2) = runs
        w1, w2 = r1 - l1, r2 - l2
        if not (min_w < w1 < max_w and min_w < w2 < max_w):
            continue
        if abs(w1 - w2) > width * 0.02:
            continue
        if not (0 <= l2 - r1 < width * 0.04):
            continue
        if not (width * 0.32 < l1 and r2 < width * 0.68):
            continue

        dark_pixels = white_pixels = total = 0
        for yy in range(max(0, y - 6), min(height, y + 7), 2):
            for xx in range(l1, r2, 3):
                r, g, b = pixels[xx, yy]
                total += 1
                lum = (r + g + b) / 3
                if lum < 60:
                    dark_pixels += 1
                elif lum > 150:
                    white_pixels += 1
        if not total:
            continue
        if dark_pixels / total < 0.45 or white_pixels / total < 0.02:
            continue
        return (round((l2 + r2) / 2), y)
    return None


def _looks_like_delta_login(image_path):
    """是否停在三角洲登录页。"""
    return delta_force_login_page_point(image_path) is not None


def _safe_detector_call(detector, image_path, *extra):
    """调用字节码视觉识别函数时兜底文件不存在或损坏，避免单元测试或过渡帧抛 FileNotFoundError。"""
    try:
        return detector(image_path, *extra)
    except OSError:
        return None


def _looks_like_replenish_modal(image_path):
    """识别三角洲一键补齐清单 / 价格变动提醒弹窗（横线 + 浅灰蓝标题栏）。"""
    try:
        with Image.open(image_path) as image:
            shot = image.convert("RGB")
            width, height = shot.size
            if width < height:
                return False
            top_line = shot.crop((round(width * 0.13), round(height * 0.145), round(width * 0.88), round(height * 0.165)))
            title_area = shot.crop((round(width * 0.13), round(height * 0.08), round(width * 0.45), round(height * 0.16)))
            top_pixels = list(top_line.getdata())
            title_pixels = list(title_area.getdata())
    except Exception:
        return False
    if not top_pixels or not title_pixels:
        return False

    def _is_modal_pixel(px):
        r, g, b = px
        return r > 100 and g > 110 and b > 115 and (max(px) - min(px)) < 55

    top_ratio = sum(1 for px in top_pixels if _is_modal_pixel(px)) / len(top_pixels)
    title_ratio = sum(1 for px in title_pixels if _is_modal_pixel(px)) / len(title_pixels)
    return top_ratio >= 0.05 and title_ratio >= 0.04


def _green_button_ratio(shot, x1f, y1f, x2f, y2f):
    """计算指定归一化区域内高亮绿像素占比（用于识别模式卡底栏绿条）。"""
    width, height = shot.size
    crop = shot.crop((int(width * x1f), int(height * y1f), int(width * x2f), int(height * y2f)))
    pixels = list(crop.get_flattened_data() if hasattr(crop, "get_flattened_data") else crop.getdata())
    if not pixels:
        return 0.0
    green_hits = sum(
        1 for r, g, b in pixels if g >= 180 and (g - r) >= 90 and b >= 80 and (g - b) >= 20
    )
    return green_hits / len(pixels)


def _looks_like_fenghuo_start_screen(image_path):
    """检测三角洲「烽火地带」模式选择页左下角亮绿色「前往游玩」按钮区域。"""
    try:
        with Image.open(image_path) as image:
            shot = image.convert("RGB")
            w, h = shot.size
            if w <= h:
                return False
            return _green_button_ratio(shot, 0.07, 0.85, 0.32, 0.94) >= 0.35
    except Exception:
        return False


def _looks_like_other_mode_start_screen(image_path):
    """检测是否停在「全面战场 / 黑潮爆破 / 红鼠窝竞技场」等非烽火地带模式卡片上。

    先检测目标卡片区域是否存在高亮绿条；若存在，再排除大厅/特勤处/详情页/登录页
    （大厅右下角“开始行动”绿按钮正好落在 0.78~0.95 区间，且第 4 张卡额外校验顶边绿框）。
    """
    try:
        with Image.open(image_path) as image:
            shot = image.convert("RGB")
            w, h = shot.size
            if w <= h:
                return False
            hit = (
                _green_button_ratio(shot, 0.34, 0.85, 0.59, 0.94) >= 0.35
                or _green_button_ratio(shot, 0.60, 0.85, 0.78, 0.94) >= 0.35
                or (
                    _green_button_ratio(shot, 0.78, 0.85, 0.95, 0.94) >= 0.35
                    and _green_button_ratio(shot, 0.78, 0.69, 0.95, 0.73) >= 0.04
                )
            )
    except Exception:
        return False
    if not hit:
        return False
    if (
        _safe_detector_call(delta_force_main_lobby_point, image_path) is not None
        or _safe_detector_call(delta_force_special_office_score, image_path) is not None
        or _safe_detector_call(delta_force_station_detail_score, image_path) is not None
        or delta_force_login_page_point(image_path) is not None
    ):
        return False
    return True


def _looks_like_mode_select_screen(image_path):
    """是否处于任意三角洲模式选择页（烽火地带或其它模式选中态）。"""
    return _looks_like_fenghuo_start_screen(image_path) or _looks_like_other_mode_start_screen(image_path)


def _delta_force_agreement_checked(image_path, agreement_tap=None):
    """检测三角洲登录页左下角协议框是否已打勾。图像无法识别返回 None。"""
    pt = agreement_tap if isinstance(agreement_tap, dict) else {}
    ax = float(pt.get("x", 734))
    ay = float(pt.get("y", 924))
    try:
        with Image.open(image_path) as image:
            shot = image.convert("RGB")
            width, height = shot.size
            if width < height:
                return None
            cx = max(4, min(width - 5, round(width * (ax / 2400.0))))
            cy = max(4, min(height - 5, round(height * (ay / 1080.0))))
            dx = max(4, min(14, round(width * 10 / 2400.0)))
            dy = max(4, min(14, round(height * 10 / 1080.0)))
            crop = shot.crop((cx - dx, cy - dy, cx + dx + 1, cy + dy + 1))
            pixels = list(crop.getdata())
    except Exception:
        return None
    if not pixels:
        return None
    bright_ratio = sum(1 for r, g, b in pixels if r > 170 and g > 170 and b > 170) / len(pixels)
    return bright_ratio >= 0.08


def _ensure_login_agreement_checked(runner, image_path, profile=None, *, assume_login_page=False):
    """停在登录页时仅在未勾选状态下去点协议框，避免把已勾上的复选框点掉。"""
    if not assume_login_page and delta_force_login_page_point(image_path) is None:
        return False
    agreement = (profile or {}).get("login_agreement_tap") if isinstance(profile, dict) else None
    if not isinstance(agreement, dict) or agreement.get("x") is None or agreement.get("y") is None:
        agreement = {"x": 734, "y": 924}
    checked = _delta_force_agreement_checked(image_path, agreement)
    if checked is None:
        return False
    if checked:
        runner.log("登录页协议已勾选，无需重复点击")
        return True
    try:
        with Image.open(image_path) as image:
            width, height = image.size
    except Exception:
        return False
    tx = max(4, min(width - 5, round(width * (float(agreement["x"]) / 2400.0))))
    ty = max(4, min(height - 5, round(height * (float(agreement["y"]) / 1080.0))))
    runner.client.tap(tx, ty)
    runner.log(f"检测到登录页协议未勾选，已自动勾选 ({tx},{ty})")
    runner.sleep_interruptible(0.8)
    return True


def _runner_delta_profile(runner):
    if hasattr(runner, "selected_delta_force_profile"):
        try:
            prof = runner.selected_delta_force_profile()
            if isinstance(prof, dict):
                return prof
        except Exception:
            pass
    return {}


def _tap_profile_or_fraction(runner, image_path, profile, key, fraction, wait_seconds=2.5):
    pt = (profile or {}).get(key) if isinstance(profile, dict) else None
    if isinstance(pt, dict) and pt.get("x") is not None and pt.get("y") is not None:
        runner.client.tap(int(pt["x"]), int(pt["y"]))
        runner.sleep_interruptible(wait_seconds)
        return True
    try:
        with Image.open(image_path) as image:
            width, height = image.size
    except Exception:
        return False
    runner.client.tap(round(width * fraction[0]), round(height * fraction[1]))
    runner.sleep_interruptible(wait_seconds)
    return True


def _logout_from_active_game(runner, profile=None):
    """若游戏残留了旧账号登录态（未退到登录页），自动从大厅/特勤处安全退出到登录页。"""
    profile = profile if isinstance(profile, dict) else _runner_delta_profile(runner)
    path = runner._resolve_path("captures/delta_force_logout_state.png")
    path.parent.mkdir(parents=True, exist_ok=True)
    for _attempt in range(2):
        runner.check_cancelled()
        runner.client.screenshot(path)
        if delta_force_login_page_point(path) is not None:
            _ensure_login_agreement_checked(runner, path, profile)
            return True
        kind, point = _blocking_overlay_action(path)
        if point:
            runner.client.tap(int(point[0]), int(point[1]))
            runner.sleep_interruptible(1.2)
            runner.client.screenshot(path)
        popup_res = _safe_detector_call(_delta_force_start_popup_close_point, path, 0.9, 0.0741, 0.9, 0.0667)
        if popup_res is not None:
            runner.client.tap(int(popup_res[0]), int(popup_res[1]))
            runner.sleep_interruptible(1.5)
            runner.client.screenshot(path)
        if _looks_like_replenish_modal(path) and _safe_detector_call(delta_force_station_detail_score, path) is None and _safe_detector_call(delta_force_special_office_score, path) is None and _safe_detector_call(delta_force_main_lobby_point, path) is None:
            _tap_profile_or_fraction(runner, path, None, "", (0.86, 0.117), 1.5)
            runner.client.screenshot(path)
        if _safe_detector_call(delta_force_station_detail_score, path) is not None:
            _tap_profile_or_fraction(runner, path, profile, "detail_back_tap", (0.0708, 0.0463), 2.5)
            runner.client.screenshot(path)
        if _safe_detector_call(delta_force_special_office_score, path) is not None:
            _tap_profile_or_fraction(runner, path, profile, "lobby_back_tap", (0.075, 0.0454), 2.5)
            runner.client.screenshot(path)
        if delta_force_login_page_point(path) is not None:
            _ensure_login_agreement_checked(runner, path, profile)
            return True
        if _looks_like_mode_select_screen(path):
            # 模式选择页右上角设置齿轮中心为 (2123, 76)，即比例 (0.8846, 0.0704)
            _tap_profile_or_fraction(runner, path, None, "", (0.8846, 0.0704), 2.0)
        else:
            _tap_profile_or_fraction(runner, path, profile, "settings_tap", (0.9417, 0.0463), 2.0)
        _tap_profile_or_fraction(runner, path, profile, "logout_tap", (0.89, 0.9204), 2.0)
        _tap_profile_or_fraction(runner, path, profile, "logout_confirm_tap", (0.62, 0.7204), 2.5)
        deadline = _time.monotonic() + 25.0
        while _time.monotonic() < deadline:
            runner.check_cancelled()
            runner.client.screenshot(path)
            if delta_force_login_page_point(path) is not None:
                _ensure_login_agreement_checked(runner, path, profile)
                return True
            runner.sleep_interruptible(1.5)
    return False


_QQ_OFFLINE_MARKERS = ("下线通知", "当前设备已下线", "你的QQ密码可能已经泄露")
_QQ_LOGGED_OUT_MARKERS = (
    "一键登录",
    "账密登录",
    "使用其他QQ账号登录",
    "使用其他账号登录",
    "请输入QQ号",
    "输入密码",
    "手机号登录",
    "短信验证码登录",
)
_QQ_AUTH_BUTTON_LABELS = {"同意", "允许", "授权并登录", "确认登录", "确认授权"}
_QQ_LOADING_MARKERS = ("正在加载", "加载中", "正在获取")


def _qq_ui_dump_xml(runner, dump_path="/sdcard/codex_qq_ui.xml"):
    """读取当前页面 UIAutomator XML，优先复用实例的 _dump_ui_xml 便于单测替身注入。"""
    if hasattr(runner, "_dump_ui_xml"):
        try:
            return str(runner._dump_ui_xml(dump_path) or "")
        except TypeError:
            return str(runner._dump_ui_xml() or "")
        except Exception:
            pass
    try:
        runner.client.shell("uiautomator", "dump", dump_path, timeout=15)
        return str(runner.client.shell("cat", dump_path, timeout=10) or "")
    except Exception:
        return ""


def _analyze_qq_auth_xml(xml_text):
    """识别 QQ 授权页当前状态: offline / ready / logged_out / loading / unknown。"""
    if not str(xml_text or "").strip():
        return "unknown", None
    try:
        root = _ET.fromstring(xml_text)
        nodes = list(root.iter("node"))
    except Exception:
        return "unknown", None

    labels = []
    ready_buttons = []
    confirm_points = []
    for node in nodes:
        label = str(node.attrib.get("text", "")).strip() or str(node.attrib.get("content-desc", "")).strip()
        if not label:
            continue
        labels.append(label)
        bounds = _parse_bounds(str(node.attrib.get("bounds", "")))
        if bounds is not None:
            cx = (bounds[0] + bounds[2]) // 2
            cy = (bounds[1] + bounds[3]) // 2
        else:
            cx = cy = None
        if label in _QQ_AUTH_BUTTON_LABELS and cx is not None:
            ready_buttons.append((cy, cx, bounds))
        if any(k in label for k in ("确定", "我知道了", "知道了")) and cx is not None:
            confirm_points.append((cx, cy))

    joined = " | ".join(labels)
    if any(marker in joined for marker in _QQ_OFFLINE_MARKERS):
        return "offline", (confirm_points[0] if confirm_points else None)
    if ready_buttons:
        # 有多个候选时取靠下方的主操作按钮，避开顶部说明栏误命中
        ready_buttons.sort(reverse=True)
        cy, cx, _bounds = ready_buttons[0]
        return "ready", (cx, cy)
    if any(marker in joined for marker in _QQ_LOGGED_OUT_MARKERS):
        return "logged_out", None
    if not labels or any(marker in joined for marker in _QQ_LOADING_MARKERS):
        return "loading", None
    return "unknown", None


def _perform_qq_authorize_tap(runner, x, y, label, ready_timeout=10.0):
    """安全执行 QQ 授权点击：等待“正在加载”、识别下线/未登录、跳过已回游戏的重复点击。"""
    dfm = "com.tencent.tmgp.dfm"
    qq = "com.tencent.mobileqq"
    current, _error = _foreground_package_ex(runner.client)
    if current == dfm:
        runner.log(f"{label}: 已回到游戏，无需再次点击 QQ 授权")
        return False

    # 如果刚切换动画还没落到 QQ，短暂等一下再读取页面
    if current and current != qq:
        pkg_wait = _wait_for_package_poll(runner, [qq, dfm], min(4.0, ready_timeout), 0.5)
        if pkg_wait == dfm:
            runner.log(f"{label}: 已回到游戏，无需再次点击 QQ 授权")
            return False

    deadline = _time.monotonic() + max(2.0, float(ready_timeout))
    last_loading_log = 0.0
    unknown_hits = 0
    fallback_point = (int(x), int(y)) if (x or y) else None
    for _poll in range(20):
        if _time.monotonic() >= deadline:
            break
        runner.check_cancelled()
        current, _error = _foreground_package_ex(runner.client)
        if current == dfm:
            runner.log(f"{label}: 授权完成，已自动返回游戏")
            return False

        xml_text = _qq_ui_dump_xml(runner, "/sdcard/codex_qq_auth.xml")
        state, point = _analyze_qq_auth_xml(xml_text)
        if state == "offline":
            if point:
                runner.client.tap(int(point[0]), int(point[1]))
            raise StepVerificationError(
                "QQ 授权页弹出“下线通知”，当前 QQ 账号已被其它设备顶下线，无法自动授权"
            )
        if state == "logged_out":
            raise StepVerificationError(
                "QQ 授权页停在未登录/一键登录/密码登录界面（未登录或需要验证码），无法自动完成授权"
            )
        if state == "ready":
            target = point if (point and point[1] >= 200) else fallback_point
            if target is None:
                raise StepVerificationError(f"{label}: 缺少授权按钮坐标")
            runner.client.tap(int(target[0]), int(target[1]))
            runner.log(f"{label}: 已确认“同意”按钮并点击 {target[0]},{target[1]}")
            return True
        if state == "loading":
            now = _time.monotonic()
            if now - last_loading_log >= 3.0:
                runner.log(f"{label}: QQ 授权页仍在加载，等待加载完成后再点击")
                last_loading_log = now
            runner.sleep_interruptible(1.0)
            continue
        unknown_hits += 1
        if unknown_hits >= 2 and xml_text:
            break
        runner.sleep_interruptible(0.8)

    current, _error = _foreground_package_ex(runner.client)
    if current == dfm:
        runner.log(f"{label}: 已回到游戏，无需点击授权")
        return False
    if fallback_point is None:
        raise StepVerificationError(f"{label}: 未检测到“同意”按钮且缺少备用坐标")
    runner.log(f"{label}: 未检测到未登录拦截，按配置坐标点击 {fallback_point[0]},{fallback_point[1]}")
    runner.client.tap(int(fallback_point[0]), int(fallback_point[1]))
    return True


def _recover_delta_login(runner, config):
    """QQ 授权卡住时的自救：退出卡住的授权页 → 回到游戏登录页 → 重走一次 QQ 登录和两层授权。

    真实场景：点了"同意"后按钮变灰、QQ 授权页停住不动，游戏一直不回来。
    这时干等没有意义，必须退出去重新发起一次授权。
    """
    client = runner.client
    qq = "com.tencent.mobileqq"
    dfm = "com.tencent.tmgp.dfm"
    current, _error = _foreground_package_ex(client)
    if current == qq:
        runner.log("授权卡住自救: 按返回键退出卡住的 QQ 授权页")
        client.keyevent("BACK")
        runner.sleep_interruptible(1.5)
        current, _error = _foreground_package_ex(client)
        if current == qq:
            # 部分机型返回键只退回 QQ 内部页面，再退一层
            client.keyevent("BACK")
            runner.sleep_interruptible(1.5)
            current, _error = _foreground_package_ex(client)
    if current != dfm:
        runner.log(f"授权卡住自救: 当前前台是 {current or 'unknown'}，没有回到游戏，放弃本次自救")
        return False
    if not _tap_step_point(client, config.get("login_tap")):
        runner.log("授权卡住自救: 缺少 QQ 登录按钮坐标，放弃自救")
        return False
    runner.log("授权卡住自救: 已回到游戏，重新点击 QQ 登录")
    runner.sleep_interruptible(1.5)
    if not _wait_for_package_poll(runner, [qq], float(config.get("qq_wait", 20.0)), 0.8):
        runner.log("授权卡住自救: QQ 授权页没有再次出现")
        return False
    runner.sleep_interruptible(float(config.get("auth_gap", 1.0)))
    auth1 = config.get("auth1_tap") or {}
    auth2 = config.get("auth2_tap") or {}
    if auth1.get("x") is not None and auth1.get("y") is not None:
        if _perform_qq_authorize_tap(runner, int(auth1["x"]), int(auth1["y"]), "授权自救第一层", ready_timeout=8.0):
            runner.sleep_interruptible(float(config.get("auth1_wait", 2.0)))
    if auth2.get("x") is not None and auth2.get("y") is not None:
        _perform_qq_authorize_tap(runner, int(auth2["x"]), int(auth2["y"]), "授权自救第二层", ready_timeout=8.0)
    runner.sleep_interruptible(1.0)
    runner.log("授权卡住自救: 已重新提交授权，继续等待游戏返回")
    return True


def _patch_wait_foreground_package_action():
    original_run_step = ScriptRunner.run_step

    def wait_foreground_package(self, step):
        packages = step.get("packages") or step.get("package") or []
        if isinstance(packages, str):
            packages = [packages]
        packages = [str(package).strip() for package in packages if str(package).strip()]
        if not packages:
            raise ValueError("wait_foreground_package requires package or packages")
        timeout = float(step.get("timeout", 30.0))
        poll_seconds = max(0.2, float(step.get("poll_seconds", 0.8)))
        settle_seconds = max(0.0, float(step.get("settle_seconds", 0.0)))
        label = step.get("note") or "waiting foreground package"
        if getattr(self, "dry_run", False):
            # 和 run_step 里其他动作保持一致：预演只打印，不真的去查设备。
            self.log(f"预演: {label}（等待 {', '.join(packages)}）")
            return
        self.log(f"{label}: waiting for {', '.join(packages)}")
        recover = step.get("recover_login")
        if not isinstance(recover, dict):
            recover = None
        recover_open = step.get("recover_qq_open")
        if not isinstance(recover_open, dict):
            recover_open = None
        active_recover = recover or recover_open
        first_wait = float(active_recover.get("first_wait", 18.0)) if active_recover else timeout
        started = _time.monotonic()
        first_deadline = started + min(first_wait, timeout)
        deadline = started + timeout
        recovered = False
        last_package = ""
        last_error = ""
        command_failures = 0
        while _time.monotonic() < deadline:
            self.check_cancelled()
            current, error = _foreground_package_ex(self.client)
            if current:
                last_package = current
                command_failures = 0
            elif error:
                command_failures += 1
                last_error = error
                if command_failures >= 3:
                    # 连续查询失败多半是无线 ADB 掉线/卡死，早点报错，不做无谓的长等待。
                    raise StepVerificationError(
                        f"{label}: 连续 {command_failures} 次读取前台应用失败，设备可能掉线或无线 ADB 超时；"
                        f"最后错误: {last_error}"
                    )
            if current in packages:
                if settle_seconds:
                    self.sleep_interruptible(settle_seconds)
                self.log(f"{label}: foreground is {current}")
                return
            if recover and not recovered and _time.monotonic() >= first_deadline:
                recovered = True
                self.log(
                    f"{label}: {first_wait:g}s 内没等到 {', '.join(packages)}，"
                    f"当前停留 {current or 'unknown'}，尝试返回并重新授权"
                )
                try:
                    rescued = _recover_delta_login(self, recover)
                except ScriptCancelled:
                    raise
                except Exception as exc:
                    rescued = False
                    self.log(f"{label}: 自救过程出错: {exc}")
                if rescued:
                    extra = float(recover.get("retry_timeout", 30.0))
                    deadline = max(deadline, _time.monotonic() + extra)
                    self.log(f"{label}: 已重新提交授权，额外再等 {extra:g}s")
            if recover_open and not recovered and _time.monotonic() >= first_deadline:
                recovered = True
                self.log(
                    f"{label}: {first_wait:g}s 内没等到 {', '.join(packages)}，"
                    f"当前停留 {current or 'unknown'}，尝试关提示并重新点击登录"
                )
                try:
                    rescued = _recover_qq_open(self, recover_open)
                except ScriptCancelled:
                    raise
                except Exception as exc:
                    rescued = False
                    self.log(f"{label}: 自救过程出错: {exc}")
                if rescued:
                    extra = float(recover_open.get("retry_timeout", 20.0))
                    deadline = max(deadline, _time.monotonic() + extra)
                    self.log(f"{label}: 已重新点击登录，额外再等 {extra:g}s")
            self.sleep_interruptible(poll_seconds)
        detail = f"last foreground package: {last_package or 'unknown'}"
        if last_error:
            detail += f"; 最后错误: {last_error}"
        # 注意：这里必须抛 StepVerificationError 而不是内置 TimeoutError。
        # run_steps 只会捕获 (StepVerificationError, ScriptFormatError, AdbError)，
        # TimeoutError 会直接穿透整轮流程，也不会触发人工介入/继续执行。
        raise StepVerificationError(
            f"{label} 等待超时（{timeout:g}s）；期望 {', '.join(packages)}；{detail}。"
            "请确认游戏页面或无线 ADB 连接后重试。"
        )

    def dismiss_blocking_notice(self, step):
        """关闭挡住操作的全屏提示（成长守护弹窗、安全观察期公告等）。"""
        label = step.get("note") or "关闭全屏提示"
        if getattr(self, "dry_run", False):
            self.log(f"预演: {label}")
            return
        timeout = float(step.get("timeout", 6.0))
        deadline = _time.monotonic() + timeout
        path = self._resolve_path("captures/delta_force_notice_check.png")
        path.parent.mkdir(parents=True, exist_ok=True)
        taps = 0
        while taps < 3 and _time.monotonic() < deadline:
            self.check_cancelled()
            self.client.screenshot(path)
            kind, point = _blocking_overlay_action(path)
            if not point:
                if taps == 0:
                    self.log(f"{label}: 当前没有全屏提示")
                return
            name = "遮挡弹窗" if kind == "dialog" else "全屏公告"
            self.log(f"{label}: 检测到{name}，点击关闭 {point}")
            self.client.tap(int(point[0]), int(point[1]))
            taps += 1
            self.sleep_interruptible(1.5)
        if taps:
            self.log(f"{label}: 已点击 {taps} 次关闭")

    def tap_login_qq(self, step):
        """登录页点击 QQ 登录：等资源校验与登录页真正就绪、校验协议勾选、关闭遮挡弹窗，再执行点击。"""
        x = int(step.get("x", 0))
        y = int(step.get("y", 0))
        label = step.get("note") or "点击 QQ 登录"
        if getattr(self, "dry_run", False):
            self.log(f"预演: {label}（{x},{y}）")
            return
        ready_timeout = float(step.get("ready_timeout", 130.0))
        profile = _runner_delta_profile(self)
        path = self._resolve_path("captures/delta_force_login_ready.png")
        path.parent.mkdir(parents=True, exist_ok=True)
        deadline = _time.monotonic() + ready_timeout
        confirmed_point = None
        last_brightness = None
        last_wait_log = 0.0
        for _poll in range(90):
            if _time.monotonic() >= deadline:
                break
            self.check_cancelled()
            self.client.screenshot(path)
            kind, point = _blocking_overlay_action(path)
            if point:
                name = "遮挡弹窗" if kind == "dialog" else "全屏公告"
                self.log(f"{label}: 检测到{name}，先点掉 {point}")
                self.client.tap(int(point[0]), int(point[1]))
                self.sleep_interruptible(1.2)
                continue
            login_pt = delta_force_login_page_point(path)
            if login_pt is not None:
                _ensure_login_agreement_checked(self, path, profile, assume_login_page=True)
                confirmed_point = login_pt
                self.log(f"{label}: 检测到登录页已就绪 {login_pt}")
                break
            if (
                _safe_detector_call(delta_force_main_lobby_point, path) is not None
                or _safe_detector_call(delta_force_special_office_score, path) is not None
                or _safe_detector_call(_delta_force_start_popup_close_point, path, 0.9, 0.0741, 0.9, 0.0667) is not None
                or _looks_like_mode_select_screen(path)
            ):
                self.sleep_interruptible(1.5)
                self.client.screenshot(path)
                login_pt = delta_force_login_page_point(path)
                if login_pt is not None:
                    _ensure_login_agreement_checked(self, path, profile, assume_login_page=True)
                    confirmed_point = login_pt
                    self.log(f"{label}: 过渡画面后检测到登录页已就绪 {login_pt}")
                    break
                if (
                    _safe_detector_call(delta_force_main_lobby_point, path) is not None
                    or _safe_detector_call(delta_force_special_office_score, path) is not None
                    or _safe_detector_call(_delta_force_start_popup_close_point, path, 0.9, 0.0741, 0.9, 0.0667) is not None
                    or _looks_like_mode_select_screen(path)
                ):
                    self.log(f"{label}: 检测到游戏跳过登录页直接进入了旧登录态，先退出登录再重新登录当前 QQ")
                    if _logout_from_active_game(self, profile):
                        self.client.screenshot(path)
                        login_pt = delta_force_login_page_point(path)
                        if login_pt is not None:
                            _ensure_login_agreement_checked(self, path, profile, assume_login_page=True)
                            confirmed_point = login_pt
                            self.log(f"{label}: 退出旧登录态成功，检测到登录页已就绪 {login_pt}")
                            break
            last_brightness = _image_mean_brightness(path)
            now = _time.monotonic()
            if now - last_wait_log >= 6.0:
                if last_brightness is not None and last_brightness < 12:
                    self.log(f"{label}: 页面还很暗（亮度 {last_brightness:.0f}），可能还在检查资源/加载，继续等待")
                else:
                    self.log(f"{label}: 暂未看到微信/QQ登录按钮（可能仍在片头或检查资源），继续等待")
                last_wait_log = now
            self.sleep_interruptible(2.0)

        if confirmed_point is None:
            if last_brightness is not None and last_brightness < 12:
                raise StepVerificationError(
                    f"{label}: 等待 {ready_timeout:g}s 后画面仍偏暗/处于资源加载中（亮度 {last_brightness:.0f}），"
                    "未进入三角洲登录页"
                )
            self.log(f"{label}: 未检测到典型登录按钮特征，按预设坐标兜底点击 {x},{y}")
        self.client.tap(x, y)
        self.log(f"{label}: 点击 {x},{y}")

    def verify_delta_force_logout(self, step):
        """确认已退出到三角洲登录页（若仍停在旧大厅/设置则自动补退），并保证协议已勾选。"""
        label = step.get("note") or "确认退出登录并检查协议"
        if getattr(self, "dry_run", False):
            self.log(f"预演: {label}")
            return
        timeout = float(step.get("timeout", 25.0))
        profile = _runner_delta_profile(self)
        path = self._resolve_path(str(step.get("screenshot_path") or "captures/gui_logout_05_login_agreement_checked.png"))
        path.parent.mkdir(parents=True, exist_ok=True)
        deadline = _time.monotonic() + max(5.0, timeout)
        first_half = _time.monotonic() + min(12.0, max(5.0, timeout * 0.6))
        healed = False
        while _time.monotonic() < deadline:
            self.check_cancelled()
            self.client.screenshot(path)
            if delta_force_login_page_point(path) is not None:
                _ensure_login_agreement_checked(self, path, profile)
                self.log(f"{label}: 已确认停在三角洲登录页且协议就绪")
                return
            current, _err = _foreground_package_ex(self.client)
            if current and current != "com.tencent.tmgp.dfm":
                self.log(f"{label}: 当前前台已不在三角洲（{current}），直接继续清理关闭游戏")
                return
            if not healed and _time.monotonic() >= first_half:
                healed = True
                self.log(f"{label}: 等待后仍未回到登录页，执行退出登录自愈")
                if _logout_from_active_game(self, profile):
                    self.client.screenshot(path)
                    _ensure_login_agreement_checked(self, path, profile)
                    return
            self.sleep_interruptible(1.5)
        self.log(f"{label}: 超时未检测到登录页（后续仍会强制关闭游戏进程，下轮进入游戏会二次校验退出状态）")

    def dismiss_start_popup_robust(self, step):
        """先等刚返回的加载条过完，再循环清空所有堆叠弹窗（赛季/活动/成长守护），直达大厅。"""
        screenshot_path = self._resolve_path(str(step.get("screenshot_path") or "captures/gui_production_02_popup_check.png"))
        screenshot_path.parent.mkdir(parents=True, exist_ok=True)
        close_xp = float(step.get("close_xp", 0.9))
        close_yp = float(step.get("close_yp", 0.0741))
        detect_xp = float(step.get("detect_xp", close_xp))
        detect_yp = float(step.get("detect_yp", 0.0667))

        # 若刚切回游戏还在 93% 加载条，先最多等 12 秒让弹窗或大厅真正渲染出来
        wait_deadline = _time.monotonic() + 12.0
        for _poll in range(7):
            self.check_cancelled()
            self.client.screenshot(screenshot_path)
            if (
                _blocking_overlay_action(screenshot_path)[1] is not None
                or _safe_detector_call(_delta_force_start_popup_close_point, screenshot_path, close_xp, close_yp, detect_xp, detect_yp) is not None
                or _safe_detector_call(delta_force_main_lobby_point, screenshot_path) is not None
                or _safe_detector_call(delta_force_special_office_score, screenshot_path) is not None
                or delta_force_login_page_point(screenshot_path) is not None
            ):
                break
            if _time.monotonic() >= wait_deadline:
                break
            self.sleep_interruptible(2.0)

        self.log(f"三角洲弹窗检查截图保存到: {screenshot_path}")
        any_dismissed = False
        for _turn in range(4):
            kind, point = _blocking_overlay_action(screenshot_path)
            if point:
                name = "遮挡弹窗" if kind == "dialog" else "全屏公告"
                self.log(f"检测到三角洲{name}，点击关闭 {point}")
                self.client.tap(int(point[0]), int(point[1]))
                any_dismissed = True
                self.sleep_interruptible(1.5)
                self.client.screenshot(screenshot_path)
                continue
            popup_res = _safe_detector_call(_delta_force_start_popup_close_point, screenshot_path, close_xp, close_yp, detect_xp, detect_yp)
            if popup_res is not None:
                px, py, pscore = popup_res
                self.log(f"检测到三角洲开始游戏弹窗，点击关闭 X: {px},{py}，识别分数 {pscore:.3f}")
                self.client.tap(int(px), int(py))
                any_dismissed = True
                self.sleep_interruptible(2.0)
                self.client.screenshot(screenshot_path)
                continue
            if _safe_detector_call(delta_force_main_lobby_point, screenshot_path) is not None:
                if any_dismissed:
                    self.log("已确认回到三角洲大厅，活动弹窗已清空")
                break
            break
        return any_dismissed

    ScriptRunner._dismiss_delta_force_start_popup = dismiss_start_popup_robust

    def tap_qq_authorize(self, step):
        """QQ 授权点击：等待加载完成，识别“同意”，遇到一键登录/输密码立即报错止损。"""
        x = int(step.get("x", 0))
        y = int(step.get("y", 0))
        label = step.get("note") or "点击 QQ 授权"
        if getattr(self, "dry_run", False):
            self.log(f"预演: {label}（{x},{y}）")
            return
        ready_timeout = float(step.get("ready_timeout", 10.0))
        _perform_qq_authorize_tap(self, x, y, label, ready_timeout=ready_timeout)

    def tap_delta_force_start_game(self, step):
        """等待授权后加载完成并识别「前往游玩」按钮再点击，若回退到登录页则自动补做一次 QQ 授权。"""
        x = int(step.get("x", 0))
        y = int(step.get("y", 0))
        label = step.get("note") or "点击开始游戏"
        if getattr(self, "dry_run", False):
            self.log(f"预演: {label}（{x},{y}）")
            return
        ready_timeout = float(step.get("ready_timeout", 45.0))
        recover_login = step.get("recover_login") if isinstance(step.get("recover_login"), dict) else None
        profile = _runner_delta_profile(self)
        path = self._resolve_path("captures/delta_force_start_game_ready.png")
        path.parent.mkdir(parents=True, exist_ok=True)
        deadline = _time.monotonic() + ready_timeout
        relogin_count = 0
        mode_switch_taps = 0
        last_wait_log = 0.0
        for _poll in range(60):
            if _time.monotonic() >= deadline:
                break
            self.check_cancelled()
            self.client.screenshot(path)
            kind, point = _blocking_overlay_action(path)
            if point:
                name = "遮挡弹窗" if kind == "dialog" else "全屏公告"
                self.log(f"{label}: 检测到{name}，先点掉 {point}")
                self.client.tap(int(point[0]), int(point[1]))
                self.sleep_interruptible(1.5)
                continue
            if _looks_like_fenghuo_start_screen(path):
                self.log(f"{label}: 检测到「前往游玩」按钮已就绪，点击 {x},{y}")
                self.client.tap(x, y)
                return
            if mode_switch_taps < 2 and _looks_like_other_mode_start_screen(path):
                mode_switch_taps += 1
                self.log(
                    f"{label}: 检测到当前选中了其它模式（如全面战场），先点击烽火地带切换 ({x},{y}) (第 {mode_switch_taps}/2 次)"
                )
                self.client.tap(x, y)
                self.sleep_interruptible(1.5)
                continue
            if (
                _safe_detector_call(delta_force_main_lobby_point, path) is not None
                or _safe_detector_call(delta_force_special_office_score, path) is not None
                or _safe_detector_call(_delta_force_start_popup_close_point, path, 0.9, 0.0741, 0.9, 0.0667) is not None
            ):
                self.log(f"{label}: 检测到已进入大厅或活动弹窗，跳过点击开始游戏")
                return
            if delta_force_login_page_point(path) is not None:
                if relogin_count < 1 and recover_login:
                    relogin_count += 1
                    self.log(f"{label}: 检测到授权后返回登录页，自动补做一次 QQ 授权登录")
                    _ensure_login_agreement_checked(self, path, profile, assume_login_page=True)
                    rescued = _recover_delta_login(self, recover_login)
                    if rescued:
                        _wait_for_package_poll(
                            self,
                            ["com.tencent.tmgp.dfm"],
                            float(recover_login.get("return_timeout", 30.0)),
                            0.8,
                        )
                        self.sleep_interruptible(3.0)
                    deadline = max(deadline, _time.monotonic() + ready_timeout)
                    continue
                raise StepVerificationError(
                    f"{label}: 补做 QQ 授权后仍停留在三角洲登录页，未进入模式选择页；截图: {path}"
                )
            now = _time.monotonic()
            if now - last_wait_log >= 6.0:
                self.log(f"{label}: 仍在登录校验或加载画面，等待「前往游玩」按钮出现")
                last_wait_log = now
            self.sleep_interruptible(2.0)

        self.log(f"{label}: 等待 {ready_timeout:g}s 未识别到「前往游玩」特征，按预设坐标兜底点击 {x},{y}")
        self.client.tap(x, y)
        self.sleep_interruptible(1.5)
        self.client.screenshot(path)
        if _looks_like_fenghuo_start_screen(path):
            self.log(f"{label}: 兜底点击后切到了烽火地带选中态，补点第二次进入大厅 ({x},{y})")
            self.client.tap(x, y)

    def run_step_with_wait_foreground(self, action, step):
        if action == "wait_foreground_package":
            return wait_foreground_package(self, step)
        if action == "dismiss_blocking_notice":
            return dismiss_blocking_notice(self, step)
        if action == "tap_login_qq":
            return tap_login_qq(self, step)
        if action == "tap_qq_authorize":
            return tap_qq_authorize(self, step)
        if action == "tap_delta_force_start_game":
            return tap_delta_force_start_game(self, step)
        if action == "verify_delta_force_logout":
            return verify_delta_force_logout(self, step)
        return original_run_step(self, action, step)

    ScriptRunner.run_step = run_step_with_wait_foreground


_patch_wait_foreground_package_action()
del _patch_wait_foreground_package_action


def _dialog_close_candidates(image_path):
    """检测屏幕中央的大块弹窗（如「给家长的温馨提示」成长守护弹窗），返回候选关闭点。

    做法：找"面积最大的近白色连通块"当弹窗主体，再往上找绿色标题栏；
    关闭 X 通常在标题栏右上角外侧一点。返回 1~3 个候选点，按可信度排序。
    识别不到弹窗时返回空列表（调用方据此不做任何点击）。
    """
    try:
        with Image.open(image_path) as image:
            shot = image.convert("RGB")
            width, height = shot.size
            pixels = shot.load()
    except Exception:
        return []
    if width < height:
        return []
    step = 4
    grid_w, grid_h = width // step, height // step
    grid = [[False] * grid_w for _ in range(grid_h)]
    for gy in range(grid_h):
        y = gy * step
        row = grid[gy]
        for gx in range(grid_w):
            x = gx * step
            r, g, b = pixels[x, y]
            row[gx] = r > 235 and g > 235 and b > 235

    seen = [[False] * grid_w for _ in range(grid_h)]
    best_area = 0
    best_box = None
    for sy in range(grid_h):
        for sx in range(grid_w):
            if not grid[sy][sx] or seen[sy][sx]:
                continue
            stack = [(sx, sy)]
            seen[sy][sx] = True
            area = 0
            min_x = max_x = sx
            min_y = max_y = sy
            while stack:
                x, y = stack.pop()
                area += 1
                if x < min_x:
                    min_x = x
                elif x > max_x:
                    max_x = x
                if y < min_y:
                    min_y = y
                elif y > max_y:
                    max_y = y
                for nx, ny in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
                    if 0 <= nx < grid_w and 0 <= ny < grid_h and grid[ny][nx] and not seen[ny][nx]:
                        seen[ny][nx] = True
                        stack.append((nx, ny))
            if area > best_area:
                best_area = area
                best_box = (min_x, min_y, max_x, max_y)
    if best_box is None:
        return []

    left = best_box[0] * step
    body_top = best_box[1] * step
    right = best_box[2] * step
    bottom = best_box[3] * step
    body_w = (right - left) / width
    body_h = (bottom - body_top) / height
    center_x = (left + right) / 2 / width
    # 只接受"居中、够大、不太靠边"的白色块，避免把普通亮画面当成弹窗
    if not (0.18 <= body_w <= 0.62 and 0.22 <= body_h <= 0.85):
        return []
    if not (0.30 <= center_x <= 0.70 and 0.12 <= body_top / height <= 0.72):
        return []

    # 往上找绿色标题栏（成长守护弹窗的特征）
    header_top = None
    for y in range(max(0, body_top - int(height * 0.30)), body_top, step):
        green_hits = 0
        total = 0
        for x in range(left, right, step):
            r, g, b = pixels[x, y]
            total += 1
            if g > 120 and g > r + 25 and g > b + 25:
                green_hits += 1
        if total and green_hits / total > 0.3:
            header_top = y
            break

    candidates = []
    if header_top is not None:
        candidates.append((right + round(0.026 * width), header_top + round(0.032 * height)))
    candidates.append((right + round(0.026 * width), body_top + round(0.045 * height)))
    candidates.append((right - round(0.02 * width), body_top + round(0.02 * height)))
    # 去掉越界点并去重
    cleaned = []
    for x, y in candidates:
        x = max(4, min(width - 4, int(x)))
        y = max(4, min(height - 4, int(y)))
        if (x, y) not in cleaned:
            cleaned.append((x, y))
    return cleaned


def _notice_confirm_point(image_path):
    """识别全屏公告（如「账号已进入观察期」）里的绿色「确定」按钮，返回其中心点。

    只在画面下半部分找一条"宽而扁"的绿色按钮：宽 10%~40% 屏、高 3%~16% 屏、水平居中。
    找不到就返回 None，调用方不做任何点击。
    """
    try:
        with Image.open(image_path) as image:
            shot = image.convert("RGB")
            width, height = shot.size
            pixels = shot.load()
    except Exception:
        return None
    if width < height:
        return None
    xs = []
    ys = []
    for y in range(int(height * 0.55), int(height * 0.85), 3):
        for x in range(int(width * 0.30), int(width * 0.70), 3):
            r, g, b = pixels[x, y]
            if g > 90 and g > r + 25 and g > b + 10:
                xs.append(x)
                ys.append(y)
    if len(xs) < 40:
        return None
    left, right = min(xs), max(xs)
    top, bottom = min(ys), max(ys)
    sampled_cells = max(1, ((right - left) // 3 + 1) * ((bottom - top) // 3 + 1))
    fill_ratio = len(xs) / sampled_cells
    if fill_ratio < 0.45:
        return None
    box_w = (right - left) / width
    box_h = (bottom - top) / height
    center_x = (left + right) / 2 / width
    center_y = (top + bottom) / 2 / height
    if not (0.10 <= box_w <= 0.40 and 0.03 <= box_h <= 0.16):
        return None
    if not (0.35 <= center_x <= 0.65 and 0.55 <= center_y <= 0.85):
        return None
    return int((left + right) / 2), int((top + bottom) / 2)


def _blocking_overlay_action(image_path):
    """统一识别"挡住操作的覆盖层"，返回 (类型, 点击点)。

    顺序很重要：先认成长守护那种"白色弹窗 + 右上角 X"，
    确认不在常规界面（详情页 / 特勤处 / 登录页 / 大厅 / 补齐清单弹窗）后再认"全屏公告 + 绿色确定按钮"。
    """
    points = _dialog_close_candidates(image_path)
    if points:
        return "dialog", points[0]
    if (
        _safe_detector_call(delta_force_station_detail_score, image_path) is not None
        or _safe_detector_call(delta_force_special_office_score, image_path) is not None
        or delta_force_login_page_point(image_path) is not None
        or _safe_detector_call(delta_force_main_lobby_point, image_path) is not None
        or _looks_like_replenish_modal(image_path)
    ):
        return None, None
    point = _notice_confirm_point(image_path)
    if point:
        return "notice", point
    return None, None


def _image_mean_brightness(image_path):
    """整屏平均亮度（0~255），用来判断是不是还在黑屏加载。"""
    try:
        with Image.open(image_path) as image:
            data = image.convert("L").resize((64, 36)).tobytes()
    except Exception:
        return None
    if not data:
        return None
    return sum(data) / len(data)


def _recover_qq_open(runner, config):
    """点了 QQ 登录但 QQ 没起来时的自救：若游戏还在加载先等片刻，关掉提示再检查协议与登录态，然后重按登录。"""
    client = runner.client
    profile = _runner_delta_profile(runner)
    path = runner._resolve_path("captures/delta_force_qq_open_check.png")
    path.parent.mkdir(parents=True, exist_ok=True)
    for _attempt in range(5):
        runner.check_cancelled()
        client.screenshot(path)
        kind, point = _blocking_overlay_action(path)
        if point:
            name = "遮挡弹窗" if kind == "dialog" else "全屏公告"
            runner.log(f"QQ 授权页没打开: 检测到{name}，先点掉 {point}")
            client.tap(int(point[0]), int(point[1]))
            runner.sleep_interruptible(1.2)
            continue
        if delta_force_login_page_point(path) is not None:
            _ensure_login_agreement_checked(runner, path, profile, assume_login_page=True)
            break
        if (
            _safe_detector_call(delta_force_main_lobby_point, path) is not None
            or _safe_detector_call(delta_force_special_office_score, path) is not None
            or _safe_detector_call(_delta_force_start_popup_close_point, path, 0.9, 0.0741, 0.9, 0.0667) is not None
            or _looks_like_mode_select_screen(path)
        ):
            runner.log("QQ 授权页没打开: 检测到已自动进入旧登录态，先执行退出登录")
            if _logout_from_active_game(runner, profile):
                client.screenshot(path)
                if delta_force_login_page_point(path) is not None:
                    _ensure_login_agreement_checked(runner, path, profile, assume_login_page=True)
                    break
        brightness = _image_mean_brightness(path)
        if brightness is not None and brightness < 12:
            runner.log(f"QQ 授权页没打开: 游戏画面仍偏暗（亮度 {brightness:.0f}），等 2 秒再重按登录")
            runner.sleep_interruptible(2.0)
            continue
        break
    if not _tap_step_point(client, config.get("login_tap")):
        runner.log("QQ 授权页没打开: 缺少登录按钮坐标，放弃自救")
        return False
    runner.log("QQ 授权页没打开: 重新点击一次 QQ 登录")
    runner.sleep_interruptible(1.2)
    return True


def _patch_improved_special_office_detection():
    global delta_force_special_office_score
    global delta_force_reward_screen_score
    global delta_force_station_detail_score
    _orig_score = delta_force_special_office_score
    _orig_reward_score = delta_force_reward_screen_score
    _orig_detail_score = delta_force_station_detail_score

    def delta_force_station_detail_score_robust(image_path):
        """过滤高亮度加载/建筑 CG 与登录页，避免 detail_score 误判。"""
        score = _orig_detail_score(image_path)
        if score is None or float(score) > 0.28:
            return None
        if delta_force_login_page_point(image_path) is not None:
            return None
        return score

    delta_force_station_detail_score = delta_force_station_detail_score_robust

    def delta_force_reward_screen_score_safe(image_path):
        """排除详情页 / 特勤处 / 登录页 / 大厅 / 补齐弹窗 / 开始弹窗，避免误判成奖励动画。"""
        if (
            _safe_detector_call(delta_force_station_detail_score, image_path) is not None
            or _safe_detector_call(delta_force_special_office_score, image_path) is not None
            or delta_force_login_page_point(image_path) is not None
            or _safe_detector_call(delta_force_main_lobby_point, image_path) is not None
            or _looks_like_replenish_modal(image_path)
            or _safe_detector_call(_delta_force_start_popup_close_point, image_path, 0.9, 0.0741, 0.9, 0.0667) is not None
        ):
            return None
        return _orig_reward_score(image_path)

    delta_force_reward_screen_score = delta_force_reward_screen_score_safe

    # 自愈点击点统一用"截图百分比"表示，不再写死 2400x1080。
    # 数值对应原硬编码坐标：(2160,80)、(1800,820)、(1020,1032) / 2400x1080。
    RECOVER_CLOSE = (0.9, 0.0741)      # 右上角关闭弹窗
    RECOVER_BLANK = (0.75, 0.7593)     # 空白处/跳过奖励
    RECOVER_ENTRY = (0.425, 0.9556)    # 大厅底部特勤处入口

    def _tap_fraction(client, image_path, fraction):
        """按截图实际宽高的百分比点击，换机型不用改坐标。"""
        try:
            with Image.open(image_path) as image:
                width, height = image.size
        except Exception:
            return False
        client.tap(round(width * fraction[0]), round(height * fraction[1]))
        return True

    def delta_force_special_office_score_robust(image_path):
        reason = ""
        base_score = _orig_score(image_path)
        if base_score is None:
            reason = "原版区域特征未通过"
        elif base_score > 0.28:
            # 正常特勤处综合亮灰占比在 0.12 ~ 0.22 之间，过高说明是大厅密集文字或弹窗误判。
            reason = f"亮灰占比 {base_score:.3f} > 0.28（疑似大厅/弹窗）"
            base_score = None
        else:
            try:
                with Image.open(image_path) as image:
                    screenshot = image.convert("RGB")
                width, height = screenshot.size
                if width < height:
                    reason = "截图是竖屏"
                    base_score = None
                else:
                    # 特勤处左上角必有返回箭头与标题 "< 特勤处"（约 x: 5.5%~9.5%, y: 3%~7%）
                    box = (round(width * 0.055), round(height * 0.03), round(width * 0.095), round(height * 0.07))
                    crop = screenshot.crop(box)
                    data = list(crop.getdata())
                    bright_ratio = sum(p[0] > 150 and p[1] > 150 and p[2] > 150 for p in data) / len(data) if data else 0.0
                    if bright_ratio < 0.08:
                        reason = f"左上角返回箭头亮度不足 {bright_ratio:.3f} < 0.08"
                        base_score = None
            except Exception as exc:
                reason = f"截图无法解析: {exc}"
                base_score = None
        # 把拒判原因挂在函数对象上，方便上层日志排查"为什么这次没认出特勤处"。
        delta_force_special_office_score_robust.last_reason = reason
        return base_score

    delta_force_special_office_score_robust.last_reason = ""
    delta_force_special_office_score = delta_force_special_office_score_robust

    def verify_with_self_healing(self, step):
        screenshot_path = self._resolve_path(
            str(step.get("screenshot_path") or "captures/delta_force_special_office_check.png")
        )
        screenshot_path.parent.mkdir(parents=True, exist_ok=True)
        self.client.screenshot(screenshot_path)
        score = delta_force_special_office_score(screenshot_path)
        self.log(f"三角洲特勤处界面校验截图保存到: {screenshot_path}")

        if score is None:
            # 二次确认：无线 ADB 慢 / 动画掉帧时，第一张截图可能恰好采到过渡帧。
            # 不做二次确认就直接盲点，最坏会把本来正确的页面点乱。
            self.sleep_interruptible(0.8)
            self.client.screenshot(screenshot_path)
            score = delta_force_special_office_score(screenshot_path)
            if score is not None:
                self.log(f"首张截图疑似过渡帧，二次截图确认已在特勤处，识别分数 {score:.3f}")

        if score is None:
            # 覆盖层优先：成长守护弹窗、安全观察期公告都会把特勤处整个挡住，
            # 这时候点右上角(2160,80)根本点不到它，必须点它自己的关闭/确定按钮。
            kind, point = _blocking_overlay_action(screenshot_path)
            if point:
                name = "遮挡弹窗" if kind == "dialog" else "全屏公告"
                self.log(f"自愈诊断 - 检测到{name}，尝试点击 {point}")
                for _ in range(2):
                    self.client.tap(int(point[0]), int(point[1]))
                    self.sleep_interruptible(1.3)
                    self.client.screenshot(screenshot_path)
                    score = delta_force_special_office_score(screenshot_path)
                    if score is not None:
                        self.log(f"自愈成功：已关闭{name}并确认特勤处界面")
                        break
                    kind, point = _blocking_overlay_action(screenshot_path)
                    if not point:
                        break
                    name = "遮挡弹窗" if kind == "dialog" else "全屏公告"
                    self.log(f"自愈诊断 - 还有{name}，继续点击 {point}")

        for attempt in range(2):
            if score is not None:
                break
            issue = None
            if hasattr(self, "screenshot_issue"):
                try:
                    issue = self.screenshot_issue(str(screenshot_path), False)
                except Exception:
                    issue = None
            if issue:
                # 黑屏/锁屏/截图损坏时点屏幕没有意义，先重拍再判断。
                self.log(f"自愈暂停：当前截图异常（{issue}），重新截图后再判断 (第 {attempt + 1}/2 次)")
                self.sleep_interruptible(0.8)
                self.client.screenshot(screenshot_path)
                score = delta_force_special_office_score(screenshot_path)
                continue
            reason = getattr(delta_force_special_office_score, "last_reason", "")
            self.log(
                f"未识别到特勤处升级制造界面（{reason or '页面异常'}），正在自愈进入 (第 {attempt + 1}/2 次)..."
            )
            popup_res = _delta_force_start_popup_close_point(screenshot_path, 0.9, 0.0741, 0.9, 0.0667)
            if popup_res is not None:
                self.log(f"自愈诊断 - 检测到活动弹窗，先点击关闭 X: {popup_res[0]},{popup_res[1]}")
                self.client.tap(int(popup_res[0]), int(popup_res[1]))
                self.sleep_interruptible(2.0)
                self.client.screenshot(screenshot_path)
                score = delta_force_special_office_score(screenshot_path)
                if score is not None:
                    self.log(f"自愈成功：关弹窗后已在特勤处，识别分数 {score:.3f}")
                    break
            if _looks_like_mode_select_screen(screenshot_path):
                self.log("自愈诊断 - 检测到仍停留在模式选择页，点击烽火地带进入大厅（避开右上角齿轮设置）")
                if _looks_like_other_mode_start_screen(screenshot_path):
                    _tap_fraction(self.client, screenshot_path, (0.1221, 0.8454))
                    self.sleep_interruptible(1.5)
                _tap_fraction(self.client, screenshot_path, (0.1221, 0.8454))
                self.sleep_interruptible(5.0)
                self.client.screenshot(screenshot_path)
                popup_res2 = _delta_force_start_popup_close_point(screenshot_path, 0.9, 0.0741, 0.9, 0.0667)
                if popup_res2 is not None:
                    self.log(f"自愈诊断 - 进大厅后检测到活动弹窗，点击关闭 X: {popup_res2[0]},{popup_res2[1]}")
                    self.client.tap(int(popup_res2[0]), int(popup_res2[1]))
                    self.sleep_interruptible(2.0)
                _tap_fraction(self.client, screenshot_path, RECOVER_ENTRY)
                self.sleep_interruptible(3.5)
                self.client.screenshot(screenshot_path)
                score = delta_force_special_office_score(screenshot_path)
                if score is not None:
                    self.log(f"自愈成功：从模式选择页进入特勤处，识别分数 {score:.3f}")
                continue
            if delta_force_main_lobby_point(screenshot_path) is not None:
                self.log("自愈诊断 - 已确认在大厅，直接点击特勤处入口重新进入")
                _tap_fraction(self.client, screenshot_path, RECOVER_ENTRY)
                self.sleep_interruptible(3.5)
                self.client.screenshot(screenshot_path)
                score = delta_force_special_office_score(screenshot_path)
                if score is not None:
                    self.log(f"自愈成功：已从大厅进入三角洲特勤处，识别分数 {score:.3f}")
                continue
            _tap_fraction(self.client, screenshot_path, RECOVER_CLOSE)
            self.sleep_interruptible(1.0)
            _tap_fraction(self.client, screenshot_path, RECOVER_BLANK)
            self.sleep_interruptible(1.0)
            _tap_fraction(self.client, screenshot_path, RECOVER_ENTRY)
            self.sleep_interruptible(3.5)
            self.client.screenshot(screenshot_path)
            score = delta_force_special_office_score(screenshot_path)
            if score is not None:
                self.log(f"自愈成功：已重新进入三角洲特勤处升级制造界面，识别分数 {score:.3f}")

        if score is None:
            reason = getattr(delta_force_special_office_score, "last_reason", "")
            raise StepVerificationError(
                "点击特勤处后未识别到升级制造界面，可能是特勤处坐标偏移、页面还在大厅或被弹窗遮挡。"
                f"最后一次判定原因: {reason or '未知'}。"
                f"请手动切到特勤处升级制造界面后点继续执行，截图: {screenshot_path}"
            )
        self.log(f"已确认进入三角洲特勤处升级制造界面，识别分数 {score:.3f}")

    ScriptRunner._verify_delta_force_special_office = verify_with_self_healing


_patch_improved_special_office_detection()
del _patch_improved_special_office_detection


def _patch_tolerant_screen_stability():
    """把“画面仍在变化”从致命错误降级为提示。

    背景原因：三角洲的登录页、烽火地带模式页、大厅都带持续播放的 CG/动画。
    32x32 缩略图逐帧差分永远超过 4.5% 阈值，capture_verified_screen 重试 5 次后
    会抛 StepVerificationError，run_steps 再把它转成“等待人工处理”，任务就永远
    停在第一步不动。

    这里只放宽“小幅动画导致的不稳定”：差异 <= 0.15 说明只是背景在动，继续执行；
    差异更大（例如登录页 -> 大厅的真实切页）仍然报错，避免在过渡帧上盲点。
    截图本身黑屏、锁屏、损坏也照常报错。画面是否点对，由后续界面校验兜底。
    """
    original_capture = ScriptRunner.capture_verified_screen
    tolerance = 0.15

    def capture_verified_screen_tolerant(self, output, require_ready=False, stable=True, phase=""):
        try:
            return original_capture(
                self,
                output,
                require_ready=require_ready,
                stable=stable,
                phase=phase,
            )
        except StepVerificationError as exc:
            message = str(exc)
            if "画面仍在变化" not in message:
                raise
            match = _re.search(r"差异\s*([0-9.]+)", message)
            distance = float(match.group(1)) if match else 0.0
            if distance > tolerance:
                raise
            first_line = message.splitlines()[0] if message else "画面仍在变化"
            self.log(
                f"{first_line}；差异 {distance:.3f} 属于背景动画范围（阈值 {tolerance:.2f}），"
                "按可操作状态继续（不中断流程）"
            )
            return None

    ScriptRunner.capture_verified_screen = capture_verified_screen_tolerant


_patch_tolerant_screen_stability()
del _patch_tolerant_screen_stability


def _patch_stability_is_opt_in():
    """稳定校验改为“步骤显式要求才启用”。

    三角洲特勤处右侧有持续旋转的 3D 全息模型，技术中心/工作台/制药台等页面
    也都有动画。10/20 的改动把三角洲智能流程的 stable_screen_before_action
    固定成 True，导致每个工位点击前的截图都“永远在变化”，流程走两步就卡进
    人工等待。10/7 能完整跑完 6 轮，正是因为当时没有这个全局稳定校验。

    现在只有步骤自己写 stable_screen=True 才做逐帧稳定校验；其余步骤只检查
    截图是否黑屏/锁屏/损坏。这样既恢复旧版可用性，也保留按步骤开启的能力。
    """
    original = ScriptRunner.should_require_stable_screen

    def should_require_stable_screen_opt_in(step, default=False):
        if isinstance(step, dict) and "stable_screen" in step:
            return original(step, default)
        return False

    ScriptRunner.should_require_stable_screen = staticmethod(should_require_stable_screen_opt_in)


_patch_stability_is_opt_in()
del _patch_stability_is_opt_in



_QQ_ID_PATTERN = _re.compile(r"(?<!\d)([1-9]\d{4,12})(?!\d)")
_QQ_MASKED_ID_PATTERN = _re.compile(r"(?<!\d)(\d{2,4}\*+\d{2,4})(?!\d)")
_QQ_ROW_NOISE_LABELS = {
    "账号管理",
    "账号关联",
    "添加或注册账号",
    "编辑",
    "删除",
    "完成",
    "当前使用",
    "当前登录",
    "使用中",
    "在线",
    "离线",
    "已登录",
    "切换",
    "退出当前账号",
    "账号与安全",
    "返回",
}


def _account_identifiers(account):
    """返回账号的所有可用于去重匹配的非空标识集合。"""
    if not isinstance(account, dict):
        return set()
    keys = set()
    for field in ("key", "qq_id", "label"):
        val = str(account.get(field) or "").strip()
        if val:
            keys.add(val)
    return keys


def _parse_qq_identity(ordered_labels, fallback_label="未知账号"):
    """从按纵坐标排好序的文本片段中提取 {qq_id, nickname, label, key}。"""
    pieces = []
    for raw in ordered_labels:
        for part in str(raw or "").splitlines():
            cleaned = part.strip()
            if cleaned and cleaned not in _QQ_ROW_NOISE_LABELS:
                pieces.append(cleaned)

    qq_id = ""
    for text in pieces:
        match = _QQ_ID_PATTERN.search(text)
        if match:
            qq_id = match.group(1)
    if not qq_id:
        for text in pieces:
            masked = _QQ_MASKED_ID_PATTERN.search(text)
            if masked:
                qq_id = masked.group(1)

    nickname = ""
    for text in pieces:
        candidate = text
        if qq_id and qq_id in candidate:
            candidate = candidate.replace(qq_id, " ")
        for noise in ("当前登录", "当前使用", "使用中", "已登录", "账号"):
            candidate = candidate.replace(noise, " ")
        candidate = candidate.strip(" \t,，:：()（）-_|")
        if candidate and candidate not in _QQ_ROW_NOISE_LABELS and not candidate.isdigit():
            nickname = candidate
            break

    if nickname and qq_id:
        label = f"{nickname}({qq_id})"
    elif qq_id:
        label = qq_id
    elif nickname:
        label = nickname
    else:
        label = fallback_label
    key = qq_id or nickname or fallback_label
    return {
        "qq_id": qq_id,
        "nickname": nickname,
        "label": label,
        "key": key,
    }


def _extract_qq_account_state(xml_text):
    """解析 QQ「账号与安全 -> 账号管理」页，提取当前账号与全部可切换账号行。"""
    try:
        root = _ET.fromstring(xml_text)
    except _ET.ParseError as exc:
        raise ScriptFormatError("无法解析当前 QQ 页面 UIAutomator XML") from exc

    nodes = list(root.iter("node"))
    header_bounds = [
        bounds
        for node in nodes
        if _node_label(node) == "账号管理"
        and (bounds := _parse_bounds(str(node.attrib.get("bounds", "")))) is not None
    ]
    if not header_bounds:
        raise ScriptFormatError("当前页面未找到“账号管理”，请确认已进入 QQ 的账号与安全页")

    header_bottom = min(header_bounds, key=lambda b: b[1])[3]
    boundary_tops = [
        bounds[1]
        for node in nodes
        if _node_label(node) in {"账号关联", "添加或注册账号"}
        and (bounds := _parse_bounds(str(node.attrib.get("bounds", "")))) is not None
        and bounds[1] > header_bottom
    ]
    boundary_top = min(boundary_tops) if boundary_tops else 10**9

    row_map = {}
    for node in nodes:
        if node.attrib.get("clickable") != "true":
            continue
        bounds = _parse_bounds(str(node.attrib.get("bounds", "")))
        if bounds is None:
            continue
        x1, y1, x2, y2 = bounds
        if y1 < header_bottom or y2 > boundary_top:
            continue
        if (x2 - x1) < 500 or (y2 - y1) < 80:
            continue
        row_map.setdefault(bounds, []).append(node)

    sorted_bounds = sorted(row_map.keys(), key=lambda b: (b[1], b[0]))
    if not sorted_bounds:
        raise ScriptFormatError("未识别到“账号管理”下的可点击账号行")

    node_records = []
    for node in nodes:
        label = _node_label(node)
        bounds = _parse_bounds(str(node.attrib.get("bounds", "")))
        node_records.append((node, label, bounds))

    matched_node_ids = set()
    switchable = []
    tagged_current = None
    for index, bounds in enumerate(sorted_bounds, start=1):
        x1, y1, x2, y2 = bounds
        row_label_items = []
        seen_in_row = set()
        row_marked_current = False
        for container in row_map[bounds]:
            if container.attrib.get("selected") == "true" or container.attrib.get("checked") == "true":
                row_marked_current = True
            for sub in container.iter("node"):
                nid = id(sub)
                matched_node_ids.add(nid)
                if sub.attrib.get("selected") == "true" or sub.attrib.get("checked") == "true":
                    row_marked_current = True
                if nid in seen_in_row:
                    continue
                sub_label = _node_label(sub)
                if sub_label:
                    if sub_label in {"当前登录", "当前使用", "使用中"}:
                        row_marked_current = True
                    sb = _parse_bounds(str(sub.attrib.get("bounds", ""))) or bounds
                    seen_in_row.add(nid)
                    row_label_items.append((sb[1], sb[0], sub_label))
        for node, label, nb in node_records:
            nid = id(node)
            if nb is None:
                continue
            cx = (nb[0] + nb[2]) // 2
            cy = (nb[1] + nb[3]) // 2
            if x1 - 8 <= cx <= x2 + 8 and y1 - 8 <= cy <= y2 + 8:
                matched_node_ids.add(nid)
                if node.attrib.get("selected") == "true" or node.attrib.get("checked") == "true":
                    row_marked_current = True
                if label and nid not in seen_in_row:
                    if label in {"当前登录", "当前使用", "使用中"}:
                        row_marked_current = True
                    seen_in_row.add(nid)
                    row_label_items.append((nb[1], nb[0], label))

        row_label_items.sort(key=lambda item: (item[0], item[1]))
        identity = _parse_qq_identity(
            [item[2] for item in row_label_items],
            fallback_label=f"可切换账号#{index}",
        )
        identity["index"] = index
        identity["bounds"] = bounds
        identity["center"] = ((x1 + x2) // 2, (y1 + y2) // 2)
        if row_marked_current and tagged_current is None and (identity["qq_id"] or identity["nickname"]):
            tagged_current = identity
        else:
            switchable.append(identity)

    for re_idx, item in enumerate(switchable, start=1):
        item["index"] = re_idx

    current = None
    if tagged_current is not None:
        current = dict(tagged_current)
        current["index"] = 0
        current["bounds"] = None
    else:
        unmatched_items = []
        for node, label, nb in node_records:
            if id(node) in matched_node_ids or not label or nb is None:
                continue
            if label in _QQ_ROW_NOISE_LABELS:
                continue
            nx1, ny1, nx2, ny2 = nb
            cy = (ny1 + ny2) // 2
            if ny1 < header_bottom - 4 or cy > boundary_top:
                continue
            unmatched_items.append((ny1, nx1, label))
        unmatched_items.sort(key=lambda item: (item[0], item[1]))
        bands = []
        for item in unmatched_items:
            if not bands or item[0] - bands[-1][0][0] > 140:
                bands.append([item])
            else:
                bands[-1].append(item)
        chosen_band = None
        for band in bands:
            joined_band = " | ".join(x[2] for x in band)
            if _QQ_ID_PATTERN.search(joined_band) or _QQ_MASKED_ID_PATTERN.search(joined_band):
                chosen_band = band
                break
        if chosen_band is None and bands:
            chosen_band = bands[0]
        if chosen_band:
            parsed = _parse_qq_identity([x[2] for x in chosen_band], fallback_label="")
            if parsed["qq_id"] or parsed["nickname"]:
                parsed["index"] = 0
                parsed["bounds"] = None
                current = parsed

    roster = ([current] if current is not None else []) + switchable
    return {
        "current": current,
        "switchable": switchable,
        "roster": roster,
    }


def _find_qq_settings_security_tap_point(xml_text):
    """当仍停在 QQ 设置页时，查找“账号与安全”条目坐标。"""
    try:
        nodes = _ui_nodes(xml_text)
    except Exception:
        return None
    for node in nodes:
        if _node_label(node) == "账号与安全":
            bounds = _parse_bounds(str(node.attrib.get("bounds", "")))
            if bounds is not None and bounds[3] > 200:
                return ((bounds[0] + bounds[2]) // 2, (bounds[1] + bounds[3]) // 2)
    return None


def _patch_qq_account_management_resilience():
    """增强 QQ 账号管理识别与选号：
    1. 关掉“下线通知”与安全提醒；
    2. 遇到横屏转竖屏或白屏加载（如 2026-11-12 03:14 现场）轮询等待而非首帧秒报错；
    3. 识别停在 QQ 登录页时快速报错；
    4. 解析所有账号昵称与 QQ 号，支持按 exclude_keys / target_key 精准切换，避免失败轮次导致漏号。
    """
    confirm_labels = ("确定", "我知道了", "知道了", "重新登录")

    def _dismiss_qq_offline_notice(self, xml_text=""):
        if not xml_text:
            xml_text = _qq_ui_dump_xml(self, "/sdcard/codex_qq_offline_notice.xml")
        if not xml_text:
            return False
        try:
            nodes = _ui_nodes(xml_text)
        except Exception:
            return False

        texts = [label for node in nodes if (label := _node_label(node))]
        joined = " | ".join(texts)
        if not any(marker in joined for marker in _QQ_OFFLINE_MARKERS):
            return False

        point = None
        for node in nodes:
            label = _node_label(node)
            if not label or not any(name in label for name in confirm_labels):
                continue
            bounds = _parse_bounds(str(node.attrib.get("bounds", "")))
            if bounds is not None:
                point = ((bounds[0] + bounds[2]) // 2, (bounds[1] + bounds[3]) // 2)
                break
        if point is None:
            self.log("QQ 下线通知: 识别到弹窗但没找到“确定”按钮，跳过")
            return False
        self.log(f"QQ 下线通知: 检测到 QQ 已被其它设备顶下线，先点“确定”关掉弹窗 {point}")
        self.client.tap(int(point[0]), int(point[1]))
        _time.sleep(1.5)
        return True

    def _qq_account_state(self, step):
        timeout = float((step or {}).get("wait_timeout", 14.0)) if isinstance(step, dict) else 14.0
        deadline = _time.monotonic() + max(3.0, timeout)
        last_error = None
        reopen_count = 0
        logged_out_hits = 0
        dynamic_sec_tapped = False
        logged_waiting = False
        max_polls = 20

        for _poll in range(max_polls):
            self.check_cancelled()
            xml_text = _qq_ui_dump_xml(self, "/sdcard/codex_qq_account_security.xml")
            if xml_text and _dismiss_qq_offline_notice(self, xml_text):
                self.sleep_interruptible(1.2)
                continue

            cancel_point = None
            if xml_text:
                try:
                    cancel_point = _qq_security_prompt_cancel_point(xml_text)
                except Exception:
                    cancel_point = None
            if cancel_point is not None:
                self.log("识别账号列表前检测到 QQ 安全提醒，先点击取消")
                self.client.tap(*cancel_point)
                self.sleep_interruptible(1.2)
                continue

            try:
                if not xml_text:
                    raise ScriptFormatError("未能读取 QQ 页面 UIAutomator XML")
                state = _extract_qq_account_state(xml_text)
                self.last_qq_account_state = state
                return state
            except ScriptFormatError as exc:
                last_error = exc
                if xml_text:
                    try:
                        if _is_qq_messages_page(xml_text) and reopen_count < 2:
                            reopen_count += 1
                            self.log("当前在 QQ 消息界面，重新进入账号与安全")
                            self._open_qq_account_security_from_messages(step)
                            continue
                    except Exception:
                        pass

                    auth_state, _ = _analyze_qq_auth_xml(xml_text)
                    if auth_state == "logged_out":
                        logged_out_hits += 1
                        if logged_out_hits >= 2:
                            raise StepVerificationError(
                                "QQ 当前处于未登录/一键登录/输密码界面，无法打开账号管理"
                            ) from exc
                    else:
                        logged_out_hits = 0

                    if _poll >= 2 and not dynamic_sec_tapped:
                        sec_pt = _find_qq_settings_security_tap_point(xml_text)
                        if sec_pt is not None:
                            dynamic_sec_tapped = True
                            self.log(f"仍停在 QQ 设置页，补点“账号与安全” {sec_pt}")
                            self.client.tap(int(sec_pt[0]), int(sec_pt[1]))
                            self.sleep_interruptible(1.8)
                            continue

                if _time.monotonic() >= deadline:
                    break
                if not logged_waiting:
                    self.log("等待 QQ 账号与安全页旋转/加载完成...")
                    logged_waiting = True
                self.sleep_interruptible(1.0)

        if last_error is not None:
            raise last_error
        raise ScriptFormatError("未能识别 QQ 账号管理列表")

    def _qq_account_rows_resilient(self, step):
        state = _qq_account_state(self, step)
        return [item["bounds"] for item in state["switchable"]]

    def _qq_last_account_point_smart(self, step):
        total_accounts = _qq_total_accounts(step) if isinstance(step, dict) else None
        if total_accounts is not None and total_accounts - 1 == 0:
            self.log("QQ 总账号数为 1，当前账号已是唯一账号，不执行 QQ 切换")
            return None

        state = _qq_account_state(self, step)
        switchable = state["switchable"]
        rows = [item["bounds"] for item in switchable]
        current = state.get("current")
        cur_label = (current or {}).get("label") or "未知当前账号"
        switch_labels = ", ".join(item["label"] for item in switchable)
        self.log(f"QQ 账号管理识别: 当前={cur_label}；可切换({len(switchable)})={switch_labels}")

        target_key = str(step.get("target_key") or "").strip() if isinstance(step, dict) else ""
        exclude_raw = step.get("exclude_keys") if isinstance(step, dict) else None
        exclude_keys = {str(item).strip() for item in (exclude_raw or []) if str(item).strip()}

        chosen = None
        if target_key:
            if current is not None and target_key in _account_identifiers(current):
                state["selected_target"] = current
                self.log(f"目标账号 {cur_label} 已是当前登录账号，无需切换")
                return None
            for item in switchable:
                if target_key in _account_identifiers(item):
                    chosen = item
                    break
            if chosen is not None:
                state["selected_target"] = chosen
                cx, cy = chosen["center"]
                self.log(f"按指定目标切换到账号: {chosen['label']}（第 {chosen['index']} 个可切换账号）")
                return (cx, cy, chosen["index"])

        if exclude_keys:
            candidates = [item for item in switchable if not (_account_identifiers(item) & exclude_keys)]
            if candidates:
                chosen = candidates[-1]
                state["selected_target"] = chosen
                cx, cy = chosen["center"]
                self.log(
                    f"排除已执行账号后选择切换目标: {chosen['label']}（第 {chosen['index']} 个可切换账号）"
                )
                return (cx, cy, chosen["index"])
            self.log("可切换列表中的所有账号在本轮均已尝试过，回退按序号切换")

        target_index = (total_accounts - 1) if total_accounts is not None else None
        index = target_index or len(rows)
        if len(rows) < index:
            raise ScriptFormatError(
                f"QQ 总账号数配置为 {total_accounts}，需要 {index} 个可切换账号行，但当前只识别到 {len(rows)} 个"
            )
        chosen = switchable[index - 1]
        state["selected_target"] = chosen
        x1, y1, x2, y2 = rows[index - 1]
        if target_index is not None:
            self.log(
                f"QQ 总账号数配置为 {total_accounts}；识别到 {len(rows)} 个可切换账号行，"
                f"准备点击第 {index} 个: {chosen['label']}"
            )
        else:
            self.log(
                f"识别到 {len(rows)} 个可切换 QQ 账号行（当前登录账号不参与切换），准备点击: {chosen['label']}"
            )
        return ((x1 + x2) // 2, (y1 + y2) // 2, index)

    ScriptRunner._qq_account_state = _qq_account_state
    ScriptRunner._qq_account_rows = _qq_account_rows_resilient
    ScriptRunner._qq_last_account_point = _qq_last_account_point_smart


_patch_qq_account_management_resilience()
del _patch_qq_account_management_resilience


def _patch_special_office_login_page_diagnosis():
    """特勤处校验失败时，先判断“是不是根本还停在登录页”。

    原来只要识别不到特勤处，就一律归因于“坐标偏移 / 被弹窗遮挡”，然后盲点
    三次 (右上角关闭 / 空白 / 特勤处入口)。如果页面其实是登录页，这三次点击
    会点到“微信登录”“协议勾选”等地方，把状态搞得更乱，最后报一个误导性的错。

    这里在自愈之前先做一次登录页判断：
      - 是登录页 → 直接给出准确原因，并提示先登录，不再乱点；
      - 不是登录页 → 走原来的自愈逻辑。
    """
    original_verify = ScriptRunner._verify_delta_force_special_office

    def verify_with_login_page_diagnosis(self, step):
        try:
            path = self._resolve_path(
                str((step or {}).get("screenshot_path") or "captures/delta_force_special_office_check.png")
            )
            path.parent.mkdir(parents=True, exist_ok=True)
            self.client.screenshot(path)
            if delta_force_login_page_point(path) is not None:
                raise StepVerificationError(
                    "当前页面是三角洲登录页，说明这一轮没有真正登录进游戏（常见原因："
                    "上一轮 QQ 切号时被其它设备顶下线，或授权没有生效）。"
                    "脚本已停止继续点击，避免在登录页乱点。请先确认 QQ 账号已登录，"
                    f"然后重新运行；截图: {path}"
                )
        except StepVerificationError:
            raise
        except ScriptCancelled:
            raise
        except Exception as exc:
            self.log(f"登录页预判出错（继续原校验）: {exc}")
        return original_verify(self, step)

    ScriptRunner._verify_delta_force_special_office = verify_with_login_page_diagnosis


_patch_special_office_login_page_diagnosis()
del _patch_special_office_login_page_diagnosis


def _patch_login_page_retry_loop():
    """登录页自愈要能重试，而不是点一次就放弃。

    2026-10-26 的现场：QQ 被别的设备顶下线后，点“QQ登录”会先弹 QQ 的登录页，
    需要重新输密码；脚本点完一次发现没回到游戏就放弃，接着按大厅坐标盲点，
    最后在“校验特勤处”报一个和真实原因无关的错。

    这里把“点 QQ 登录 → 等授权 → 等回游戏”做成最多 3 次的重试；每次失败都
    重新截图确认，仍然停在登录页才真正放弃，并在日志里说清楚是登录没成功。
    """
    original_run_step = ScriptRunner.run_step

    def _try_login_once(self, point, profile, check_path=None):
        login_tap = profile.get("login_qq_tap") or {}
        auth1 = profile.get("qq_authorize_first_tap") or {}
        auth2 = profile.get("qq_authorize_second_tap") or {}
        qq = "com.tencent.mobileqq"
        dfm = "com.tencent.tmgp.dfm"

        # 仅在协议未勾选时点击勾选（避免把已勾选框点成取消勾选）
        if check_path is not None:
            _ensure_login_agreement_checked(self, check_path, profile)

        self.client.tap(int(point[0]), int(point[1]))
        self.log(f"登录页: 点击 QQ 登录 {point[0]},{point[1]}")
        self.sleep_interruptible(1.5)

        if not _wait_for_package_poll(self, [qq], 20.0, 0.8):
            # QQ 没有起来，可能已经处于登录态，直接回游戏看页面
            return False
        self.sleep_interruptible(2.0)
        if auth1.get("x") is not None and auth1.get("y") is not None:
            if _perform_qq_authorize_tap(self, int(auth1["x"]), int(auth1["y"]), "登录自愈第一层授权", ready_timeout=8.0):
                self.sleep_interruptible(2.5)
        if auth2.get("x") is not None and auth2.get("y") is not None:
            _perform_qq_authorize_tap(self, int(auth2["x"]), int(auth2["y"]), "登录自愈第二层授权", ready_timeout=8.0)
        self.sleep_interruptible(2.0)
        if not _wait_for_package_poll(self, [dfm], 35.0, 0.8):
            return False
        self.sleep_interruptible(5.0)
        return True

    def _ensure_logged_in_with_retry(self, step):
        profile = {}
        try:
            if hasattr(self, "selected_delta_force_profile"):
                profile = self.selected_delta_force_profile() or {}
        except Exception:
            profile = {}
        if not (profile.get("login_qq_tap") and profile.get("qq_authorize_first_tap")):
            self.log("登录态检查: 缺少登录/授权坐标，跳过登录页自愈")
            return False

        check_path = self._resolve_path("captures/delta_force_login_state_check.png")
        check_path.parent.mkdir(parents=True, exist_ok=True)

        for attempt in range(1, 4):
            self.client.screenshot(check_path)
            point = delta_force_login_page_point(check_path)
            if point is None:
                if attempt == 1:
                    return False  # 本来就不在登录页
                self.log(f"登录页自愈: 第 {attempt - 1} 次重试后已回到游戏")
                return True
            self.log(f"检测到游戏停在登录页（第 {attempt}/3 次尝试），按识别到的 QQ 按钮重新登录 {point}")
            try:
                if _try_login_once(self, point, profile, check_path):
                    self.sleep_interruptible(4.0)
                    self.client.screenshot(check_path)
                    if delta_force_login_page_point(check_path) is None:
                        self.log("登录页自愈: 已重新登录并回到游戏")
                        return True
            except ScriptCancelled:
                raise
            except Exception as exc:
                self.log(f"登录页自愈第 {attempt} 次出错: {exc}")
            self.sleep_interruptible(3.0)

        self.log(
            "登录页自愈失败: 连续 3 次都没能登录进游戏。"
            "多半是 QQ 账号被其它设备顶下线，需要人工在手机上重新登录 QQ。"
        )
        return False

    def run_step_with_login_retry(self, action, step):
        note = str((step or {}).get("note", "")) if isinstance(step, dict) else ""
        if not getattr(self, "dry_run", False) and action == "tap" and "点击开始游戏" in note:
            try:
                _ensure_logged_in_with_retry(self, step)
            except ScriptCancelled:
                raise
            except Exception as exc:
                self.log(f"登录态检查出错（不影响主流程）: {exc}")
        return original_run_step(self, action, step)

    ScriptRunner.run_step = run_step_with_login_retry


_patch_login_page_retry_loop()
del _patch_login_page_retry_loop







