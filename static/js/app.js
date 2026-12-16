if ("serviceWorker" in navigator) {
  window.addEventListener("load", () => {
    navigator.serviceWorker.register("/service-worker.js").catch(() => {});
  });
}

const loadingBar = document.querySelector("#global-loading");

// Tema: Automático (sigue al sistema), Claro u Oscuro. El script inline de base.html
// aplica la preferencia guardada antes del CSS; acá se cambia y se sincroniza.
const THEME_KEY = "motoservice-tema";
const THEMES = ["auto", "light", "dark"];
const darkQuery = window.matchMedia ? window.matchMedia("(prefers-color-scheme: dark)") : null;

const readTheme = () => {
  try {
    const value = localStorage.getItem(THEME_KEY);
    return THEMES.includes(value) ? value : "auto";
  } catch {
    return "auto";
  }
};

const applyTheme = (theme, { alCargar = false } = {}) => {
  const root = document.documentElement;
  const dark = theme === "dark" || (theme === "auto" && Boolean(darkQuery?.matches));
  // Sin transiciones durante el cambio: los colores no se animan. Al cargar no hace falta
  // (tema-inicial.js ya fijó el tema) y cancelaría el llenado del medidor de la ficha.
  if (!alCargar) root.classList.add("theme-switching");
  if (theme === "auto") root.removeAttribute("data-theme");
  else root.dataset.theme = theme;
  root.dataset.bsTheme = dark ? "dark" : "light";
  window.requestAnimationFrame(() => {
    window.requestAnimationFrame(() => root.classList.remove("theme-switching"));
  });

  // Con un tema forzado, la barra del navegador usa ese color sin importar el sistema.
  document.querySelectorAll('meta[name="theme-color"][data-tema]').forEach((meta) => {
    meta.dataset.color ||= meta.content;
    const forced = document.querySelector(`meta[name="theme-color"][data-tema="${dark ? "dark" : "light"}"]`);
    meta.content = theme === "auto" ? meta.dataset.color : forced.dataset.color || forced.content;
  });

  document.querySelectorAll("[data-theme-picker] input[type='radio']").forEach((input) => {
    input.checked = input.value === theme;
  });
};

document.querySelectorAll("[data-theme-picker]").forEach((picker) => {
  picker.hidden = false;
});
applyTheme(readTheme(), { alCargar: true });

document.addEventListener("change", (event) => {
  const input = event.target;
  if (!input.matches?.("[data-theme-picker] input[type='radio']") || !THEMES.includes(input.value)) return;
  try {
    localStorage.setItem(THEME_KEY, input.value);
  } catch {
    // Sin almacenamiento el tema vale sólo para esta página.
  }
  applyTheme(input.value);
});

darkQuery?.addEventListener?.("change", () => {
  if (readTheme() === "auto") applyTheme("auto");
});

// El HTML trae "Ctrl K"; en Mac/iOS el atajo real es ⌘K.
const platform = navigator.userAgentData?.platform || navigator.platform || "";
if (/mac|iphone|ipad|ipod/i.test(platform)) {
  document.querySelectorAll(".search-hint").forEach((hint) => {
    hint.textContent = "⌘K";
  });
}

document.addEventListener("keydown", (event) => {
  if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === "k") {
    const search = document.querySelector("#global-search");
    if (search) {
      event.preventDefault();
      search.focus();
    }
  }
});

// Confirmación de acciones: modal propio para forms con data-confirm-message.
const confirmModal = document.querySelector("#confirm-modal");
const CONFIRM_TONES = {
  danger: "btn-confirm-danger",
  warning: "btn-confirm-warning",
  primary: "btn-primary",
};
let pendingConfirmation = null;

