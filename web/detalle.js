// Página de detalle de una reacción. Solo lee datos del servidor local.
"use strict";

function crear(etiqueta, clase, contenido) {
  const el = document.createElement(etiqueta);
  if (clase) el.className = clase;
  if (contenido !== undefined && contenido !== null) el.textContent = contenido; // nunca HTML
  return el;
}

function normalizar(texto) {
  return (texto || "").normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase();
}

// 1.5 -> "1,5"; null -> "-"
function numero(valor) {
  if (valor === null || valor === undefined || valor === "") return "-";
  const n = Number(valor);
  if (!isFinite(n)) return String(valor);
  return String(Math.round(n * 1000) / 1000).replace(".", ",");
}

function texto(valor) {
  return valor === null || valor === undefined || valor === "" ? "-" : String(valor);
}

// /archivo/<carpeta>/<subcarpeta>/<ruta con carpetas>
function direccionArchivo(carpeta, subcarpeta, ruta) {
  return "/archivo/" + [carpeta, subcarpeta].concat(ruta.split("/"))
    .map(encodeURIComponent).join("/");
}

function mostrarEncabezado(d) {
  const f = d.ficha;
  const titulo = (f.codigo || d.carpeta) + (f.nombre ? " — " + f.nombre : "");
  document.getElementById("titulo").textContent = titulo;
  document.title = f.codigo || d.carpeta;

  const meta = document.getElementById("meta");
  if (f.estado) {
    meta.appendChild(crear("span", "estado estado-" + normalizar(f.estado).replace(/\s+/g, "-"), f.estado));
  }
  if (f.fecha) meta.appendChild(crear("span", "dato", "Fecha: " + f.fecha));
  if (f.descripcion) meta.appendChild(crear("span", "dato", f.descripcion));

  const alertas = document.getElementById("alertas");
  if (d.errores.length || d.avisos.length) {
    const caja = crear("div", d.errores.length ? "alerta error" : "alerta aviso");
    caja.appendChild(crear("strong", "", "⚠ El validador encontró:"));
    const lista = crear("ul");
    d.errores.forEach(e => lista.appendChild(crear("li", "", "ERROR: " + e)));
    d.avisos.forEach(a => lista.appendChild(crear("li", "", "AVISO: " + a)));
    caja.appendChild(lista);
    alertas.appendChild(caja);
  }
}

function mostrarEsquema(d) {
  const caja = document.getElementById("esquema");
  if (!d.imagen) {
    caja.appendChild(crear("p", "vacio", "Esta reacción todavía no tiene esquema."));
    return;
  }
  const enlace = crear("a");
  enlace.href = "/datos/" + encodeURIComponent(d.carpeta) + "/" + encodeURIComponent(d.imagen);
  enlace.target = "_blank";
  const img = crear("img");
  img.src = enlace.href;
  img.alt = "Esquema de la reacción " + (d.ficha.codigo || d.carpeta);
  enlace.appendChild(img);
  caja.appendChild(enlace);
}

function filaTabla(etiqueta, valor) {
  const tr = crear("tr");
  tr.appendChild(crear("th", "", etiqueta));
  tr.appendChild(crear("td", "", texto(valor)));
  return tr;
}

