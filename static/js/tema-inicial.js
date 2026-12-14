(function () {
  var tema = "auto";
  try { tema = localStorage.getItem("motoservice-tema") || "auto"; } catch (error) {}
  if (tema !== "light" && tema !== "dark") tema = "auto";
  var raiz = document.documentElement;
  var oscuro = tema === "dark" || (tema === "auto" && !!window.matchMedia && window.matchMedia("(prefers-color-scheme: dark)").matches);
  if (tema !== "auto") raiz.setAttribute("data-theme", tema);
  raiz.setAttribute("data-bs-theme", oscuro ? "dark" : "light");
})();
