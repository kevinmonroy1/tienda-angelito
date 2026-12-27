const $ = id => document.getElementById(id);

const moneda = new Intl.NumberFormat("es-GT", {
    style: "currency",
    currency: "GTQ"
});

const dinero = centavos => moneda.format(centavos / 100);

let productos = [];
const carrito = new Map();

let procesando = false;
let resultadoIncierto = false;
let totalConfirmado = 0;
let tiendaAbierta = false;
let jornadaActual = null;
const pendienteKey = "angelito-venta-pendiente:"+document.body.dataset.usuario;

function mostrarError(mensaje, modal = false) {
    const elemento = $(modal ? "modal-error" : "venta-error");
    elemento.textContent = mensaje;
    elemento.hidden = false;
}

function limpiarMensajes() {
    $("venta-error").hidden = true;
    $("venta-exitosa").hidden = true;
    $("modal-error").hidden = true;
}

async function consultar(ruta) {
    const respuesta = await fetch(ruta, {
        credentials: "same-origin",
        cache: "no-store"
    });

    if (respuesta.status === 401) {
        window.location.replace("/login");
        throw new Error("La sesión ha expirado.");
    }

    if (!respuesta.ok) {
        throw new Error("No se pudo consultar la información.");
    }

    return respuesta.json();
}

function crearElemento(tipo, clase, texto) {
    const elemento = document.createElement(tipo);

    if (clase) elemento.className = clase;
    if (texto !== undefined) elemento.textContent = texto;

    return elemento;
}

async function cargarProductos() {
    const datos = await consultar("/api/productos");

    productos = datos.filter(p => p.activo !== false);

    // Actualizamos los productos seleccionados
    for (const [id, item] of carrito) {
        const producto = productos.find(p => p.id === id);

        if (producto) {
            item.producto = producto;
        } else {
            item.producto = { ...item.producto, stock: 0 };
        }
    }

    mostrarCatalogo();
    mostrarCarrito();
}

function productosFiltrados() {
    const busqueda = $("buscar-producto").value
        .trim().toLowerCase();

    return productos.filter(producto =>
        producto.nombre.toLowerCase().includes(busqueda) ||
        String(producto.codigo).toLowerCase().includes(busqueda)
    );
}

function mostrarCatalogo() {
    const contenedor = $("catalogo-productos");
    contenedor.replaceChildren();

    const filtrados = productosFiltrados();

    $("cantidad-productos").textContent =
        `${filtrados.length} productos`;

    if (!filtrados.length) {
        contenedor.append(
            crearElemento(
                "p", "empty-state",
                "No se encontraron productos."
            )
        );
        return;
    }

    filtrados.forEach(producto => {
        const cantidad = carrito.get(producto.id)?.cantidad || 0;
        const disponibles = Math.max(0, Math.round((producto.stock - cantidad)*10000)/10000);

        const tarjeta = crearElemento("button", "producto-card");

        tarjeta.type = "button";
        tarjeta.disabled =
            !tiendaAbierta || disponibles === 0 || procesando || resultadoIncierto;

        tarjeta.append(
            crearElemento("small", "", producto.codigo),
            crearElemento("strong", "", producto.nombre),
            crearElemento(
                "span", "producto-precio",
                moneda.format(producto.precio_venta)
            ),
            crearElemento(
                "small", disponibles ? "" : "text-danger",
                disponibles ? `${disponibles} ${producto.unidad || "unidad"} disponibles` : "Sin existencias"
            )
        );

        tarjeta.addEventListener(
            "click", () => agregarProducto(producto.id)
        );

        contenedor.append(tarjeta);
    });
}

function agregarProducto(id) {
    if (!tiendaAbierta || procesando || resultadoIncierto) return;

    const producto = productos.find(p => p.id === id);

    if (!producto) return;

    const actual = carrito.get(id)?.cantidad || 0;

    if (actual >= producto.stock) {
        mostrarError("No hay más existencias disponibles.");
        return;
    }

    limpiarMensajes();

    carrito.set(id, {
        producto,
        cantidad: Math.min(producto.stock,Math.round((actual + 1)*10000)/10000)
    });

    actualizarVista();
}

