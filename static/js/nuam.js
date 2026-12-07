// Comportamiento mínimo de la interfaz. Toda validación ocurre en el servidor.
(function () {
  // Selector de sesión de la cabecera: «Cerrar sesión» envía el POST de salida.
  document.querySelectorAll("[data-salir]").forEach(function (sel) {
    sel.addEventListener("change", function () {
      if (sel.value === "salir") sel.form.submit();
    });
  });

  // Pestañas «Por montos» / «Factores directos» del ingreso manual.
  document.querySelectorAll("[data-pestanas]").forEach(function (cont) {
    var botones = cont.querySelectorAll("[data-pestana]");
    botones.forEach(function (btn) {
      btn.addEventListener("click", function () {
        var destino = btn.getAttribute("data-pestana");
        botones.forEach(function (b) {
          var activa = b === btn;
          b.classList.toggle("activa", activa);
          b.setAttribute("aria-selected", activa ? "true" : "false");
        });
        document.querySelectorAll("[data-panel]").forEach(function (p) {
          p.hidden = p.getAttribute("data-panel") !== destino;
        });
      });
    });
  });

  // Enter en un campo usa el botón de su propia pestaña (evita recalcular al editar factores).
  document.querySelectorAll("[data-panel] input").forEach(function (inp) {
    inp.addEventListener("keydown", function (ev) {
      if (ev.key !== "Enter") return;
      ev.preventDefault();
      inp.closest("[data-panel]").querySelector("button[type=submit]").click();
    });
  });
})();
