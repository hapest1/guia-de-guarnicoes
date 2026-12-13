/* Escolha do posto ou graduação, comum às ferramentas de cálculo. Ver bizu/posto.py. */
(function () {
  var CHAVE = 'bz-posto';
  function tem(sel, id) { return !!id && [].some.call(sel.options, function (o) { return o.value === id; }); }
  function guardado() { try { return localStorage.getItem(CHAVE); } catch (e) { return null; } }
  function doEndereco() { try { return new URLSearchParams(location.search).get('posto'); } catch (e) { return null; } }
  window.bzPosto = {
    liga: function (sel, aoMudar) {
      function avisa() { aoMudar(sel.value, sel.options[sel.selectedIndex].text); }
      var id = [doEndereco(), guardado()].filter(function (x) { return tem(sel, x); })[0];
      if (id) sel.value = id;
      sel.addEventListener('change', function () {
        try { localStorage.setItem(CHAVE, sel.value); } catch (e) {}
        avisa();
      });
      avisa();
    }
  };
})();
