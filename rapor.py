#!/usr/bin/env python3
"""kordon-rapor — bu sunucunun kısa sağlık özetini Kordon toplayıcısına gönderir (yalnız standart kitaplık).

Root gerekmez. Cron ile 5 dakikada bir çalışır. Giden yalnız sayılar ve adlar: disk doluluğu, yük, bellek,
çalışma süresi, hatalı servis adları, zamanlanmış işlerin son koşu sonucu, konteyner adları ve durumları.
Dosya içeriği, kullanıcı, log, veri GÖNDERİLMEZ.

Ayar: ~/.config/kordon/jeton (600)  — bu sunucuya özel jeton
      ~/.config/kordon/ayar.json   — {"url": "http://toplayici:3002/api/rapor", "diskler": ["/", "/veri"],
                                      "kalite_komutu": ["/usr/bin/python3", "-I", "/opt/kordon/kalite_oku.py"]}
      kalite_komutu isteğe bağlıdır; çıktısı kalite.py'deki biçimde tek bir JSON nesnesidir.
Konteynerler: "kordon.izle=true|false" etiketi izlenen konteyner listesini elle düzeltir.
Deneme: kordon-rapor --kuru   (göndermeden ekrana basar)
"""
import datetime
import json
import os
import shutil
import subprocess
import sys
import time
import urllib.request

DIZIN = os.path.expanduser("~/.config/kordon")
# İşletim sisteminin kendi bakım zamanlayıcıları: izlemeye değmez.
SISTEM_ZAMANLAYICI = ("apt-daily", "apt-daily-upgrade", "apport-autoreport", "dpkg-db-backup", "e2scrub_all",
                      "fstrim", "fwupd-refresh", "logrotate", "man-db", "motd-news", "snapd.snap-repair",
                      "sysstat-collect", "sysstat-summary", "systemd-tmpfiles-clean", "ua-timer",
                      "update-notifier-download", "update-notifier-motd", "certbot")


def oku(ad):
    with open(os.path.join(DIZIN, ad), encoding="utf-8") as f:
        return f.read()


def calistir(komut, zaman=20):
    try:
        c = subprocess.run(komut, capture_output=True, text=True, timeout=zaman)
        return c.stdout if c.returncode == 0 else None
    except Exception:
        return None


def cpu_yuzde():
    def ornek():
        with open("/proc/stat") as f:
            deger = list(map(int, f.readline().split()[1:9]))
        return sum(deger), deger[3] + deger[4]
    try:
        a, b = ornek()
        time.sleep(1)
        c, d = ornek()
        if c > a:
            return round(max(0, min(100, 100 * (1 - (d - b) / (c - a)))), 1)
    except (OSError, ValueError, IndexError):
        return None


def bellek_yuzde():
    m = {}
    with open("/proc/meminfo") as f:
        for s in f:
            k, v = s.split(":", 1)
            m[k] = int(v.split()[0])
    toplam, uygun = m.get("MemTotal"), m.get("MemAvailable")
    return round(100 * (toplam - uygun) / toplam, 1) if toplam and uygun is not None else None


def unix(x):
    """'@1796950201' (--timestamp=unix) ya da zamanlayıcı alanlarındaki 'Fri 2026-12-11 02:00:01 UTC'."""
    x = (x or "").strip()
    if x.startswith("@"):
        try:
            return int(x[1:])
        except ValueError:
            return None
    p = x.split()
    if len(p) < 3 or p[0] == "n/a":
        return None
    try:
        t = datetime.datetime.strptime(p[1] + " " + p[2], "%Y-%m-%d %H:%M:%S")
    except ValueError:
        return None
    bolge = p[3] if len(p) > 3 else ""
    if bolge in ("UTC", "GMT"):
        return int(t.replace(tzinfo=datetime.timezone.utc).timestamp())
    if bolge[:1] in "+-" and bolge[1:].isdigit():
        saat = int(bolge[1:3])
        fark = datetime.timedelta(hours=saat if bolge[0] == "+" else -saat)
        return int(t.replace(tzinfo=datetime.timezone(fark)).timestamp())
    return int(time.mktime(t.timetuple()))  # yerel saat dilimi


def systemd_goster(birimler, alanlar):
    if not birimler:
        return []
    cikti = calistir(["systemctl", "show", "--timestamp=unix"] + ["-p" + a for a in alanlar] + list(birimler))
    if cikti is None:
        return []
    bloklar, b = [], {}
    for satir in cikti.splitlines() + [""]:
        if not satir.strip():
            if b:
                bloklar.append(b)
            b = {}
            continue
        k, _, v = satir.partition("=")
        b[k] = v
    return bloklar


def hatali_servisler():
    cikti = calistir(["systemctl", "--failed", "--no-legend", "--plain"], 10)
    if cikti is None:
        return None
    adlar = [s.split()[0] for s in cikti.splitlines() if s.strip()][:100]
    liste = []
    for b in systemd_goster(adlar, ["Id", "TriggeredBy", "StateChangeTimestamp"]):
        liste.append({"ad": b.get("Id", ""), "tetikli": bool(b.get("TriggeredBy", "").strip()),
                      "zaman": unix(b.get("StateChangeTimestamp"))})
    return liste


