import UIKit
import WebKit
import StoreKit
import Capacitor

class SceneDelegate: UIResponder, UIWindowSceneDelegate {
    var window: UIWindow?

    func scene(_ scene: UIScene, willConnectTo session: UISceneSession, options connectionOptions: UIScene.ConnectionOptions) {
        guard let windowScene = scene as? UIWindowScene else { return }

        window = UIWindow(windowScene: windowScene)
        window?.rootViewController = GuiaContainerViewController()
        window?.makeKeyAndVisible()

        SceneDelegateProxy.shared.scene(scene, willConnectTo: session, options: connectionOptions)
    }

    func scene(_ scene: UIScene, openURLContexts URLContexts: Set<UIOpenURLContext>) {
        SceneDelegateProxy.shared.scene(scene, openURLContexts: URLContexts)
    }

    func scene(_ scene: UIScene, continue userActivity: NSUserActivity) {
        SceneDelegateProxy.shared.scene(scene, continue: userActivity)
    }
}

// MARK: - Conteúdo (fichas, guias e ferramentas embutidos no app)

/// Tela de conteúdo. Avisa as páginas de que a navegação principal é nativa
/// (para não desenharem a barra de abas em HTML) e liga o gesto de voltar do iOS.
final class GuiaBridgeViewController: CAPBridgeViewController {
    override func capacitorDidLoad() {
        super.capacitorDidLoad()
        let aviso = WKUserScript(source: "window.GG_NATIVO={abas:true,alturaAbas:49};",
                                 injectionTime: .atDocumentStart,
                                 forMainFrameOnly: true)
        webView?.configuration.userContentController.addUserScript(aviso)
        webView?.allowsBackForwardNavigationGestures = true
    }
}

// MARK: - Navegação principal nativa

/// Raiz do app: conteúdo em cima, barra de abas nativa embaixo.
/// A barra é montada com botões do UIKit (e não com UITabBar) para ter sempre 49 pt de altura,
/// em qualquer versão do iOS: o anúncio fica encostado logo acima dela.
final class GuiaContainerViewController: UIViewController {

    private struct Aba {
        let titulo: String
        let icone: String
        let caminho: String?      // nil = abre o menu "Mais"
        let prefixos: [String]    // caminhos em que a aba aparece selecionada
    }

    private let abas: [Aba] = [
        Aba(titulo: "Início", icone: "house", caminho: "/index.html", prefixos: []),
        Aba(titulo: "Mapa", icone: "map", caminho: "/locais-de-servir.html", prefixos: ["/locais-de-servir"]),
        Aba(titulo: "Rota", icone: "arrow.triangle.turn.up.right.diamond", caminho: "/planejamento-de-rota.html", prefixos: ["/planejamento-de-rota"]),
        Aba(titulo: "Salvos", icone: "bookmark", caminho: "/salvos.html", prefixos: ["/salvos"]),
        Aba(titulo: "Mais", icone: "ellipsis.circle", caminho: nil, prefixos: [])
    ]

    private let bridgeVC = GuiaBridgeViewController()
    private let barra = UIView()
    private var botoes: [UIButton] = []
    private static let alturaBarra: CGFloat = 49
    private var observacaoURL: NSKeyValueObservation?
    private var abaAtual = 0

    private let fundo = UIColor(red: 0.925, green: 0.937, blue: 0.906, alpha: 1)   // #ECEFE7
    private let verde = UIColor(red: 0.173, green: 0.353, blue: 0.216, alpha: 1)   // #2C5A37
    private let cinza = UIColor(red: 0.345, green: 0.384, blue: 0.310, alpha: 1)   // #58624F
    // Barra de abas com as cores da marca Bizu da Tropa (iguais às do cabeçalho das páginas)
    private let fundoBarra = UIColor(red: 0.067, green: 0.149, blue: 0.102, alpha: 1)   // #11261A
    private let ouro = UIColor(red: 0.867, green: 0.690, blue: 0.353, alpha: 1)         // #DDB05A
    private let apagado = UIColor(red: 0.725, green: 0.780, blue: 0.706, alpha: 1)      // #B9C7B4

    override var childForStatusBarStyle: UIViewController? { return bridgeVC }
    override var childForStatusBarHidden: UIViewController? { return bridgeVC }

