"""Tarayıcı testi: 15 sekme × 4 ekran genişliği, rehber turu, arama, rapor indirme ve bağlantı kopması.

  python demo.py &
  python ui_smoke.py --url http://127.0.0.1:8080

Yalnız okuma uçlarını kullanır. Uygulama Playwright gerektirmez; test için ayrıca kurulur
(pip install playwright && playwright install chromium).
"""
import argparse
import json
import os
from pathlib import Path
from urllib.request import urlopen

from playwright.sync_api import sync_playwright
import app

def verify(url, captures):
    with urlopen(url+"/api/panel", timeout=10) as response:
        data = json.load(response)
    assert data["sunucular"]
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True, channel=os.environ.get("PW_KANAL") or None)
        page = browser.new_page()
        errors = []
        page.on("pageerror", lambda err: errors.append(str(err)))
        page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
        disconnect = False
        def handle(route):
            req = route.request
            path = req.url.removeprefix(url).split("#")[0]
            if req.method != 'GET' or path not in (*app.DOSYALAR, "/api/panel"):
                route.fulfill(status=204)
            elif path == "/api/panel":
                if disconnect:
                    route.fulfill(status=503)
                else:
                    route.fulfill(json=data)
            else:
                route.continue_()

        page.route("**/*", handle)
        page.set_default_timeout(8000)
        page.goto(url+'/')
        print("İlk yükleme (ms)", page.evaluate("Math.round(performance.getEntriesByType('navigation')[0].loadEventEnd)"))
        page.locator('.hero').wait_for()
        for w, h in [(1440,1000), (390,844), (1024,768), (320,680)]:
            page.set_viewport_size({"width":w,"height":h})
            for target in ('genel','devir','alarmlar','disk','konteyner','servis','siteler','nobet',
                           'olaylar','sunucular','isler','kalite','plan','yedek','repolar'):
                page.evaluate("k=>location.hash=k", target)
                page.locator(f'[aria-current="page"][href="#{target}"]').wait_for(state="attached")
                if target == 'genel' and captures:
                    page.screenshot(path=str(captures / f"{w}.png"),full_page=True)
                if page.evaluate('document.documentElement.scrollWidth>innerWidth'):
                    errors.append((w,target,'overflow'))
                if w in (390,1440):
                    button = page.locator('#view button[data-open]').first
                    if button.count():
                        button.click()
                        page.locator('#detail[open]').wait_for()
                        page.keyboard.press('Escape')
                    if target == "kalite" and data.get("kalite"):
                        assert page.locator('#view button[data-open^="q"]').count() == len(data["kalite"]["liste"])
                        if data["kalite"].get("gunler"):
                            assert page.locator('#view .qday').count() == 41
                            page.locator('#view .qday').last.click()
                            assert data["kalite"]["gunler"][-1][0] in page.locator('#qread').inner_text()
                    if target == "plan":
                        page.locator('[data-filter="yedek"]').click()
                        assert not page.locator('#view .slot + i + div small').filter(has_text='Veri akışı').count()
                    if target == "devir":
                        page.locator('[data-period="1"]').click()
                        page.locator('[data-period="1"].active').wait_for()
                    if target == "repolar" and captures:
                        page.screenshot(path=str(captures / f"repolar{w}.png"))
                    if target == "repolar":
                        page.locator('[data-filter="pr"]').click()
                        expected = sum(1 for r in data["repolar"]["liste"] if r.get("acik_pr"))
                        assert page.locator('#view button[data-open]').count() == expected
                        if expected:
                            page.locator('#view button[data-open]').first.click()
                            assert "Varsayılan dal" in page.locator('#detail').inner_text()
                            assert page.locator('#detail a[href$="/pulls"]').count() == 1
                            page.keyboard.press('Escape')
            if w in (1440,390,320):
                page.locator('#guideLaunch').click()
                page.fill('#guideQuery','eksik gün kalite')
                assert page.locator('#guideAnswers button').first.get_attribute('data-route') == 'kalite'
                page.fill('#guideQuery','github pr')
                assert page.locator('#guideAnswers button').first.get_attribute('data-route') == 'repolar'
                page.fill('#guideQuery','Yedekler nerede?')
                assert page.locator('#guideAnswers button').first.get_attribute('data-route') == 'yedek'
                page.keyboard.press('Enter')
                page.locator('[aria-current="page"][href="#yedek"]').wait_for(state='attached')
                page.locator('#guideLaunch').click()
                if captures:
                    page.wait_for_timeout(200)
                    page.screenshot(path=str(captures / f"rehber{w}.png"))
                page.locator('[data-guide="start"]').click()
                for i in range(8):
                    page.locator('.guideFocus').wait_for()
                    assert f'{i+1} / 8' in page.locator('#tour').inner_text()
                    assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
                    assert page.evaluate("(()=>{const t=document.getElementById('tabbar');return getComputedStyle(t).display==='none'||document.getElementById('tour').getBoundingClientRect().bottom<=t.getBoundingClientRect().top+1})()"), f'tur kutusu alt çubuğun altında kaldı: {w}px, durak {i+1}'
                    if i==1 and captures:
                        page.screenshot(path=str(captures / f"tur{w}.png"))
                    page.locator('[data-guide="next"]').click()
                page.locator('[aria-current="page"][href="#yedek"]').wait_for(state='attached')
                page.locator('#tour').wait_for(state='hidden')
                page.locator('#guideLaunch').click()
                page.locator('[data-guide="start"]').click()
                page.keyboard.press("ArrowRight")
                assert '2 / 8' in page.locator('#tour').inner_text()
                page.keyboard.press("ArrowLeft")
                assert '1 / 8' in page.locator('#tour').inner_text()
                page.keyboard.press("Escape")
                page.locator('#tour').wait_for(state='hidden')
                page.locator('[data-guide="open"].quiet').click()
                page.locator('#guide[open]').wait_for()
                page.keyboard.press('Escape')
        page.keyboard.press("Control+k")
        page.fill("#query", data["sunucular"][0]["ad"])
        page.keyboard.press("Enter")
        page.locator('#detail[open]').wait_for()
        page.keyboard.press("Escape")
        page.evaluate("location.hash='disk'")
        page.locator('#diskPick').select_option(index=0)
        page.locator('[data-hours="168"]').click()
        page.evaluate("location.hash='olaylar'")
        with page.expect_download() as response:
            page.locator('#export').click()
        assert response.value.suggested_filename.startswith('kordon-hafta-')
        assert not errors, errors
        disconnect = True
        page.locator('#refresh').click()
        page.locator('#warning').wait_for()
        assert 'Çevrimdışı' in page.locator('#live').inner_text()
        disconnect = False
        page.locator('#refresh').click()
        page.locator('#warning').wait_for(state="hidden")
        assert page.locator('#live').inner_text() == "Canlı"
        browser.close()
        print("5 bölüm, 15 sekme × 4 genişlik, 8 durak, arama, devir, takvim, disk grafiği ve rapor indirme başarılı.")

if __name__ == "__main__":
    args = argparse.ArgumentParser()
    args.add_argument('--url',default='http://127.0.0.1:8080')
    args.add_argument('--captures',type=Path)
    opts = args.parse_args()
    verify(opts.url.rstrip('/'), opts.captures)