function mostrarTablas(d) {
  const cuerpo = document.getElementById("reactivos");
  const reactivos = d.calculo.reactivos;
  if (!reactivos.length) {
    const tr = crear("tr");
    const td = crear("td", "vacio", "Sin reactivos cargados.");
    td.colSpan = 4;
    tr.appendChild(td);
    cuerpo.appendChild(tr);
  }
  reactivos.forEach(r => {
    const tr = crear("tr", r.limitante ? "limitante" : "");
    tr.appendChild(crear("td", "", r.nombre));
    tr.appendChild(crear("td", "num", numero(r.equivalentes)));
    tr.appendChild(crear("td", "num", numero(r.mmol)));
    tr.appendChild(crear("td", "centro", r.limitante ? "✓" : ""));
    cuerpo.appendChild(tr);
  });

  const f = d.ficha;
  const p = (f.producto_esperado && typeof f.producto_esperado === "object") ? f.producto_esperado : {};
  const c = d.calculo;
  const condiciones = document.getElementById("condiciones");
  [
    ["Producto esperado", p.nombre],
    ["Sinónimos", Array.isArray(p.sinonimos) && p.sinonimos.length ? p.sinonimos.join(", ") : ""],
    ["SMILES", p.smiles],
    ["Solvente", f.solvente],
    ["Atmósfera", f.atmosfera],
    ["Temperatura", f.temperatura],
    ["Tiempo", f.tiempo],
    ["Rendimiento", f.rendimiento],
    ["mmol de producto (100 %)", c.escala === null ? "" : numero(c.escala)],
    ["mmol de producto (según rendimiento)", c.mmol_producto === null ? "" : numero(c.mmol_producto)],
    ["Plantilla del esquema", f.plantilla],
    ["Comentario", f.otro_comentario],
  ].forEach(([etiqueta, valor]) => condiciones.appendChild(filaTabla(etiqueta, valor)));
}

// --- acciones: abrir carpeta y subir archivos (piden la clave de sesión) ---

const TOKEN = (document.querySelector('meta[name="token"]') || {}).content || "";
let datosActuales = null;

async function accion(url, cuerpo, extraHeaders) {
  const opciones = { method: "POST", headers: Object.assign({ "X-Token": TOKEN }, extraHeaders || {}) };
  if (cuerpo !== undefined) opciones.body = cuerpo;
  const resp = await fetch(url, opciones);
  let datos;
  try { datos = await resp.json(); } catch (e) { datos = { ok: false, motivo: "Respuesta inesperada del servidor." }; }
  return datos;
}

async function abrirCarpeta(seccion, etiquetaEstado) {
  let url = "/api/abrir-carpeta?c=" + encodeURIComponent(datosActuales.carpeta);
  if (seccion) url += "&s=" + encodeURIComponent(seccion);
  etiquetaEstado.textContent = "Abriendo…";
  try {
    const r = await accion(url);
    etiquetaEstado.textContent = r.ok ? "Abierta en el Explorador." : "✗ " + r.motivo;
  } catch (e) {
    etiquetaEstado.textContent = "✗ No se pudo contactar al servidor.";
  }
}

async function abrirArchivo(seccion, ruta, etiquetaEstado) {
  const url = "/api/abrir-archivo?c=" + encodeURIComponent(datosActuales.carpeta) +
              "&s=" + encodeURIComponent(seccion) + "&r=" + encodeURIComponent(ruta);
  etiquetaEstado.textContent = "Abriendo…";
  try {
    const r = await accion(url);
    etiquetaEstado.textContent = r.ok ? "Abierto (puede tardar unos segundos)." : "✗ " + r.motivo;
  } catch (e) {
    etiquetaEstado.textContent = "✗ No se pudo contactar al servidor.";
  }
}

async function subirArchivos(seccion, columna, archivos, lista) {
  lista.replaceChildren();
  for (const archivo of archivos) {
    const item = crear("li", "", archivo.name + ": subiendo…");
    lista.appendChild(item);
    let url = "/api/subir?c=" + encodeURIComponent(datosActuales.carpeta) +
              "&s=" + encodeURIComponent(seccion);
    if (columna) url += "&col=" + encodeURIComponent(columna);
    try {
      const r = await accion(url, archivo, {
        "Content-Type": "application/octet-stream",
        "X-Nombre": encodeURIComponent(archivo.name),
      });
      if (r.ok) {
        item.className = "ok";
        item.textContent = "✓ " + archivo.name + " → guardado como " + r.guardado_como +
                           (r.aviso ? " (" + r.aviso + ")" : "");
      } else {
        item.className = "rechazo";
        item.textContent = "✗ " + archivo.name + ": " + r.motivo;
      }
    } catch (e) {
      item.className = "rechazo";
      item.textContent = "✗ " + archivo.name + ": no se pudo contactar al servidor.";
    }
  }
  await recargarSecciones();
  // Mantener visible el resultado de la subida tras recargar.
  const clave = seccion + "/" + (columna || "");
  const destino = Array.from(document.querySelectorAll(".resultado-subida"))
    .find(el => el.dataset.destino === clave);
  if (destino) destino.replaceWith(lista);
}

