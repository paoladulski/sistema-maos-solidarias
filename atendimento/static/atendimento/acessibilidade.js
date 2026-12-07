/* Botões A−, A+ e Alto contraste. A escolha fica salva no navegador. */
(function () {
  var raiz = document.documentElement;
  var MIN = 1, MAX = 5, PADRAO = 2;

  function salvar(chave, valor) {
    try { localStorage.setItem(chave, valor); } catch (e) {}
  }

  function nivelAtual() {
    var n = parseInt(raiz.dataset.fonte, 10);
    return isNaN(n) ? PADRAO : n;
  }

  function atualizarBotoes() {
    var nivel = nivelAtual();
    document.querySelectorAll("[data-fonte]").forEach(function (botao) {
      botao.disabled = (botao.dataset.fonte === "menos" && nivel <= MIN) ||
                       (botao.dataset.fonte === "mais" && nivel >= MAX);
    });
    var contraste = document.querySelector("[data-contraste]");
    if (contraste) {
      contraste.setAttribute("aria-pressed", raiz.classList.contains("alto-contraste") ? "true" : "false");
    }
  }

  document.querySelectorAll("[data-fonte]").forEach(function (botao) {
    botao.addEventListener("click", function () {
      var passo = botao.dataset.fonte === "mais" ? 1 : -1;
      var nivel = Math.min(MAX, Math.max(MIN, nivelAtual() + passo));
      raiz.dataset.fonte = String(nivel);
      salvar("ms-fonte", String(nivel));
      atualizarBotoes();
    });
  });

  var contraste = document.querySelector("[data-contraste]");
  if (contraste) {
    contraste.addEventListener("click", function () {
      var ativo = raiz.classList.toggle("alto-contraste");
      salvar("ms-contraste", ativo ? "1" : "0");
      atualizarBotoes();
    });
  }

  atualizarBotoes();
})();