const resubmitConfirmed = (form, submitter) => {
  // La segunda vuelta no vuelve a pedir confirmación y conserva el botón
  // usado (nombre y valor), así HTMX y el estado is-submitting funcionan igual.
  form.dataset.confirmed = "true";
  if (typeof form.requestSubmit === "function") {
    form.requestSubmit(submitter?.form === form ? submitter : undefined);
    return;
  }
  if (submitter?.name) {
    const hidden = document.createElement("input");
    hidden.type = "hidden";
    hidden.name = submitter.name;
    hidden.value = submitter.value;
    form.append(hidden);
  }
  form.submit();
};

const openConfirmation = (form, submitter) => {
  const tone = CONFIRM_TONES[form.dataset.confirmTone] ? form.dataset.confirmTone : "danger";
  const accept = confirmModal.querySelector("[data-confirm-accept]");
  confirmModal.querySelector("#confirm-modal-title").textContent =
    form.dataset.confirmTitle || "¿Confirmás esta acción?";
  confirmModal.querySelector("#confirm-modal-message").textContent = form.dataset.confirmMessage;
  accept.textContent = form.dataset.confirmButton || "Confirmar";
  accept.className = `btn ${CONFIRM_TONES[tone]}`;
  pendingConfirmation = {
    form,
    submitter,
    tone,
    confirmed: false,
    returnFocus: submitter || document.activeElement,
  };
  window.bootstrap.Modal.getOrCreateInstance(confirmModal).show();
};

if (confirmModal) {
  confirmModal.addEventListener("shown.bs.modal", () => {
    // En acciones destructivas el foco arranca en "Cancelar".
    const selector = pendingConfirmation?.tone === "primary" ? "[data-confirm-accept]" : "[data-confirm-cancel]";
    confirmModal.querySelector(selector)?.focus();
  });
  confirmModal.querySelector("[data-confirm-accept]").addEventListener("click", () => {
    if (!pendingConfirmation) return;
    pendingConfirmation.confirmed = true;
    window.bootstrap.Modal.getOrCreateInstance(confirmModal).hide();
  });
  confirmModal.addEventListener("hidden.bs.modal", () => {
    // Cancelar, Escape o clic afuera llegan acá sin confirmar.
    const pending = pendingConfirmation;
    pendingConfirmation = null;
    if (!pending) return;
    if (pending.returnFocus?.isConnected) pending.returnFocus.focus();
    if (pending.confirmed) resubmitConfirmed(pending.form, pending.submitter);
  });
}

// Fase de captura: corre antes que HTMX y que el estado is-submitting.
document.addEventListener(
  "submit",
  (event) => {
    const form = event.target;
    if (!(form instanceof HTMLFormElement) || !form.matches("[data-confirm-message]")) return;
    if (form.dataset.confirmed === "true") {
      delete form.dataset.confirmed;
      return;
    }
    if (!confirmModal || !window.bootstrap?.Modal) {
      if (!window.confirm(form.dataset.confirmMessage)) {
        event.preventDefault();
        event.stopImmediatePropagation();
      }
      return;
    }
    event.preventDefault();
    event.stopImmediatePropagation();
    if (!pendingConfirmation) openConfirmation(form, event.submitter || null);
  },
  true
);

document.addEventListener("submit", (event) => {
  const form = event.target.closest("form");
  if (!form) return;

  if ((form.method || "get").toLowerCase() !== "post") return;

  const button = event.submitter || form.querySelector("button[type='submit']");
  if (!button || button.disabled) return;

  button.dataset.originalText = button.innerHTML;
  button.setAttribute("aria-busy", "true");
  button.classList.add("is-submitting");
  window.setTimeout(() => {
    button.disabled = true;
  }, 0);
});

