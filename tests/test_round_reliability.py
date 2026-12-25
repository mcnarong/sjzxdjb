"""Offline regressions: no real ADB device or account is accessed."""
import itertools
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from adb_automation import script_runner as sr, workflows as wf


def _make_qq_account_xml(current_name, current_id, switchable):
    """Build a realistic QQ 账号与安全 -> 账号管理 UIAutomator XML tree."""
    lines = [
        "<hierarchy rotation='0'>",
        "<node text='账号与安全' bounds='[0,80][1080,180]' clickable='false'/>",
        "<node text='账号管理' bounds='[40,220][400,280]' clickable='false'/>",
        # Current logged-in account row (non-clickable container, matching QQ Android)
        "<node clickable='false' bounds='[40,300][1040,440]'>",
        f"  <node text='{current_name}' bounds='[200,320][500,370]' clickable='false'/>",
        f"  <node text='{current_id}' bounds='[200,375][500,420]' clickable='false'/>",
        "</node>",
    ]
    top = 460
    for name, qid in switchable:
        bot = top + 140
        lines.extend(
            [
                f"<node clickable='true' bounds='[40,{top}][1040,{bot}]'>",
                f"  <node text='{name}' bounds='[200,{top + 20}][500,{top + 70}]' clickable='false'/>",
                f"  <node text='{qid}' bounds='[200,{top + 75}][500,{top + 120}]' clickable='false'/>",
                "</node>",
            ]
        )
        top = bot + 20
    lines.append(
        f"<node text='添加或注册账号' bounds='[40,{top + 20}][1040,{top + 120}]' clickable='true'/>"
    )
    lines.append("</hierarchy>")
    return "\n".join(lines)


