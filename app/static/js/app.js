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
});
