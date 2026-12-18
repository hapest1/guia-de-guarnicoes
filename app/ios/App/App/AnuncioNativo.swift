import UIKit
import WebKit
import Capacitor
import GoogleMobileAds

// Anúncio nativo avançado do AdMob na página da cidade (um por página).
//
// Por que não usar o anúncio nativo do @capacitor-community/admob: ele só acompanha a rolagem de uma caixa
// interna com overflow, e aqui quem rola é a página inteira. Além disso, a etiqueta dele é fixa em inglês.
// Aqui o anúncio fica DENTRO da área de rolagem do WKWebView: anda junto com o texto, quadro a quadro, e
// arrastar o dedo em cima dele rola a página normalmente. O SDK do Google é o mesmo do banner.
//
// Quem decide quando pedir, onde pôr e quando esconder é a página (app/anuncio-nativo.js), sempre depois do
// pedido de consentimento feito em abas.js.

@objc(AnuncioNativoPlugin)
final class AnuncioNativoPlugin: CAPPlugin, CAPBridgedPlugin {
    let identifier = "AnuncioNativoPlugin"
    let jsName = "AnuncioNativo"
    let pluginMethods: [CAPPluginMethod] = [
        CAPPluginMethod(name: "carregar", returnType: CAPPluginReturnPromise),
        CAPPluginMethod(name: "medir", returnType: CAPPluginReturnPromise),
        CAPPluginMethod(name: "posicionar", returnType: CAPPluginReturnPromise),
        CAPPluginMethod(name: "esconder", returnType: CAPPluginReturnPromise),
        CAPPluginMethod(name: "remover", returnType: CAPPluginReturnPromise)
    ]

    private var pagina = ""                 // código da página dona do anúncio
    private var pedido: CAPPluginCall?
    private var carregador: AdLoader?
    private var cartao: CartaoDeAnuncio?
    private let recorte = RecorteDoAnuncio()
    private var lugar = CGRect.zero         // posição do anúncio no documento
    private var topo: CGFloat = 0           // faixa do cabeçalho fixo da página
    private var base: CGFloat = 0           // faixa do banner, embaixo
    private var visivel = false
    private var observadores: [NSKeyValueObservation] = []
    private var caminho: String?

    override func load() {
        DispatchQueue.main.async { [weak self] in self?.observar() }
    }

    private func observar() {
        guard let webView = bridge?.webView, observadores.isEmpty else { return }
        recorte.isHidden = true
        webView.scrollView.addSubview(recorte)
        let acompanhar: () -> Void = { [weak self] in self?.encaixar() }
        observadores = [
            webView.scrollView.observe(\.contentOffset) { _, _ in acompanhar() },
            webView.scrollView.observe(\.bounds) { _, _ in acompanhar() },
            webView.scrollView.observe(\.zoomScale) { _, _ in acompanhar() },
            // Mudou de página: o anúncio da página anterior some na hora
            webView.observe(\.url) { [weak self] webView, _ in
                guard let self = self, webView.url?.path != self.caminho else { return }
                self.caminho = webView.url?.path
                self.visivel = false
                self.encaixar()
            }
        ]
        caminho = webView.url?.path
    }

    // MARK: Chamadas da página

    @objc func carregar(_ call: CAPPluginCall) {
        guard let pagina = call.getString("pagina"), let adId = call.getString("adId"), !adId.isEmpty,
              let largura = call.getDouble("largura"), largura >= 200 else {
            call.reject("Parâmetros inválidos")
            return
        }
        DispatchQueue.main.async {
            self.observar()
            self.limpar()
            self.pagina = pagina
            self.lugar.size.width = CGFloat(largura)
            self.pedido = call

            let opcoes = NativeAdViewAdOptions()
            opcoes.preferredAdChoicesPosition = .topRightCorner
            let video = VideoOptions()
            video.shouldStartMuted = true
            let carregador = AdLoader(adUnitID: adId, rootViewController: self.bridge?.viewController,
                                      adTypes: [.native], options: [opcoes, video])
            carregador.delegate = self
            self.carregador = carregador
            carregador.load(Request())
        }
    }

    @objc func medir(_ call: CAPPluginCall) {
        DispatchQueue.main.async {
            guard call.getString("pagina") == self.pagina, let cartao = self.cartao, let largura = call.getDouble("largura") else {
                call.reject("Sem anúncio")
                return
            }
            call.resolve(["altura": Double(cartao.montar(largura: CGFloat(largura)))])
        }
    }

