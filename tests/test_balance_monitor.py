"""只读回放本机已有截图，其余文件和设备均隔离。"""
import os
import subprocess
import tempfile
import tkinter as tk
import unittest
from pathlib import Path
from tkinter import ttk
from unittest.mock import Mock, call, patch

from PIL import Image, ImageDraw

from adb_automation import balance_monitor as bm, qq_account_skip as qs, scheduler, workflows as wf


CAPTURES = Path(r'D:\三角洲助手\captures')
A = dict(key='100001', qq_id='100001', nickname='测试号A', label='测试号A(100001)')
B = dict(key='100002', qq_id='100002', nickname='测试号B', label='测试号B(100002)')


class BalanceTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.cache = self.root / 'account_balances.json'
        self.enterContext(patch.object(bm, 'ACCOUNT_BALANCES_PATH', self.cache))
        self.enterContext(patch.object(qs, 'KNOWN_QQ_ACCOUNTS_PATH', self.root / 'accounts.json'))
        self.enterContext(patch.object(wf, 'PROJECT_ROOT', self.root))

    def test_parse_numeric_context(self):
        for raw, clean, amount, display in [
            ('7 ， 9 0 6 K', '7,906K', 7906000, '790.6万'),
            ('50 ， 141K', '50,141K', 50141000, '5,014.1万'),
            ('50 ， 19 9 K', '50,199K', 50199000, '5,019.9万'),
            ('12.5M', '12.5M', 12500000, '1,250万'),
            ('542,100', '542,100', 542100, '54.2万'),
            ('8 5 o O', '8500', 8500, '8,500'),
            ('I2。5m', '12.5M', 12500000, '1,250万'),
            ('l．5K', '1.5K', 1500, '1,500'), ('0', '0', 0, '0'),
        ]:
            with self.subTest(text=raw):
                self.assertEqual(bm.parse_havoc_balance_text(raw),
                                 dict(raw_text=clean, amount=amount, display=display))

    def test_invalid_amounts(self):
        for s in (None, '', 'K', 'OOIO', '-1K', '−20', '1K + 50', '1,23K', '1.2.3', '12M3', 'x12', '1.2', '1.0001K'):
            with self.subTest(text=s):
                self.assertIsNone(bm.parse_havoc_balance_text(s))

    def test_warning_threshold_and_format(self):
        for value in ('', None, 'oops', -1, '1.1', 100001, True):
            self.assertEqual(bm.normalize_balance_warn_wan(value), 100)
        for value in [0, 15, 100000]:
            self.assertEqual(bm.normalize_balance_warn_wan(' %s ' % value), value)
        self.assertEqual(bm.format_balance_wan(33205000), '3,320.5万')
        self.assertEqual(bm.format_balance_wan(10000), '1万')
        self.assertTrue(bm.is_balance_low(999999, 100))
        self.assertFalse(bm.is_balance_low(1000000, 100))
        self.assertFalse(bm.is_balance_low(0, 0))
        self.assertFalse(bm.is_balance_low(None, 100))

    def test_atomic_cache_keeps_other_accounts_and_last_good_value(self):
        self.assertEqual(bm.load_account_balances(), {})
        first = bm.parse_havoc_balance_text('850K')
        bm.save_account_balance(dict(A, key='old', bounds=[1, 2]), first, checked_at='test')
        data = bm.save_account_balance(B, bm.parse_havoc_balance_text('2M'))
        self.assertEqual(set(data), {'100001', '100002'})
        self.assertEqual(data['100001'], dict(first, checked_at='test', label=A['label'], nickname=A['nickname'], qq_id=A['qq_id']))
        self.assertTrue(data['100002']['checked_at'])
        self.assertEqual(bm.save_account_balance(A, None), data)
        with patch.object(Path, 'replace', side_effect=PermissionError('busy')):
            self.assertEqual(bm.save_account_balance(A, bm.parse_havoc_balance_text('0')), data)
        self.assertEqual(list(self.root.glob('*.tmp')), [])
        self.assertEqual(bm.load_account_balances(), data)
        self.assertEqual(bm.save_account_balance(A, bm.parse_havoc_balance_text('1K'))['100001']['amount'], 1000)

    def test_cache_corruption_and_key_fallback(self):
        for corrupt in ['{', '[]', '{"bad":null}', '{"bad":{"amount":"oops"}}']:
            self.cache.write_text(corrupt, encoding='utf-8')
            self.assertEqual(bm.load_account_balances(), {})
        bm.save_account_balance({'key': 'virtual'}, bm.parse_havoc_balance_text('0'))
        self.assertEqual(bm.load_account_balances()['virtual']['amount'], 0)

    def test_no_currency_bar_never_calls_ocr(self):
        image = self.root / 'not-a-detail.png'
        im = Image.new('RGB', (2400, 1080))
        ImageDraw.Draw(im).rectangle((2140, 35, 2142, 40), fill='gold')
        im.save(image)
        ocr = Mock()
        self.assertFalse(bm._prepare_havoc_crop(image, self.root / 'out.png'))
        self.assertIsNone(bm.extract_havoc_balance_from_image(image, ocr_runner=ocr))
        self.assertIsNone(bm.extract_havoc_balance_from_image(self.root / 'absent.png'))
        ocr.assert_not_called()

    def test_injected_ocr_crop_and_temp_cleanup(self):
        image = self.root / 'detail.png'
        im = Image.new('RGB', (2400, 1080))
        draw = ImageDraw.Draw(im)
        draw.rectangle((1940, 26, 1970, 60), fill='silver')
        draw.text((1982, 28), '850K', fill='white')
        draw.rectangle((2140, 35, 2162, 56), fill='gold')
        im.save(image)
        paths = []
        def read(path):
            paths.append(path)
            with Image.open(path) as crop:
                self.assertEqual(crop.height, (76+32)*3)
                self.assertEqual(set(crop.getextrema()), {0, 255})
                self.assertEqual(crop.getpixel((0, 0)), 255)
            return '850K'
        self.assertEqual(bm.extract_havoc_balance_from_image(image, ocr_runner=read)['display'], '85万')
        self.assertFalse(paths[0].exists())
        self.assertIsNone(bm.extract_havoc_balance_from_image(image, ocr_runner=Mock(side_effect=RuntimeError())))

    @unittest.skipUnless(os.name == 'nt', 'Windows only')
    def test_windows_ocr_timeout_is_nonfatal_and_path_not_in_script(self):
        name = self.root / "a 'quoted' ; test.png"
        with patch.object(subprocess, 'run', side_effect=subprocess.TimeoutExpired('powershell', 10)) as run:
            self.assertEqual(bm._run_windows_ocr(name), '')
        self.assertNotIn(str(name), ' '.join(run.call_args.args[0]))
        self.assertEqual(run.call_args.kwargs['env']['BALANCE_OCR_PATH'], str(name))
        self.assertEqual(run.call_args.kwargs['timeout'], 10)
        self.assertEqual(run.call_args.kwargs['creationflags'], subprocess.CREATE_NO_WINDOW)

    @unittest.skipUnless(os.name == 'nt' and (CAPTURES / 'gui_detail_01_tech.png').is_file(), '无本地 Windows 实图')
    def test_windows_real_detail_replay(self):
        for image in sorted(CAPTURES.glob('gui_detail_0[1-4]_*.png')):
            with self.subTest(image=image.name):
                result = bm.extract_havoc_balance_from_image(image)
                self.assertIsNotNone(result)
                self.assertTrue(0 <= result['amount'] < 10**12)
                self.assertEqual(result['display'], bm.format_balance_wan(result['amount']))

    def test_options_config_roundtrip(self):
        self.assertEqual(wf.WorkflowOptions().balance_warn_wan, 100)
        for raw, expected in [('0', 0), (' 42 ', 42), (None, 100), ('invalid', 100)]:
            opts = wf.WorkflowOptions.from_config({'balance_warn_wan': raw, 'qq_skip_accounts': ['100001']})
            self.assertEqual(opts.balance_warn_wan, expected)
            data = scheduler.normalize_schedule_config({'workflow': opts.to_config()})
            path = self.root / 'schedule.json'
            scheduler.save_schedule_config(data, path)
            loaded = scheduler.load_schedule_config(path)['workflow']
            self.assertEqual(loaded['balance_warn_wan'], expected)
            self.assertEqual(loaded['qq_skip_accounts'], ['100001'])

    def flow(self):
        self.logs = []
        flow = wf.AutomationWorkflow(Mock(), log=self.logs.append)
        flow.current_device_info = lambda: None
        flow.options.delta_force_smart_check = True
        flow.options.qq_account_count = 2
        flow.options.full_flow_rounds = 2
        flow._runner = Mock(return_value=Mock(last_qq_account_state=None))
        return flow

    def test_busy_probe_runs_once_before_logout_and_resets_old_round(self):
        flow = self.flow()
        runner = flow._runner.return_value
        flow._balance_detail_path = self.root / 'old.png'
        flow._last_round_balance = bm.parse_havoc_balance_text('2M')
        flow.inspect_delta_force_station = Mock(return_value='busy')
        flow.confirm_delta_force_station_state = Mock(return_value='busy')
        flow.build_delta_force_entry_steps = Mock(return_value=[])
        flow.build_delta_force_exit_steps = Mock(return_value=[{'action': 'log'}])
        with patch.object(wf, 'extract_havoc_balance_from_image', return_value=bm.parse_havoc_balance_text('850K')) as extract:
            flow.run_delta_force_production_smart()
        probe = self.root / 'captures/gui_balance_probe.png'
        flow.client.screenshot.assert_called_once_with(probe)
        extract.assert_called_once_with(probe)
        self.assertEqual(runner.sleep_interruptible.call_args_list, [call(1.5), call(1.2)])
        self.assertEqual(runner.run_steps.call_args_list[-2].args[0][0]['xp'], .068)
        self.assertEqual(runner.run_steps.call_args_list[-1], call([{'action': 'log'}]))
        self.assertEqual(flow._last_round_balance['amount'], 850000)
        self.assertIn('当前仓库哈夫币余额: 85万（原始: 850K）', self.logs)
        self.assertIn('⚠️ 低余额预警: 低于 100 万', self.logs)

    def test_probe_failure_returns_and_ocr_failure_does_not_raise(self):
        flow = self.flow()
        runner = flow._runner.return_value
        stations = flow.selected_delta_force_stations()
        flow.inspect_delta_force_station = Mock(return_value='busy')
        flow.client.screenshot.side_effect = OSError('busy')
        flow.run_delta_force_final_recheck(runner, stations)
        self.assertEqual(runner.run_steps.call_args.args[0][0]['yp'], .046)
        flow._balance_detail_path = self.root / 'latest.png'
        with patch.object(wf, 'extract_havoc_balance_from_image', side_effect=RuntimeError('blocked')):
            flow.run_delta_force_final_recheck(runner, stations)
        self.assertEqual(flow.client.screenshot.call_count, 1)
        self.assertFalse(self.cache.exists())

    def test_latest_replenish_detail_preferred_and_disabled_warning(self):
        flow = self.flow()
        flow.options.balance_warn_wan = 0
        runner = flow._runner.return_value
        stations = flow.selected_delta_force_stations()
        flow.inspect_delta_force_station = Mock(side_effect=['empty','busy'] + ['busy'] * len(stations))
        flow.delta_force_detail_needs_replenish = Mock(side_effect=[True, False])
        flow.delta_force_replenish_list_score = Mock(return_value=0.3)
        with patch.object(wf, 'delta_force_special_office_score', return_value=None), \
             patch.object(wf, 'delta_force_station_detail_score', return_value=0.2), \
             patch.object(wf, 'extract_havoc_balance_from_image', return_value=bm.parse_havoc_balance_text('1K')) as extract:
            flow.run_delta_force_station_smart(runner, stations[0], 1)
            flow.run_delta_force_final_recheck(runner, stations)
        self.assertTrue(extract.call_args.args[0].name.endswith('_after_replenish_check.png'))
        self.assertFalse(any('低余额预警' in s for s in self.logs))
        self.assertFalse(any('probe' in str(c) for c in flow.client.screenshot.call_args_list))

    def test_full_flow_late_identity_and_summary(self):
        flow = self.flow()
        runner = flow._runner.return_value
        stages = iter([(A,B),(B,A)])
        def switch(steps):
            current, target = next(stages)
            runner.last_qq_account_state = dict(current=current, switchable=[target], selected_target=target)
        runner.run_steps.side_effect = switch
        amounts = iter(['850K', '7,906K'])
        def produce():
            flow._last_round_balance = bm.parse_havoc_balance_text(next(amounts))
        flow.run_delta_force_production_smart = produce
        flow.run_full_automation()
        data = bm.load_account_balances()
        self.assertEqual(data['100001']['amount'], 850000)
        self.assertEqual(data['100002']['amount'], 7906000)
        self.assertIn('账号余额汇总(2): 测试号A(100001)=85万、测试号B(100002)=790.6万', self.logs)
        self.assertIn('⚠️ 低余额预警账号(1): 测试号A(100001)', self.logs)

    def test_missing_next_balance_never_reuses_previous_amount(self):
        flow = self.flow()
        runner = flow._runner.return_value
        flow.options.balance_warn_wan = 0
        stages = iter([(A,B),(B,A)])
        def switch(steps):
            current, target = next(stages)
            runner.last_qq_account_state = dict(current=current, switchable=[target], selected_target=target)
        runner.run_steps.side_effect = switch
        def produce():
            if runner.run_steps.call_count == 0:
                flow._last_round_balance = bm.parse_havoc_balance_text('850K')
        flow.run_delta_force_production_smart = produce
        flow.run_full_automation()
        self.assertEqual(set(bm.load_account_balances()), {'100001'})
        self.assertIn('账号余额汇总(1): 测试号A(100001)=85万', self.logs)
        self.assertFalse(any('低余额预警' in s for s in self.logs))


