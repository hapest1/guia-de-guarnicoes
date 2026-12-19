import XCTest

// Só no simulador, só com o anúncio de TESTE do Google.
final class Roteiro: XCTestCase {
    let app = XCUIApplication(bundleIdentifier: "com.guiadeguarnicoes.app")
    var n = 0
    func foto(_ nome: String) {
        n += 1
        let a = XCTAttachment(screenshot: XCUIScreen.main.screenshot())
        a.name = String(format: "%02d-%@", n, nome); a.lifetime = .keepAlways; add(a)
    }
    func diz(_ s: String) { print("ROTEIRO " + s) }
    var selo: XCUIElement { app.staticTexts["Anúncio"].firstMatch }
    var titulo: XCUIElement { app.webViews.staticTexts.matching(NSPredicate(format: "label CONTAINS[c] 'O que fazer e lazer'")).element(boundBy: app.webViews.staticTexts.matching(NSPredicate(format: "label CONTAINS[c] 'O que fazer e lazer'")).count - 1) }
    func arrasta(de y1: CGFloat, para y2: CGFloat, x: CGFloat = 0.5) {
        let a = app.coordinate(withNormalizedOffset: CGVector(dx: x, dy: y1)), b = app.coordinate(withNormalizedOffset: CGVector(dx: x, dy: y2))
        a.press(forDuration: 0.05, thenDragTo: b, withVelocity: .slow, thenHoldForDuration: 0.3)
        usleep(700_000)
    }
    // Mensagem do Google que vem antes do pedido do iOS ("Our app wants to stay free for you" / Continue)
    func mensagemDoGoogle(_ mola: XCUIApplication) {
        let b = app.buttons.matching(NSPredicate(format: "label IN {'Continue', 'Continuar'}")).firstMatch
        diz("mensagem do Google acessivel: \(b.waitForExistence(timeout: 90))"); sleep(2); foto("mensagem-do-google")
        diz("anuncio antes da mensagem: \(selo.exists)")
        if b.exists { b.tap() } else {
            app.coordinate(withNormalizedOffset: CGVector(dx: 0.5, dy: UIDevice.current.userInterfaceIdiom == .pad ? 0.55 : 0.61)).tap()
        }
        sleep(1); foto("depois-da-mensagem")
    }
    func avisos() {
        let mola = XCUIApplication(bundleIdentifier: "com.apple.springboard")
        mensagemDoGoogle(mola)
        for _ in 0..<3 {
            let alerta = mola.alerts.firstMatch
            guard alerta.waitForExistence(timeout: 6) else { return }
            diz("aviso do iOS: " + alerta.label); foto("aviso-do-ios")
            diz("anuncio antes da resposta: \(selo.exists)")
            alerta.buttons.element(boundBy: 0).tap(); sleep(2)
        }
    }
    func desce(ateY alvo: CGFloat) -> Bool {   // desce até o selo ficar em alvo (fração da tela) ou acima
        for _ in 0..<40 {
            if selo.exists, selo.isHittable, selo.frame.minY < app.frame.height * alvo { return true }
            arrasta(de: 0.70, para: 0.36)
        }
        return false
    }

