// Lista de reacciones con buscador. Solo lee datos del servidor local.
"use strict";

let reacciones = [];

// Quita tildes y pasa a minúsculas: "Bromación" -> "bromacion".
function normalizar(texto) {
  return (texto || "").normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase();
}

function crear(etiqueta, clase, contenido) {
  const el = document.createElement(etiqueta);
  if (clase) el.className = clase;
  if (contenido !== undefined) el.textContent = contenido; // textContent: nunca interpreta HTML
  return el;
}

function coincide(r, consulta) {
  if (!consulta) return true;
  const campos = [r.codigo, r.carpeta, r.nombre, r.producto].concat(r.sinonimos);
  return campos.some(c => normalizar(c).includes(consulta));
}

function ordenar(lista, criterio) {
  const copia = lista.slice();
  if (criterio === "codigo") {
    copia.sort((a, b) => (a.codigo || a.carpeta).localeCompare(b.codigo || b.carpeta, "es", { numeric: true }));
  } else {
    const signo = criterio === "fecha-asc" ? 1 : -1;
    copia.sort((a, b) => signo * (a.fecha || "").localeCompare(b.fecha || ""));
  }
  return copia;
}

function direccionDetalle(r) {
  return "/reaccion?c=" + encodeURIComponent(r.carpeta);
}

function fila(r) {
  const tr = crear("tr", "fila-reaccion");
  const href = direccionDetalle(r);
  // Clic en cualquier parte de la fila abre el detalle; Ctrl/Cmd+clic, en otra pestaña.
  tr.addEventListener("click", evento => {
    if (evento.target.closest("a")) return;     // el enlace del código ya se encarga
    if (evento.ctrlKey || evento.metaKey) window.open(href, "_blank");
    else window.location.href = href;
  });

  const tdImg = crear("td", "esquema");
  if (r.imagen) {
    const img = crear("img");
    img.src = "/datos/" + encodeURIComponent(r.carpeta) + "/" + encodeURIComponent(r.imagen);
    img.alt = "Esquema " + (r.codigo || r.carpeta);
    img.loading = "lazy";
    tdImg.appendChild(img);
  } else {
    tdImg.appendChild(crear("span", "sin-imagen", "sin esquema"));
  }
  tr.appendChild(tdImg);

  const tdCodigo = crear("td", "codigo");
  const enlace = crear("a", "", r.codigo || r.carpeta);
  enlace.href = href;
  tdCodigo.appendChild(enlace);
  if (r.errores.length || r.avisos.length) {
    const esError = r.errores.length > 0;
    const marca = crear("span", esError ? "marca error" : "marca aviso", "⚠");
    const lineas = r.errores.map(e => "ERROR: " + e).concat(r.avisos.map(a => "AVISO: " + a));
    marca.title = lineas.join("\n");
    tdCodigo.appendChild(marca);
  }
  tr.appendChild(tdCodigo);

  tr.appendChild(crear("td", "", r.nombre));

  const tdProd = crear("td");
  tdProd.appendChild(crear("div", "", r.producto));
  if (r.sinonimos.length) tdProd.appendChild(crear("div", "sinonimos", r.sinonimos.join(", ")));
  tr.appendChild(tdProd);

  tr.appendChild(crear("td", "fecha", r.fecha));

  const tdEstado = crear("td");
  if (r.estado) {
    tdEstado.appendChild(crear("span", "estado estado-" + normalizar(r.estado).replace(/\s+/g, "-"), r.estado));
  }
  tr.appendChild(tdEstado);

  tr.appendChild(crear("td", "rendimiento", r.rendimiento));

  // Espectros sin exportar (PNG/PDF): "RMN: no procesado", etc.
  const tdEsp = crear("td", "espectros");
  const pendientes = r.pendientes || [];
  if (pendientes.length) {
    pendientes.forEach(p => tdEsp.appendChild(crear("span", "pendiente", p + ": no procesado")));
  } else {
    tdEsp.appendChild(crear("span", "completo", "✓"));
    tdEsp.title = "Todos los espectros tienen PNG o PDF.";
  }
  tr.appendChild(tdEsp);
  return tr;
}

function mostrar() {
  const consulta = normalizar(document.getElementById("buscar").value.trim());
  const estado = document.getElementById("estado").value;
  const criterio = document.getElementById("orden").value;

  const visibles = ordenar(
    reacciones.filter(r => coincide(r, consulta) && (!estado || r.estado === estado)),
    criterio
  );

  const cuerpo = document.getElementById("filas");
  cuerpo.replaceChildren(...visibles.map(fila));
  document.getElementById("vacio").hidden = visibles.length > 0;
  document.getElementById("contador").textContent =
    visibles.length + " de " + reacciones.length + " reacciones";
}

async function cargar() {
  try {
    const resp = await fetch("/api/reacciones");
    if (!resp.ok) throw new Error("respuesta " + resp.status);
    const datos = await resp.json();
    reacciones = datos.reacciones;
    document.getElementById("carpeta").textContent = "· " + datos.carpeta;
    mostrar();
  } catch (e) {
    document.getElementById("contador").textContent =
      "No se pudo leer la lista de reacciones (" + e.message + "). ¿Está abierto el servidor?";
  }
}

// --- "Añadir entrada": abre nueva.bat en una ventana nueva (lo hace el servidor) ---
const TOKEN = (document.querySelector('meta[name="token"]') || {}).content || "";

async function nuevaReaccion() {
  const estado = document.getElementById("estado-nueva");
  estado.textContent = "Abriendo…";
  try {
    const resp = await fetch("/api/nueva-reaccion", { method: "POST", headers: { "X-Token": TOKEN } });
    const r = await resp.json();
    estado.textContent = r.ok
      ? "Se abrió una ventana para cargar la reacción. Al terminar, volvé acá: la lista se actualiza sola."
      : "✗ " + r.motivo;
  } catch (e) {
    estado.textContent = "✗ No se pudo contactar al servidor.";
  }
}

document.getElementById("buscar").addEventListener("input", mostrar);
document.getElementById("estado").addEventListener("change", mostrar);
document.getElementById("orden").addEventListener("change", mostrar);
document.getElementById("nueva").addEventListener("click", nuevaReaccion);
document.getElementById("actualizar").addEventListener("click", cargar);
// Al volver a esta pestaña (por ejemplo, después de cargar una reacción), se actualiza la lista.
document.addEventListener("visibilitychange", () => { if (!document.hidden) cargar(); });
window.addEventListener("focus", cargar);
cargar();
