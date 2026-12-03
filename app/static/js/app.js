document.addEventListener("DOMContentLoaded", () => {
  const btnMenu = document.getElementById("btn-menu");
  const sidebar = document.getElementById("sidebar");
  if (btnMenu && sidebar) {
    btnMenu.addEventListener("click", () => {
      sidebar.classList.toggle("open");
    });
  }

  const selPres = document.getElementById("entrada-presentacion");
  const inputTara = document.getElementById("entrada-tara");
  const inputBruto = document.getElementById("entrada-bruto");
  const netoBox = document.getElementById("entrada-neto-box");

  function actualizarNetoEntrada() {
    if (!selPres || !inputTara || !inputBruto || !netoBox) return;
    const opcion = selPres.options[selPres.selectedIndex];
    const taraG = opcion ? Number(opcion.dataset.taraG || 0) : 0;
    inputTara.value = (taraG / 1000).toFixed(3);

    const brutoKg = Number(inputBruto.value);
    if (!inputBruto.value || Number.isNaN(brutoKg) || brutoKg <= 0) {
      netoBox.textContent = "0.000 kg";
      netoBox.classList.remove("live-error");
      return;
    }

    const brutoG = Math.round(brutoKg * 1000);
    const netoG = brutoG - taraG;
    if (netoG <= 0) {
      netoBox.textContent = "La tara debe ser menor al peso bruto";
      netoBox.classList.add("live-error");
    } else {
      netoBox.textContent = `${(netoG / 1000).toFixed(3)} kg`;
      netoBox.classList.remove("live-error");
    }
  }

  if (selPres && inputBruto) {
    selPres.addEventListener("change", actualizarNetoEntrada);
    inputBruto.addEventListener("input", actualizarNetoEntrada);
    actualizarNetoEntrada();
  }

  const selCrudo = document.getElementById("despique-crudo");
  const selLimpio = document.getElementById("despique-limpio");
  const inpEntrada = document.getElementById("despique-entrada");
  const inpSalida = document.getElementById("despique-salida");
  const mermaBox = document.getElementById("despique-merma-box");
  const rendBox = document.getElementById("despique-rend-box");

  function filtrarLimpioPorTipo() {
    if (!selCrudo || !selLimpio) return;
    const opCrudo = selCrudo.options[selCrudo.selectedIndex];
    const tipoId = opCrudo ? opCrudo.dataset.tipoId : "";
    let primerVisible = -1;
    for (let i = 0; i < selLimpio.options.length; i += 1) {
      const opt = selLimpio.options[i];
      const coincide = opt.dataset.tipoId === tipoId;
      opt.hidden = !coincide;
      opt.disabled = !coincide;
      if (coincide && primerVisible === -1) primerVisible = i;
    }
    if (selLimpio.selectedIndex < 0 || selLimpio.options[selLimpio.selectedIndex].disabled) {
      if (primerVisible !== -1) selLimpio.selectedIndex = primerVisible;
    }
  }

  function actualizarCalculoDespique() {
    if (!selCrudo || !inpEntrada || !inpSalida || !mermaBox || !rendBox) return;
    const opCrudo = selCrudo.options[selCrudo.selectedIndex];
    const existenciaG = opCrudo ? Number(opCrudo.dataset.existenciaG || 0) : 0;
    const ent = Number(inpEntrada.value);
    const sal = Number(inpSalida.value);

    if (!inpEntrada.value || Number.isNaN(ent) || ent <= 0) {
      mermaBox.textContent = "0.000 kg";
      rendBox.textContent = "0.00 %";
      mermaBox.classList.remove("live-error");
      rendBox.classList.remove("live-error");
      return;
    }

    const entG = Math.round(ent * 1000);
    if (entG > existenciaG) {
      mermaBox.textContent = "Supera existencia disponible";
      mermaBox.classList.add("live-error");
    } else {
      mermaBox.classList.remove("live-error");
    }

    if (!inpSalida.value || Number.isNaN(sal) || sal <= 0) {
      if (entG <= existenciaG) mermaBox.textContent = "0.000 kg";
      rendBox.textContent = "0.00 %";
      rendBox.classList.remove("live-error");
      return;
    }

    const salG = Math.round(sal * 1000);
    if (salG > entG) {
      mermaBox.textContent = "La salida supera la entrada";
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

  if (selCrudo && selLimpio) {
    selCrudo.addEventListener("change", () => {
      filtrarLimpioPorTipo();
      actualizarCalculoDespique();
    });
    inpEntrada.addEventListener("input", actualizarCalculoDespique);
    inpSalida.addEventListener("input", actualizarCalculoDespique);
    filtrarLimpioPorTipo();
    actualizarCalculoDespique();
  }

  const posProd = document.getElementById("pos-producto");
  const posPres = document.getElementById("pos-presentacion");
  const posTara = document.getElementById("pos-tara");
  const posBruto = document.getElementById("pos-bruto");
  const posNetoBox = document.getElementById("pos-neto-box");
  const posImporteBox = document.getElementById("pos-importe-box");
  const btnAgregar = document.getElementById("btn-agregar-carrito");
  const carritoBody = document.getElementById("pos-carrito-body");
  const posTotal = document.getElementById("pos-total");
  const posContador = document.getElementById("pos-contador");
  const itemsJsonInput = document.getElementById("pos-items-json");
  const formCobrar = document.getElementById("form-cobrar");

  if (posProd && posPres && posTara && posBruto && carritoBody) {
    const carrito = [];

    function formatoPesos(centavos) {
      return `$${(centavos / 100).toLocaleString("en-US", {
        minimumFractionDigits: 2,
        maximumFractionDigits: 2,
      })}`;
    }

    function sincronizarTaraPos() {
      const opt = posPres.options[posPres.selectedIndex];
      const taraG = opt ? Number(opt.dataset.taraG || 0) : 0;
      posTara.value = (taraG / 1000).toFixed(3);
      actualizarLineaPos();
    }

    function obtenerLineaActual() {
      const optProd = posProd.options[posProd.selectedIndex];
      const optPres = posPres.options[posPres.selectedIndex];
      if (!optProd || !optPres) return null;

      const precioC = Number(optProd.dataset.precioC || 0);
      const brutoKg = Number(posBruto.value);
      const taraKg = Number(posTara.value || 0);
      if (!posBruto.value || Number.isNaN(brutoKg) || brutoKg <= 0 || Number.isNaN(taraKg) || taraKg < 0) {
        return { error: null, brutoG: 0, taraG: 0, netoG: 0, importeC: 0 };
      }

      const brutoG = Math.round(brutoKg * 1000);
      const taraG = Math.round(taraKg * 1000);
      if (taraG >= brutoG) {
        return { error: "La tara debe ser menor al bruto", brutoG, taraG, netoG: 0, importeC: 0 };
      }
      const netoG = brutoG - taraG;
      const importeC = Math.round((netoG / 1000) * precioC);
      return {
        error: null,
        producto_id: Number(optProd.value),
        producto_nombre: optProd.dataset.nombre,
        presentacion_id: Number(optPres.value),
        bruto_kg: (brutoG / 1000).toFixed(3),
        tara_kg: (taraG / 1000).toFixed(3),
        brutoG,
        taraG,
        netoG,
        precioC,
        importeC,
      };
    }

    function actualizarLineaPos() {
      const calc = obtenerLineaActual();
      if (!calc) return;
      if (calc.error) {
        posNetoBox.textContent = calc.error;
        posNetoBox.classList.add("live-error");
        posImporteBox.textContent = "$0.00";
        return;
      }
      posNetoBox.classList.remove("live-error");
      posNetoBox.textContent = `${(calc.netoG / 1000).toFixed(3)} kg`;
      posImporteBox.textContent = formatoPesos(calc.importeC);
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
          <td class="num">${(item.brutoG / 1000).toFixed(2)}</td>
          <td class="num">${(item.taraG / 1000).toFixed(2)}</td>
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
          bruto_kg: c.bruto_kg,
          tara_kg: c.tara_kg,
        }))
      );
    }

    btnAgregar.addEventListener("click", () => {
      const calc = obtenerLineaActual();
      if (!calc || calc.error || calc.netoG <= 0) {
        actualizarLineaPos();
        return;
      }
      carrito.push(calc);
      posBruto.value = "";
      actualizarLineaPos();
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
        const calc = obtenerLineaActual();
        if (calc && !calc.error && calc.netoG > 0) {
          carrito.push(calc);
          renderCarrito();
        } else {
          e.preventDefault();
          alert("Agrega al menos un producto al carrito antes de cobrar.");
        }
      }
    });

    posProd.addEventListener("change", actualizarLineaPos);
    posPres.addEventListener("change", sincronizarTaraPos);
    posTara.addEventListener("input", actualizarLineaPos);
    posBruto.addEventListener("input", actualizarLineaPos);
    sincronizarTaraPos();
  }
});