    override func viewDidLoad() {
        super.viewDidLoad()
        overrideUserInterfaceStyle = .light
        view.backgroundColor = fundo

        addChild(bridgeVC)
        let conteudo: UIView = bridgeVC.view
        conteudo.translatesAutoresizingMaskIntoConstraints = false
        view.addSubview(conteudo)

        barra.backgroundColor = fundoBarra
        barra.translatesAutoresizingMaskIntoConstraints = false
        view.addSubview(barra)

        let linha = UIView()
        linha.backgroundColor = ouro
        linha.translatesAutoresizingMaskIntoConstraints = false
        barra.addSubview(linha)

        for (i, aba) in abas.enumerated() {
            var atributos = AttributeContainer()
            atributos.font = UIFont.systemFont(ofSize: 10, weight: .medium)
            var config = UIButton.Configuration.plain()
            config.image = UIImage(systemName: aba.icone,
                                   withConfiguration: UIImage.SymbolConfiguration(pointSize: 19, weight: .regular))
            config.imagePlacement = .top
            config.imagePadding = 3
            config.attributedTitle = AttributedString(aba.titulo, attributes: atributos)
            config.contentInsets = NSDirectionalEdgeInsets(top: 4, leading: 0, bottom: 2, trailing: 0)
            let botao = UIButton(configuration: config)
            botao.tag = i
            botao.accessibilityLabel = aba.titulo
            botao.addTarget(self, action: #selector(tocouAba(_:)), for: .touchUpInside)
            botoes.append(botao)
        }
        let pilha = UIStackView(arrangedSubviews: botoes)
        pilha.axis = .horizontal
        pilha.distribution = .fillEqually
        pilha.translatesAutoresizingMaskIntoConstraints = false
        barra.addSubview(pilha)
        marcarAba(0)

        NSLayoutConstraint.activate([
            conteudo.topAnchor.constraint(equalTo: view.topAnchor),
            conteudo.leadingAnchor.constraint(equalTo: view.leadingAnchor),
            conteudo.trailingAnchor.constraint(equalTo: view.trailingAnchor),
            conteudo.bottomAnchor.constraint(equalTo: barra.topAnchor),
            barra.leadingAnchor.constraint(equalTo: view.leadingAnchor),
            barra.trailingAnchor.constraint(equalTo: view.trailingAnchor),
            barra.bottomAnchor.constraint(equalTo: view.bottomAnchor),
            pilha.topAnchor.constraint(equalTo: barra.topAnchor),
            pilha.leadingAnchor.constraint(equalTo: view.safeAreaLayoutGuide.leadingAnchor),
            pilha.trailingAnchor.constraint(equalTo: view.safeAreaLayoutGuide.trailingAnchor),
            pilha.bottomAnchor.constraint(equalTo: view.safeAreaLayoutGuide.bottomAnchor),
            pilha.heightAnchor.constraint(equalToConstant: GuiaContainerViewController.alturaBarra),
            linha.topAnchor.constraint(equalTo: barra.topAnchor),
            linha.leadingAnchor.constraint(equalTo: barra.leadingAnchor),
            linha.trailingAnchor.constraint(equalTo: barra.trailingAnchor),
            linha.heightAnchor.constraint(equalToConstant: 0.5)
        ])
        bridgeVC.didMove(toParent: self)

        // A aba selecionada acompanha a página aberta (links, gesto de voltar etc.)
        observacaoURL = bridgeVC.webView?.observe(\.url, options: [.new]) { [weak self] webView, _ in
            let caminho = webView.url?.path ?? ""
            DispatchQueue.main.async { self?.sincronizarAba(caminho: caminho) }
        }

        // Pedido de avaliação: conta os dias de uso e, na hora certa, deixa o iOS mostrar a folha de estrelas
        NotificationCenter.default.addObserver(self, selector: #selector(appFicouAtivo),
                                               name: UIApplication.didBecomeActiveNotification, object: nil)
    }

    @objc private func appFicouAtivo() {
        PedidoDeAvaliacao.registrarUso()
        NSObject.cancelPreviousPerformRequests(withTarget: self, selector: #selector(pedirAvaliacao), object: nil)
        perform(#selector(pedirAvaliacao), with: nil, afterDelay: 4)
    }

    /// Roda 4 s depois de o app ficar ativo, para o pedido não cair em cima da abertura nem de um menu aberto.
    @objc private func pedirAvaliacao() {
        guard presentedViewController == nil,
              UIApplication.shared.applicationState == .active,
              let cena = view.window?.windowScene,
              PedidoDeAvaliacao.estaNaHora() else { return }
        PedidoDeAvaliacao.marcarPedido()
        SKStoreReviewController.requestReview(in: cena)
    }

    private func sincronizarAba(caminho: String) {
        var nova = 0
        for (i, aba) in abas.enumerated() where aba.prefixos.contains(where: { caminho.hasPrefix($0) }) {
            nova = i
        }
        marcarAba(nova)
    }

    private func marcarAba(_ indice: Int) {
        abaAtual = indice
        for (i, botao) in botoes.enumerated() {
            botao.tintColor = (i == indice) ? ouro : apagado
            botao.accessibilityTraits = (i == indice) ? [.button, .selected] : [.button]
        }
    }

    private func navegar(_ caminho: String) {
        let destino = caminho.replacingOccurrences(of: "\"", with: "")
        bridgeVC.webView?.evaluateJavaScript("window.location.href=\"\(destino)\";", completionHandler: nil)
    }

    @objc private func tocouAba(_ botao: UIButton) {
        let aba = abas[botao.tag]
        guard let caminho = aba.caminho else {
            abrirMais()
            return
        }
        marcarAba(botao.tag)
        navegar(caminho)
    }

    private func abrirMais() {
        let mais = MaisViewController(style: .insetGrouped)
        mais.aoEscolher = { [weak self] acao in self?.executar(acao) }
        let nav = UINavigationController(rootViewController: mais)
        nav.overrideUserInterfaceStyle = .light
        nav.view.tintColor = verde
        nav.modalPresentationStyle = .pageSheet
        if let folha = nav.sheetPresentationController {
            folha.detents = [.medium(), .large()]
            folha.prefersGrabberVisible = true
        }
        present(nav, animated: true, completion: nil)
    }

    private func executar(_ acao: MaisViewController.Acao) {
        switch acao {
        case .pagina(let caminho):
            navegar(caminho)
        case .externo(let endereco):
            guard let url = URL(string: endereco) else { return }
            UIApplication.shared.open(url, options: [:], completionHandler: nil)
        case .email(let endereco):
            guard let url = URL(string: "mailto:" + endereco) else { return }
            UIApplication.shared.open(url, options: [:]) { [weak self] abriu in
                if !abriu { self?.mostrarEmail(endereco) }
            }
        case .ajustes:
            guard let url = URL(string: UIApplication.openSettingsURLString) else { return }
            UIApplication.shared.open(url, options: [:], completionHandler: nil)
        }
    }

    /// Sem app de e-mail configurado: mostra o endereço e deixa copiar.
    private func mostrarEmail(_ endereco: String) {
        let alerta = UIAlertController(title: "Contato", message: endereco, preferredStyle: .alert)
        alerta.addAction(UIAlertAction(title: "Copiar e-mail", style: .default) { _ in
            UIPasteboard.general.string = endereco
        })
        alerta.addAction(UIAlertAction(title: "Fechar", style: .cancel, handler: nil))
        present(alerta, animated: true, completion: nil)
    }
}

// MARK: - Menu "Mais" (ferramentas, Comandos Militares, sobre e contato)

final class MaisViewController: UITableViewController {

    enum Acao {
        case pagina(String)
        case externo(String)
        case email(String)
        case ajustes
    }

    private struct Linha {
        let titulo: String
        let icone: String
        let acao: Acao
    }

    private struct Secao {
        let titulo: String
        let rodape: String?
        let linhas: [Linha]
    }

    static let emailSuporte = "guiadeguarnicoes@gmail.com"

    var aoEscolher: ((Acao) -> Void)?

    private let secoes: [Secao] = [
        Secao(titulo: "Bizu da Tropa", rodape: nil, linhas: [
            Linha(titulo: "Avante, Tropa! (beta)", icone: "flag", acao: .pagina("/tropa/index.html")),
            Linha(titulo: "Descontos para militares", icone: "tag", acao: .pagina("/descontos/index.html")),
            Linha(titulo: "Grupo de Descontos no WhatsApp", icone: "bubble.left.and.bubble.right", acao: .externo("https://chat.whatsapp.com/CTZpjU8yaYk1C16O4dhZnE")),
            Linha(titulo: "Bizu do futuro Soldado", icone: "person", acao: .pagina("/bizu-do-futuro-soldado.html"))
        ]),
        Secao(titulo: "Ferramentas", rodape: nil, linhas: [
            Linha(titulo: "Calculadora de Transferência", icone: "plus.forwardslash.minus", acao: .pagina("/calculadora-de-transferencia.html")),
            Linha(titulo: "Calculadora de Ajuda de Custo", icone: "banknote", acao: .pagina("/calculadora-de-ajuda-de-custo.html")),
            Linha(titulo: "Comparar guarnições", icone: "arrow.left.arrow.right", acao: .pagina("/comparar.html")),
            Linha(titulo: "Checklist da chegada", icone: "checklist", acao: .pagina("/checklist-da-chegada.html")),
            Linha(titulo: "Hotéis de Trânsito", icone: "bed.double", acao: .pagina("/hoteis-de-transito.html")),
            Linha(titulo: "Guias da mudança", icone: "book", acao: .pagina("/guias/index.html"))
        ]),
        Secao(titulo: "Soldo e carreira", rodape: nil, linhas: [
            Linha(titulo: "Comparador de Soldo", icone: "chart.line.uptrend.xyaxis", acao: .pagina("/comparador-de-soldo.html")),
            Linha(titulo: "Soldo Líquido", icone: "creditcard", acao: .pagina("/soldo-liquido.html")),
            Linha(titulo: "Teste Físico", icone: "stopwatch", acao: .pagina("/teste-fisico.html")),
            Linha(titulo: "Previsão de Reserva", icone: "calendar", acao: .pagina("/previsao-de-reserva.html")),
            Linha(titulo: "Diárias", icone: "briefcase", acao: .pagina("/diarias.html")),
            Linha(titulo: "Compensação do Temporário", icone: "dollarsign.circle", acao: .pagina("/compensacao-do-temporario.html")),
            Linha(titulo: "Gratificação de Representação", icone: "rosette", acao: .pagina("/gratificacao-de-representacao.html")),
            Linha(titulo: "Verbas da Inatividade", icone: "rectangle.portrait.and.arrow.right", acao: .pagina("/verbas-da-inatividade.html"))
        ]),
        Secao(titulo: "Guia de Guarnições", rodape: nil, linhas: [
            Linha(titulo: "CMA · Amazônia", icone: "mappin.and.ellipse", acao: .pagina("/index.html#cma")),
            Linha(titulo: "CMAO · Amazônia Oriental", icone: "mappin.and.ellipse", acao: .pagina("/index.html#cmao")),
            Linha(titulo: "CMNE · Nordeste", icone: "mappin.and.ellipse", acao: .pagina("/index.html#cmne")),
            Linha(titulo: "CMP · Planalto", icone: "mappin.and.ellipse", acao: .pagina("/index.html#cmp")),
            Linha(titulo: "CML · Leste", icone: "mappin.and.ellipse", acao: .pagina("/index.html#cml")),
            Linha(titulo: "CMSE · Sudeste", icone: "mappin.and.ellipse", acao: .pagina("/index.html#cmse")),
            Linha(titulo: "CMO · Oeste", icone: "mappin.and.ellipse", acao: .pagina("/index.html#cmo")),
            Linha(titulo: "CMS · Sul", icone: "mappin.and.ellipse", acao: .pagina("/index.html#cms"))
        ]),
        Secao(titulo: "Sobre e contato",
              rodape: "Bizu da Tropa é independente, feito por e para militares e suas famílias. Não é publicação oficial do Exército Brasileiro nem de nenhuma Força.",
              linhas: [
            Linha(titulo: "Sobre o Bizu da Tropa", icone: "info.circle", acao: .pagina("/sobre.html")),
            Linha(titulo: "Fale conosco por e-mail", icone: "envelope", acao: .email(MaisViewController.emailSuporte)),
            Linha(titulo: "Contribua", icone: "square.and.pencil", acao: .pagina("/contribuir.html")),
            Linha(titulo: "Política de privacidade", icone: "hand.raised", acao: .pagina("/privacidade.html")),
            Linha(titulo: "Permissões do app", icone: "gearshape", acao: .ajustes)
        ])
    ]

    override func viewDidLoad() {
        super.viewDidLoad()
        title = "Mais"
        tableView.register(UITableViewCell.self, forCellReuseIdentifier: "linha")
        navigationItem.rightBarButtonItem = UIBarButtonItem(barButtonSystemItem: .close, target: self, action: #selector(fechar))
    }

    @objc private func fechar() {
        dismiss(animated: true, completion: nil)
    }

    override func numberOfSections(in tableView: UITableView) -> Int {
        return secoes.count
    }

    override func tableView(_ tableView: UITableView, numberOfRowsInSection section: Int) -> Int {
        return secoes[section].linhas.count
    }

    override func tableView(_ tableView: UITableView, titleForHeaderInSection section: Int) -> String? {
        return secoes[section].titulo
    }

    override func tableView(_ tableView: UITableView, titleForFooterInSection section: Int) -> String? {
        guard let rodape = secoes[section].rodape else { return nil }
        let info = Bundle.main.infoDictionary
        let versao = (info?["CFBundleShortVersionString"] as? String) ?? ""
        return rodape + "\n\nVersão " + versao
    }

    override func tableView(_ tableView: UITableView, cellForRowAt indexPath: IndexPath) -> UITableViewCell {
        let celula = tableView.dequeueReusableCell(withIdentifier: "linha", for: indexPath)
        let linha = secoes[indexPath.section].linhas[indexPath.row]
        var conteudo = celula.defaultContentConfiguration()
        conteudo.text = linha.titulo
        conteudo.image = UIImage(systemName: linha.icone) ?? UIImage(systemName: "circle")
        celula.contentConfiguration = conteudo
        celula.accessoryType = .disclosureIndicator
        return celula
    }

    override func tableView(_ tableView: UITableView, didSelectRowAt indexPath: IndexPath) {
        tableView.deselectRow(at: indexPath, animated: true)
        let acao = secoes[indexPath.section].linhas[indexPath.row].acao
        let escolher = aoEscolher
        dismiss(animated: true) { escolher?(acao) }
    }
}

// MARK: - Pedido de avaliação na App Store

/// Quando pedir a avaliação (a folha de estrelas do próprio iOS, sem sair do app).
/// O iOS decide se a folha aparece e limita a 3 vezes por ano. Aqui fica só a regra de quando tentar:
/// a partir do 4º dia de uso, com 7 dias ou mais desde a primeira abertura, uma vez por versão do app
/// e com 120 dias ou mais entre um pedido e outro.
/// A contagem fica num arquivo pequeno do próprio app (Application Support) e não sai do aparelho.
enum PedidoDeAvaliacao {
    static let diasDeUsoMinimos = 4
    static let diasDesdeOInicio = 7
    static let diasEntrePedidos = 120

    private struct Registro: Codable {
        var diasDeUso: Int = 0
        var ultimoDia: String = ""
        var primeiroUso: Date?
        var ultimoPedido: Date?
        var versaoDoPedido: String = ""
    }

    private static var versao: String {
        return (Bundle.main.object(forInfoDictionaryKey: "CFBundleShortVersionString") as? String) ?? ""
    }

    private static var arquivo: URL? {
        guard let pasta = FileManager.default.urls(for: .applicationSupportDirectory, in: .userDomainMask).first else { return nil }
        return pasta.appendingPathComponent("avaliacao.json")
    }

    private static func ler() -> Registro {
        guard let url = arquivo,
              let dados = try? Data(contentsOf: url),
              let registro = try? JSONDecoder().decode(Registro.self, from: dados) else { return Registro() }
        return registro
    }

    private static func gravar(_ registro: Registro) {
        guard let url = arquivo, let dados = try? JSONEncoder().encode(registro) else { return }
        try? FileManager.default.createDirectory(at: url.deletingLastPathComponent(), withIntermediateDirectories: true, attributes: nil)
        try? dados.write(to: url, options: .atomic)
    }

    private static func dia(_ data: Date) -> String {
        let partes = Calendar.current.dateComponents([.year, .month, .day], from: data)
        return String(format: "%04d-%02d-%02d", partes.year ?? 0, partes.month ?? 0, partes.day ?? 0)
    }

    /// Conta um dia de uso (uma vez por dia) e guarda a data da primeira abertura.
    static func registrarUso(agora: Date = Date()) {
        var registro = ler()
        let hoje = dia(agora)
        if registro.primeiroUso != nil && registro.ultimoDia == hoje { return }
        if registro.primeiroUso == nil { registro.primeiroUso = agora }
        if registro.ultimoDia != hoje {
            registro.ultimoDia = hoje
            registro.diasDeUso += 1
        }
        gravar(registro)
    }

    static func estaNaHora(agora: Date = Date()) -> Bool {
        let registro = ler()
        guard registro.diasDeUso >= diasDeUsoMinimos,
              let inicio = registro.primeiroUso,
              agora.timeIntervalSince(inicio) >= Double(diasDesdeOInicio) * 86_400,
              registro.versaoDoPedido != versao else { return false }
        if let ultimo = registro.ultimoPedido, agora.timeIntervalSince(ultimo) < Double(diasEntrePedidos) * 86_400 {
            return false
        }
        return true
    }

    static func marcarPedido(agora: Date = Date()) {
        var registro = ler()
        registro.ultimoPedido = agora
        registro.versaoDoPedido = versao
        gravar(registro)
    }
}
