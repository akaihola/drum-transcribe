"""The user-run timing diagnostic must measure real, deliberately late audio."""
import importlib
from pathlib import Path

from playwright.sync_api import sync_playwright
from until import until

phone = importlib.import_module('phone-flow')
with sync_playwright() as pw:
    browser = pw.chromium.launch(args=['--autoplay-policy=no-user-gesture-required'])
    context = browser.new_context(**phone.PHONE)
    page = context.new_page()
    errors = []
    page.on('pageerror', lambda error: errors.append(str(error)))
    page.goto(phone.app + '/experiments/audio-timing')
    page.wait_for_selector('#run:enabled')
    assert page.title() == 'Click timing check · Plokkaus'
    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
    for late in (False, True):
        if late:
            page.evaluate('''() => {
              window.timingReport = null;
              const p = timingPlayer, beep = p.beep;
              p.beep = function(at, ...args) { return beep.call(this, at + .25, ...args); };
            }''')
        page.click('#run')
        until(page, 'window.timingReport', timeout=30000)
        report = page.evaluate('timingReport')
        assert not report.get('error') and not report['hiddenDuringCheck'], report
        assert len(report['phases']) == 2
        for phase in report['phases']:
            assert phase['complete'], phase
            assert abs(phase['medianMs'] - (250 if late else 0)) < 35, phase
            assert max(phase['clickMinusBeatMs']) - min(phase['clickMinusBeatMs']) < 50, phase
        assert not page.evaluate('timingPlayer.playing')
        assert page.is_visible('#copy')
        print(f"ok  {'deliberately 250 ms late' if late else 'production'} click, "
              + ', '.join(f"{p['phase']}: {p['medianMs']} ms" for p in report['phases']))
    page.evaluate("() => { navigator.clipboard.writeText = async () => {throw Error('denied')}; }")
    page.click('#copy')
    assert page.is_visible('#report')
    assert page.eval_on_selector('#report', 'e => e.selectionEnd - e.selectionStart') > 0
    assert 'audio-timing-1' in page.input_value('#report')
    assert not page.evaluate("Object.keys(localStorage).some(k => k.startsWith('practice:audio-timing'))")
    print('ok  copy fallback selects the full result; Your songs remains unchanged')
    shot = Path('.cache/ipad-timing-diagnostic.png')
    shot.parent.mkdir(exist_ok=True)
    page.screenshot(path=str(shot), full_page=True)
    page.set_viewport_size({'width': 1280, 'height': 800})
    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
    assert not errors, errors
    browser.close()
print('all audio-timing diagnostic checks passed (Chromium, not iPad)')
