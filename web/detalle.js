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

function mostrarSecciones(d) {
  const contenedor = document.getElementById("secciones");
  d.secciones.forEach(s => {
    const seccion = crear("section", "tarjeta");
    seccion.appendChild(crear("h2", "", s.titulo));

    if (!s.archivos.length && !s.otros.length) {
      seccion.appendChild(crear("p", "vacio", "Sin archivos todavía."));
    }

    const galeria = crear("div", "galeria");
    s.archivos.forEach(a => {
      const url = direccionArchivo(d.carpeta, s.subcarpeta, a.ruta);
      const figura = crear("figure", a.tipo === "pdf" ? "archivo-pdf" : "archivo-imagen");
      if (a.tipo === "pdf") {
        const marco = crear("iframe");
        marco.src = url;
        marco.title = a.ruta;
        figura.appendChild(marco);
      } else {
        const enlace = crear("a");
        enlace.href = url;
        enlace.target = "_blank";
        const img = crear("img");
        img.src = url;
        img.alt = a.ruta;
        img.loading = "lazy";
        enlace.appendChild(img);
        figura.appendChild(enlace);
      }
      const pie = crear("figcaption");
      pie.appendChild(crear("span", "", a.ruta + " "));
      const abrir = crear("a", "", "abrir aparte");
      abrir.href = url;
      abrir.target = "_blank";
      pie.appendChild(abrir);
      figura.appendChild(pie);
      galeria.appendChild(figura);
    });
    if (s.archivos.length) seccion.appendChild(galeria);

    if (s.otros.length) {
      seccion.appendChild(crear("h3", "", "Otros archivos (no se muestran en el navegador)"));
      const lista = crear("ul", "otros-archivos");
      s.otros.forEach(nombre => lista.appendChild(crear("li", "", nombre)));
      seccion.appendChild(lista);
    }
    contenedor.appendChild(seccion);
  });
}

async function cargar() {
  const carpeta = new URLSearchParams(window.location.search).get("c") || "";
  const error = document.getElementById("error");
  try {
    const resp = await fetch("/api/reaccion?c=" + encodeURIComponent(carpeta));
    if (!resp.ok) throw new Error(await resp.text());
    const d = await resp.json();
    mostrarEncabezado(d);
    mostrarEsquema(d);
    mostrarTablas(d);
    mostrarSecciones(d);
    document.getElementById("contenido").hidden = false;
  } catch (e) {
    document.getElementById("titulo").textContent = "No se pudo abrir la reacción";
    error.textContent = e.message + " ¿Está abierto el servidor?";
    error.hidden = false;
  }
}

cargar();
