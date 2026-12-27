const moneda = new Intl.NumberFormat("es-GT", {
    style: "currency",
    currency: "GTQ"
});

const numero = new Intl.NumberFormat("es-GT");
const selector = document.getElementById("periodo");
const actualizar = document.getElementById("actualizar-dashboard");
const mensajeError = document.getElementById("dashboard-error");

let solicitudActual = null;

function texto(id, valor) {
    document.getElementById(id).textContent = valor;
}

function fechaISO(fecha) {
    return fecha.toISOString().slice(0, 10);
}

function obtenerPeriodo() {
    const partes = new Intl.DateTimeFormat("en-CA", {
        timeZone: "America/Guatemala",
        year: "numeric",
        month: "2-digit",
        day: "2-digit"
    }).formatToParts(new Date());

    const valores = Object.fromEntries(
        partes.map(p => [p.type, p.value])
    );

    const hoy = new Date(
        `${valores.year}-${valores.month}-${valores.day}T00:00:00Z`
    );

    const desde = new Date(hoy);

    switch (selector.value) {
        case "semana":
            desde.setUTCDate(
                desde.getUTCDate() - (desde.getUTCDay() + 6) % 7
            );
            break;

        case "mes":
            desde.setUTCDate(1);
            break;

        case "anio":
            desde.setUTCMonth(0, 1);
            break;
    }

    return new URLSearchParams({
        desde: fechaISO(desde),
        hasta: fechaISO(hoy)
    }).toString();
}

async function consultar(ruta, signal) {
    const respuesta = await fetch(ruta, {
        credentials: "same-origin",
        cache: "no-store",
        signal
    });

    if (respuesta.status === 401) {
        window.location.replace("/login");
        throw new Error("La sesion ha expirado.");
    }

    if (!respuesta.ok) {
        throw new Error("No se pudieron obtener los reportes.");
    }

    return respuesta.json();
}

function mostrarResumen(datos) {
    const { ventas, compras, autoconsumo, inventario } = datos;

    texto("total-ventas", moneda.format(ventas.total));
    texto("cantidad-ventas", `${numero.format(ventas.cantidad)} ventas`);
    texto("ganancia-bruta", moneda.format(ventas.ganancia_bruta));

    texto("total-compras", moneda.format(compras.total));
    texto("cantidad-compras", `${numero.format(compras.cantidad)} compras`);

    texto("total-autoconsumo", moneda.format(autoconsumo.costo_total));
    texto("unidades-autoconsumo",
        `${numero.format(autoconsumo.unidades)} unidades consumidas`);

    texto("productos-activos", numero.format(inventario.productos_activos));
    texto("existencias-totales",
        `${numero.format(inventario.existencias)} unidades en inventario`);

    texto("stock-bajo", numero.format(inventario.stock_bajo));
    texto("productos-agotados",
        `${numero.format(inventario.agotados)} productos agotados`);

    texto("valor-inventario", moneda.format(inventario.valor_costo));
    texto("ticket-promedio", moneda.format(ventas.ticket_promedio));

    const margen = Number(ventas.total) > 0
        ? Number(ventas.ganancia_bruta) / Number(ventas.total) * 100
        : null;

    texto("margen-bruto", margen === null
        ? "N/D"
        : `${margen.toFixed(2)}%`);

    document.getElementById("ganancia-bruta").className =
        `metric-value ${Number(ventas.ganancia_bruta) < 0
            ? "text-danger" : "text-success"}`;

    document.getElementById("margen-bruto").className =
        `metric-value ${margen < 0
            ? "text-danger" : "text-success"}`;

    texto("periodo-grafica",
        `${datos.periodo.desde} al ${datos.periodo.hasta}`);
}

function crearSVG(nombre, atributos = {}) {
    const elemento = document.createElementNS(
        "http://www.w3.org/2000/svg", nombre
    );

    for (const [clave, valor] of Object.entries(atributos)) {
        elemento.setAttribute(clave, valor);
    }

    return elemento;
}