function disminuirProducto(id) {
    if (procesando || resultadoIncierto) return;

    const item = carrito.get(id);

    if (!item) return;

    if (item.cantidad <= 1) {
        carrito.delete(id);
    } else {
        item.cantidad = Math.round((item.cantidad-1)*10000)/10000;
    }

    actualizarVista();
}

function actualizarVista() {
    mostrarCatalogo();
    mostrarCarrito();
}

function precioCentavos(producto) {
    return Math.round(Number(producto.precio_venta) * 100);
}

function subtotalCentavos(item) {
    const unidades = Math.round(item.cantidad * 10000);
    const valor = BigInt(precioCentavos(item.producto)) * BigInt(unidades);
    return Number((valor + 5000n) / 10000n);
}

function calcularTotal() {
    return [...carrito.values()].reduce(
        (total, item) =>
            total + subtotalCentavos(item),
        0
    );
}

function crearBoton(texto, clase, accion, etiqueta) {
    const boton = crearElemento("button", clase, texto);

    boton.type = "button";
    boton.disabled = procesando || resultadoIncierto;

    if (etiqueta) boton.setAttribute("aria-label", etiqueta);

    boton.addEventListener("click", accion);

    return boton;
}

function mostrarCarrito() {
    const contenedor = $("carrito-productos");
    contenedor.replaceChildren();

    let unidades = 0;

    if (!carrito.size) {
        contenedor.append(
            crearElemento(
                "p", "empty-state",
                "No hay productos en el carrito."
            )
        );
    }

    for (const [id, item] of carrito) {
        unidades += item.cantidad;

        const fila = crearElemento("div", "carrito-item");
        const encabezado = crearElemento("div", "carrito-item-header");

        encabezado.append(
            crearElemento("strong", "", item.producto.nombre),
            crearBoton("Quitar", "eliminar-producto", () => {
                carrito.delete(id);
                actualizarVista();
            })
        );

        const controles = crearElemento("div", "carrito-item-controls");
        const cantidades = crearElemento("div", "cantidad-controls");

        const menos = crearBoton(
            "-", "cantidad-button",
            () => disminuirProducto(id),
            `Disminuir cantidad de ${item.producto.nombre}`
        );

        const mas = crearBoton(
            "+", "cantidad-button",
            () => agregarProducto(id),
            `Aumentar cantidad de ${item.producto.nombre}`
        );

        mas.disabled = mas.disabled ||
            item.cantidad >= item.producto.stock;

        const cantidadInput=document.createElement('input');cantidadInput.type='number';cantidadInput.min='0.0001';cantidadInput.max=item.producto.stock;cantidadInput.step='0.0001';cantidadInput.value=item.cantidad;cantidadInput.style.width='85px';cantidadInput.className='pos-input';cantidadInput.disabled=procesando||resultadoIncierto;cantidadInput.setAttribute('aria-label','Cantidad de '+item.producto.nombre);cantidadInput.onchange=()=>{const n=Number(cantidadInput.value);if(!cantidadInput.validity.valid||!Number.isFinite(n)||n<=0){cantidadInput.value=item.cantidad;return;}item.cantidad=n;actualizarVista();};
        cantidades.append(menos,cantidadInput,mas);

        controles.append(
            cantidades,
            crearElemento(
                "strong", "",
                dinero(subtotalCentavos(item))
            )
        );

        fila.append(encabezado, controles);

        if (item.cantidad > item.producto.stock) {
            fila.append(
                crearElemento(
                    "small", "text-danger",
                    "La cantidad supera las existencias actuales."
                )
            );
        }

        contenedor.append(fila);
    }

    $("cantidad-carrito").textContent = `${unidades} unidades`;

    actualizarPago();
}

function efectivoValido() {
    const campo = $("efectivo-recibido");

    return campo.value !== "" &&
        campo.validity.valid &&
        Number.isFinite(Number(campo.value)) &&
        Number.isSafeInteger(efectivoCentavos());
}

function efectivoCentavos() {
    return Math.round(
        Number($("efectivo-recibido").value || 0) * 100
    );
}

