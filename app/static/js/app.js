document.addEventListener("DOMContentLoaded", () => {
  const btnMenu = document.getElementById("btn-menu");
  const sidebar = document.getElementById("sidebar");
  if (btnMenu && sidebar) {
    btnMenu.addEventListener("click", () => {
      sidebar.classList.toggle("open");
    });
  }

  function evaluarPesoNormal(opcion, netoG) {
    if (!opcion) return null;
    const minG = Number(opcion.dataset.pesoMinG || 0);
    const maxG = Number(opcion.dataset.pesoMaxG || 0);
    if (minG <= 0 && maxG <= 0) return null;
    if (netoG < minG || (maxG > 0 && netoG > maxG)) {
      const nombre = (opcion.dataset.nombre || "presentación").toLowerCase();
      const rango =
        minG === maxG
          ? `${(minG / 1000).toFixed(2)} kg`
          : `${(minG / 1000).toFixed(2)} a ${(maxG / 1000).toFixed(2)} kg`;
      return `Peso fuera de lo normal para un ${nombre} (normal: ${rango}). Puedes continuar si es correcto.`;
    }
    return null;
  }

  function formatearEtiquetaEnvases(cantidad, nombre) {
    if (!nombre || nombre === "Sin envase") return "Sin envase";
    const base = nombre.toLowerCase();
    if (cantidad === 1) return `1 ${base}`;
    const plural = /[aeiou]$/.test(base) ? `${base}s` : `${base}es`;
    return `${cantidad} ${plural}`;
  }

  function inicializarCapturaPeso(prefix, opciones = {}) {
    const selPres = document.getElementById(`${prefix}-presentacion`);
    const inputTara = document.getElementById(`${prefix}-tara`);
    const envaseBox = document.getElementById(`${prefix}-envase-controles`);
    const directWrap = document.getElementById(`${prefix}-directo-wrap`);
    const inputCantidad = document.getElementById(`${prefix}-cantidad`);
    const selModo = document.getElementById(`${prefix}-modo`);
    const wrapIgual = document.getElementById(`${prefix}-wrap-igual`);
    const wrapUno = document.getElementById(`${prefix}-wrap-uno`);
    const inputPesoEnvase = document.getElementById(`${prefix}-peso-envase`);
    const inputUno = document.getElementById(`${prefix}-uno-input`);
    const btnUnoAgregar = document.getElementById(`${prefix}-uno-agregar`);
    const listaUno = document.getElementById(`${prefix}-uno-lista`);
    const hiddenPesosUno = document.getElementById(`${prefix}-pesos-uno`);
    const inputBrutoDirecto = document.getElementById(`${prefix}-bruto`);
    const checkIncluye = document.getElementById(`${prefix}-incluye-envase`);
    const netoBox = document.getElementById(`${prefix}-neto-box`);
    const avisoBox = document.getElementById(`${prefix}-aviso-box`);

    if (!selPres || !netoBox) return null;

    let pesosLista = [];

    function obtenerOpcionPres() {
      return selPres.options[selPres.selectedIndex];
    }

    function conEnvase() {
      const op = obtenerOpcionPres();
      return op ? op.dataset.conEnvase === "1" : false;
    }

    function obtenerTaraUnitG() {
      if (inputTara && !inputTara.readOnly) {
        const v = Number(inputTara.value || 0);
        return Number.isNaN(v) || v < 0 ? 0 : Math.round(v * 1000);
      }
      const op = obtenerOpcionPres();
      return op ? Number(op.dataset.taraG || 0) : 0;
    }

    function sincronizarPresentacion() {
      const op = obtenerOpcionPres();
      const taraG = op ? Number(op.dataset.taraG || 0) : 0;
      if (inputTara) inputTara.value = (taraG / 1000).toFixed(3);

      const usaEnvase = conEnvase();
      if (envaseBox) envaseBox.classList.toggle("hidden", !usaEnvase);
      if (directWrap) directWrap.classList.toggle("hidden", usaEnvase);

      if (usaEnvase) {
        const minG = Number(op.dataset.pesoMinG || 0);
        const maxG = Number(op.dataset.pesoMaxG || 0);
        if (inputPesoEnvase && (minG > 0 || maxG > 0)) {
          const promedioKg = (minG + maxG) / 2000;
          inputPesoEnvase.value = promedioKg % 1 === 0 ? promedioKg.toFixed(0) : promedioKg.toFixed(1);
        }
        sincronizarModo();
      } else {
        if (selModo) selModo.value = "igual";
        if (inputCantidad) inputCantidad.value = "1";
      }
      actualizar();
    }

    function sincronizarModo() {
      const modo = selModo ? selModo.value : "igual";
      if (wrapIgual) wrapIgual.classList.toggle("hidden", modo !== "igual");
      if (wrapUno) wrapUno.classList.toggle("hidden", modo !== "uno_por_uno");
      if (inputCantidad) inputCantidad.readOnly = modo === "uno_por_uno";
      actualizar();
    }

    function parsearTextoPesos(texto) {
      return String(texto || "")
        .split(/[\n,;]+/)
        .map((s) => s.trim())
        .filter((s) => s.length > 0)
        .map((s) => Number(s))
        .filter((n) => !Number.isNaN(n) && n > 0);
    }

    function renderListaUno() {
      if (!listaUno || !hiddenPesosUno) return;
      listaUno.innerHTML = "";
      pesosLista.forEach((kg, idx) => {
        const li = document.createElement("li");
        li.className = "peso-chip";
        li.innerHTML = `<span>${kg} kg</span><button type="button" data-idx="${idx}" aria-label="Quitar">&times;</button>`;
        listaUno.appendChild(li);
      });
      hiddenPesosUno.value = pesosLista.join(",");
      if (selModo && selModo.value === "uno_por_uno" && inputCantidad) {
        inputCantidad.value = String(pesosLista.length || 0);
      }
    }

    function agregarPesosDesdeInput() {
      if (!inputUno) return;
      const nuevos = parsearTextoPesos(inputUno.value);
      if (nuevos.length === 0) return;
      pesosLista = pesosLista.concat(nuevos);
      inputUno.value = "";
      renderListaUno();
      actualizar();
    }

    function calcularEstado() {
      const op = obtenerOpcionPres();
      const usaEnvase = conEnvase();
      const taraUnitG = obtenerTaraUnitG();
      const incluye = checkIncluye ? checkIncluye.checked : false;
      const modo = usaEnvase ? (selModo ? selModo.value : "igual") : "directo";

      let cantidad = 1;
      let brutoTotalG = 0;
      let taraTotalG = 0;
      let netoTotalG = 0;
      let error = null;
      let aviso = null;
      let pesosUnoArr = [];

      if (modo === "igual") {
        cantidad = Number(inputCantidad ? inputCantidad.value : 1);
        const unitKg = Number(inputPesoEnvase ? inputPesoEnvase.value : 0);
        if (!Number.isInteger(cantidad) || cantidad <= 0) {
          error = "La cantidad de envases debe ser mayor a cero";
        } else if (!inputPesoEnvase.value || Number.isNaN(unitKg) || unitKg <= 0) {
          return { vacio: true, cantidad, modo, brutoTotalG: 0, taraTotalG: 0, netoTotalG: 0 };
        } else {
          const unitG = Math.round(unitKg * 1000);
          brutoTotalG = cantidad * unitG;
          taraTotalG = incluye ? cantidad * taraUnitG : 0;
          if (taraTotalG >= brutoTotalG) {
            error = "La tara supera el peso capturado";
          } else {
            netoTotalG = brutoTotalG - taraTotalG;
            const netoUnitG = unitG - (incluye ? taraUnitG : 0);
            aviso = evaluarPesoNormal(op, netoUnitG);
          }
        }
      } else if (modo === "uno_por_uno") {
        const pendientes = inputUno ? parsearTextoPesos(inputUno.value) : [];
        pesosUnoArr = pesosLista.concat(pendientes);
        cantidad = pesosUnoArr.length;
        if (cantidad === 0) {
          return { vacio: true, cantidad: 0, modo, brutoTotalG: 0, taraTotalG: 0, netoTotalG: 0 };
        }
        for (const pKg of pesosUnoArr) {
          const pG = Math.round(pKg * 1000);
          if (incluye && taraUnitG >= pG) {
            error = "La tara supera el peso de un envase";
            break;
          }
          brutoTotalG += pG;
          const netG = pG - (incluye ? taraUnitG : 0);
          if (!aviso) aviso = evaluarPesoNormal(op, netG);
        }
        if (!error) {
          taraTotalG = incluye ? cantidad * taraUnitG : 0;
          netoTotalG = brutoTotalG - taraTotalG;
        }
      } else {
        const brutoKg = Number(inputBrutoDirecto ? inputBrutoDirecto.value : 0);
        if (!inputBrutoDirecto.value || Number.isNaN(brutoKg) || brutoKg <= 0) {
          return { vacio: true, cantidad: 1, modo: "directo", brutoTotalG: 0, taraTotalG: 0, netoTotalG: 0 };
        }
        brutoTotalG = Math.round(brutoKg * 1000);
        taraTotalG = incluye ? taraUnitG : 0;
        if (taraTotalG >= brutoTotalG) {
          error = "La tara debe ser menor al peso bruto";
        } else {
          netoTotalG = brutoTotalG - taraTotalG;
        }
      }

      return {
        vacio: false,
        error,
        aviso,
        cantidad,
        modo,
        usaEnvase,
        incluye,
        presId: Number(selPres.value),
        presNombre: op ? op.dataset.nombre : "",
        taraUnitG,
        brutoTotalG,
        taraTotalG,
        netoTotalG,
        pesoEnvaseKg: inputPesoEnvase ? inputPesoEnvase.value : "",
        pesosUno: pesosUnoArr,
      };
    }

    function actualizar() {
      const est = calcularEstado();
      if (est.vacio) {
        netoBox.textContent = `${est.cantidad} envase(s) · 0.000 kg`;
        netoBox.classList.remove("live-error");
        if (avisoBox) avisoBox.classList.add("hidden");
        if (opciones.onUpdate) opciones.onUpdate(est);
        return;
      }
      if (est.error) {
        netoBox.textContent = est.error;
        netoBox.classList.add("live-error");
        if (avisoBox) avisoBox.classList.add("hidden");
        if (opciones.onUpdate) opciones.onUpdate(est);
        return;
      }
      const etq = est.usaEnvase
        ? formatearEtiquetaEnvases(est.cantidad, est.presNombre)
        : "Sin envase";
      netoBox.textContent = `${etq} · ${(est.netoTotalG / 1000).toFixed(3)} kg`;
      netoBox.classList.remove("live-error");
      if (avisoBox) {
        if (est.aviso) {
          avisoBox.textContent = est.aviso;
          avisoBox.classList.remove("hidden");
        } else {
          avisoBox.classList.add("hidden");
        }
      }
      if (opciones.onUpdate) opciones.onUpdate(est);
    }

    selPres.addEventListener("change", sincronizarPresentacion);
    if (selModo) selModo.addEventListener("change", sincronizarModo);
    if (inputCantidad) inputCantidad.addEventListener("input", actualizar);
    if (inputPesoEnvase) inputPesoEnvase.addEventListener("input", actualizar);
    if (inputBrutoDirecto) inputBrutoDirecto.addEventListener("input", actualizar);
    if (inputTara && !inputTara.readOnly) inputTara.addEventListener("input", actualizar);
    if (checkIncluye) checkIncluye.addEventListener("change", actualizar);
    if (inputUno) {
      inputUno.addEventListener("input", actualizar);
      inputUno.addEventListener("keydown", (e) => {
        if (e.key === "Enter") {
          e.preventDefault();
          agregarPesosDesdeInput();
        }
      });
    }
    if (btnUnoAgregar) btnUnoAgregar.addEventListener("click", agregarPesosDesdeInput);
    if (listaUno) {
      listaUno.addEventListener("click", (e) => {
        const btn = e.target.closest("button[data-idx]");
        if (!btn) return;
        pesosLista.splice(Number(btn.dataset.idx), 1);
        renderListaUno();
        actualizar();
      });
    }

    sincronizarPresentacion();

    return {
      obtenerEstado: calcularEstado,
      prepararEnvio: () => {
        if (selModo && selModo.value === "uno_por_uno" && inputUno && inputUno.value.trim()) {
          agregarPesosDesdeInput();
        }
        if (hiddenPesosUno) hiddenPesosUno.value = pesosLista.join(",");
      },
      limpiar: () => {
        pesosLista = [];
        renderListaUno();
        if (inputUno) inputUno.value = "";
        if (inputBrutoDirecto) inputBrutoDirecto.value = "";
        actualizar();
      },
      actualizar,
    };
  }

  const formEntrada = document.getElementById("form-entrada");
  const ctrlEntrada = inicializarCapturaPeso("entrada");
  if (formEntrada && ctrlEntrada) {
    formEntrada.addEventListener("submit", () => {
      ctrlEntrada.prepararEnvio();
    });
  }

  const selCrudo = document.getElementById("despique-crudo");
  const selLimpio = document.getElementById("despique-limpio");
  const selCocido = document.getElementById("despique-cocido");
  const inpEntrada = document.getElementById("despique-entrada");
  const inpLimpioKg = document.getElementById("despique-limpio-kg");
  const inpCocidoKg = document.getElementById("despique-cocido-kg");
  const mermaBox = document.getElementById("despique-merma-box");
  const rendBox = document.getElementById("despique-rend-box");

  function filtrarSelectPorTipo(selectEl, tipoId) {
    if (!selectEl) return;
    let primerVisible = -1;
    for (let i = 0; i < selectEl.options.length; i += 1) {
      const opt = selectEl.options[i];
      const coincide = opt.dataset.tipoId === tipoId;
      opt.hidden = !coincide;
      opt.disabled = !coincide;
      if (coincide && primerVisible === -1) primerVisible = i;
    }
    if (selectEl.selectedIndex < 0 || selectEl.options[selectEl.selectedIndex].disabled) {
      if (primerVisible !== -1) selectEl.selectedIndex = primerVisible;
    }
  }

  function filtrarDestinosDespique() {
    if (!selCrudo) return;
    const opCrudo = selCrudo.options[selCrudo.selectedIndex];
    const tipoId = opCrudo ? opCrudo.dataset.tipoId : "";
    filtrarSelectPorTipo(selLimpio, tipoId);
    filtrarSelectPorTipo(selCocido, tipoId);
  }

  function actualizarCalculoDespique() {
    if (!selCrudo || !inpEntrada || !mermaBox || !rendBox) return;
    const opCrudo = selCrudo.options[selCrudo.selectedIndex];
    const existenciaG = opCrudo ? Number(opCrudo.dataset.existenciaG || 0) : 0;
    const ent = Number(inpEntrada.value);
    const lim = Number(inpLimpioKg ? inpLimpioKg.value || 0 : 0);
    const coc = Number(inpCocidoKg ? inpCocidoKg.value || 0 : 0);

    if (!inpEntrada.value || Number.isNaN(ent) || ent <= 0) {
      mermaBox.textContent = "0.000 kg";
      rendBox.textContent = "0.00 %";
      mermaBox.classList.remove("live-error");
      rendBox.classList.remove("live-error");
      return;
    }

    const entG = Math.round(ent * 1000);
    const limG = Number.isNaN(lim) || lim < 0 ? 0 : Math.round(lim * 1000);
    const cocG = Number.isNaN(coc) || coc < 0 ? 0 : Math.round(coc * 1000);
    const salG = limG + cocG;

    if (entG > existenciaG) {
      mermaBox.textContent = "Supera existencia disponible";
      mermaBox.classList.add("live-error");
    } else {
      mermaBox.classList.remove("live-error");
    }

    if (salG <= 0) {
      if (entG <= existenciaG) mermaBox.textContent = "0.000 kg";
      rendBox.textContent = "0.00 %";
      rendBox.classList.remove("live-error");
      return;
    }

    if (salG > entG) {
      mermaBox.textContent = "Las salidas superan la entrada";
      rendBox.textContent = "Inválido";
      mermaBox.classList.add("live-error");
      rendBox.classList.add("live-error");
      return;
    }

    const mermaG = entG - salG;
    const rend = (salG * 100) / entG;
    if (entG <= existenciaG) {
      mermaBox.textContent = `${(mermaG / 1000).toFixed(3)} kg`;
      mermaBox.classList.remove("live-error");
    }
    rendBox.textContent = `${rend.toFixed(2)} %`;
    rendBox.classList.remove("live-error");
  }

  if (selCrudo && inpEntrada) {
    selCrudo.addEventListener("change", () => {
      filtrarDestinosDespique();
      actualizarCalculoDespique();
    });
    inpEntrada.addEventListener("input", actualizarCalculoDespique);
    if (inpLimpioKg) inpLimpioKg.addEventListener("input", actualizarCalculoDespique);
    if (inpCocidoKg) inpCocidoKg.addEventListener("input", actualizarCalculoDespique);
    filtrarDestinosDespique();
    actualizarCalculoDespique();
  }

  const posProd = document.getElementById("pos-producto");
  const posImporteBox = document.getElementById("pos-importe-box");
  const btnAgregar = document.getElementById("btn-agregar-carrito");
  const carritoBody = document.getElementById("pos-carrito-body");
  const posTotal = document.getElementById("pos-total");
  const posContador = document.getElementById("pos-contador");
  const itemsJsonInput = document.getElementById("pos-items-json");
  const formCobrar = document.getElementById("form-cobrar");

  function formatoPesos(centavos) {
    return `$${(centavos / 100).toLocaleString("en-US", {
      minimumFractionDigits: 2,
      maximumFractionDigits: 2,
    })}`;
  }

  const ctrlPos = inicializarCapturaPeso("pos", {
    onUpdate: (est) => {
      if (!posProd || !posImporteBox) return;
      if (est.vacio || est.error) {
        posImporteBox.textContent = "$0.00";
        return;
      }
      const optProd = posProd.options[posProd.selectedIndex];
      const precioC = optProd ? Number(optProd.dataset.precioC || 0) : 0;
      const importeC = Math.round((est.netoTotalG / 1000) * precioC);
      posImporteBox.textContent = formatoPesos(importeC);
    },
  });

  if (posProd && ctrlPos && carritoBody) {
    const carrito = [];

    function construirLineaPos() {
      ctrlPos.prepararEnvio();
      const est = ctrlPos.obtenerEstado();
      const optProd = posProd.options[posProd.selectedIndex];
      if (!optProd || !est || est.vacio || est.error || est.netoTotalG <= 0) return null;
      const precioC = Number(optProd.dataset.precioC || 0);
      const importeC = Math.round((est.netoTotalG / 1000) * precioC);
      return {
        producto_id: Number(optProd.value),
        producto_nombre: optProd.dataset.nombre,
        presentacion_id: est.presId,
        presentacion_etiqueta: est.usaEnvase
          ? formatearEtiquetaEnvases(est.cantidad, est.presNombre)
          : "Sin envase",
        modo_peso: est.modo,
        cantidad_envases: est.cantidad,
        peso_envase_kg: est.pesoEnvaseKg,
        pesos_uno: est.pesosUno,
        bruto_kg: (est.brutoTotalG / 1000).toFixed(3),
        tara_kg: (est.taraUnitG / 1000).toFixed(3),
        incluye_envase: est.incluye,
        taraTotalG: est.taraTotalG,
        netoG: est.netoTotalG,
        precioC,
        importeC,
      };
    }

    function renderCarrito() {
      carritoBody.innerHTML = "";
      if (carrito.length === 0) {
        carritoBody.innerHTML = '<tr id="pos-carrito-vacio"><td colspan="7" class="empty-cell">Agrega productos desde el panel izquierdo.</td></tr>';
        posTotal.textContent = "$0.00";
        posContador.textContent = "0 líneas";
        itemsJsonInput.value = "[]";
        return;
      }

      let totalC = 0;
      carrito.forEach((item, idx) => {
        totalC += item.importeC;
        const tr = document.createElement("tr");
        tr.innerHTML = `
          <td><strong>${item.producto_nombre}</strong></td>
          <td>${item.presentacion_etiqueta}</td>
          <td class="num">${(item.taraTotalG / 1000).toFixed(2)}</td>
          <td class="num"><strong>${(item.netoG / 1000).toFixed(2)}</strong></td>
          <td class="num">${formatoPesos(item.precioC)}</td>
          <td class="num"><strong>${formatoPesos(item.importeC)}</strong></td>
          <td><button type="button" class="btn btn-danger btn-sm" data-quitar="${idx}">Quitar</button></td>
        `;
        carritoBody.appendChild(tr);
      });

      posTotal.textContent = formatoPesos(totalC);
      posContador.textContent = `${carrito.length} línea(s)`;
      itemsJsonInput.value = JSON.stringify(
        carrito.map((c) => ({
          producto_id: c.producto_id,
          presentacion_id: c.presentacion_id,
          modo_peso: c.modo_peso,
          cantidad_envases: c.cantidad_envases,
          peso_envase_kg: c.peso_envase_kg,
          pesos_uno: c.pesos_uno,
          bruto_kg: c.bruto_kg,
          tara_kg: c.tara_kg,
          incluye_envase: c.incluye_envase,
        }))
      );
    }

    btnAgregar.addEventListener("click", () => {
      const linea = construirLineaPos();
      if (!linea) return;
      carrito.push(linea);
      ctrlPos.limpiar();
      renderCarrito();
    });

    carritoBody.addEventListener("click", (e) => {
      const btn = e.target.closest("[data-quitar]");
      if (!btn) return;
      carrito.splice(Number(btn.dataset.quitar), 1);
      renderCarrito();
    });

    formCobrar.addEventListener("submit", (e) => {
      if (carrito.length === 0) {
        const linea = construirLineaPos();
        if (linea) {
          carrito.push(linea);
          renderCarrito();
        } else {
          e.preventDefault();
          alert("Agrega al menos un producto al carrito antes de cobrar.");
        }
      }
    });

    posProd.addEventListener("change", () => ctrlPos.actualizar());
  }
});