function mostrarGrafica(datos) {
    const contenedor = document.getElementById("grafica-ventas");
    contenedor.replaceChildren();

    if (!datos.length) return;

    const ancho = 640;
    const alto = 240;
    const margen = { izquierda: 100, derecha: 20, arriba: 15, abajo: 40 };
    const areaX = ancho - margen.izquierda - margen.derecha;
    const areaY = alto - margen.arriba - margen.abajo;

    const maximo = Math.max(
        1, ...datos.map(d => Number(d.total))
    );

    const svg = crearSVG("svg", {
        viewBox: `0 0 ${ancho} ${alto}`,
        role: "img",
        "aria-label": "Grafica de ingresos diarios"
    });

    for (let i = 0; i <= 4; i++) {
        const y = margen.arriba + areaY * i / 4;

        svg.append(crearSVG("line", {
            x1: margen.izquierda,
            x2: ancho - margen.derecha,
            y1: y,
            y2: y,
            stroke: "var(--border)",
            "stroke-dasharray": "4 4"
        }));

        const etiqueta = crearSVG("text", {
            x: margen.izquierda - 10,
            y: y + 4,
            fill: "var(--muted)",
            "font-size": 11,
            "text-anchor": "end"
        });

        etiqueta.textContent = moneda.format(maximo * (1 - i / 4));
        svg.append(etiqueta);
    }

    const puntos = datos.map((dato, i) => {
        const x = datos.length === 1
            ? margen.izquierda + areaX / 2
            : margen.izquierda + areaX * i / (datos.length - 1);

        const y = margen.arriba + areaY *
            (1 - Number(dato.total) / maximo);

        return { x, y, dato };
    });

    svg.append(crearSVG("polyline", {
        points: puntos.map(p => `${p.x},${p.y}`).join(" "),
        stroke: "var(--primary)",
        "stroke-width": 2.5,
        "stroke-linejoin": "round",
        fill: "none"
    }));

    const salto = Math.max(1, Math.ceil(datos.length / 6));

    puntos.forEach((p, i) => {
        const punto = crearSVG("circle", {
            cx: p.x,
            cy: p.y,
            r: datos.length > 60 ? 1.5 : 3.5,
            fill: "var(--primary)"
        });

        const titulo = crearSVG("title");
        titulo.textContent =
            `${p.dato.fecha}: ${moneda.format(p.dato.total)}`;

        punto.append(titulo);
        svg.append(punto);

        if (i === datos.length - 1 || (i % salto === 0 && datos.length - 1 - i >= salto / 2)) {
            const fecha = crearSVG("text", {
                x: p.x,
                y: alto - 12,
                fill: "var(--muted)",
                "font-size": 11,
                "text-anchor": "middle"
            });

            fecha.textContent = p.dato.fecha.slice(5);
            svg.append(fecha);
        }
    });

    contenedor.append(svg);
}

function mostrarRanking(productos) {
    const contenedor = document.getElementById("ranking-productos");
    contenedor.replaceChildren();

    if (!productos.length) {
        const mensaje = document.createElement("p");
        mensaje.className = "empty-state";
        mensaje.textContent = "No hay ventas en este periodo.";
        contenedor.append(mensaje);
        return;
    }

    const maximo = Math.max(
        1, ...productos.map(p => Number(p.unidades_vendidas))
    );

    productos.forEach(producto => {
        const item = document.createElement("div");
        item.className = "ranking-item";

        const etiqueta = document.createElement("div");
        etiqueta.className = "ranking-label";

        const nombre = document.createElement("span");
        nombre.textContent = producto.nombre;

        const cantidad = document.createElement("strong");
        cantidad.textContent =
            `${numero.format(producto.unidades_vendidas)} uds.`;

        etiqueta.append(nombre, cantidad);

        const pista = document.createElement("div");
        pista.className = "ranking-track";

        const barra = document.createElement("div");
        barra.className = "ranking-fill";
        barra.style.width =
            `${Number(producto.unidades_vendidas) / maximo * 100}%`;

        pista.append(barra);
        item.append(etiqueta, pista);
        contenedor.append(item);
    });
}

function mostrarAlertas(productos) {
    const tabla = document.getElementById("tabla-alertas");
    tabla.replaceChildren();

    document.getElementById("alertas-vacias").hidden =
        productos.length > 0;

    productos.forEach(producto => {
        const fila = document.createElement("tr");

        [
            producto.codigo,
            producto.nombre,
            producto.stock_minimo,
            producto.stock
        ].forEach((valor, i) => {
            const celda = document.createElement("td");
            celda.textContent = valor;

            if (i === 3) {
                celda.className = producto.agotado
                    ? "text-danger"
                    : "text-warning";
            }

            fila.append(celda);
        });

        tabla.append(fila);
    });
}

async function cargarDashboard() {
    if (solicitudActual) solicitudActual.abort();

    const controlador = new AbortController();
    solicitudActual = controlador;

    actualizar.disabled = true;
    actualizar.textContent = "Cargando...";
    mensajeError.hidden = true;

    const periodo = obtenerPeriodo();

    try {
        const [resumen, ventas, ranking, alertas] =
            await Promise.all([
                consultar(`/api/reportes/resumen?${periodo}`, controlador.signal),
                consultar(`/api/reportes/ventas-diarias?${periodo}`, controlador.signal),
                consultar(`/api/reportes/productos-mas-vendidos?${periodo}&limite=5`, controlador.signal),
                consultar("/api/reportes/stock-bajo", controlador.signal)
            ]);

        if (controlador.signal.aborted) return;

        mostrarResumen(resumen);
        mostrarGrafica(ventas);
        mostrarRanking(ranking);
        mostrarAlertas(alertas);

    } catch (error) {
        if (error.name === "AbortError") return;

        mensajeError.textContent = error.message +
            " Los datos mostrados podrian estar desactualizados.";

        mensajeError.hidden = false;

    } finally {
        if (solicitudActual === controlador) {
            actualizar.disabled = false;
            actualizar.textContent = "Actualizar";
        }
    }
}

selector.addEventListener("change", cargarDashboard);
actualizar.addEventListener("click", cargarDashboard);

cargarDashboard();

