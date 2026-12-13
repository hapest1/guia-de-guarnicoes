import base64, glob, json, os, re, subprocess, time
os.makedirs("saida-prints", exist_ok=True)
run = lambda *a, **k: subprocess.run(a, check=True, capture_output=True, text=True, **k).stdout
APP = glob.glob("dd/Build/Products/Release-iphonesimulator/*.app")[0]
CENAS = {  # nome: (página, seletor que fica no alto da tela)
    "1-inicio": ("/index.html", ""),
    "2-ficha": ("/manaus-am.html", ""),
    "3-calculadora": ("/calculadora-de-transferencia.html?o=rio-de-janeiro-rj&d=manaus-am", "#res"),
    "4-mapa": ("/locais-de-servir.html", "MAPA"),
    "4-hoteis": ("/hoteis-de-transito.html", ""),
    "5-descontos": ("/descontos/manaus-am.html", ""),
    "5-descontos-indice": ("/descontos/index.html", ""),
    "6-salvos": ("/salvos.html", ""),
}
JS = """(function(){var alvo=%s,sel=%s,P=(window.Capacitor&&Capacitor.Plugins)||{};
if(!sessionStorage.getItem('cena')){sessionStorage.setItem('cena','1');
var ir=function(){location.replace(alvo)};
if(P.Preferences)P.Preferences.set({key:'gg_salvos',value:JSON.stringify(['manaus-am','santa-maria-rs','campo-grande-ms','rio-de-janeiro-rj'])}).then(ir,ir);else ir();return}
if(!sel)return;
addEventListener('load',function(){setTimeout(function(){var e=sel==='MAPA'?document.getElementById('lsmap').parentNode:document.querySelector(sel),h=document.querySelector('header.top');
scrollTo({top:e.getBoundingClientRect().top+scrollY-(h?h.getBoundingClientRect().height:0)-14,behavior:'instant'})},1500)})})();"""
disp = json.loads(run("xcrun", "simctl", "list", "devices", "available", "-j"))["devices"]
todos = [(r, d["name"], d["udid"]) for r, l in disp.items() for d in l]
print("\n".join(sorted({n for _, n, _ in todos})))
def acha(padrao):
    c = sorted((r, n, u) for r, n, u in todos if re.search(padrao, n))
    return c[-1]
for rot, padrao in (("iphone", r"iPhone 1\d Pro Max"), ("ipad", r"iPad Pro 13")):
    r, n, u = acha(padrao); print(rot, r, n)
    run("xcrun", "simctl", "boot", u); run("xcrun", "simctl", "bootstatus", u, "-b")
    run("xcrun", "simctl", "ui", u, "appearance", "light")
    run("xcrun", "simctl", "status_bar", u, "override", "--time", "9:41", "--dataNetwork", "wifi", "--wifiMode", "active", "--wifiBars", "3", "--cellularMode", "active", "--cellularBars", "4", "--batteryState", "charged", "--batteryLevel", "100")
    run("xcrun", "simctl", "install", u, APP)
    ident = run("/usr/libexec/PlistBuddy", "-c", "Print CFBundleIdentifier", APP + "/Info.plist").strip()
    for i, (nome, (pag, sel)) in enumerate(CENAS.items()):
        js = JS % (json.dumps(pag), json.dumps(sel))
        env = dict(os.environ, SIMCTL_CHILD_CENA_JS=base64.b64encode(js.encode()).decode())
        subprocess.run(["xcrun", "simctl", "terminate", u, ident], capture_output=True)
        run("xcrun", "simctl", "launch", u, ident, env=env)
        time.sleep(40 if i == 0 else 14)
        run("xcrun", "simctl", "io", u, "screenshot", "saida-prints/%s-%s.png" % (rot, nome))
        print("ok", rot, nome)
    run("xcrun", "simctl", "shutdown", u)