/* ---- Tema visual: modo oscuro, avisos que se van solos y números animados ---- */
document.addEventListener("DOMContentLoaded", () => {
  const btnTema = document.getElementById("btn-tema");
  if (btnTema) {
    btnTema.addEventListener("click", () => {
      const raiz = document.documentElement;
      const nuevo = raiz.getAttribute("data-theme") === "dark" ? "light" : "dark";
      raiz.setAttribute("data-theme", nuevo);
      try { localStorage.setItem("cj-tema", nuevo); } catch (e) { /* sin almacenamiento */ }
    });
  }

  document.querySelectorAll(".flash").forEach((aviso, i) => {
    const cerrar = () => {
      aviso.classList.add("saliendo");
      setTimeout(() => aviso.remove(), 450);
    };
    aviso.addEventListener("click", cerrar);
    setTimeout(cerrar, 5500 + i * 700);
  });

  const animar = (el) => {
    el.classList.remove("pop");
    void el.offsetWidth;
    el.classList.add("pop");
  };
  const observador = new MutationObserver((cambios) => {
    cambios.forEach((c) => {
      const el = c.target.nodeType === 1 ? c.target : c.target.parentElement;
      if (el) animar(el);
    });
  });
  document.querySelectorAll(".live-big, #pos-total").forEach((el) => {
    observador.observe(el, { childList: true, characterData: true, subtree: true });
  });
});