    /// Devolve ok=false quando o anúncio já não é desta página (ela precisa pedir outro).
    @objc func posicionar(_ call: CAPPluginCall) {
        DispatchQueue.main.async {
            guard call.getString("pagina") == self.pagina, let cartao = self.cartao else {
                call.resolve(["ok": false])
                return
            }
            let largura = CGFloat(call.getDouble("largura") ?? 0)
            self.lugar = CGRect(x: CGFloat(call.getDouble("x") ?? 0), y: CGFloat(call.getDouble("y") ?? 0),
                                width: largura, height: cartao.montar(largura: largura))
            self.topo = CGFloat(call.getDouble("topo") ?? 0)
            self.base = CGFloat(call.getDouble("base") ?? 0)
            self.visivel = true
            self.encaixar()
            call.resolve(["ok": true])
        }
    }

    @objc func esconder(_ call: CAPPluginCall) {
        DispatchQueue.main.async {
            if call.getString("pagina") == self.pagina {
                self.visivel = false
                self.encaixar()
            }
            call.resolve()
        }
    }

    @objc func remover(_ call: CAPPluginCall) {
        DispatchQueue.main.async {
            if call.getString("pagina") == self.pagina { self.limpar() }
            call.resolve()
        }
    }

    // MARK: Encaixe

    /// O recorte cobre só a parte livre da tela (entre o cabeçalho fixo e o banner) e o anúncio fica parado no
    /// documento. Assim ele passa por baixo do cabeçalho, como o texto, e nunca por cima dele.
    private func encaixar() {
        guard let rolagem = bridge?.webView?.scrollView, let cartao = cartao else {
            recorte.isHidden = true
            return
        }
        let livre = CGRect(x: rolagem.contentOffset.x, y: rolagem.contentOffset.y + topo,
                           width: rolagem.bounds.width, height: max(0, rolagem.bounds.height - topo - base))
        // Com a página ampliada (pinça) o anúncio não acompanha a escala: fica escondido até voltar ao normal
        let ampliada = abs(rolagem.zoomScale - 1) > 0.01
        guard visivel, !ampliada, livre.height > 0, livre.intersects(lugar) else {
            recorte.isHidden = true
            return
        }
        CATransaction.begin()
        CATransaction.setDisableActions(true)
        recorte.frame = livre
        cartao.frame = lugar.offsetBy(dx: -livre.minX, dy: -livre.minY)
        recorte.isHidden = false
        if rolagem.subviews.last !== recorte { rolagem.bringSubviewToFront(recorte) }
        CATransaction.commit()
    }

    private func limpar() {
        pedido?.reject("Pedido cancelado")
        pedido = nil
        carregador?.delegate = nil
        carregador = nil
        cartao?.nativeAd = nil
        cartao?.removeFromSuperview()
        cartao = nil
        visivel = false
        recorte.isHidden = true
    }
}

extension AnuncioNativoPlugin: NativeAdLoaderDelegate {
    func adLoader(_ adLoader: AdLoader, didReceive nativeAd: NativeAd) {
        guard adLoader === carregador else { return }
        nativeAd.rootViewController = bridge?.viewController
        let novo = CartaoDeAnuncio(anuncio: nativeAd)
        cartao = novo
        recorte.addSubview(novo)
        let altura = novo.montar(largura: lugar.width)
        pedido?.resolve(["altura": Double(altura)])
        pedido = nil
    }

    func adLoader(_ adLoader: AdLoader, didFailToReceiveAdWithError error: Error) {
        guard adLoader === carregador else { return }
        pedido?.reject(error.localizedDescription)
        pedido = nil
        carregador = nil
    }
}

/// Deixa passar para a página os toques fora do anúncio.
private final class RecorteDoAnuncio: UIView {
    override init(frame: CGRect) {
        super.init(frame: frame)
        clipsToBounds = true
        backgroundColor = .clear
    }

    required init?(coder: NSCoder) { fatalError("init(coder:) não é usado") }

    override func hitTest(_ point: CGPoint, with event: UIEvent?) -> UIView? {
        let alvo = super.hitTest(point, with: event)
        return alvo === self ? nil : alvo
    }
}

/// Cartão do anúncio: faixa com a etiqueta "Anúncio" (o canto direito fica livre para o AdChoices, que o SDK
/// põe sozinho), ícone, título, anunciante, imagem ou vídeo, texto e botão.
private final class CartaoDeAnuncio: NativeAdView {
    private let etiqueta = UILabel()
    private let icone = UIImageView()
    private let titulo = UILabel()
    private let anunciante = UILabel()
    private let midia = MediaView()
    private let texto = UILabel()
    private let botao = UILabel()
    private var proporcao: CGFloat = 16.0 / 9.0