class BalanceWindowTests(unittest.TestCase):
    def test_hidden_balance_controls(self):
        from adb_automation import balance_monitor, desktop_app as desktop, qq_account_skip

        accounts = [
            {'key': '100001', 'qq_id': '100001', 'nickname': '测试号A'},
            {'key': '100002', 'qq_id': '100002', 'nickname': '测试号B'},
        ]
        balances = {'100001': {'amount': 32628000}, '100002': {'amount': 850000}}
        root = tk.Tk()
        root.withdraw()
        self.addCleanup(root.destroy)
        self.enterContext(patch.object(tk.Misc, 'after'))
        self.enterContext(patch('threading.Thread.start'))
        self.enterContext(patch('subprocess.Popen', side_effect=AssertionError('unexpected process')))
        for name in ('_install_tray_mode', 'AdbClient', 'save_schedule_config', '_load_asset_photo'):
            self.enterContext(patch.object(desktop, name, return_value=None))
        for name in ('wireless_adb.load_config', 'power_control.load_power_config', 'wait_settings.load_wait_settings'):
            self.enterContext(patch('adb_automation.' + name, return_value={}))
        self.enterContext(patch('adb_automation.power_control.power_event_log_path'))
        self.enterContext(patch('adb_automation.license_gate.get_machine_code', return_value='test'))
        profiles = desktop.QQ_DEVICE_PROFILES, desktop.DELTA_FORCE_DEVICE_PROFILES
        self.enterContext(patch('adb_automation.workflows.refresh_device_profiles', return_value=profiles))
        self.enterContext(patch.object(desktop, 'load_schedule_config', side_effect=lambda *_: {
            'workflow': {'balance_warn_wan': 120}, 'connection_mode': 'usb',
        }))
        self.enterContext(patch.object(qq_account_skip, 'load_known_qq_accounts', return_value=accounts))
        self.enterContext(patch.object(balance_monitor, 'load_account_balances', return_value=balances))

        app = desktop.DesktopApp(root)
        app._show_page('full')
        grid = app._qq_skip_grid
        entry = next(w for w in grid.master.winfo_children() if isinstance(w, ttk.Entry)
                     and str(w.cget('textvariable')) == str(app._balance_warn_wan_var))
        status, = app.preview_label.master.grid_slaves(row=10, column=0)

        def summary():
            return root.getvar(str(status.cget('textvariable')))

        def labels():
            return [w.cget('text') for w in grid.winfo_children() if isinstance(w, ttk.Checkbutton)]

        self.assertEqual(entry.get(), '120')
        self.assertEqual(labels(), ['测试号A(100001) · 3,262.8万', '⚠️ 测试号B(100002) · 85万'])
        self.assertEqual(summary(), '⚠️ 1个号低于120万')
        grid.winfo_children()[1].invoke()
        for value, expected in [(85, '余额正常'), (100, '⚠️ 1个号低于100万'), (0, '低余额预警已关闭')]:
            entry.delete(0, 'end')
            entry.insert(0, str(value))
            self.assertEqual(summary(), expected)
            self.assertEqual(labels()[1].startswith('⚠️ '), value == 100)
            self.assertEqual(app._options().balance_warn_wan, value)
            workflow = app._schedule_config()['workflow']
            self.assertEqual(workflow['balance_warn_wan'], value)
            self.assertEqual(workflow['qq_skip_accounts'], ['100002'])
        balances.clear()
        app._balance_warn_wan_var.set('100')
        self.assertEqual(summary(), '暂无余额记录')
        self.assertEqual(labels(), ['测试号A(100001) · 未读余额', '测试号B(100002) · 未读余额'])
