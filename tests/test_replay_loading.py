"""Replay transport stays unavailable until a recording is successfully loaded."""

from __future__ import annotations

import json
import pathlib
import re
import shutil
import subprocess

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
CONTROLS = ("prev", "play", "next", "scrub", "speed", "show-removed")


def test_replay_initial_html_disables_controls_without_javascript():
    page = (ROOT / "site/replay.html").read_text()
    for name in CONTROLS:
        control = re.search(rf'<(?:button|input|select)\b[^>]*id="{name}"[^>]*>', page)
        assert control is not None
        assert "disabled" in control.group()
        assert 'aria-disabled="true"' in control.group()
    assert 'id="load-status" role="status" aria-live="polite"' in page


@pytest.mark.parametrize("failure", ["network", "http", "json"])
def test_replay_failure_retry_and_keyboard_in_chromium(tmp_path, failure):
    chromium = shutil.which("chromium") or shutil.which("chromium-browser")
    if not chromium:
        pytest.skip("Chromium is required for replay load/retry DOM regression")
    page = (ROOT / "site/replay.html").read_text()
    source = (ROOT / "site/replay.js").read_text()
    recording = (ROOT / "site/assets/trace.json").read_text()
    setup = f"""
      const recording = {recording};
      const failure = {json.dumps(failure)};
      let finishFirst;
      let calls = 0;
      window.fetch = () => {{
        calls++;
        if (calls === 1) return new Promise((resolve, reject) => {{
          finishFirst = () => failure === 'network' ? reject(Error('offline')) :
            resolve({{ok: failure !== 'http', status: 404,
              json: () => Promise.reject(Error('invalid JSON'))}});
        }});
        return Promise.resolve({{ok: true, json: () => Promise.resolve(recording)}});
      }};
    """
    harness = """
      (async () => {
        const result = document.createElement('pre');
        result.id = 'regression-result';
        document.body.append(result);
        const $ = id => document.getElementById(id);
        const check = (ok, message) => { if (!ok) throw Error(message); };
        const tick = () => new Promise(resolve => setTimeout(resolve, 0));
        const controls = ['prev', 'play', 'next', 'scrub', 'speed', 'show-removed'];
        const disabled = () => controls.every(id => $(id).disabled &&
          $(id).getAttribute('aria-disabled') === 'true');
        const key = key => document.body.dispatchEvent(new KeyboardEvent('keydown', {key, bubbles:true}));
        try {
          check(disabled(), 'loading controls disabled');
          $('next').click(); key('ArrowRight'); key(' ');
          check($('scrub').value === '1' && $('play').textContent === 'Play', 'loading keys inert');
          finishFirst(); await tick(); await tick();
          check(disabled(), 'failure controls disabled');
          check($('step-title').textContent === 'Could not load the recording', 'failure title');
          check($('load-status').textContent.includes('Playback is disabled'), 'accessible error');
          check(!$('retry').hidden && !$('retry').disabled, 'retry available');
          $('next').click(); key('ArrowRight'); key(' ');
          check($('scrub').value === '1' && $('scrub-out').textContent === '1 / 6', 'failure keys inert');
          $('retry').focus(); $('retry').click();
          check(disabled() && $('retry').disabled, 'retry loading disabled');
          await tick(); await tick();
          check(controls.every(id => !$(id).disabled && $(id).getAttribute('aria-disabled') === 'false'), 'success enabled');
          check($('retry').hidden && document.activeElement === $('play'), 'retry focus recovery');
          check($('load-status').textContent.includes('Playback is ready'), 'accessible success');
          $('next').click();
          check($('scrub-out').textContent === '2 / 6', 'one listener after retry');
          key('ArrowRight');
          check($('scrub-out').textContent === '3 / 6', 'keyboard works after retry');
          $('scrub').value = '6'; $('scrub').dispatchEvent(new Event('input'));
          check($('scrub-out').textContent === '6 / 6', 'seek after retry');
          $('play').click();
          check($('play').textContent === 'Pause' && $('scrub-out').textContent === '1 / 6', 'play restarts');
          $('play').click();
          result.textContent = 'PASS: load failure and retry recovery';
        } catch (error) { result.textContent = 'FAIL: ' + error.message; }
      })();
    """
    page = page.replace('<script src="main.js"></script>', "")
    page = page.replace('<script src="replay.js"></script>',
                        f"<script>{setup}</script><script>{source}</script><script>{harness}</script>")
    fixture = tmp_path / "replay.html"
    fixture.write_text(page)
    result = subprocess.run(
        [chromium, "--headless", "--no-sandbox", "--disable-gpu",
         "--disable-dev-shm-usage", "--no-zygote", "--virtual-time-budget=2000",
         f"--user-data-dir={tmp_path / 'chromium'}", "--dump-dom", fixture.as_uri()],
        capture_output=True, text=True, timeout=60,
    )
    assert result.returncode == 0, result.stderr
    assert '<pre id="regression-result">PASS: load failure and retry recovery</pre>' in result.stdout