// Login: el ojito muestra u oculta la contraseña. Sin JavaScript el botón queda oculto.
document.querySelectorAll("[data-password-toggle]").forEach((boton) => {
  const campo = document.getElementById(boton.getAttribute("aria-controls"));
  if (!campo) return;
  const fijar = (visible) => {
    campo.type = visible ? "text" : "password";
    boton.setAttribute("aria-pressed", String(visible));
  };
  boton.hidden = false;
  boton.addEventListener("click", () => {
    fijar(campo.type === "password");
    campo.focus();
  });
  // El gestor de contraseñas del navegador solo la guarda si el campo es de tipo password al enviar,
  // y al volver con «Atrás» no debe quedar a la vista.
  campo.form?.addEventListener("submit", () => fijar(false));
  window.addEventListener("pagehide", () => fijar(false));
});

// Nuevo servicio: la confirmación de kilometraje menor sólo se muestra cuando
// hace falta. Sin JavaScript la muestra el servidor junto al error.
document.querySelectorAll("[data-revelar-si-menor]").forEach((aviso) => {
  const campo = document.getElementById(aviso.dataset.revelarSiMenor);
  if (!campo) return;
  const actualizar = () => {
    const ultimo = document.querySelector("#moto-contexto [data-kilometraje-actual]")?.dataset.kilometrajeActual;
    aviso.hidden = !(ultimo !== undefined && campo.value !== "" && Number(campo.value) < Number(ultimo));
  };
  campo.addEventListener("input", actualizar);
  document.body.addEventListener("htmx:afterSwap", actualizar);
  actualizar();
});