def isler():
    cikti = calistir(["systemctl", "list-units", "--type=timer", "--all", "--plain", "--no-legend"], 10)
    if cikti is None:
        return None
    zamanlayicilar = [s.split()[0] for s in cikti.splitlines() if s.strip()]
    zamanlayicilar = [z for z in zamanlayicilar if z.removesuffix(".timer") not in SISTEM_ZAMANLAYICI][:150]
    zb = systemd_goster(zamanlayicilar, ["Id", "Unit", "ActiveState", "LastTriggerUSec", "NextElapseUSecRealtime"])
    if zamanlayicilar and not zb:
        return None
    servisler = [b.get("Unit") for b in zb if b.get("Unit")]
    sb = {b.get("Id"): b for b in systemd_goster(servisler, [
        "Id", "Result", "ActiveState", "ExecMainExitTimestamp", "ExecMainStatus", "StateChangeTimestamp"])}
    if servisler and not sb:
        return None
    liste = []
    for z in zb:
        s = sb.get(z.get("Unit"), {})
        try:
            cikis = int(s.get("ExecMainStatus", ""))
        except ValueError:
            cikis = None
        liste.append({"zamanlayici": z.get("Id", ""), "zamanlayici_durum": z.get("ActiveState", ""),
                      "servis": z.get("Unit", ""), "son_tetik": unix(z.get("LastTriggerUSec")),
                      "sonraki": unix(z.get("NextElapseUSecRealtime")), "sonuc": s.get("Result", ""),
                      "durum": s.get("ActiveState", ""), "son_bitis": unix(s.get("ExecMainExitTimestamp")),
                      "degisim": unix(s.get("StateChangeTimestamp")),
                      "cikis": cikis})
    return liste


def konteynerler():
    if not shutil.which("docker"):
        return None
    kimlikler = calistir(["docker", "ps", "-aq"], 20)
    if kimlikler is None:
        return None
    kimlikler = kimlikler.split()[:200]
    if not kimlikler:
        return []
    bicim = "{{.Name}}|{{.State.Status}}|{{if .State.Health}}{{.State.Health.Status}}{{end}}|{{.RestartCount}}|{{.State.ExitCode}}|{{.State.OOMKilled}}|{{.HostConfig.RestartPolicy.Name}}|{{index .Config.Labels \"kordon.izle\"}}"
    cikti = calistir(["docker", "inspect", "--format", bicim] + kimlikler, 30)
    if cikti is None:
        return None
    liste = []
    for satir in cikti.splitlines():
        p = satir.split("|")
        if len(p) != 8:
            continue
        try:
            yeniden = int(p[3])
        except ValueError:
            yeniden = None
        liste.append({"ad": p[0].lstrip("/"), "durum": p[1], "saglik": p[2], "yeniden": yeniden,
                      "cikis": int(p[4]) if p[4].isdigit() else None, "oom": p[5] == "true",
                      "politika": p[6], "izle": p[7] if p[7] in ("true", "false") else None})
    return liste


def main():
    ayar = json.loads(oku("ayar.json"))
    diskler = []
    for yol in ayar.get("diskler", ["/"]):
        try:
            d = shutil.disk_usage(yol)
        except OSError:
            continue
        # df ile aynı hesap: root payı hariç; GiB
        diskler.append({"yol": yol, "yuzde": round(100 * d.used / (d.used + d.free), 1),
                        "bos_gb": round(d.free / 2**30, 1)})
    with open("/proc/uptime") as f:
        calisma_gun = round(float(f.read().split()[0]) / 86400, 2)
    hs = hatali_servisler()
    rapor = {"surum": 3, "cpu_yuzde": cpu_yuzde(), "diskler": diskler, "yuk1": round(os.getloadavg()[0], 2), "cekirdek": os.cpu_count(),
             "bellek_yuzde": bellek_yuzde(), "calisma_gun": calisma_gun,
             "hatali_servis": len(hs) if hs is not None else None,
             "hatali_servis_adlari": [s["ad"] for s in hs or []],
             "servisler": hs or [], "isler": isler(), "konteynerler": konteynerler()}
    komut = ayar.get("kalite_komutu")
    if isinstance(komut, list) and komut and all(isinstance(x, str) for x in komut):
        try:
            sonuc = calistir(komut, 11) or "{}"
            rapor["kalite"] = json.loads(sonuc) if len(sonuc) <= 8192 else {}
        except (ValueError, RecursionError):
            rapor["kalite"] = {}
    if "--kuru" in sys.argv:
        print(json.dumps(rapor, ensure_ascii=False, indent=1))
        return 0
    rq = urllib.request.Request(ayar["url"], data=json.dumps(rapor).encode(), method="POST", headers={
        "Content-Type": "application/json", "Authorization": "Bearer " + oku("jeton").strip()})
    with urllib.request.urlopen(rq, timeout=20) as r:
        r.read()
    return 0


if __name__ == "__main__":
    sys.exit(main())
