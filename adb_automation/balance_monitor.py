"""仅在本机读取制作详情页的哈夫币数字，失败时保留上次有效记录。"""
from __future__ import annotations

import json
import os
import re
import subprocess
import tempfile
import threading
from datetime import datetime
from decimal import Decimal
from pathlib import Path

from .adb import RUNTIME_ROOT

ACCOUNT_BALANCES_PATH = RUNTIME_ROOT / 'account_balances.json'
DEFAULT_BALANCE_WARN_WAN = 100
_cache_lock = threading.Lock()


def normalize_balance_warn_wan(value) -> int:
    text = str(value).strip()
    if re.fullmatch(r'[0-9]{1,6}', text) and int(text) <= 100000:
        return int(text)
    return DEFAULT_BALANCE_WARN_WAN


def format_balance_wan(amount) -> str:
    amount = int(amount)
    if amount < 10000:
        return f'{amount:,}'
    return f'{Decimal(amount) / 10000:,.1f}'.removesuffix('.0') + '万'


def is_balance_low(amount, warn_wan) -> bool:
    threshold = normalize_balance_warn_wan(warn_wan)
    return threshold > 0 and amount is not None and int(amount) < threshold * 10000


def parse_havoc_balance_text(text) -> dict | None:
    raw = re.sub(r'\s+', '', str(text or '')).translate(str.maketrans('，。．', ',..'))
    # 必须先有数字，且整段符合数值语法；不从任意界面文本截取局部数字。
    if len(raw) > 24 or not re.search('[0-9]', raw):
        return None
    raw = raw.translate(str.maketrans('OoIlkm', '0011KM'))
    match = re.fullmatch(r'([0-9]{1,3}(?:,[0-9]{3})+|[0-9]+)(?:\.([0-9]+))?([KM]?)', raw)
    if not match:
        return None
    whole, fraction, unit = match.groups()
    places = {'': 0, 'K': 3, 'M': 6}[unit]
    if fraction and len(fraction) > places:
        return None
    amount = int(whole.replace(',', '') + (fraction or '').ljust(places, '0'))
    return {'raw_text': raw, 'amount': amount, 'display': format_balance_wan(amount)}