function actualizarPago() {
    const total = calcularTotal();
    const efectivo = $("metodo-pago").value === "efectivo";

    $("total-venta").textContent = dinero(total);
    $("seccion-efectivo").hidden = !efectivo;

    const fiado = $("metodo-pago").value === "fiado";
    $("seccion-cliente").hidden = !fiado;
    let pagoValido = !fiado || Boolean($("cliente-venta").value);

    if (efectivo) {
        const diferencia = efectivoCentavos() - total;

        pagoValido = efectivoValido() && diferencia >= 0;

        $("etiqueta-cambio").textContent =
            diferencia >= 0 ? "Cambio" : "Efectivo faltante";

        $("cambio").textContent = dinero(Math.abs(diferencia));

        $("cambio").className =
            diferencia >= 0 ? "text-success" : "text-danger";
    }

    const stockValido = [...carrito.values()].every(
        item => item.cantidad <= item.producto.stock
    );

    const totalValido = Number.isSafeInteger(total) &&
        total >= 0 && total <= 999999999999;

    $("confirmar-venta").disabled =
        !tiendaAbierta || !carrito.size || carrito.size > 500 ||
        !pagoValido || !stockValido || !totalValido ||
        procesando || resultadoIncierto;

    $("vaciar-carrito").disabled =
        !carrito.size || procesando || resultadoIncierto;
}

$("buscar-producto").addEventListener("input", mostrarCatalogo);

$("buscar-producto").addEventListener("keydown", evento => {
    if (evento.key !== "Enter") return;

    evento.preventDefault();

    const codigo = evento.target.value.trim().toLowerCase();

    if (!codigo) return;

    const producto = productos.find(
        p => String(p.codigo).toLowerCase() === codigo
    );

    if (producto) {
        agregarProducto(producto.id);
        evento.target.value = "";
        mostrarCatalogo();
    }
});

$("metodo-pago").addEventListener("change", actualizarPago);
$("efectivo-recibido").addEventListener("input", actualizarPago);

$("vaciar-carrito").addEventListener("click", () => {
    if (procesando || resultadoIncierto) return;

    carrito.clear();
    $("efectivo-recibido").value = "";
    limpiarMensajes();
    actualizarVista();
});

$("confirmar-venta").addEventListener("click", () => {
    if ($("confirmar-venta").disabled) return;

    limpiarMensajes();

    totalConfirmado = calcularTotal();

    const resumen = $("resumen-confirmacion");
    resumen.replaceChildren();

    for (const item of carrito.values()) {
        resumen.append(
            crearElemento(
                "p", "",
                `${item.cantidad} x ${item.producto.nombre} - ${
                    dinero(subtotalCentavos(item))
                }`
            )
        );
    }

    resumen.append(
        crearElemento("p", "text-success",
            `Total estimado: ${dinero(totalConfirmado)}`),
        crearElemento("p", "muted",
            `Método de pago: ${$("metodo-pago").value}`)
    );

    $("modal-confirmacion").showModal();
});

$("cancelar-confirmacion").addEventListener("click", () => {
    if (!procesando) $("modal-confirmacion").close();
});

$("modal-confirmacion").addEventListener("cancel", evento => {
    if (procesando) evento.preventDefault();
});