    func testAnuncio() throws {
        continueAfterFailure = true
        app.launchEnvironment["CENA_PAGINA"] = "/manaus-am.html"
        app.launch(); avisos(); sleep(8); foto("topo-da-ficha")
        diz("antes de rolar, anuncio na tela: \(selo.exists && selo.isHittable)")
        let achou = desce(ateY: 0.62)
        foto("anuncio-entrando"); XCTAssertTrue(achou, "anúncio não apareceu")
        guard achou else { diz(app.debugDescription); return }
        diz("selo \(selo.frame) titulo \(titulo.frame) tela \(app.frame)")

        // Arrastar começando EM CIMA do anúncio rola a página, e o anúncio anda igual ao texto
        for (i, passo) in [(CGFloat(0.60), CGFloat(0.50)), (0.50, 0.58), (0.60, 0.46)].enumerated() {
            let s = selo.frame.minY, t = titulo.frame.minY
            arrasta(de: passo.0, para: passo.1, x: 0.45)
            let ds = selo.frame.minY - s, dt = titulo.frame.minY - t
            diz("arrasto \(i): anuncio andou \(ds), texto andou \(dt)")
            XCTAssertEqual(ds, dt, accuracy: 1.5); XCTAssertGreaterThan(abs(ds), 10)
            foto("arrasto-\(i)")
        }
        diz("botao de voltar ao topo na tela: \(app.links["Voltar ao topo"].isHittable)")

        let menu = app.buttons.matching(NSPredicate(format: "label CONTAINS[c] 'menu'")).firstMatch
        if menu.exists, menu.isHittable {
            menu.tap(); sleep(1); foto("menu-aberto"); diz("com menu aberto, anuncio: \(selo.exists && selo.isHittable)")
            menu.tap(); sleep(1); foto("menu-fechado"); diz("menu fechado, anuncio: \(selo.exists && selo.isHittable)")
        } else { diz("sem botao de menu") }

        // Passando por baixo do cabeçalho fixo, aos poucos
        for i in 0..<4 { arrasta(de: 0.62, para: 0.50); foto("saindo-\(i)") }
        // Rolagem rápida de ida e volta (para o vídeo)
        for _ in 0..<3 { app.swipeDown(velocity: .fast) }
        for _ in 0..<3 { app.swipeUp(velocity: .fast) }
        sleep(2); foto("depois-da-rolagem-rapida")

        if UIDevice.current.userInterfaceIdiom == .pad {
            XCUIDevice.shared.orientation = .landscapeLeft; sleep(3); foto("deitado")
            for _ in 0..<12 { if selo.exists, selo.isHittable { break }; arrasta(de: 0.4, para: 0.7) }
            foto("deitado-com-anuncio"); diz("deitado: selo \(selo.exists ? "\(selo.frame)" : "fora") titulo \(titulo.frame)")
            XCUIDevice.shared.orientation = .portrait; sleep(3); foto("em-pe-de-novo")
        }

        app.buttons["Mapa"].firstMatch.tap(); sleep(4); foto("aba-mapa")
        diz("na aba Mapa, anuncio da ficha: \(selo.exists && selo.isHittable)")
        XCTAssertFalse(selo.exists && selo.isHittable)
        // gesto de voltar pela borda
        app.coordinate(withNormalizedOffset: CGVector(dx: 0, dy: 0.5)).press(forDuration: 0.05, thenDragTo: app.coordinate(withNormalizedOffset: CGVector(dx: 0.9, dy: 0.5)))
        sleep(4); foto("voltou-com-o-gesto")
        for _ in 0..<40 { if selo.exists, selo.isHittable { break }; arrasta(de: 0.70, para: 0.40) }
        foto("voltou-e-achou"); diz("depois de voltar: \(selo.exists && selo.isHittable)")
        if selo.exists, selo.isHittable { diz("selo \(selo.frame) titulo \(titulo.frame)") }
    }

    // Sai por um link de verdade da página e volta com o gesto pela borda
    func testVoltar() throws {
        app.launchEnvironment["CENA_PAGINA"] = "/manaus-am.html"
        app.launch(); sleep(12)
        guard desce(ateY: 0.62) else { foto("sem-anuncio-para-voltar"); XCTFail("anúncio não apareceu"); return }
        foto("antes-de-sair"); let menu = app.buttons.matching(NSPredicate(format: "label CONTAINS[c] 'menu'")).firstMatch
        if menu.exists, menu.isHittable { menu.tap(); sleep(1) }
        let links = app.webViews.links.matching(NSPredicate(format: "label == 'Salvos'")).allElementsBoundByIndex.filter { $0.isHittable }
        guard let link = links.first else { foto("sem-link"); XCTFail("sem link"); return }
        link.tap(); sleep(4); foto("outra-pagina"); diz("na outra pagina, anuncio: \(selo.exists && selo.isHittable)")
        XCTAssertFalse(selo.exists && selo.isHittable)
        app.coordinate(withNormalizedOffset: CGVector(dx: 0.002, dy: 0.5)).press(forDuration: 0.1, thenDragTo: app.coordinate(withNormalizedOffset: CGVector(dx: 0.95, dy: 0.5)), withVelocity: .default, thenHoldForDuration: 0)
        sleep(6); foto("de-volta"); diz("de volta: titulo existe \(titulo.exists), anuncio na tela \(selo.exists && selo.isHittable)")
        for _ in 0..<4 { if selo.exists, selo.isHittable { break }; arrasta(de: 0.40, para: 0.65) }
        let achou = desce(ateY: 0.62); foto("de-volta-com-anuncio"); diz("de volta, anuncio: \(achou)")
        if achou { diz("de volta: selo \(selo.frame) titulo \(titulo.frame)") }
    }

    func testSemInternetOuSemAnuncio() throws {
        app.launchEnvironment["CENA_PAGINA"] = "/santa-maria-rs.html"
        app.launchEnvironment["CENA_SEM_ANUNCIO"] = "1"
        app.launch(); avisos(); sleep(5)
        for _ in 0..<45 { if titulo.isHittable, titulo.frame.minY < app.frame.height * 0.6 { break }; arrasta(de: 0.70, para: 0.40) }
        sleep(2); foto("sem-anuncio"); diz("sem anuncio, selo existe: \(selo.exists)")
        XCTAssertFalse(selo.exists)
    }
}