def _prepare_havoc_crop(image_path, out_path) -> bool:
    from PIL import Image, ImageOps
    try:
        with Image.open(image_path) as image:
            w, h = image.size
            if w <= h:
                return False
            bar = image.crop((int(.76*w), int(.01*h), int(.96*w), int(.08*h))).convert('RGB')
        width, height = bar.size
        pixels = bar.load()
        gold_xs = []
        for x in range(width // 2, width):
            for y in range(height):
                r, g, b = pixels[x, y]
                if r > 145 and g > 115 and b < 85:
                    gold_xs.append(x)
        if len(gold_xs) < 20:
            return False
        right = min(gold_xs) - 6
        mask = bar.convert('L').point(lambda v: 255 if v > 130 else 0)
        cols = mask.getprojection()[0][:right]
        # 第一段连续亮列是银币；跳过图标和后面的间隙，不把银币当成 0。
        start = cols.index(1)
        end = cols.index(0, start)
        left = cols.index(1, end)
        if left >= right:
            return False
        text = ImageOps.invert(mask.crop((left, 0, right, height)))
        padded = ImageOps.expand(text, border=16, fill=255)
        padded.resize((padded.width*3, padded.height*3), Image.Resampling.NEAREST).save(out_path, 'PNG')
        return True
    except (OSError, ValueError, TypeError, IndexError):
        return False


# 在系统 Windows PowerShell 中等待 WinRT 异步任务，无需额外的 Python OCR 包。
_OCR_SCRIPT = r'''
$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = [System.Text.UTF8Encoding]::new($false)
Add-Type -AssemblyName System.Runtime.WindowsRuntime
$null = [Windows.Storage.StorageFile,Windows.Storage,ContentType=WindowsRuntime]
$null = [Windows.Storage.Streams.IRandomAccessStreamWithContentType,Windows.Storage.Streams,ContentType=WindowsRuntime]
$null = [Windows.Graphics.Imaging.BitmapDecoder,Windows.Graphics.Imaging,ContentType=WindowsRuntime]
$null = [Windows.Graphics.Imaging.SoftwareBitmap,Windows.Graphics.Imaging,ContentType=WindowsRuntime]
$null = [Windows.Media.Ocr.OcrEngine,Windows.Foundation,ContentType=WindowsRuntime]
$null = [Windows.Media.Ocr.OcrResult,Windows.Foundation,ContentType=WindowsRuntime]
$asTask = [System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object {
    $_.Name -eq 'AsTask' -and $_.IsGenericMethod -and $_.GetParameters().Count -eq 1 -and
    $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1'
} | Select-Object -First 1
function Resolve-Operation($op, [Type]$resultType) {
    $task = $asTask.MakeGenericMethod($resultType).Invoke($null, @($op))
    $task.GetAwaiter().GetResult()
}
$engine = [Windows.Media.Ocr.OcrEngine]::TryCreateFromUserProfileLanguages()
if ($null -eq $engine) { exit 1 }
$file = Resolve-Operation ([Windows.Storage.StorageFile]::GetFileFromPathAsync($env:BALANCE_OCR_PATH)) ([Windows.Storage.StorageFile])
$stream = Resolve-Operation ($file.OpenReadAsync()) ([Windows.Storage.Streams.IRandomAccessStreamWithContentType])
try {
    $decoder = Resolve-Operation ([Windows.Graphics.Imaging.BitmapDecoder]::CreateAsync($stream)) ([Windows.Graphics.Imaging.BitmapDecoder])
    $bitmap = Resolve-Operation ($decoder.GetSoftwareBitmapAsync()) ([Windows.Graphics.Imaging.SoftwareBitmap])
    $result = Resolve-Operation ($engine.RecognizeAsync($bitmap)) ([Windows.Media.Ocr.OcrResult])
    [Console]::Write($result.Text)
} finally {
    if ($bitmap) { $bitmap.Dispose() }
    $stream.Dispose()
}
'''


def _run_windows_ocr(image_path) -> str:
    if os.name != 'nt':
        return ''
    try:
        exe = Path(os.environ['SystemRoot']) / 'System32/WindowsPowerShell/v1.0/powershell.exe'
        proc = subprocess.run(
            [str(exe), '-NoProfile', '-NonInteractive', '-WindowStyle', 'Hidden', '-Command', _OCR_SCRIPT],
            env={**os.environ, 'BALANCE_OCR_PATH': str(Path(image_path).resolve())},
            capture_output=True, timeout=10, creationflags=subprocess.CREATE_NO_WINDOW,
        )
        return proc.stdout.decode('utf-8-sig').strip() if proc.returncode == 0 else ''
    except (OSError, KeyError, TypeError, ValueError, subprocess.SubprocessError):
        return ''


def extract_havoc_balance_from_image(image_path, *, ocr_runner=None) -> dict | None:
    try:
        with tempfile.TemporaryDirectory(prefix='havoc_') as folder:
            crop = Path(folder) / 'balance.png'
            if _prepare_havoc_crop(image_path, crop):
                return parse_havoc_balance_text((ocr_runner or _run_windows_ocr)(crop))
    except Exception:
        pass
    return None


def load_account_balances(path=None) -> dict[str, dict]:
    try:
        data = json.loads(Path(path or ACCOUNT_BALANCES_PATH).read_text(encoding='utf-8-sig'))
        if not isinstance(data, dict):
            return {}
        valid = {}
        for key, row in data.items():
            if not key or not isinstance(row, dict) or type(row.get('amount')) is not int or row['amount'] < 0:
                continue
            valid[key] = dict(row, display=format_balance_wan(row['amount']))
        return valid
    except (OSError, TypeError, ValueError, RecursionError):
        return {}


def save_account_balance(account, balance_info, *, checked_at=None, path=None) -> dict[str, dict]:
    with _cache_lock:
        data = load_account_balances(path)
        if not isinstance(account, dict) or not isinstance(balance_info, dict):
            return data
        qq_id = str(account.get('qq_id') or '').strip()
        key = qq_id or str(account.get('key') or '').strip()
        amount = balance_info.get('amount')
        if not key or type(amount) is not int or amount < 0:
            return data
        temp = None
        try:
            destination = Path(path or ACCOUNT_BALANCES_PATH)
            destination.parent.mkdir(parents=True, exist_ok=True)
            row = dict(raw_text=str(balance_info.get('raw_text') or ''), amount=amount,
                       display=format_balance_wan(amount), checked_at=str(checked_at or datetime.now().isoformat(timespec='seconds')),
                       label=str(account.get('label') or key), nickname=str(account.get('nickname') or ''), qq_id=qq_id)
            updated = {**data, key: row}
            with tempfile.NamedTemporaryFile('w', dir=destination.parent, prefix=destination.name + '.',
                                             suffix='.tmp', encoding='utf-8', delete=False) as out:
                temp = Path(out.name)
                json.dump(updated, out, indent=2, ensure_ascii=False)
            temp.replace(destination)
            return updated
        except (OSError, TypeError, ValueError, RecursionError):
            if temp:
                try:
                    temp.unlink(missing_ok=True)
                except OSError:
                    pass
            return data