$("procesar-venta").addEventListener("click", async () => {
    if (procesando || resultadoIncierto || !carrito.size) return;

    procesando = true;

    $("procesar-venta").disabled = true;
    $("cancelar-confirmacion").disabled = true;
    $("procesar-venta").textContent = "Procesando...";
    $("modal-error").hidden = true;

    let enviada = false;
    let registrada = false;

    try {
        // Comprobamos precios y existencias antes de enviar la venta
        await cargarProductos();

        const stockValido = [...carrito.values()].every(
            item => item.cantidad <= item.producto.stock
        );

        if (!stockValido || calcularTotal() !== totalConfirmado) {
            $("modal-confirmacion").close();

            throw new Error(
                "Los precios o existencias cambiaron. Revisa el carrito."
            );
        }

        const token = await consultar("/auth/csrf");

        enviada = true;

        const solicitud = {
            solicitud_id: crypto.randomUUID(),
            jornada_id: jornadaActual,
            metodo_pago: $("metodo-pago").value,
            cliente_id: Number($("cliente-venta").value) || null,
            total_confirmado: (totalConfirmado / 100).toFixed(2),
            ...($("metodo-pago").value === "efectivo" ? {efectivo_recibido: (efectivoCentavos()/100).toFixed(2)} : {}),
            detalles: [...carrito.values()].map(item => ({producto_id:item.producto.id,cantidad:item.cantidad}))
        };
        sessionStorage.setItem(pendienteKey,JSON.stringify(solicitud));
        const respuesta = await fetch("/api/ventas", {
            method:"POST",credentials:"same-origin",
            headers:{"Content-Type":"application/json","X-CSRFToken":token.csrf_token},
            body:JSON.stringify(solicitud)
        });

        if (respuesta.status === 401) {
            enviada = false;
            window.location.replace("/login");
            return;
        }

        if (respuesta.status >= 400 && respuesta.status < 500) {
            enviada = false;
            sessionStorage.removeItem(pendienteKey);
        }

        const datos = await respuesta.json();

        if (!respuesta.ok) {
            throw new Error(
                datos.error || "No se pudo registrar la venta."
            );
        }

        registrada = true;
        sessionStorage.removeItem(pendienteKey);

        const diferencia =
            Math.round(Number(datos.total) * 100) !== totalConfirmado;

        carrito.clear();
        $("efectivo-recibido").value = "";

        $("modal-confirmacion").close();

        $("venta-exitosa").textContent =
            `Venta #${datos.id} registrada correctamente. Total: ${
                moneda.format(datos.total)
            }`;

        $("venta-exitosa").hidden = false;
        const comprobante = document.createElement('a');
        comprobante.href='/comprobante/'+datos.id;comprobante.target='_blank';comprobante.rel='noopener';comprobante.textContent=' · Ver comprobante';
        $("venta-exitosa").append(comprobante);

        if (diferencia) {
            mostrarError(
                "El total registrado cambió. Verifica el importe cobrado."
            );
        }

        actualizarVista();
        await cargarProductos();

    } catch (error) {

        if (enviada && !registrada) {
            resultadoIncierto = true;

            mostrarError(
                "No se pudo confirmar el resultado de la operación. " +
                "No repitas la venta hasta comprobar si fue registrada.",
                true
            );

        } else if (registrada) {
            mostrarError(
                "La venta fue registrada, pero no se pudo actualizar el catálogo."
            );

        } else {
            mostrarError(error.message, $("modal-confirmacion").open);
        }

    } finally {
        procesando = false;

        $("procesar-venta").disabled = resultadoIncierto;
        $("cancelar-confirmacion").disabled = false;
        $("procesar-venta").textContent = "Confirmar venta";

        actualizarVista();
    }
});

$("cliente-venta").addEventListener("change", actualizarPago);
(async()=>{
    const pendiente=sessionStorage.getItem(pendienteKey);
    if(pendiente){
        resultadoIncierto=true;
        mostrarError('Existe una venta pendiente de verificar. No registres otra venta hasta resolverla.');
        const recuperar=document.createElement('button');recuperar.type='button';recuperar.textContent='Recuperar venta pendiente';recuperar.className='secondary-button';
        $('venta-error').after(recuperar);
        recuperar.onclick=async()=>{
            if(!confirm('Consultar o completar exactamente la misma venta pendiente, sin duplicarla?'))return;
            recuperar.disabled=true;
            try{
                const token=await consultar('/auth/csrf');
                const r=await fetch('/api/ventas',{method:'POST',credentials:'same-origin',headers:{'Content-Type':'application/json','X-CSRFToken':token.csrf_token},body:pendiente});
                const d=await r.json();if(!r.ok)throw Error(d.error||'No se pudo recuperar');
                sessionStorage.removeItem(pendienteKey);resultadoIncierto=false;recuperar.remove();location.reload();
            }catch(e){mostrarError(e.message+' · La venta sigue pendiente. Consulta al administrador.');recuperar.disabled=false;}
        };
    }
    jornadaActual=(await consultar('/api/jornada')).jornada?.id||null;
    tiendaAbierta=Boolean(jornadaActual);
    if(!tiendaAbierta){mostrarError('Tienda cerrada. Abre una jornada desde Inicio antes de registrar ventas.');}
    const clientes=await consultar('/api/clientes');
    for(const c of clientes){const o=document.createElement('option');o.value=c.id;o.textContent=c.nombre;$("cliente-venta").append(o);}
    selectorBuscable($("cliente-venta"));
    await cargarProductos();
})().catch(error=>mostrarError(error.message));
