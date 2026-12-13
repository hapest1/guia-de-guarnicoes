import base64, glob, json, os, re, subprocess, time
os.makedirs("saida-prints", exist_ok=True)
run = lambda *a, **k: subprocess.run(a, check=True, capture_output=True, text=True, **k).stdout
APP = glob.glob("dd/Build/Products/Release-iphonesimulator/*.app")[0]
CENAS = {  # nome: (página, o que fazer depois de abrir: "topo:<seletor>" ou "busca:<texto>")
    "1-inicio": ("/index.html", "busca:rio"),
    "1-inicio-b": ("/index.html", "busca:santa"),
    "2-ficha": ("/manaus-am.html", ""),
    "3-calculadora": ("/calculadora-de-transferencia.html?o=rio-de-janeiro-rj&d=manaus-am&qa=2", "aviso"),
    "4-mapa": ("/locais-de-servir.html", "topo:.ls-mapcard"),
    "5-descontos": ("/descontos/manaus-am.html", ""),
    "6-salvos": ("/salvos.html", ""),
}
SALVOS = {"iphone": ["manaus-am", "santa-maria-rs", "campo-grande-ms", "rio-de-janeiro-rj"],
          "ipad": ["manaus-am", "santa-maria-rs", "campo-grande-ms", "rio-de-janeiro-rj", "brasilia-df", "curitiba-pr", "recife-pe", "resende-rj", "porto-alegre-rs", "belem-pa", "natal-rn", "fortaleza-ce", "boa-vista-rr", "salvador-ba", "sao-paulo-sp"]}
JS = """(function(){var alvo=%s,faz=%s,salvos=%s,P=(window.Capacitor&&Capacitor.Plugins)||{};
if(!sessionStorage.getItem('cena')){sessionStorage.setItem('cena','1');
var ir=function(){location.replace(alvo)};
if(P.Preferences)P.Preferences.set({key:'gg_recentes',value:'[]'}).then(function(){return P.Preferences.set({key:'gg_salvos',value:JSON.stringify(salvos)})}).then(ir,ir);else ir();return}
function rola(){var h=document.querySelector('header.top').getBoundingClientRect().bottom,e;
if(faz.indexOf('topo:')===0){e=document.querySelector(faz.slice(5));scrollTo({top:e.getBoundingClientRect().top+scrollY-h-16,behavior:'instant'})}
else if(faz==='aviso'){e=[].filter.call(document.querySelectorAll('#res *,#res ~ *'),function(x){return x.offsetHeight&&/^\\s*Estimativa n/.test(x.textContent)})[0];scrollTo({top:e.getBoundingClientRect().top+scrollY-innerHeight-2,behavior:'instant'})}
else if(faz.indexOf('busca:')===0){var i=document.getElementById('bz-q');i.value=faz.slice(6);i.dispatchEvent(new Event('input',{bubbles:true}))}}
if(faz)addEventListener('load',function(){[1500,4000,7000].forEach(function(t){setTimeout(rola,t)})})})();"""
disp = json.loads(run("xcrun", "simctl", "list", "devices", "available", "-j"))["devices"]
todos = [(r, d["name"], d["udid"]) for r, l in disp.items() for d in l]
print("\n".join(sorted({n for _, n, _ in todos})))
def acha(padrao):
    c = sorted((r, n, u) for r, n, u in todos if re.search(padrao, n))
    return c[-1]
for rot, padrao in (("iphone", r"iPhone 1\d Pro Max"), ) if os.environ.get("SO_INICIO") else (("iphone", r"iPhone 1\d Pro Max"), ("ipad", r"iPad Pro 13")):
    r, n, u = acha(padrao); print(rot, r, n)
    run("xcrun", "simctl", "boot", u); run("xcrun", "simctl", "bootstatus", u, "-b")
    run("xcrun", "simctl", "spawn", u, "defaults", "write", "-g", "AppleLanguages", "-array", "pt-BR")
    run("xcrun", "simctl", "spawn", u, "defaults", "write", "-g", "AppleLocale", "pt_BR")
    run("xcrun", "simctl", "shutdown", u); run("xcrun", "simctl", "boot", u); run("xcrun", "simctl", "bootstatus", u, "-b")
    run("xcrun", "simctl", "ui", u, "appearance", "light")
    run("xcrun", "simctl", "status_bar", u, "override", "--time", "9:41", "--dataNetwork", "wifi", "--wifiMode", "active", "--wifiBars", "3", "--cellularMode", "active", "--cellularBars", "4", "--batteryState", "discharging", "--batteryLevel", "100")
    run("xcrun", "simctl", "install", u, APP)
    ident = run("/usr/libexec/PlistBuddy", "-c", "Print CFBundleIdentifier", APP + "/Info.plist").strip()
    for i, (nome, (pag, sel)) in enumerate(CENAS.items()):
        if os.environ.get("SO_INICIO") and not nome.startswith("1-"): continue
        js = JS % (json.dumps(pag), json.dumps(sel), json.dumps(SALVOS[rot]))
        env = dict(os.environ, SIMCTL_CHILD_CENA_JS=base64.b64encode(js.encode()).decode())
        subprocess.run(["xcrun", "simctl", "terminate", u, ident], capture_output=True)
        run("xcrun", "simctl", "launch", u, ident, env=env)
        time.sleep(40 if i == 0 else 20)
        arq = "saida-prints/%s-%s.png" % (rot, nome)
        for _ in range(4):   # de vez em quando o simulador devolve a tela preta (arquivo minúsculo): espera e repete
            run("xcrun", "simctl", "io", u, "screenshot", arq)
            if os.path.getsize(arq) > 200000: break
            time.sleep(8)
        print("ok", rot, nome)
    run("xcrun", "simctl", "shutdown", u)