// Nuevo servicio: buscador de moto con sugerencias (combobox). Sin JavaScript el campo
// envía un GET a la página de búsqueda y cada opción es un enlace que recarga el formulario.
document.querySelectorAll("[data-moto-buscador]").forEach((buscador) => {
  const moto = buscador.querySelector('input[name="moto"]');
  const entrada = buscador.querySelector("#moto-buscar");
  const popup = buscador.querySelector("#moto-sugerencias");
  const estado = buscador.querySelector("#moto-buscador-estado");
  const elegida = buscador.querySelector("[data-moto-elegida]");
  // Es #moto-contexto: la copia provisional de la sugerencia se muestra al instante y HTMX la
  // reemplaza con la tarjeta del servidor.
  const resumen = buscador.querySelector("[data-moto-resumen]");
  const campo = buscador.querySelector("[data-moto-campo]");
  const cambiar = buscador.querySelector("[data-moto-cambiar]");
  if (!moto || !entrada || !popup || !estado || !elegida || !resumen || !campo || !cambiar) return;

  let activa = -1;
  // Se decide por el DOM: tras un POST con error el campo oculto conserva un valor crudo inválido.
  const hayElegida = () => !elegida.hidden;
  const opciones = () => popup.querySelectorAll('[role="option"]');

  const limpiarActiva = () => {
    opciones().forEach((opcion) => opcion.setAttribute("aria-selected", "false"));
    entrada.removeAttribute("aria-activedescendant");
    activa = -1;
  };

  const activar = (indice) => {
    const lista = opciones();
    lista.forEach((opcion, i) => opcion.setAttribute("aria-selected", String(i === indice)));
    activa = indice;
    entrada.setAttribute("aria-activedescendant", lista[indice].id);
    lista[indice].scrollIntoView({ block: "nearest" });
  };

  // Con solo avisos ("sin resultados") la lista se muestra pero no hay nada para recorrer.
  const abrir = () => {
    if (!popup.childElementCount) return;
    popup.hidden = false;
    entrada.setAttribute("aria-expanded", String(opciones().length > 0));
  };

  const cerrar = () => {
    popup.hidden = true;
    entrada.setAttribute("aria-expanded", "false");
    limpiarActiva();
  };

  // Circular: pasado el último vuelve al primero.
  const mover = (paso) => {
    const total = opciones().length;
    if (!total) return;
    if (popup.hidden) abrir();
    activar(activa < 0 ? (paso > 0 ? 0 : total - 1) : (activa + paso + total) % total);
  };

  const elegir = (opcion) => {
    // Corta una búsqueda en vuelo: su respuesta ya no tiene dónde mostrarse.
    window.htmx?.trigger(entrada, "htmx:abort");
    moto.value = opcion.dataset.motoId;
    // Un campo oculto no dispara "change" solo: esto activa el hx-get que carga #moto-contexto.
    moto.dispatchEvent(new Event("change", { bubbles: true }));
    resumen.replaceChildren(opcion.querySelector(".moto-resumen").cloneNode(true));
    elegida.hidden = false;
    // El foco pasa a "Cambiar" antes de ocultar el campo, así no cae al <body>.
    cambiar.focus();
    campo.hidden = true;
    cerrar();
    popup.innerHTML = "";
    entrada.value = "";
    estado.textContent = `Moto elegida: ${resumen.textContent.replace(/\s+/g, " ").trim()}`;
    buscador.querySelector("#moto-error")?.remove();
    entrada.removeAttribute("aria-invalid");
    entrada.setAttribute("aria-describedby", "moto-ayuda");
  };

  document.body.addEventListener("htmx:afterSwap", (event) => {
    if (event.target !== popup) return;
    // Si el foco ya salió del buscador, la respuesta tardía no debe reabrir la lista.
    if (!hayElegida() && popup.childElementCount && buscador.contains(document.activeElement)) {
      limpiarActiva();
      abrir();
    } else {
      cerrar();
    }
  });

  // Con una moto ya elegida, ni se envía ni se muestra una búsqueda tardía. Sin
  // stopPropagation la barra de carga global ya estaría prendida y nunca se apagaría.
  entrada.addEventListener("htmx:beforeRequest", (event) => {
    if (!hayElegida()) return;
    event.preventDefault();
    event.stopPropagation();
  });

  document.body.addEventListener("htmx:beforeSwap", (event) => {
    if (event.detail.target === popup && hayElegida()) event.detail.shouldSwap = false;
  });

  entrada.addEventListener("input", () => {
    if (entrada.value.trim().length >= 2) return;
    cerrar();
    popup.innerHTML = "";
  });

  entrada.addEventListener("keydown", (event) => {
    if (event.isComposing) return;
    if (event.key === "ArrowDown" || event.key === "ArrowUp") {
      event.preventDefault();
      mover(event.key === "ArrowDown" ? 1 : -1);
    } else if (event.key === "Enter") {
      // Siempre: el campo pertenece al formulario GET de la página sin JavaScript.
      event.preventDefault();
      const opcion = opciones()[activa];
      if (opcion) elegir(opcion);
    } else if (event.key === "Escape") {
      if (popup.hidden) return;
      // En type=search, Chromium borra el texto con Esc.
      event.preventDefault();
      event.stopPropagation();
      cerrar();
    } else if (event.key === "Tab") {
      cerrar();
    }
  });

  // Sin esto el campo pierde el foco al apretar y el focusout cierra la lista antes del clic.
  popup.addEventListener("mousedown", (event) => event.preventDefault());
  popup.addEventListener("click", (event) => {
    const opcion = event.target.closest('[role="option"]');
    if (!opcion) return;
    event.preventDefault();
    elegir(opcion);
  });

  buscador.addEventListener("focusout", (event) => {
    if (!buscador.contains(event.relatedTarget)) cerrar();
  });

  cambiar.addEventListener("click", (event) => {
    event.preventDefault();
    moto.value = "";
    // El endpoint devuelve vacío para un id vacío: limpia #moto-contexto y el aviso de km.
    moto.dispatchEvent(new Event("change", { bubbles: true }));
    resumen.replaceChildren();
    campo.hidden = false;
    entrada.value = "";
    popup.innerHTML = "";
    cerrar();
    estado.textContent = "Moto quitada. Buscá otra.";
    entrada.focus();
    elegida.hidden = true;
  });

  // En el celular, el teclado virtual no debe tapar la lista de sugerencias.
  entrada.addEventListener("focus", () => {
    if (window.matchMedia("(max-width: 767.98px)").matches) entrada.scrollIntoView({ block: "start" });
  });
});

