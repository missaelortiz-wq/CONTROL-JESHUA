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
});