async function recargarSecciones() {
  const resp = await fetch("/api/reaccion?c=" + encodeURIComponent(datosActuales.carpeta));
  if (!resp.ok) return;
  datosActuales = await resp.json();
  document.getElementById("secciones").replaceChildren();
  mostrarSecciones(datosActuales);
}

function mostrarCarpeta(d) {
  document.getElementById("ruta").textContent = d.ruta;
  const estado = document.getElementById("estado-carpeta");
  document.getElementById("abrir-carpeta").addEventListener("click", () => abrirCarpeta("", estado));
  document.getElementById("copiar-ruta").addEventListener("click", async () => {
    try {
      await navigator.clipboard.writeText(d.ruta);
      estado.textContent = "Ruta copiada.";
    } catch (e) {
      estado.textContent = "No se pudo copiar; seleccioná la ruta y copiala a mano.";
    }
  });
}

// Botón "Subir archivos" (+ selector oculto) y la lista donde se ve el resultado.
function controlesDeSubida(d, seccion, columna, texto) {
  const lista = crear("ul", "resultado-subida");
  lista.dataset.destino = seccion + "/" + (columna || "");
  const selector = crear("input");
  selector.type = "file";
  selector.multiple = true;
  selector.accept = d.extensiones_subida.join(",");
  selector.hidden = true;
  selector.addEventListener("change", () => {
    if (selector.files.length) subirArchivos(seccion, columna, Array.from(selector.files), lista);
  });
  const boton = crear("button", "", texto || "Subir archivos");
  boton.type = "button";
  boton.title = "Permitidos: " + d.extensiones_subida.join(", ");
  boton.addEventListener("click", () => selector.click());
  return { boton, selector, lista };
}

// Recuadro "No procesado": falta el PNG/PDF exportado.
function avisoNoProcesado(crudos) {
  const caja = crear("div", "no-procesado");
  caja.appendChild(crear("strong", "", "No procesado"));
  caja.appendChild(crear("span", "", crudos.length
    ? " — hay datos (" + crudos.join(", ") + ") pero falta exportar el PNG/PDF. Exportalo y subilo."
    : " — todavía no hay PNG ni PDF. Exportalo desde el programa y subilo."));
  return caja;
}