class RoundReliabilityTests(unittest.TestCase):
    def setUp(self):
        # 旧流程模拟器也会触发账号缓存，隔离于用户运行目录。
        root = self.enterContext(tempfile.TemporaryDirectory())
        self.enterContext(patch("adb_automation.qq_account_skip.KNOWN_QQ_ACCOUNTS_PATH", Path(root) / "accounts.json"))

    def workflow(self):
        flow = wf.AutomationWorkflow(Mock(), log=Mock())
        flow.current_device_info = lambda: None
        flow.options.delta_force_smart_check = True
        flow.options.qq_account_count = 4
        flow.options.full_flow_rounds = 4
        return flow

    def runner(self, root):
        runner = sr.ScriptRunner(Mock(), base_dir=root, log=Mock())
        runner.sleep_interruptible = Mock()
        return runner

    def test_last_recovery_attempt_can_succeed(self):
        flow = self.workflow()
        flow.classify_delta_force_station = Mock(return_value="producing")
        flow.delta_force_state_label = lambda state: state
        with tempfile.TemporaryDirectory() as root, \
             patch.object(wf, "PROJECT_ROOT", Path(root)), \
             patch.object(wf, "delta_force_special_office_score", side_effect=[None] * 4 + [0.2]), \
             patch.object(wf, "delta_force_station_detail_score", return_value=0.2), \
             patch("time.sleep"), patch("time.monotonic", side_effect=itertools.count()):
            state = flow.inspect_delta_force_station({"key": "tech", "label": "tech"}, 1, "check", "inspect")
        self.assertEqual(state, "producing")

    def test_entry_stops_qq_first_and_keeps_fast_path(self):
        flow = self.workflow()
        steps = flow.build_delta_force_entry_steps()
        actions = [s.get("action") for s in steps]
        self.assertNotIn("ensure_delta_force_login_ready", actions)
        self.assertNotIn("select_delta_force_fenghuo_mode", actions)
        self.assertIn("tap_login_qq", actions)
        self.assertIn("tap_qq_authorize", actions)
        self.assertIn("tap_delta_force_start_game", actions)
        start_step = next(s for s in steps if s.get("action") == "tap_delta_force_start_game")
        self.assertTrue(start_step.get("allow_dynamic_screen"))
        self.assertIsInstance(start_step.get("recover_login"), dict)
        force_stops = [s for s in steps if s.get("action") == "shell" and s.get("command") == ["am", "force-stop", "com.tencent.mobileqq"]]
        self.assertTrue(force_stops)
        launch_idx = next(i for i, s in enumerate(steps) if s.get("action") == "launch")
        stop_idx = next(i for i, s in enumerate(steps) if s.get("action") == "shell" and s.get("command") == ["am", "force-stop", "com.tencent.mobileqq"])
        self.assertLess(stop_idx, launch_idx)

    def test_runner_receives_profile_provider(self):
        flow = self.workflow()
        runner = flow._runner()
        self.assertEqual(runner.selected_delta_force_profile(), flow.selected_delta_force_profile())

    def test_five_successful_rounds_still_run(self):
        flow = self.workflow()
        flow.options.full_flow_rounds = 5
        flow.run_delta_force_production_smart = Mock()
        runner = Mock(spec=sr.ScriptRunner)
        runner.last_qq_account_state = None
        flow._runner = Mock(return_value=runner)
        flow.run_full_automation()
        self.assertEqual(flow.run_delta_force_production_smart.call_count, 5)
        self.assertEqual(runner.run_steps.call_count, 5)

    def test_extract_qq_account_state_disambiguates_duplicate_nicknames(self):
        xml = _make_qq_account_xml(
            "测试甲",
            "1000000002",
            [("测试乙", "1000000003"), ("测试丙", "1000000004"), ("测试甲", "1000000005")],
        )
        state = sr._extract_qq_account_state(xml)
        self.assertEqual(state["current"]["qq_id"], "1000000002")
        self.assertEqual(state["current"]["label"], "测试甲(1000000002)")
        self.assertEqual([a["label"] for a in state["switchable"]], ["测试乙(1000000003)", "测试丙(1000000004)", "测试甲(1000000005)"])
        self.assertEqual(len({a["key"] for a in state["roster"]}), 4)

    def test_parse_qq_identity_strips_account_prefix(self):
        parsed = sr._parse_qq_identity(["账号，小号三， 账号", "1000000001"])
        self.assertEqual(parsed["label"], "小号三(1000000001)")
        parsed_single = sr._parse_qq_identity(["账号，测试乙， 账号1000000003"])
        self.assertEqual(parsed_single["label"], "测试乙(1000000003)")
        xml = _make_qq_account_xml("账号，小号三， 账号", "1000000001", [("账号，测试乙， 账号", "1000000003")])
        state = sr._extract_qq_account_state(xml)
        self.assertEqual(state["current"]["label"], "小号三(1000000001)")
        self.assertEqual([a["label"] for a in state["switchable"]], ["测试乙(1000000003)"])

    def test_qq_account_rows_waits_past_landscape_loading_spinner(self):
        loading_xml = "<hierarchy rotation='1'><node text='' bounds='[0,0][2400,1080]'/></hierarchy>"
        ready_xml = _make_qq_account_xml("测试甲", "1000000002", [("测试乙", "1000000003")])
        with tempfile.TemporaryDirectory() as root:
            runner = self.runner(root)
            runner._dump_ui_xml = Mock(side_effect=[loading_xml, loading_xml, ready_xml])
            rows = runner._qq_account_rows({"wait_timeout": 10.0})
        self.assertEqual(len(rows), 1)
        self.assertEqual(runner.last_qq_account_state["current"]["label"], "测试甲(1000000002)")

    def test_qq_account_rows_rejects_logged_out_qq_quickly(self):
        logged_out_xml = "<hierarchy><node text='一键登录' bounds='[100,800][980,920]'/></hierarchy>"
        with tempfile.TemporaryDirectory() as root:
            runner = self.runner(root)
            runner._dump_ui_xml = Mock(return_value=logged_out_xml)
            with self.assertRaises(sr.StepVerificationError):
                runner._qq_account_rows({"wait_timeout": 10.0})

    def test_authorization_skips_when_game_already_returned(self):
        with tempfile.TemporaryDirectory() as root:
            runner = self.runner(root)
            with patch.object(sr, "_foreground_package_ex", return_value=("com.tencent.tmgp.dfm", "")):
                runner.run_step("tap_qq_authorize", {"x": 426, "y": 724})
            runner.client.tap.assert_not_called()

    def test_authorization_waits_for_loading_then_taps_agree(self):
        loading_xml = "<hierarchy><node text='正在加载...' bounds='[200,500][800,600]'/></hierarchy>"
        ready_xml = (
            "<hierarchy>"
            "<node text='同意' bounds='[120,710][960,810]' clickable='true'/>"
            "</hierarchy>"
        )
        with tempfile.TemporaryDirectory() as root:
            runner = self.runner(root)
            runner._dump_ui_xml = Mock(side_effect=[loading_xml, ready_xml])
            with patch.object(sr, "_foreground_package_ex", return_value=("com.tencent.mobileqq", "")):
                runner.run_step("tap_qq_authorize", {"x": 426, "y": 750})
            runner.client.tap.assert_called_once_with(540, 760)

    def test_authorization_rejects_one_click_login_and_password_page(self):
        for marker in ("输入密码", "一键登录"):
            with self.subTest(marker=marker), tempfile.TemporaryDirectory() as root:
                runner = self.runner(root)
                runner._dump_ui_xml = Mock(return_value=f"<hierarchy><node text='{marker}' bounds='[100,700][900,800]'/></hierarchy>")
                with patch.object(sr, "_foreground_package_ex", return_value=("com.tencent.mobileqq", "")):
                    with self.assertRaises(sr.StepVerificationError):
                        runner.run_step("tap_qq_authorize", {"x": 426, "y": 750})
                runner.client.tap.assert_not_called()

    def test_tap_login_qq_waits_until_login_buttons_appear(self):
        with tempfile.TemporaryDirectory() as root:
            runner = self.runner(root)
            with patch.object(sr, "_blocking_overlay_action", return_value=(None, None)), \
                 patch.object(sr, "delta_force_login_page_point", side_effect=[None, None, (1390, 850)]), \
                 patch.object(sr, "_image_mean_brightness", return_value=4.0):
                runner.run_step("tap_login_qq", {"x": 1390, "y": 850, "ready_timeout": 15.0})
            runner.client.tap.assert_called_once_with(1390, 850)

    def test_tap_login_qq_fails_fast_if_stuck_dark_after_timeout(self):
        with tempfile.TemporaryDirectory() as root:
            runner = self.runner(root)
            with patch.object(sr, "_blocking_overlay_action", return_value=(None, None)), \
                 patch.object(sr, "delta_force_login_page_point", return_value=None), \
                 patch.object(sr, "_image_mean_brightness", return_value=4.0), \
                 patch("adb_automation.script_runner._time.monotonic", side_effect=itertools.count(0, 10)):
                with self.assertRaises(sr.StepVerificationError):
                    runner.run_step("tap_login_qq", {"x": 1390, "y": 850, "ready_timeout": 15.0})
            runner.client.tap.assert_not_called()

    def _simulate_4_account_flow(self, *, fail_df_accounts=None, transient_df_fail_once=None, fail_qq_switch_on_calls=None):
        """Stateful 4-account simulator using real ScriptRunner QQ selection + resilient scheduler."""
        accounts = [
            ("测试丙", "1000000004"),
            ("测试甲", "1000000002"),
            ("测试乙", "1000000003"),
            ("测试甲", "1000000005"),
        ]
        fail_df_accounts = set(fail_df_accounts or ())
        transient_df_fail_once = set(transient_df_fail_once or ())
        fail_qq_switch_on_calls = set(fail_qq_switch_on_calls or ())
        logs = []
        executed_df = []
        qq_switch_calls = [0]

        flow = wf.AutomationWorkflow(Mock(), log=logs.append)
        flow.current_device_info = lambda: None
        flow.options.delta_force_smart_check = True
        flow.options.qq_account_count = 4
        flow.options.full_flow_rounds = 4

        def fake_df_run():
            cur_name, cur_id = accounts[0]
            label = f"{cur_name}({cur_id})"
            executed_df.append(label)
            if label in transient_df_fail_once:
                transient_df_fail_once.remove(label)
                raise sr.StepVerificationError("等待 QQ 授权完成并返回三角洲 等待超时（45s）")
            if label in fail_df_accounts:
                raise sr.StepVerificationError("QQ 授权页停在未登录/一键登录/密码登录界面（未登录或需要验证码）")

        def build_runner():
            with tempfile.TemporaryDirectory() as tmp:
                r = sr.ScriptRunner(flow.client, base_dir=Path(tmp), log=flow.log)
            r.sleep_interruptible = Mock()

            def fake_run_steps(steps):
                for s in steps:
                    if s.get("action") != "tap_qq_account_last":
                        continue
                    qq_switch_calls[0] += 1
                    if qq_switch_calls[0] in fail_qq_switch_on_calls:
                        raise sr.ScriptFormatError("当前页面未找到“账号管理”，请确认已进入 QQ 的账号与安全页")
                    cur_name, cur_id = accounts[0]
                    r._dump_ui_xml = Mock(return_value=_make_qq_account_xml(cur_name, cur_id, accounts[1:]))
                    pt = r._qq_last_account_point(s)
                    if pt is not None:
                        _cx, _cy, switch_idx = pt
                        chosen = accounts.pop(switch_idx)
                        accounts.insert(0, chosen)

            r.run_steps = fake_run_steps
            return r

        flow.run_delta_force_production_smart = fake_df_run
        flow._runner = build_runner
        return flow, logs, executed_df, accounts

    def test_four_accounts_all_succeed_cycle_back_to_initial(self):
        flow, logs, executed_df, final_accounts = self._simulate_4_account_flow()
        with patch("time.sleep"):
            flow.run_full_automation()

        self.assertEqual(len(executed_df), 4)
        self.assertEqual(len(set(executed_df)), 4)
        self.assertEqual(final_accounts[0], ("测试丙", "1000000004"))
        joined = "\n".join(logs)
        self.assertIn("三角洲成功 4/4 轮", joined)
        self.assertIn("未执行(漏掉)账号(0): 无", joined)

    def test_qq_offline_notice_dismissed_then_account_rows_succeed(self):
        offline_xml = (
            "<hierarchy>"
            "<node text='下线通知' bounds='[100,600][900,700]'/>"
            "<node text='你的QQ帐号在其它设备登录，当前设备已下线' bounds='[100,710][900,820]'/>"
            "<node text='确定' bounds='[300,850][780,950]' clickable='true'/>"
            "</hierarchy>"
        )
        ready_xml = _make_qq_account_xml("测试甲", "1000000002", [("测试乙", "1000000003")])
        with tempfile.TemporaryDirectory() as root:
            runner = self.runner(root)
            runner._dump_ui_xml = Mock(side_effect=[offline_xml, ready_xml])
            with patch("adb_automation.script_runner._time.sleep"):
                rows = runner._qq_account_rows({"wait_timeout": 10.0})
        self.assertEqual(len(rows), 1)
        runner.client.tap.assert_called_once_with(540, 900)

    def test_four_accounts_round1_auth_failure_runs_other_3_accounts_with_zero_misses(self):
        flow, logs, executed_df, _accounts = self._simulate_4_account_flow(
            fail_df_accounts={"测试丙(1000000004)"}
        )
        with patch("time.sleep"):
            flow.run_full_automation()

        # Round 1 skipped retry (non-retryable 一键登录), then switched & ran all other 3 healthy accounts!
        self.assertEqual(len(executed_df), 4)
        self.assertEqual(len(set(executed_df)), 4)
        joined = "\n".join(logs)
        self.assertIn("三角洲成功 3/4 轮", joined)
        self.assertIn("已执行成功账号(3):", joined)
        self.assertIn("执行失败账号(1): 测试丙(1000000004)", joined)
        self.assertIn("未执行(漏掉)账号(0): 无", joined)

    def test_four_accounts_transient_round1_failure_recovers_on_retry(self):
        flow, logs, executed_df, final_accounts = self._simulate_4_account_flow(
            transient_df_fail_once={"测试丙(1000000004)"}
        )
        with patch("time.sleep"):
            flow.run_full_automation()

        self.assertEqual(executed_df.count("测试丙(1000000004)"), 2)
        self.assertEqual(len(set(executed_df)), 4)
        self.assertEqual(final_accounts[0], ("测试丙", "1000000004"))
        joined = "\n".join(logs)
        self.assertIn("三角洲成功 4/4 轮", joined)
        self.assertIn("已执行成功账号(4):", joined)
        self.assertIn("未执行(漏掉)账号(0): 无", joined)

    def test_qq_switch_failure_recovers_before_next_delta_run(self):
        flow, logs, executed_df, _ = self._simulate_4_account_flow(fail_qq_switch_on_calls={1})
        with patch("time.sleep"):
            flow.run_full_automation()

        # Round 1 succeeded DF -> Round 1 switch failed -> Round 2 ran QQ补切 FIRST -> all 4 unique accounts ran!
        self.assertEqual(len(executed_df), 4)
        self.assertEqual(len(set(executed_df)), 4)
        self.assertIn("三角洲成功 4/4 轮", "\n".join(logs))

    def test_two_consecutive_qq_switch_failures_abort_and_list_missed_accounts(self):
        # Round 1 DF succeeds & switches (discovers all 4 accounts in roster); Round 2 switch fails twice in a row.
        flow, logs, executed_df, _ = self._simulate_4_account_flow(fail_qq_switch_on_calls={2, 3})
        with patch("time.sleep"):
            with self.assertRaises(sr.ScriptFormatError):
                flow.run_full_automation()

        # Account 2 ran once in Round 2 before switch broke; Round 3补切 failed -> aborted cleanly without re-running Account 2!
        self.assertEqual(len(executed_df), 2)
        self.assertEqual(len(set(executed_df)), 2)
        joined = "\n".join(logs)
        self.assertIn("未执行(漏掉)账号(2):", joined)

    def test_stop_request_stops_before_first_round(self):
        flow = self.workflow()
        flow.should_stop = lambda: True
        flow.run_delta_force_production_smart = Mock()
        with self.assertRaises(sr.ScriptCancelled):
            flow.run_full_automation()
        flow.run_delta_force_production_smart.assert_not_called()

    def test_full_dry_run_has_no_device_calls(self):
        flow = self.workflow()
        flow.run_full_automation(dry_run=True)
        flow.client.assert_not_called()
        self.assertEqual(flow.client.method_calls, [])

    def test_notice_confirm_point_checks_fill_ratio_and_screen_guards(self):
        from PIL import Image, ImageDraw
        with tempfile.TemporaryDirectory() as root:
            p_solid = Path(root) / "solid_notice.png"
            im = Image.new("RGB", (2400, 1080), (20, 25, 30))
            draw = ImageDraw.Draw(im)
            draw.rectangle((1000, 700, 1400, 780), fill=(40, 180, 90))
            im.save(p_solid)
            self.assertIsNotNone(sr._notice_confirm_point(p_solid))
            self.assertEqual(sr._blocking_overlay_action(p_solid)[0], "notice")

            p_hollow = Path(root) / "hollow_button.png"
            im2 = Image.new("RGB", (2400, 1080), (20, 25, 30))
            draw2 = ImageDraw.Draw(im2)
            draw2.rectangle((1000, 820, 1400, 900), outline=(40, 180, 90), width=4)
            im2.save(p_hollow)
            self.assertIsNone(sr._notice_confirm_point(p_hollow))

            with patch.object(sr, "delta_force_station_detail_score", return_value=0.16):
                self.assertEqual(sr._blocking_overlay_action(p_solid), (None, None))

    def test_reward_screen_score_returns_none_on_detail_or_popup(self):
        with patch.object(sr, "delta_force_station_detail_score", return_value=0.16), \
             patch.object(sr, "delta_force_special_office_score", return_value=None), \
             patch.object(sr, "delta_force_login_page_point", return_value=None), \
             patch.object(sr, "delta_force_main_lobby_point", return_value=None), \
             patch.object(sr, "_looks_like_replenish_modal", return_value=False), \
             patch.object(sr, "_delta_force_start_popup_close_point", return_value=None):
            self.assertIsNone(sr.delta_force_reward_screen_score("dummy.png"))
            self.assertIsNone(wf.delta_force_reward_screen_score("dummy.png"))

        with patch.object(sr, "delta_force_station_detail_score", return_value=None), \
             patch.object(sr, "delta_force_special_office_score", return_value=None), \
             patch.object(sr, "delta_force_login_page_point", return_value=None), \
             patch.object(sr, "delta_force_main_lobby_point", return_value=None), \
             patch.object(sr, "_looks_like_replenish_modal", return_value=False), \
             patch.object(sr, "_delta_force_start_popup_close_point", return_value=(2160, 80, 0.31)):
            self.assertIsNone(sr.delta_force_reward_screen_score("dummy.png"))

    def test_station_smart_handles_price_change_modal_and_bounds_reward_depth(self):
        flow = self.workflow()
        flow.delta_force_state_label = lambda s: s
        station = {"key": "workbench", "label": "工作台", "slot_xp": 0.38, "slot_yp": 0.4}
        with tempfile.TemporaryDirectory() as root, \
             patch.object(wf, "PROJECT_ROOT", Path(root)), \
             patch.object(wf, "delta_force_special_office_score", return_value=None), \
             patch.object(wf, "delta_force_station_detail_score", side_effect=[0.15, 0.16, None, 0.16]):
            flow.inspect_delta_force_station = Mock(side_effect=["empty", "busy"])
            flow.delta_force_detail_needs_replenish = Mock(side_effect=[True, False])
            flow.delta_force_replenish_list_score = Mock(side_effect=[0.307, 0.328])
            flow.build_delta_force_station_open_steps = Mock(return_value=[])
            flow.build_delta_force_replenish_open_steps = Mock(return_value=[])
            flow.build_delta_force_replenish_confirm_steps = Mock(return_value=[{"action": "tap"}])
            flow.build_delta_force_produce_steps = Mock(return_value=[{"action": "produce"}])
            runner = Mock()
            state = flow.run_delta_force_station_smart(runner, station, 2, "gui")
        self.assertEqual(state, "busy")
        self.assertEqual(flow.build_delta_force_replenish_confirm_steps.call_count, 2)
        flow.build_delta_force_produce_steps.assert_called_once()

        # Verify reward recursion depth never loops infinitely
        with tempfile.TemporaryDirectory() as root, \
             patch.object(wf, "PROJECT_ROOT", Path(root)), \
             patch.object(wf, "delta_force_special_office_score", return_value=None), \
             patch.object(wf, "delta_force_station_detail_score", return_value=None), \
             patch.object(wf, "delta_force_reward_screen_score", return_value=0.12):
            flow2 = self.workflow()
            flow2.delta_force_state_label = lambda s: s
            flow2.inspect_delta_force_station = Mock(return_value="empty")
            flow2.build_delta_force_station_open_steps = Mock(return_value=[])
            runner2 = Mock()
            flow2.run_delta_force_station_smart(runner2, station, 2, "gui")
        self.assertLessEqual(flow2.inspect_delta_force_station.call_count, 4)

    def test_agreement_checkbox_detector_skips_checked_and_taps_unchecked(self):
        from PIL import Image, ImageDraw
        with tempfile.TemporaryDirectory() as root:
            runner = self.runner(root)
            checked_img = Path(root) / "checked.png"
            im1 = Image.new("RGB", (2400, 1080), (15, 20, 25))
            d1 = ImageDraw.Draw(im1)
            d1.line((726, 924, 732, 932), fill=(245, 245, 245), width=3)
            d1.line((732, 932, 742, 916), fill=(245, 245, 245), width=3)
            im1.save(checked_img)

            unchecked_img = Path(root) / "unchecked.png"
            Image.new("RGB", (2400, 1080), (15, 20, 25)).save(unchecked_img)

            with patch.object(sr, "delta_force_login_page_point", return_value=(1390, 850)):
                self.assertTrue(sr._delta_force_agreement_checked(checked_img))
                sr._ensure_login_agreement_checked(runner, checked_img, {"login_agreement_tap": {"x": 734, "y": 924}})
                runner.client.tap.assert_not_called()

                self.assertFalse(sr._delta_force_agreement_checked(unchecked_img))
                sr._ensure_login_agreement_checked(runner, unchecked_img, {"login_agreement_tap": {"x": 734, "y": 924}})
                runner.client.tap.assert_called_once_with(734, 924)

    def test_extract_qq_account_state_handles_5_accounts_bottom_and_middle_current(self):
        bottom_xml = "\n".join([
            "<hierarchy rotation='0'>",
            "<node text='账号与安全' bounds='[0,80][1080,180]' clickable='false'/>",
            "<node text='账号管理' bounds='[40,220][400,280]' clickable='false'/>",
            "<node clickable='true' bounds='[40,300][1040,440]'><node text='测试乙' bounds='[200,320][500,370]'/><node text='1000000003' bounds='[200,375][500,420]'/></node>",
            "<node clickable='true' bounds='[40,460][1040,600]'><node text='小号三' bounds='[200,480][500,530]'/><node text='1000000001' bounds='[200,535][500,580]'/></node>",
            "<node clickable='true' bounds='[40,620][1040,760]'><node text='测试丙' bounds='[200,640][500,690]'/><node text='1000000004' bounds='[200,695][500,740]'/></node>",
            "<node clickable='true' bounds='[40,780][1040,920]'><node text='测试甲' bounds='[200,800][500,850]'/><node text='1000000002' bounds='[200,855][500,900]'/></node>",
            "<node clickable='false' bounds='[40,940][1040,1080]'><node text='测试甲' bounds='[200,960][500,1010]'/><node text='1000000005' bounds='[200,1015][500,1060]'/></node>",
            "<node text='添加或注册账号' bounds='[40,1100][1040,1200]' clickable='true'/>",
            "</hierarchy>",
        ])
        state = sr._extract_qq_account_state(bottom_xml)
        self.assertEqual(state["current"]["qq_id"], "1000000005")
        self.assertEqual(state["current"]["label"], "测试甲(1000000005)")
        self.assertEqual(len(state["switchable"]), 4)
        self.assertEqual(len({a["key"] for a in state["roster"]}), 5)

        middle_xml = "\n".join([
            "<hierarchy rotation='0'>",
            "<node text='账号与安全' bounds='[0,80][1080,180]' clickable='false'/>",
            "<node text='账号管理' bounds='[40,220][400,280]' clickable='false'/>",
            "<node clickable='true' bounds='[40,300][1040,440]'><node text='测试乙' bounds='[200,320][500,370]'/><node text='1000000003' bounds='[200,375][500,420]'/></node>",
            "<node clickable='false' bounds='[40,460][1040,600]'><node text='小号三' bounds='[200,480][500,530]'/><node text='1000000001' bounds='[200,535][500,580]'/></node>",
            "<node clickable='true' bounds='[40,620][1040,760]'><node text='测试丙' bounds='[200,640][500,690]'/><node text='1000000004' bounds='[200,695][500,740]'/></node>",
            "<node text='添加或注册账号' bounds='[40,800][1040,900]' clickable='true'/>",
            "</hierarchy>",
        ])
        state2 = sr._extract_qq_account_state(middle_xml)
        self.assertEqual(state2["current"]["qq_id"], "1000000001")
        self.assertEqual(len(state2["switchable"]), 2)

    def test_adb_screenshot_retries_once_on_bad_png_or_transient_error(self):
        from adb_automation.adb import AdbClient
        with tempfile.TemporaryDirectory() as root:
            client = AdbClient(adb_path="adb")
            out = Path(root) / "shot.png"
            good_png = b"\x89PNG\r\n\x1a\n" + b"\x00" * 32
            screencap_attempts = [0]
            pkill_calls = [0]

            def fake_run(*args, **_kwargs):
                if args[:2] == ("exec-out", "screencap"):
                    screencap_attempts[0] += 1
                    if screencap_attempts[0] == 1:
                        return Mock(stdout=b"not-a-png")
                    return Mock(stdout=good_png)
                if "pkill" in args:
                    pkill_calls[0] += 1
                return Mock(stdout="")

            with patch.object(client, "shell", return_value="mWakefulness=Awake"), \
                 patch.object(client, "is_keyguard_locked", return_value=False), \
                 patch.object(client, "run", side_effect=fake_run), \
                 patch("time.sleep"):
                res_path = client.screenshot(out)
            self.assertEqual(res_path.read_bytes(), good_png)
            self.assertEqual(screencap_attempts[0], 2)
            self.assertEqual(pkill_calls[0], 1)

    def test_tap_delta_force_start_game_waits_spinner_and_relogins_on_bounce(self):
        from PIL import Image, ImageDraw
        recover_cfg = {
            "login_tap": {"x": 1390, "y": 850},
            "auth1_tap": {"x": 426, "y": 750},
            "auth2_tap": {"x": 426, "y": 724},
            "qq_wait": 15.0,
            "auth_gap": 1.0,
            "auth1_wait": 4.0,
            "return_timeout": 30.0,
        }
        step = {
            "action": "tap_delta_force_start_game",
            "x": 293,
            "y": 913,
            "ready_timeout": 20.0,
            "recover_login": recover_cfg,
            "note": "点击开始游戏",
        }
        with tempfile.TemporaryDirectory() as root:
            runner = self.runner(root)
            runner.client.screenshot = Mock()
            with patch.object(sr, "_blocking_overlay_action", return_value=(None, None)), \
                 patch.object(sr, "delta_force_main_lobby_point", return_value=None), \
                 patch.object(sr, "delta_force_special_office_score", return_value=None), \
                 patch.object(sr, "_delta_force_start_popup_close_point", return_value=None), \
                 patch.object(sr, "_looks_like_fenghuo_start_screen", side_effect=[False, False, True]), \
                 patch.object(sr, "delta_force_login_page_point", side_effect=[None, (1392, 829)]), \
                 patch.object(sr, "_ensure_login_agreement_checked"), \
                 patch.object(sr, "_recover_delta_login", return_value=True) as mock_recover, \
                 patch.object(sr, "_wait_for_package_poll", return_value=True) as mock_wait:
                runner.run_step("tap_delta_force_start_game", step)
            mock_recover.assert_called_once_with(runner, recover_cfg)
            mock_wait.assert_called_once()
            runner.client.tap.assert_called_once_with(293, 913)

            runner.client.tap.reset_mock()
            with patch.object(sr, "_blocking_overlay_action", return_value=(None, None)), \
                 patch.object(sr, "delta_force_main_lobby_point", return_value=None), \
                 patch.object(sr, "delta_force_special_office_score", return_value=None), \
                 patch.object(sr, "_delta_force_start_popup_close_point", return_value=None), \
                 patch.object(sr, "_looks_like_fenghuo_start_screen", return_value=False), \
                 patch.object(sr, "delta_force_login_page_point", return_value=(1392, 829)), \
                 patch.object(sr, "_ensure_login_agreement_checked"), \
                 patch.object(sr, "_recover_delta_login", return_value=True), \
                 patch.object(sr, "_wait_for_package_poll", return_value=True):
                with self.assertRaises(sr.StepVerificationError):
                    runner.run_step("tap_delta_force_start_game", step)

            green_img = Path(root) / "fenghuo.png"
            im = Image.new("RGB", (240, 108), (20, 25, 30))
            ImageDraw.Draw(im).rectangle([int(240 * 0.07), int(108 * 0.85), int(240 * 0.32), int(108 * 0.94)], fill=(20, 235, 130))
            im.save(green_img)
            self.assertTrue(sr._looks_like_fenghuo_start_screen(green_img))

            dark_img = Path(root) / "dark.png"
            Image.new("RGB", (240, 108), (35, 40, 45)).save(dark_img)
            self.assertFalse(sr._looks_like_fenghuo_start_screen(dark_img))

    def test_other_mode_detector_recognizes_quanmian_and_rejects_lobby_green_button(self):
        from PIL import Image, ImageDraw
        with tempfile.TemporaryDirectory() as root:
            quanmian_img = Path(root) / "quanmian.png"
            im = Image.new("RGB", (240, 108), (20, 25, 30))
            ImageDraw.Draw(im).rectangle([int(240 * 0.34), int(108 * 0.85), int(240 * 0.59), int(108 * 0.94)], fill=(20, 235, 130))
            im.save(quanmian_img)
            with patch.object(sr, "delta_force_main_lobby_point", return_value=None), \
                 patch.object(sr, "delta_force_special_office_score", return_value=None), \
                 patch.object(sr, "delta_force_station_detail_score", return_value=None), \
                 patch.object(sr, "delta_force_login_page_point", return_value=None):
                self.assertTrue(sr._looks_like_other_mode_start_screen(quanmian_img))
                self.assertFalse(sr._looks_like_fenghuo_start_screen(quanmian_img))
                self.assertTrue(sr._looks_like_mode_select_screen(quanmian_img))

            # 大厅右下角「开始行动」绿按钮落在 0.78..0.95 x 0.85..0.94，但没有第4张卡顶边绿框，且在大厅也会被直接排除
            lobby_like_img = Path(root) / "lobby_green.png"
            im2 = Image.new("RGB", (240, 108), (20, 25, 30))
            ImageDraw.Draw(im2).rectangle([int(240 * 0.78), int(108 * 0.85), int(240 * 0.95), int(108 * 0.94)], fill=(20, 235, 130))
            im2.save(lobby_like_img)
            with patch.object(sr, "delta_force_main_lobby_point", return_value=None), \
                 patch.object(sr, "delta_force_special_office_score", return_value=None), \
                 patch.object(sr, "delta_force_station_detail_score", return_value=None), \
                 patch.object(sr, "delta_force_login_page_point", return_value=None):
                self.assertFalse(sr._looks_like_other_mode_start_screen(lobby_like_img))

            with patch.object(sr, "delta_force_main_lobby_point", return_value=(1200, 900)):
                self.assertFalse(sr._looks_like_other_mode_start_screen(quanmian_img))

    def test_tap_delta_force_start_game_switches_from_other_mode_and_taps_twice(self):
        step = {
            "action": "tap_delta_force_start_game",
            "x": 293,
            "y": 913,
            "ready_timeout": 20.0,
            "note": "点击开始游戏",
        }
        with tempfile.TemporaryDirectory() as root:
            runner = self.runner(root)
            runner.client.screenshot = Mock()
            with patch.object(sr, "_blocking_overlay_action", return_value=(None, None)), \
                 patch.object(sr, "_looks_like_fenghuo_start_screen", side_effect=[False, True]), \
                 patch.object(sr, "_looks_like_other_mode_start_screen", side_effect=[True, False]), \
                 patch.object(sr, "delta_force_main_lobby_point", return_value=None), \
                 patch.object(sr, "delta_force_special_office_score", return_value=None), \
                 patch.object(sr, "_delta_force_start_popup_close_point", return_value=None), \
                 patch.object(sr, "delta_force_login_page_point", return_value=None):
                runner.run_step("tap_delta_force_start_game", step)
            self.assertEqual(runner.client.tap.call_args_list, [((293, 913),), ((293, 913),)])

    def test_tap_login_qq_logs_out_when_game_skips_to_mode_select_screen(self):
        with tempfile.TemporaryDirectory() as root:
            runner = self.runner(root)
            runner.client.screenshot = Mock()
            runner.sleep_interruptible = Mock()
            with patch.object(sr, "_blocking_overlay_action", return_value=(None, None)), \
                 patch.object(sr, "delta_force_login_page_point", side_effect=[None, None, (1392, 829)]), \
                 patch.object(sr, "delta_force_main_lobby_point", return_value=None), \
                 patch.object(sr, "delta_force_special_office_score", return_value=None), \
                 patch.object(sr, "_delta_force_start_popup_close_point", return_value=None), \
                 patch.object(sr, "_looks_like_mode_select_screen", return_value=True), \
                 patch.object(sr, "_logout_from_active_game", return_value=True) as mock_logout, \
                 patch.object(sr, "_ensure_login_agreement_checked"):
                runner.run_step("tap_login_qq", {"x": 1390, "y": 850, "ready_timeout": 15.0})
            mock_logout.assert_called_once()
            runner.client.tap.assert_called_once_with(1390, 850)

    def test_tap_login_qq_skips_logout_when_transient_cg_resolves_to_login_page(self):
        with tempfile.TemporaryDirectory() as root:
            runner = self.runner(root)
            runner.client.screenshot = Mock()
            runner.sleep_interruptible = Mock()
            with patch.object(sr, "_blocking_overlay_action", return_value=(None, None)), \
                 patch.object(sr, "delta_force_login_page_point", side_effect=[None, (1392, 829)]), \
                 patch.object(sr, "delta_force_main_lobby_point", return_value=None), \
                 patch.object(sr, "delta_force_special_office_score", return_value=None), \
                 patch.object(sr, "_delta_force_start_popup_close_point", return_value=None), \
                 patch.object(sr, "_looks_like_mode_select_screen", return_value=True), \
                 patch.object(sr, "_logout_from_active_game", return_value=True) as mock_logout, \
                 patch.object(sr, "_ensure_login_agreement_checked") as mock_agree:
                runner.run_step("tap_login_qq", {"x": 1390, "y": 850, "ready_timeout": 15.0})
            mock_logout.assert_not_called()
            mock_agree.assert_called_once()
            runner.client.tap.assert_called_once_with(1390, 850)

    def test_logout_from_mode_select_uses_gear_icon_coordinates(self):
        from PIL import Image
        with tempfile.TemporaryDirectory() as root:
            runner = self.runner(root)
            def fake_shot(out_path):
                Image.new("RGB", (2400, 1080), (20, 25, 30)).save(out_path)
            runner.client.screenshot = Mock(side_effect=fake_shot)
            profile = {
                "settings_tap": {"x": 2260, "y": 50},
                "logout_tap": {"x": 2136, "y": 994},
                "logout_confirm_tap": {"x": 1488, "y": 778},
            }
            with patch.object(sr, "delta_force_login_page_point", side_effect=[None, None, (1392, 829)]), \
                 patch.object(sr, "_blocking_overlay_action", return_value=(None, None)), \
                 patch.object(sr, "_delta_force_start_popup_close_point", return_value=None), \
                 patch.object(sr, "_looks_like_replenish_modal", return_value=False), \
                 patch.object(sr, "delta_force_station_detail_score", return_value=None), \
                 patch.object(sr, "delta_force_special_office_score", return_value=None), \
                 patch.object(sr, "_looks_like_mode_select_screen", return_value=True), \
                 patch.object(sr, "_ensure_login_agreement_checked"):
                ok = sr._logout_from_active_game(runner, profile)
            self.assertTrue(ok)
            self.assertEqual(runner.client.tap.call_args_list[0], ((2123, 76),))
            self.assertEqual(runner.client.tap.call_args_list[1], ((2136, 994),))
            self.assertEqual(runner.client.tap.call_args_list[2], ((1488, 778),))

    def test_verify_special_office_recovers_from_mode_select_without_tapping_gear(self):
        from PIL import Image
        with tempfile.TemporaryDirectory() as root:
            runner = self.runner(root)
            def fake_shot(out_path):
                Image.new("RGB", (2400, 1080), (20, 25, 30)).save(out_path)
            runner.client.screenshot = Mock(side_effect=fake_shot)
            with patch.object(sr, "delta_force_login_page_point", return_value=None), \
                 patch.object(sr, "delta_force_special_office_score", side_effect=[None, None, 0.16]), \
                 patch.object(sr, "_blocking_overlay_action", return_value=(None, None)), \
                 patch.object(sr, "_delta_force_start_popup_close_point", return_value=None), \
                 patch.object(sr, "_looks_like_mode_select_screen", return_value=True), \
                 patch.object(sr, "_looks_like_other_mode_start_screen", return_value=True):
                runner._verify_delta_force_special_office({"screenshot_path": "captures/so_check.png"})
            taps = [c[0] for c in runner.client.tap.call_args_list]
            self.assertNotIn((2160, 80), taps)
            self.assertEqual(taps[:2], [(293, 913), (293, 913)])
            self.assertEqual(taps[-1], (1020, 1032))

    def test_station_detail_score_rejects_high_brightness_cg_and_login_page(self):
        repo_root = Path(__file__).resolve().parent.parent
        cg_capture = repo_root / "captures" / "delta_force_login_ready.png"
        if cg_capture.exists():
            self.assertIsNone(sr.delta_force_station_detail_score(str(cg_capture)))
        with tempfile.TemporaryDirectory() as root:
            bright_png = Path(root) / "bright_cg.png"
            from PIL import Image
            Image.new("RGB", (2400, 1080), (205, 195, 170)).save(bright_png)
            self.assertIsNone(sr.delta_force_station_detail_score(str(bright_png)))
            dark_png = Path(root) / "dark_with_login.png"
            Image.new("RGB", (2400, 1080), (20, 24, 30)).save(dark_png)
            with patch.object(sr, "delta_force_login_page_point", return_value=(1390, 850)):
                self.assertIsNone(sr.delta_force_station_detail_score(str(dark_png)))

if __name__ == "__main__":
    unittest.main()
