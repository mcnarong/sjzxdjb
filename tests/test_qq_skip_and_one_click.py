"""离线回归。仅使用虚构账号，唯一外部输入是可选的只读截图。"""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, call, patch

from adb_automation import qq_account_skip as qs, scheduler, script_runner as sr, workflows as wf

SHOT = Path(r"D:\三角洲助手\captures\step_checks\20261225_141734\step_008_before_tap_qq_authorize.png")
OFFLINE = '<hierarchy><node text="下线通知"/><node text="确定" bounds="[300,850][780,950]"/></hierarchy>'
AGREE = '<hierarchy><node text="同意" bounds="[120,710][960,810]"/></hierarchy>'
HOME = '<hierarchy><node text="账户及设置" bounds="[10,40][90,120]"/><node text="消息" bounds="[0,2100][220,2350]"/></hierarchy>'
PANEL = '<hierarchy><node text="切换账号"/><node text="设置"/><node text="钱包"/></hierarchy>'
POPUP = '<hierarchy><node text="隐私政策"/><node text="同意并继续" bounds="[300,1300][780,1400]"/></hierarchy>'
BLOCK = '<hierarchy><node text="安全验证"/><node text="一键登录" bounds="[0,0][0,0]"/></hierarchy>'
ACCOUNTS = [("测试号A", "100001"), ("同名号", "100002"), ("同名号", "100003")]


def page(name="测试号A", checked=False, floating=False):
    box = "[0,0][0,0]" if floating else "[110,1500][150,1540]"
    return f'''<hierarchy rotation="{int(floating)}">
      <node text="{name}" resource-id="com.tencent.mobileqq:id/k9t" bounds="[430,780][650,860]"/>
      <node text="切换账号" clickable="true" bounds="[440,900][640,980]"/>
      <node text="一键登录" clickable="true" bounds="[100,1100][980,1260]"/>
      <node class="android.widget.CheckBox" content-desc="同意协议" checkable="true"
            checked="{str(checked).lower()}" bounds="{box}"/>
    </hierarchy>'''


def rows(accounts=ACCOUNTS, picker=False):
    title = "选择需要登录的账号" if picker else "账号管理"
    lines = [f'<hierarchy><node text="{title}" bounds="[100,300][900,400]"/>']
    for i, (name, number) in enumerate(accounts):
        y = 500 + i * 180
        lines.append(f'''<node clickable="true" selected="{str(i == 0 and not picker).lower()}" bounds="[40,{y}][1040,{y+140}]">
            <node text="{name}" bounds="[200,{y+10}][520,{y+70}]"/>
            <node text="{number}" bounds="[200,{y+75}][500,{y+130}]"/></node>''')
    return ''.join(lines) + '</hierarchy>'


class OfflineTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.cache = self.root / 'accounts.json'
        self.enterContext(patch.object(qs, 'KNOWN_QQ_ACCOUNTS_PATH', self.cache))
        self.enterContext(patch.object(sr, '_foreground_package_ex', return_value=('com.tencent.mobileqq', '')))
        self.enterContext(patch('time.sleep'))
        self.runner = sr.ScriptRunner(Mock(), base_dir=self.root, log=Mock())
        self.runner.sleep_interruptible = Mock()
        self.runner._dump_ui_xml = Mock()
        self.runner.client.display_size.return_value = (1080, 2400)
        self.tap = self.runner.client.tap

    def authorize(self, *pages):
        self.runner._dump_ui_xml.side_effect = pages
        return sr._perform_qq_authorize_tap(self.runner, 430, 750, '授权')

    def test_cache_merge_and_corruption(self):
        self.assertEqual(qs.load_known_qq_accounts(), [])
        first = qs.save_known_qq_accounts([{'key': '100001'}, {'qq_id': '100001', 'nickname': '测试号A', 'index': 1}])
        self.assertEqual(first, [dict(qq_id='100001', nickname='测试号A', key='100001', label='测试号A(100001)')])
        second = qs.save_known_qq_accounts([{'qq_id': '100001'}, {'key': '100002'}, None])
        self.assertEqual(second[0], first[0])
        self.assertEqual(qs.load_known_qq_accounts(), second)
        self.assertEqual(len(second), 2)
        self.cache.write_text('{', encoding='utf-8')
        self.assertEqual(qs.load_known_qq_accounts(), [])
        self.assertEqual(qs.save_known_qq_accounts(first, self.root), first)

    def test_skip_precise_and_shared_nicknames(self):
        roster = sr._extract_qq_account_state(rows())['roster']
        self.assertEqual(qs.normalize_skip_accounts(' 100002，100003;100002；\n测试号A, '), ['100002','100003','测试号A'])
        self.assertTrue(qs.account_matches_skip(roster[1], ['同名号(100002)']))
        self.assertFalse(qs.account_matches_skip(roster[2], ['100002']))
        self.assertFalse(qs.nickname_matches_skip_unambiguously('同名号', ['100002'], roster))
        self.assertTrue(qs.nickname_matches_skip_unambiguously('同名号', ['100002','100003'], roster))
        self.assertTrue(qs.nickname_matches_skip_unambiguously('同名号', ['同名号'], []))
        self.assertFalse(qs.nickname_matches_skip_unambiguously('未知', ['100002'], roster))
        self.assertEqual(qs.format_skip_summary([], roster), '无')
        self.assertEqual(qs.format_skip_summary(['100002'], roster), '同名号(100002)')

    def test_options_and_schedule_roundtrip(self):
        opts = wf.WorkflowOptions('test_profile', False, full_flow_rounds=3, qq_skip_accounts='100001,100002,100001')
        self.assertEqual(opts.qq_profile_key, 'test_profile')
        self.assertFalse(opts.qq_screenshots)
        opts.qq_profile_key = wf.WorkflowOptions().qq_profile_key
        cfg = scheduler.normalize_schedule_config({'workflow': opts.to_config()})
        path = self.root / 'schedule.json'
        scheduler.save_schedule_config(cfg, path)
        result = scheduler.load_schedule_config(path)['workflow']
        self.assertEqual(wf.WorkflowOptions.from_config(result).to_config()['qq_skip_accounts'], ['100001','100002'])
        self.assertEqual(wf.WorkflowOptions().qq_skip_accounts, [])

    def test_scheduler_passes_skip_to_full_workflow(self):
        scheduled = scheduler.AutomationScheduler({'target': 'full_flow', 'workflow': {'qq_skip_accounts': '100003，100002'}}, log=Mock())
        with patch.object(scheduler, 'AdbClient'), patch.object(scheduler, 'AutomationWorkflow') as workflow:
            scheduler._ORIGINAL_SCHEDULER_EXECUTE_TASK(scheduled)
        self.assertEqual(workflow.call_args.kwargs['options'].qq_skip_accounts, ['100003', '100002'])
        workflow.return_value.run_full_automation.assert_called_once()

    def test_full_screen_login_and_side_panel(self):
        info = sr._parse_qq_one_click_page(page())
        self.assertEqual(info['nickname'], '测试号A')
        self.assertFalse(info['is_freeform_scaled'])
        self.assertFalse(info['checkbox_checked'])
        self.assertEqual(sr._parse_qq_one_click_page(page().replace('id/k9t', 'id/unknown'))['nickname'], '测试号A')
        self.runner._dump_ui_xml.side_effect = [OFFLINE, page(), page(checked=True), POPUP, HOME, HOME, PANEL]
        self.runner._open_qq_side_panel({'avatar_tap': {'x': 50, 'y': 80}})
        self.assertEqual(self.tap.call_args_list, [call(540,900), call(130,1520), call(540,1180), call(540,1350), call(50,80)])

    def test_side_panel_failure_recovers_after_late_login_page(self):
        self.runner._dump_ui_xml.side_effect = [HOME, HOME, OFFLINE, OFFLINE, page(checked=True), HOME, HOME, PANEL]
        self.runner._open_qq_side_panel({'max_attempts': 1, 'avatar_tap': {'x': 50, 'y': 80}})
        self.assertEqual(self.tap.call_args_list, [call(50,80), call(540,900), call(540,1180), call(50,80)])

    def test_checkbox_retry_once(self):
        self.assertTrue(self.authorize(page(), page(), AGREE))
        self.assertEqual(self.tap.call_args_list, [call(130,1520)] * 2 + [call(540,1180), call(540,760)])

    def test_offline_to_authorization(self):
        self.assertTrue(self.authorize(OFFLINE, page(), page(checked=True), AGREE))
        self.assertEqual(self.tap.call_args_list, [call(540,900), call(130,1520), call(540,1180), call(540,760)])

    def test_offline_and_one_click_attempts_bounded(self):
        with self.assertRaisesRegex(sr.StepVerificationError, '下线通知'):
            self.authorize(OFFLINE, OFFLINE)
        self.tap.assert_called_once_with(540,900)
        self.tap.reset_mock()
        with self.assertRaisesRegex(sr.StepVerificationError, '一键登录'):
            self.authorize(page(checked=True), page(checked=True))
        self.tap.assert_called_once_with(540,1180)

    def test_hard_auth_blocks_even_if_login_visible(self):
        for marker in sr._QQ_HARD_AUTH_BLOCK_MARKERS:
            xml = BLOCK.replace('安全验证', marker)
            self.assertIsNone(sr._parse_qq_one_click_page(xml))
            with self.assertRaises(sr.StepVerificationError):
                self.authorize(xml)
        self.tap.assert_not_called()

    def test_scaled_detection_and_no_blind_tap(self):
        for xml in [page(floating=True), page().replace('[100,1100][980,1260]', '[20,800][4000,810]'),
                    page().replace('[110,1500][150,1540]', '[0,0][0,0]')]:
            self.assertTrue(sr._parse_qq_one_click_page(xml)['is_freeform_scaled'])
            with self.assertRaises(sr.StepVerificationError):
                self.authorize(xml)
        self.tap.assert_not_called()

    @unittest.skipUnless(SHOT.is_file(), '未安装本机只读回放截图')
    def test_real_capture_floating_login(self):
        targets = sr._detect_floating_one_click_targets(SHOT)
        self.assertFalse(targets['checkbox_checked'])
        for key, xy in [('login_point',(425,632)), ('checkbox_point',(287,709)), ('switch_point',(425,543))]:
            for actual, expected in zip(targets[key], xy):
                self.assertAlmostEqual(actual, expected, delta=15)
        self.runner.client.screenshot.side_effect = lambda dest: dest.write_bytes(SHOT.read_bytes())
        self.assertTrue(self.authorize(OFFLINE, page(floating=True), AGREE))
        self.assertEqual(self.tap.call_args_list, [call(540,900),call(*targets['checkbox_point']),call(*targets['login_point']),call(540,760)])

    def test_skip_game_auth_then_switch_on_full_page(self):
        self.runner._qq_skip_keys = {'100001'}
        self.runner._qq_exclude_keys = {'100002'}
        self.runner._qq_known_accounts = sr._extract_qq_account_state(rows())['roster']
        with self.assertRaisesRegex(sr.StepVerificationError, '已在跳过名单'):
            self.authorize(page())
        self.tap.assert_not_called()
        self.runner._open_qq_account_security_from_messages = Mock()
        self.runner._dump_ui_xml.side_effect = [page(), rows(picker=True), page('同名号', True), HOME, rows(ACCOUNTS[::-1])]
        result = self.runner._qq_account_state({})
        self.assertEqual(result['current']['qq_id'], '100003')
        self.assertEqual(self.tap.call_args_list, [call(540,940),call(540,930),call(540,1180)])
        self.runner._open_qq_account_security_from_messages.assert_called_once()
        self.assertEqual(len(qs.load_known_qq_accounts()), 3)

    def test_picker_all_skipped_never_taps_a_row(self):
        self.runner._dump_ui_xml.return_value = rows(picker=True)
        result = sr._switch_account_on_one_click_page(self.runner, sr._parse_qq_one_click_page(page()),
            skip_keys=['100001','同名号'], exclude_keys=[], known_accounts=[])
        self.assertIsNone(result)
        self.tap.assert_called_once_with(540,940)

    def test_picker_fallback_excludes_skipped_even_if_all_attempted(self):
        self.runner._dump_ui_xml.side_effect = [rows(picker=True), page('同名号', True)]
        result = sr._switch_account_on_one_click_page(self.runner, sr._parse_qq_one_click_page(page()),
            skip_keys=['100001','100002'], exclude_keys=['100003'], known_accounts=[])
        self.assertEqual(result['key'], '100003')
        self.assertEqual(self.tap.call_args_list, [call(540,940), call(540,930), call(540,1180)])

    def test_hard_auth_returns_to_picker_only_after_back(self):
        self.runner._dump_ui_xml.side_effect = [BLOCK, page(), rows(picker=True), page('同名号',True), HOME]
        self.assertTrue(sr._recover_qq_one_click(self.runner, page(checked=True), {}))
        self.runner.client.keyevent.assert_called_once_with('BACK')
        self.assertEqual(self.tap.call_args_list, [call(540,1180),call(540,940),call(540,750),call(540,1180)])

    def test_read_only_refresh_cannot_login(self):
        self.runner._qq_read_only = True
        self.runner._dump_ui_xml.return_value = page()
        with self.assertRaises(sr.StepVerificationError):
            self.runner._open_qq_side_panel({})
        self.tap.assert_not_called()
        self.assertFalse(self.cache.exists())

    def test_index_fallback_never_selects_skipped(self):
        self.runner._dump_ui_xml.return_value = rows()
        self.runner._qq_skip_keys = {'100002'}
        step = {'total_accounts': 3, 'exclude_keys': ['100003'], 'target_key': '100002'}
        self.assertEqual(self.runner._qq_last_account_point(step), (540,930,2))
        with self.assertRaisesRegex(sr.StepVerificationError, '无可切换账号'):
            self.runner._qq_last_account_point(dict(step, skip_keys=['100003']))
        self.tap.assert_not_called()

    def test_login_recovery_does_not_switch_twice(self):
        self.runner._qq_skip_keys = {'100001'}
        self.runner._qq_known_accounts = sr._extract_qq_account_state(rows())['roster']
        self.runner._open_qq_account_security_from_messages = Mock()
        accounts = [ACCOUNTS[1], ACCOUNTS[0], ACCOUNTS[2]]
        self.runner._dump_ui_xml.side_effect = [page(), rows(picker=True), page('同名号', True), HOME, rows(accounts)]
        self.runner.run_step('tap_qq_account_last', {'total_accounts': 3})
        self.assertEqual(self.runner.last_qq_account_state['selected_target']['key'], '100002')
        self.assertEqual(self.tap.call_args_list, [call(540,940), call(540,750), call(540,1180)])

    def test_one_current_account_without_clickable_rows(self):
        xml = rows(ACCOUNTS[:1]).replace('clickable="true"', 'clickable="false"').replace(
            '</hierarchy>', '<node text="添加或注册账号" bounds="[0,750][1080,850]"/></hierarchy>')
        state = sr._extract_qq_account_state(xml)
        self.assertEqual(state['current']['qq_id'], '100001')
        self.assertEqual(state['switchable'], [])

    def test_visual_checked_circle_skips_second_check(self):
        from PIL import Image, ImageDraw
        def screenshot(dest):
            image = Image.new('RGB', (1800,900), 'white')
            draw = ImageDraw.Draw(image)
            draw.rounded_rectangle((300,400,700,480), radius=20, fill=(0,153,255))
            draw.ellipse((337,514,359,536), fill=(0,153,255))
            image.save(dest)
        self.runner.client.screenshot.side_effect = screenshot
        self.assertTrue(self.authorize(page(floating=True), AGREE))
        self.assertEqual(self.tap.call_args_list, [call(500,440), call(540,760)])

    def test_desktop_selection_and_manual_union_without_window(self):
        from adb_automation import desktop_app as desktop
        app = Mock()
        app._load_config_safely.return_value = {}
        app._profile_key.return_value = 'test_profile'
        app._read_int_var.return_value = 3
        app.station_vars = {'test': Mock()}
        app._qq_skip_vars = {number: Mock() for _, number in ACCOUNTS}
        for number, var in app._qq_skip_vars.items():
            var.get.return_value = number == '100002'
        app._qq_skip_manual.get.return_value = '100002，测试号A; 100003'
        options = desktop.DesktopApp._options(app)
        self.assertEqual(options.qq_skip_accounts, ['100002','测试号A','100003'])

    def simulate(self, skip, smart=True, configured_count=3):
        accounts = ACCOUNTS.copy()
        log, events = [], []
        flow = wf.AutomationWorkflow(Mock(), log=log.append)
        flow.current_device_info = lambda: None
        flow.options.qq_account_count = configured_count
        flow.options.full_flow_rounds = 5
        flow.options.qq_skip_accounts = skip
        flow.options.delta_force_smart_check = smart

        def make_runner():
            runner = sr.ScriptRunner(flow.client, base_dir=self.root, log=flow.log)
            runner._dump_ui_xml = lambda *_: rows(accounts)
            def run(steps):
                for step in steps:
                    if step['action'] in ('open_qq_side_panel', 'tap_qq_account_last'):
                        self.assertEqual(step['skip_keys'], sorted(skip))
                    if step['action'] == 'tap_qq_account_last':
                        point = runner._qq_last_account_point(step)
                        if point:
                            accounts.insert(0, accounts.pop(point[2]))
                            events.append(('switch', accounts[0][1]))
            runner.run_steps = run
            return runner

        def delta():
            injected = flow._runner()
            self.assertEqual(injected._qq_skip_keys, set(skip))
            self.assertEqual(len(injected._qq_known_accounts), 3)
            events.append(('game', accounts[0][1]))
        flow._runner = make_runner
        if smart:
            flow.run_delta_force_production_smart = delta
        else:
            flow.run_delta_force_production = delta
        flow.run_full_automation()
        self.assertIs(flow._runner, make_runner)
        return events, '\n'.join(log), flow.client

    def test_preflight_switches_first_and_caps_rounds(self):
        events, logs, _ = self.simulate(['100001'])
        self.assertEqual(events, [('switch','100003'),('game','100003'),('switch','100002'),('game','100002'),('switch','100003')])
        self.assertIn('三角洲成功 2/2 轮', logs)
        self.assertIn('已跳过账号(1): 测试号A(100001)', logs)
        self.assertIn('未执行(漏掉)账号(0)', logs)

    def test_preflight_does_not_trust_configured_count_one(self):
        events, _, _ = self.simulate(['100001'], configured_count=1)
        self.assertEqual(events[0], ('switch','100003'))
        self.assertNotIn(('game','100001'), events)

    def test_current_eligible_and_only_one_account_left(self):
        events, logs, client = self.simulate(['同名号'], smart=False)
        self.assertEqual(events, [('game','100001')])
        client.keyevent.assert_called_once_with('HOME')
        self.assertIn('已跳过账号(2)', logs)
        self.assertIn('含完整切号 1/1', logs)

    def test_offline_preflight_all_picker_accounts_skipped(self):
        logs = []
        flow = wf.AutomationWorkflow(self.runner.client, log=logs.append)
        flow.current_device_info = lambda: None
        flow.options.qq_skip_accounts = ['测试号A', '同名号']
        flow.run_delta_force_production_smart = Mock()
        flow._runner = Mock(return_value=self.runner)
        self.runner._dump_ui_xml.side_effect = [OFFLINE, page(), rows(picker=True)]
        self.runner.run_steps = lambda steps: self.runner._open_qq_side_panel({})
        flow.run_full_automation()
        self.tap.assert_has_calls([call(540,900),call(540,940)])
        self.assertEqual(self.tap.call_count, 2)
        self.assertIn('所有已识别账号均在跳过名单中', '\n'.join(logs))
        flow.run_delta_force_production_smart.assert_not_called()
        flow.client.keyevent.assert_called_once_with('HOME')

    def test_all_skipped_returns_home_without_game(self):
        events, logs, client = self.simulate(['测试号A','同名号'])
        self.assertEqual(events, [])
        self.assertIn('所有已识别账号均在跳过名单中，本次完整流程不执行', logs)
        self.assertIn('已跳过账号(3)', logs)
        self.assertIn('未执行(漏掉)账号(0)', logs)
        client.keyevent.assert_called_once_with('HOME')