document.body.addEventListener("htmx:beforeRequest", () => {
  loadingBar?.classList.add("is-visible");
});

const finishHtmxRequest = (event) => {
  loadingBar?.classList.remove("is-visible");
  const form = event.detail?.elt?.closest?.("form");
  const button = form?.querySelector("button.is-submitting");
  if (button) {
    button.disabled = false;
    button.removeAttribute("aria-busy");
    button.classList.remove("is-submitting");
    if (button.dataset.originalText) button.innerHTML = button.dataset.originalText;
  }
};

document.body.addEventListener("htmx:afterRequest", finishHtmxRequest);
document.body.addEventListener("htmx:responseError", finishHtmxRequest);

// Después del primer cambio por HTMX (paginar, filtrar, acciones) las listas nuevas aparecen sin
// escalonado: ya no es una pantalla que se abre. Una carga completa lo vuelve a habilitar.
document.addEventListener("htmx:beforeSwap", () => document.documentElement.classList.add("sin-escalonado"));

// Safari en iPhone no aplica :active al tocar si nada escucha el toque; la CSP prohíbe ontouchstart en línea.
document.addEventListener("touchstart", () => {}, { passive: true });

window.addEventListener("load", () => {
  document.querySelectorAll(".app-toast").forEach((toast) => {
    const tags = toast.dataset.messageTags || "";
    if (tags.includes("error")) return;
    window.setTimeout(() => {
      if (window.bootstrap?.Alert) {
        window.bootstrap.Alert.getOrCreateInstance(toast).close();
      }
    }, 6500);
  });
});

// Indicadores del inicio: los números cuentan desde cero solo la primera vez de la sesión y en
// menos de un segundo; después se ven fijos, porque repetir la cuenta en cada visita cansa. El valor
// real ya está en el HTML: sin JavaScript, con movimiento reducido o si ya contaron, se ve directamente.
// Si el navegador no deja usar sessionStorage (modo privado, almacenamiento deshabilitado), cuentan siempre.
const CONTADOS_KEY = "motoservice:indicadores-contados";
const indicadoresYaContados = () => {
  try {
    return sessionStorage.getItem(CONTADOS_KEY) !== null;
  } catch {
    return false;
  }
};
const reduceMotion = window.matchMedia?.("(prefers-reduced-motion: reduce)").matches;
const counters = document.querySelectorAll("[data-contar]");
if (counters.length && !reduceMotion && "requestAnimationFrame" in window && !indicadoresYaContados()) {
  const easeOut = (t) => 1 - Math.pow(1 - t, 4);
  counters.forEach((counter, index) => {
    const target = Number.parseInt(counter.dataset.contar, 10);
    if (!Number.isFinite(target) || target <= 0) return;
    // Recién acá se sabe que se cuenta: un inicio con todo en cero no gasta la única vez.
    try {
      sessionStorage.setItem(CONTADOS_KEY, "1");
    } catch {}
    const duration = Math.min(900, 420 + target * 18);
    const delay = index * 60;
    counter.textContent = "0";
    let start = null;
    const tick = (now) => {
      start ??= now + delay;
      const progress = Math.min(1, Math.max(0, (now - start) / duration));
      counter.textContent = String(Math.round(easeOut(progress) * target));
      if (progress < 1) window.requestAnimationFrame(tick);
    };
    window.requestAnimationFrame(tick);
  });
}