function mostrarSecciones(d) {
  const contenedor = document.getElementById("secciones");
  d.secciones.forEach(s => {
    const seccion = crear("section", "tarjeta");
    seccion.dataset.seccion = s.subcarpeta;
    seccion.appendChild(crear("h2", "", s.titulo));

    // Barra de la sección: subir (si no tiene columnas) y abrir su carpeta.
    const barra = crear("div", "acciones");
    const estado = crear("span", "estado-accion");
    let lista = null;
    if (!s.columnas.length) {
      const subida = controlesDeSubida(d, s.subcarpeta, "");
      barra.append(subida.boton, subida.selector);
      lista = subida.lista;
    }
    const abrir = crear("button", "", "Abrir carpeta " + s.titulo);
    abrir.type = "button";
    abrir.disabled = !s.existe;
    if (!s.existe) abrir.title = "La carpeta todavía no existe (se crea al subir el primer archivo).";
    abrir.addEventListener("click", () => abrirCarpeta(s.subcarpeta, estado));
    barra.append(abrir, estado);
    seccion.appendChild(barra);

    if (s.columnas.length) {
      // Una columna por tipo de imagen (ej. CG-MS: cromatograma | espectro de masas).
      const grilla = crear("div", "columnas-seccion");
      s.columnas.forEach(c => {
        const columna = crear("div", "columna");
        columna.appendChild(crear("h3", "", c.titulo));
        const subida = controlesDeSubida(d, s.subcarpeta, c.columna, "Subir " + c.titulo.toLowerCase());
        const acciones = crear("div", "acciones");
        acciones.append(subida.boton, subida.selector);
        columna.append(acciones, subida.lista);
        if (s.requiere_imagen && !c.procesado) columna.appendChild(avisoNoProcesado(s.otros));
        if (c.archivos.length) columna.appendChild(galeria(d, s.subcarpeta, c.archivos));
        grilla.appendChild(columna);
      });
      seccion.appendChild(grilla);
      if (s.archivos.length) {
        seccion.appendChild(crear("h3", "", "Sin clasificar (subidos fuera de las columnas)"));
        seccion.appendChild(galeria(d, s.subcarpeta, s.archivos));
      }
    } else {
      seccion.appendChild(lista);
      if (s.requiere_imagen && !s.procesado) seccion.appendChild(avisoNoProcesado(s.otros));
      if (s.archivos.length) seccion.appendChild(galeria(d, s.subcarpeta, s.archivos));
      else if (!s.requiere_imagen && !s.otros.length) {
        seccion.appendChild(crear("p", "vacio", "Sin archivos todavía."));
      }
    }

    if (s.otros.length) {
      seccion.appendChild(crear("h3", "", "Otros archivos (no se muestran en el navegador)"));
      const otros = crear("ul", "otros-archivos");
      s.otros.forEach(nombre => {
        const item = crear("li");
        item.appendChild(crear("span", "", nombre));
        // .mnova -> "Abrir en MestReNova", .qgd -> "Abrir en GCMSsolution"
        const punto = nombre.lastIndexOf(".");
        const ext = punto >= 0 ? nombre.slice(punto).toLowerCase() : "";
        const programa = (d.abrir_con || {})[ext];
        if (programa && !nombre.endsWith("/")) {
          const boton = crear("button", "boton-abrir", "Abrir en " + programa);
          boton.type = "button";
          const estado = crear("span", "estado-accion");
          boton.addEventListener("click", () => abrirArchivo(s.subcarpeta, nombre, estado));
          item.append(" ", boton, " ", estado);
        }
        otros.appendChild(item);
      });
      seccion.appendChild(otros);
    }
    contenedor.appendChild(seccion);
  });
}

function galeria(d, subcarpeta, archivos) {
  const contenedor = crear("div", "galeria");
  archivos.forEach(a => {
      const url = direccionArchivo(d.carpeta, subcarpeta, a.ruta);
      const figura = crear("figure", a.tipo === "pdf" ? "archivo-pdf" : "archivo-imagen");
      if (a.tipo === "pdf") {
        const marco = crear("iframe");
        marco.src = url;
        marco.title = a.ruta;
        figura.appendChild(marco);
      } else {
        // Ajustada a la pantalla por defecto; clic = tamaño real / volver a ajustar.
        const marco = crear("div", "marco-imagen");
        const img = crear("img");
        img.src = url;
        img.alt = a.ruta;
        img.loading = "lazy";
        img.title = "Clic para ampliar / reducir";
        img.addEventListener("click", () => img.classList.toggle("tamano-real"));
        marco.appendChild(img);
        figura.appendChild(marco);
      }
      const pie = crear("figcaption");
      pie.appendChild(crear("span", "", a.ruta + (a.tipo === "pdf" ? " " : " · clic para ampliar/reducir · ")));
      const abrir = crear("a", "", "abrir aparte");
      abrir.href = url;
      abrir.target = "_blank";
      pie.appendChild(abrir);
      figura.appendChild(pie);
      contenedor.appendChild(figura);
  });
  return contenedor;
}

async function cargar() {
  const carpeta = new URLSearchParams(window.location.search).get("c") || "";
  const error = document.getElementById("error");
  try {
    const resp = await fetch("/api/reaccion?c=" + encodeURIComponent(carpeta));
    if (!resp.ok) throw new Error(await resp.text());
    const d = await resp.json();
    datosActuales = d;
    mostrarEncabezado(d);
    mostrarEsquema(d);
    mostrarTablas(d);
    mostrarCarpeta(d);
    mostrarSecciones(d);
    document.getElementById("contenido").hidden = false;
  } catch (e) {
    document.getElementById("titulo").textContent = "No se pudo abrir la reacción";
    error.textContent = e.message + " ¿Está abierto el servidor?";
    error.hidden = false;
  }
}

cargar();