    init(anuncio: NativeAd) {
        super.init(frame: .zero)
        let tinta = UIColor(red: 0.118, green: 0.141, blue: 0.102, alpha: 1)
        let verde = UIColor(red: 0.173, green: 0.353, blue: 0.216, alpha: 1)

        backgroundColor = .white
        clipsToBounds = true
        layer.cornerRadius = 10
        layer.borderWidth = 1
        layer.borderColor = UIColor(red: 0.76, green: 0.78, blue: 0.73, alpha: 1).cgColor

        etiqueta.text = "Anúncio"
        etiqueta.font = .systemFont(ofSize: 12, weight: .bold)
        etiqueta.textAlignment = .center
        etiqueta.textColor = tinta
        etiqueta.backgroundColor = UIColor(red: 0.867, green: 0.690, blue: 0.353, alpha: 1)
        etiqueta.layer.cornerRadius = 4
        etiqueta.clipsToBounds = true
        addSubview(etiqueta)

        icone.image = anuncio.icon?.image
        icone.isHidden = icone.image == nil
        icone.contentMode = .scaleAspectFit
        icone.layer.cornerRadius = 8
        icone.clipsToBounds = true
        addSubview(icone)

        titulo.text = anuncio.headline
        titulo.font = .systemFont(ofSize: 17, weight: .semibold)
        titulo.textColor = tinta
        titulo.numberOfLines = 2
        addSubview(titulo)

        anunciante.text = anuncio.advertiser ?? anuncio.store
        anunciante.isHidden = (anunciante.text ?? "").isEmpty
        anunciante.font = .systemFont(ofSize: 13)
        anunciante.textColor = .darkGray
        addSubview(anunciante)

        midia.mediaContent = anuncio.mediaContent
        midia.contentMode = .scaleAspectFit
        midia.backgroundColor = UIColor(white: 0.95, alpha: 1)
        if anuncio.mediaContent.aspectRatio > 0 { proporcao = anuncio.mediaContent.aspectRatio }
        addSubview(midia)

        texto.text = anuncio.body
        texto.isHidden = (texto.text ?? "").isEmpty
        texto.font = .systemFont(ofSize: 15)
        texto.textColor = tinta
        texto.numberOfLines = 3
        addSubview(texto)

        // Sem toque próprio: quem trata o toque é o SDK do Google
        botao.text = anuncio.callToAction
        botao.isHidden = (botao.text ?? "").isEmpty
        botao.font = .systemFont(ofSize: 16, weight: .semibold)
        botao.textAlignment = .center
        botao.textColor = .white
        botao.backgroundColor = verde
        botao.layer.cornerRadius = 8
        botao.clipsToBounds = true
        botao.adjustsFontSizeToFitWidth = true
        botao.minimumScaleFactor = 0.8
        botao.isUserInteractionEnabled = false
        addSubview(botao)

        iconView = icone
        headlineView = titulo
        if anuncio.advertiser != nil { advertiserView = anunciante } else if anuncio.store != nil { storeView = anunciante }
        mediaView = midia
        bodyView = texto
        callToActionView = botao
        nativeAd = anuncio   // por último: é o que liga toques, AdChoices e contagem
    }

    required init?(coder: NSCoder) { fatalError("init(coder:) não é usado") }

    /// Distribui os elementos na largura pedida e devolve a altura do cartão.
    @discardableResult
    func montar(largura: CGFloat) -> CGFloat {
        let m: CGFloat = 12
        let util = max(0, largura - 2 * m)
        func altura(_ r: UILabel, _ l: CGFloat) -> CGFloat {
            return r.isHidden ? 0 : ceil(r.sizeThatFits(CGSize(width: l, height: .greatestFiniteMagnitude)).height)
        }

        etiqueta.frame = CGRect(x: m, y: 10, width: ceil(etiqueta.intrinsicContentSize.width) + 14, height: 22)
        var y: CGFloat = 42

        let lado: CGFloat = icone.isHidden ? 0 : 44
        let x = m + (lado > 0 ? lado + 10 : 0)
        let hTitulo = altura(titulo, largura - m - x), hAnunciante = altura(anunciante, largura - m - x)
        icone.frame = CGRect(x: m, y: y, width: lado, height: lado)
        titulo.frame = CGRect(x: x, y: y, width: largura - m - x, height: hTitulo)
        anunciante.frame = CGRect(x: x, y: y + hTitulo + 2, width: largura - m - x, height: hAnunciante)
        y += max(lado, hTitulo + (hAnunciante > 0 ? hAnunciante + 2 : 0)) + 10

        // Imagem inteira, sem cortar nem esticar. 120 pt é o mínimo do Google para vídeo.
        let hMidia = min(max(util / proporcao, 120), 300)
        midia.frame = CGRect(x: m, y: y, width: util, height: hMidia)
        y += hMidia + 10

        let hTexto = altura(texto, util)
        if hTexto > 0 {
            texto.frame = CGRect(x: m, y: y, width: util, height: hTexto)
            y += hTexto + 12
        }
        if !botao.isHidden {
            botao.frame = CGRect(x: m, y: y, width: util, height: 46)
            y += 46 + m
        }
        return ceil(y)
    }
}