// Casilla «Otro» de Nuevo servicio: al marcarla, «Otros trabajos realizados» pasa a ser
// obligatorio (asterisco y aria-required). No se marca sola al escribir, así no queda marcada
// si después se borra el texto. La validación real la hace el servidor, con o sin JavaScript.
document.querySelectorAll("[data-otro-trabajo]").forEach((casilla) => {
  const detalle = document.getElementById(casilla.dataset.otroTrabajo);
  const marca = document.querySelector("[data-otro-requerido]");
  if (!detalle || !marca) return;
  const sincronizar = () => {
    marca.hidden = !casilla.checked;
    if (casilla.checked) detalle.setAttribute("aria-required", "true");
    else detalle.removeAttribute("aria-required");
  };
  casilla.addEventListener("change", sincronizar);
  sincronizar();
});

// Nuevo servicio, panel «Próximos cambios». Los botones «Hacerlo hoy» y el aviso «Se registra en
// este servicio» nacen ocultos: sin JavaScript no hacen nada, así que solo se muestran acá.
document.querySelectorAll("[data-proximos-cambios]").forEach((panel) => {
  const casillaDe = (tipo) =>
    document.querySelector(`input[name="mantenimientos"][value="${CSS.escape(tipo ?? "")}"]`);

  // La casilla manda. Todas las filas (también las al día) avisan si el tipo se registra en este
  // servicio; solo las vencidas y por vencer tienen botón.
  const sincronizar = () => {
    panel.querySelectorAll(".proximo-fila").forEach((fila) => {
      const casilla = casillaDe(fila.dataset.filaTipo);
      const aviso = fila.querySelector("[data-registrando]");
      const boton = fila.querySelector("[data-hacer-hoy]");
      if (aviso) aviso.hidden = !casilla?.checked;
      if (!boton) return;
      boton.hidden = !casilla;
      if (!casilla) return;
      const texto = casilla.checked ? "Quitar" : "Hacerlo hoy";
      boton.textContent = texto;
      // Varias filas repiten el mismo texto: el nombre aclara a qué trabajo se refiere.
      boton.setAttribute("aria-label", `${texto}: ${fila.querySelector("strong")?.textContent.trim() ?? ""}`);
    });
  };

  // click() y no .checked: así se dispara "change" y las tarjetas de la grilla se pintan solas.
  panel.addEventListener("click", (event) => {
    const boton = event.target.closest?.("[data-hacer-hoy]");
    if (!boton) return;
    const casilla = casillaDe(boton.dataset.hacerHoy);
    casilla?.click();
    // Destello de confirmación solo al marcar. Se reinicia a mano (reflujo) para que un segundo toque
    // rápido vuelva a animar sin depender de animationend.
    const fila = boton.closest(".proximo-fila");
    fila?.classList.remove("confirmada");
    if (casilla?.checked && fila) {
      void fila.offsetWidth;
      fila.classList.add("confirmada");
    }
  });
  document.addEventListener("change", (event) => {
    if (event.target.matches?.('input[name="mantenimientos"]')) sincronizar();
  });
  document.body.addEventListener("htmx:afterSwap", (event) => {
    if ((event.detail?.target ?? event.target) === panel) sincronizar();
  });

  // Sin moto no hay nada que consultar. Listener en el propio panel y con stopPropagation: el de
  // body prende la barra de carga y, si la petición se cancela, nunca la apagaría. El "change" de la
  // moto sí pasa, aunque quede vacía: el servidor responde vacío y limpia el panel.
  panel.addEventListener("htmx:beforeRequest", (event) => {
    if (document.querySelector('input[name="moto"]')?.value) return;
    const origen = event.detail?.requestConfig?.triggeringEvent ?? event.detail?.triggeringEvent;
    if (origen?.target?.id === "id_moto") return;
    event.preventDefault();
    event.stopPropagation();
  });

  // Si el resumen para lectores de pantalla no cambió, no se vuelve a anunciar.
  document.body.addEventListener("htmx:oobBeforeSwap", (event) => {
    const destino = event.detail?.target;
    if (destino?.id !== "proximos-cambios-estado") return;
    if (event.detail.fragment?.textContent.trim() === destino.textContent.trim()) event.preventDefault();
  });

  sincronizar();
});
