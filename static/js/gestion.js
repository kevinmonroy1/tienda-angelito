(() => {

"use strict";

const $ = id => document.getElementById(id);

const modulo = $("gestion").dataset.modulo;
const admin = $("gestion").dataset.admin === "true";

const money = v => new Intl.NumberFormat("es-GT", {
    style: "currency",
    currency: "GTQ"
}).format(Number(v));

const fecha = v => v
    ? new Date(v).toLocaleString("es-GT", {
        timeZone: "America/Guatemala"
    })
    : "";

const config = {
    categorias: [
        "Categorías",
        "Organiza los productos por categoría.",
        ["nombre", "descripcion", "activa"]
    ],

    productos: [
        "Inventario",
        "Administra el catálogo y consulta las existencias.",
        [
            "codigo", "nombre", "categoria",
            "precio_venta", "unidad", "stock",
            "stock_minimo", "activo"
        ]
    ],

    proveedores: [
        "Proveedores",
        "Administra tus proveedores.",
        [
            "nombre", "nit", "contacto",
            "telefono", "correo", "activo"
        ]
    ],

    compras: [
        "Compras",
        "Registra ingresos de mercancía.",
        [
            "id", "fecha", "proveedor",
            "numero_factura", "metodo_pago", "total", "estado"
        ]
    ],

    ventas: [
        "Historial de ventas",
        "Consulta las ventas registradas.",
        [
            "id", "fecha", "usuario",
            "metodo_pago", "total", "estado"
        ]
    ],

    autoconsumos: [
        "Autoconsumo",
        "Registra el consumo interno.",
        [
            "id", "fecha", "producto",
            "cantidad", "responsable", "motivo", "estado"
        ]
    ],

    inventario: [
        "Kardex",
        "Consulta movimientos y registra ajustes.",
        [
            "fecha", "codigo", "producto",
            "tipo", "cantidad", "stock_anterior",
            "stock_nuevo", "usuario", "observaciones"
        ]
    ],

    reportes: [
        "Reportes financieros",
        "Consulta indicadores financieros por periodo.",
        ["indicador", "valor"]
    ],

    usuarios: [
        "Usuarios",
        "Administra las cuentas de vendedores.",
        ["nombre", "username", "rol", "activo"]
    ]
};

const labels = {
    id: "ID",
    codigo: "Código",
    nombre: "Nombre",
    descripcion: "Descripción",
    categoria: "Categoría",
    categoria_id: "Categoría",
    precio_compra: "Costo",
    precio_venta: "Precio",
    unidad: "Unidad de medida",
    stock: "Existencias",
    stock_minimo: "Stock mínimo",
    activo: "Estado",
    activa: "Estado",
    nit: "NIT",
    telefono: "Teléfono",
    correo: "Correo",
    contacto: "Contacto",
    direccion: "Dirección",
    fecha: "Fecha",
    numero_factura: "Factura",
    metodo_pago: "Pago",
    total: "Total",
    costo_total: "Costo total",
    ganancia_total: "Ganancia bruta",
    stock_anterior: "Anterior",
    stock_nuevo: "Nuevo saldo",
    username: "Usuario",
    observaciones: "Observaciones",
    tipo: "Tipo",
    cantidad: "Cantidad",
    responsable: "Responsable",
    motivo: "Motivo",
    producto: "Producto",
    proveedor: "Proveedor",
    usuario: "Registrado por",
    estado: "Estado",
    rol: "Rol",
    indicador: "Indicador",
    valor: "Valor"
};

const [title, subtitle, columns] = config[modulo];

if (admin && modulo === "productos") {
    columns.splice(3, 0, "precio_compra");
}

if (admin && modulo === "autoconsumos") {
    columns.push("costo_total");
}

if (admin && modulo === "ventas") {
    columns.push("ganancia_total");
}

$("titulo-gestion").textContent = title;
$("subtitulo-gestion").textContent = subtitle;

let registros = [];
let pagina = 1;
let paginas = 1;
let busy = false;
let cargarId = 0;
let guardarAccion = null;

const ruta = "/api/" + modulo;

function el(tag, text, cls) {
    const e = document.createElement(tag);

    if (text !== undefined) e.textContent = text;
    if (cls) e.className = cls;

    return e;
}

function button(text, fn) {
    const b = el("button", text);

    b.type = "button";
    b.addEventListener("click", fn);

    return b;
}

function aviso(id, text) {
    $(id).textContent = text;
    $(id).hidden = !text;
}

async function api(url, method = "GET", body) {
    const opts = {
        method,
        credentials: "same-origin",
        cache: "no-store",
        headers: {}
    };

    if (method !== "GET") {
        const t = await api("/auth/csrf");

        opts.headers["X-CSRFToken"] = t.csrf_token;

        if (body !== undefined) {
            opts.headers["Content-Type"] = "application/json";
            opts.body = JSON.stringify(body);
        }
    }

    const r = await fetch(url, opts);

    if (r.status === 401) {
        location.replace("/login");
        throw Error("Sesión expirada");
    }

    const d = await r.json().catch(() => null);

    if (!r.ok) {
        throw Error(
            d?.error || d?.mensaje || `Error HTTP ${r.status}`
        );
    }

    if (d === null) {
        throw Error("Respuesta inválida del servidor");
    }

    return d;
}

function valor(r, k) {
    let v = r[k];

    if (k === "categoria" && v && typeof v === "object") {
        v = v.nombre;
    }

    if (v === undefined && k === "categoria") {
        v = r.categoria_nombre || r.categoria_id;
    }

    if (typeof v === "boolean") {
        return v ? "Activo" : "Inactivo";
    }

    if (v === undefined || v === null) {
        return "—";
    }

    if (k === "fecha") return fecha(v);

    if ([
        "precio_compra",
        "precio_venta",
        "total",
        "costo_total",
        "ganancia_total",
        "costo_unitario",
        "precio_unitario",
        "subtotal",
        "ganancia"
    ].includes(k)) {
        return money(v);
    }

    return String(v);
}

function filtro(name, caption, type = "text", options = []) {
    const l = el("label", caption);

    const i = el(
        type === "select" ? "select" : "input",
        undefined,
        "pos-input"
    );

    i.id = name;

    if (type === "select") {
        for (const [v, t] of options) {
            const o = el("option", t);

            o.value = v;
            i.append(o);
        }
    } else {
        i.type = type;
    }

    l.append(i);
    $("filtros").append(l);

    return i;
}

function recargar() {
    pagina = 1;
    cargar();
}

if (modulo !== "reportes" && modulo !== "inventario") {

    filtro("buscar", "Buscar", "search")
        .addEventListener("input", () => { paginaLocal=1; render(); });
    if(["compras","ventas","autoconsumos"].includes(modulo)){
        filtro("fecha-historial","Fecha","date").addEventListener("input",()=>{paginaLocal=1;render();});
    }

    if (
        ["categorias", "productos", "proveedores"].includes(modulo)
        && admin
    ) {
        filtro(
            "estado-filtro",
            "Estado",
            "select",
            [
                ["todos", "Todos"],
                ["activos", "Activos"],
                ["inactivos", "Inactivos"]
            ]
        ).addEventListener("change", () => { paginaLocal=1; render(); });
    }
}

if (["inventario", "reportes"].includes(modulo)) {

    filtro("desde", "Desde", "date");
    filtro("hasta", "Hasta", "date");

    if (modulo === "inventario") {

        filtro(
            "tipo",
            "Tipo",
            "select",
            [
                ["", "Todos"],
                ...[
                    "compra",
                    "venta",
                    "autoconsumo",
                    "ajuste_entrada",
                    "ajuste_salida",
                    "anulacion_venta",
                    "anulacion_compra", "anulacion_autoconsumo"
                ].map(x => [x, x.replaceAll("_", " ")])
            ]
        );

        const p = filtro(
            "producto-filtro",
            "Producto",
            "select",
            [["", "Todos"]]
        );

        api("/api/productos?todos=true")
            .then(rows => rows.forEach(r => {
                const o = el("option", r.nombre);

                o.value = r.id;
                p.append(o);
            })).then(()=>selectorBuscable(p))
            .catch(e => aviso("gestion-error", e.message));

        const uf=filtro("usuario-filtro", "Usuario", "select", [["", "Todos"]]);
        api('/api/usuarios').then(rows=>{for(const r of rows){const o=el('option',r.nombre);o.value=r.id;uf.append(o);}selectorBuscable(uf);}).catch(e=>aviso('gestion-error',e.message));

    } else {

        filtro(
            "reporte-tipo",
            "Reporte",
            "select",
            [
                ["resumen", "Resumen financiero"],
                ["ventas-diarias", "Ventas diarias"],
                ["productos-mas-vendidos", "Más vendidos"],
                ["stock-bajo", "Stock bajo"]
            ]
        );
    }

    $("filtros").append(
        button("Aplicar filtros", recargar)
    );
}

$("filtros").append(
    button("Actualizar", recargar)
);

const puedeCrear =
    modulo === "autoconsumos" ||
    (
        admin &&
        [
            "categorias",
            "productos",
            "proveedores",
            "compras",
            "inventario",
            "usuarios"
        ].includes(modulo)
    );

$("nuevo").hidden = !puedeCrear;

$("nuevo").textContent = ({
    inventario: "Nuevo ajuste",
    compras: "Nueva compra",
    autoconsumos: "Registrar autoconsumo",
    usuarios: "Nuevo vendedor",
    productos: "Nuevo producto",
    categorias: "Nueva categoría",
    proveedores: "Nuevo proveedor"
})[modulo] || "Nuevo registro";

$("nuevo").addEventListener("click", () => {
    abrirFormulario().catch(
        e => aviso("gestion-error", e.message)
    );
});

async function cargar() {

    const id = ++cargarId;

    aviso("gestion-error", "");

    $("estado-gestion").hidden = false;
    $("estado-gestion").textContent = "Cargando...";

    try {

        let url = ruta;
        let data;

        if (modulo === "inventario" || modulo === "reportes") {

            const q = new URLSearchParams();

            for (const k of ["desde", "hasta"]) {
                if ($(k).value) q.set(k, $(k).value);
            }

            if (modulo === "inventario") {

                for (const [k, n] of [
                    ["tipo", "tipo"],
                    ["producto-filtro", "producto_id"],
                    ["usuario-filtro", "usuario_id"]
                ]) {
                    if ($(k).value) q.set(n, $(k).value);
                }

                q.set("pagina", pagina);
                q.set("limite", 50);

                data = await api(
                    ruta + "/movimientos?" + q
                );

                if (id !== cargarId) return;

                registros = data.movimientos;
                paginas = data.paginas;

            } else {

                const tipo = $("reporte-tipo").value;

                data = await api(ruta + "/" + tipo + "?" + q);

                if (id !== cargarId) return;

                if (tipo === "resumen") {

                    registros = [];

                    for (const [sec, items] of Object.entries(data)) {

                        if (![
                            "ventas",
                            "compras",
                            "autoconsumo",
                            "inventario"
                        ].includes(sec)) continue;

                        for (const [k, v] of Object.entries(items)) {

                            const monetario = [
                                "total",
                                "costo",
                                "ganancia_bruta",
                                "ticket_promedio",
                                "costo_total",
                                "valor_costo",
                                "valor_venta_estimado"
                            ].includes(k);

                            registros.push({
                                indicador:
                                    sec + " · " + k.replaceAll("_", " "),
                                valor: monetario ? money(v) : v
                            });
                        }
                    }

                } else if (tipo === "ventas-diarias") {

                    registros = data.map(r => ({
                        indicador: r.fecha,
                        valor: `${r.cantidad} ventas · ${money(r.total)}`
                    }));

                } else if (tipo === "productos-mas-vendidos") {

                    registros = data.map(r => ({
                        indicador: r.nombre,
                        valor: `${r.unidades_vendidas} uds. · ${money(r.ingresos)}`
                    }));

                } else {

                    registros = data.map(r => ({
                        indicador: r.nombre,
                        valor: `${r.stock} uds. / mínimo ${r.stock_minimo}`
                    }));
                }
            }

        } else {

            if (
                admin &&
                ["productos", "proveedores"].includes(modulo)
            ) {
                url += "?todos=true";
            }

            if (admin && modulo === "categorias") {
                url += "?todas=true";
            }

            data = await api(url);

            if (id !== cargarId) return;

            registros = data;
        }

        render();

    } catch (e) {

        if (id === cargarId) {
            registros = [];
            render();
            aviso("gestion-error", e.message);
        }
    }
}

// Resumen de los resultados del filtro actual, sin modificar los datos.
const V=window.AngelVisual;
const moduleIcons={categorias:'layers',productos:'box',proveedores:'truck',compras:'bag',ventas:'cart',autoconsumos:'box',inventario:'receipt',reportes:'chart',usuarios:'users'};
function resumenVisual(rows){
    const host=$('gestion-resumen');host.replaceChildren();
    const activos=rows.filter(r=>(r.activo??r.activa)===true),vigentes=rows.filter(r=>r.estado==='registrada');
    const sum=(rs,k)=>rs.reduce((a,r)=>a+(Number(r[k])||0),0);
    const entries={
        categorias:()=>[['Categorías en consulta',rows.length,'layers','purple'],['Activas',activos.length,'check','green'],['Inactivas',rows.length-activos.length,'clock','gold']],
        productos:()=>[['Productos en consulta',rows.length,'box','purple'],['Stock bajo',rows.filter(r=>r.activo&&Number(r.stock)<=Number(r.stock_minimo)).length,'down','gold'],['Agotados',rows.filter(r=>r.activo&&Number(r.stock)===0).length,'box','red']],
        proveedores:()=>[['Proveedores en consulta',rows.length,'truck','purple'],['Activos',activos.length,'check','green'],['Con teléfono',rows.filter(r=>r.telefono).length,'users','blue']],
        compras:()=>[['Compras vigentes',vigentes.length,'bag','purple'],['Total vigente',money(sum(vigentes,'total')),'coins','gold'],['Anuladas',rows.filter(r=>r.estado==='anulada').length,'clock','red']],
        ventas:()=>[['Ventas vigentes',vigentes.length,'cart','purple'],['Total vendido',money(sum(vigentes,'total')),'coins','green'],['Anuladas',rows.filter(r=>r.estado==='anulada').length,'clock','red']],
        autoconsumos:()=>[['Registros en consulta',rows.length,'box','purple'],['Vigentes',vigentes.length,'check','green'],['Anulados',rows.filter(r=>r.estado==='anulada').length,'clock','gold']],
        inventario:()=>[['Movimientos en esta página',rows.length,'receipt','purple'],['Entradas en esta página',rows.filter(r=>Number(r.stock_nuevo)>Number(r.stock_anterior)).length,'down','green'],['Salidas en esta página',rows.filter(r=>Number(r.stock_nuevo)<Number(r.stock_anterior)).length,'up','red']],
        reportes:()=>[['Indicadores en consulta',rows.length,'chart','purple']],
        usuarios:()=>[['Cuentas en consulta',rows.length,'users','purple'],['Activas',activos.length,'check','green'],['Inactivas',rows.length-activos.length,'clock','gold']]
    };
    for(const [label,value,ic,tone] of (entries[modulo]?.()||[])){const a=el('article',undefined,'metric-card v3-metric tone-'+tone),copy=el('div');copy.append(el('span',label,'metric-label'),el('strong',String(value),'metric-value'));a.append(V.tile(ic,tone),copy);host.append(a);}
}
function celdaVisual(r,k){const td=el('td',valor(r,k));if(['activo','activa','estado','metodo_pago','rol','tipo'].includes(k)){const v=r[k],label=td.textContent;td.replaceChildren();let tone='purple';if(v===true||v==='registrada')tone='green';else if(v===false||v==='anulada')tone='red';else if(k==='tipo')tone=Number(r.stock_nuevo)>Number(r.stock_anterior)?'green':'red';else if(v==='fiado')tone='gold';td.append(el('span',label,'v3-status tone-'+tone));}else if(k==='stock'&&r.activo&&Number(r.stock)<=Number(r.stock_minimo)){td.classList.add(Number(r.stock)===0?'text-danger':'text-warning');}else if(['total','precio_venta','precio_compra','valor'].includes(k))td.classList.add('v3-number');return td;}
V.heading($("titulo-gestion"),moduleIcons[modulo]);
let paginaLocal = 1;
function render() {

    const head = el("tr");

    columns.forEach(k => {
        head.append(el("th", labels[k] || k));
    });

    if (modulo !== "reportes") {
        head.append(el("th", "Acciones"));
    }

    $("cabecera").replaceChildren(head);
    $("filas").replaceChildren();

    const normalizar = v => String(v).normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase();
    const q = normalizar($("buscar")?.value || "");
    const estado = $("estado-filtro")?.value;

    const rows = registros.filter(r => {

        const active = r.activo ?? r.activa;
        const dia=$("fecha-historial")?.value;
        if(dia && (!r.fecha || new Intl.DateTimeFormat('sv-SE',{timeZone:'America/Guatemala',year:'numeric',month:'2-digit',day:'2-digit'}).format(new Date(r.fecha))!==dia))return false;

        return (
            !q ||
            Object.values(r).some(v =>
                typeof v !== "object" &&
                normalizar(v).includes(q)
            )
        ) && (
            !estado ||
            estado === "todos" ||
            active === (estado === "activos")
        );
    });

    resumenVisual(rows);
    const totalPaginasLocal = Math.max(1, Math.ceil(rows.length / 25));
    paginaLocal=Math.min(paginaLocal,totalPaginasLocal);
    const visibles = modulo === "inventario" ? rows : rows.slice((paginaLocal-1)*25,paginaLocal*25);
    for (const r of visibles) {

        const tr = el("tr");

        for (const k of columns) {
            tr.append(celdaVisual(r,k));
        }

        if (modulo !== "reportes") {

            const td = el("td");

            const actions = el(
                "div", undefined, "gestion-actions"
            );

            actions.append(
                button("Ver", () => ver(r))
            );

            if (
                admin &&
                ["categorias", "productos", "proveedores"].includes(modulo)
            ) {

                actions.append(
                    button("Editar", () =>
                        abrirFormulario(r).catch(
                            e => aviso("gestion-error", e.message)
                        )
                    )
                );

                const active = r.activo ?? r.activa;

                actions.append(
                    button(
                        active ? "Desactivar" : "Activar",
                        () => confirmar(
                            active
                                ? "Desactivar registro"
                                : "Activar registro",

                            () => api(
                                ruta + "/" + r.id +
                                    (active ? "" : "/activar"),
                                active ? "DELETE" : "PATCH"
                            )
                        )
                    )
                );
            }

            if (
                admin &&
                ["compras", "ventas"].includes(modulo) &&
                r.estado === "registrada"
            ) {

                actions.append(
                    button(
                        "Anular",
                        () => confirmar(
                            "Anular operación y revertir existencias",
                            () => api(
                                ruta + "/" + r.id + "/anular",
                                "PATCH"
                            )
                        )
                    )
                );
            }

            if (admin && modulo === "autoconsumos" && r.estado === "registrada") {
                actions.append(button("Anular", () => abrirModalAnulacion(r)));
            }
            if (
                admin &&
                modulo === "usuarios" &&
                r.rol === "vendedor"
            ) {

                actions.append(
                    button(
                        r.activo ? "Desactivar" : "Activar",
                        () => confirmar(
                            "Cambiar estado de la cuenta",
                            () => api(
                                ruta + "/" + r.id + "/estado",
                                "PATCH",
                                { activo: !r.activo }
                            )
                        )
                    )
                );
            }

            td.append(actions);
            tr.append(td);
        }

        $("filas").append(tr);
    }

    $("estado-gestion").hidden = rows.length > 0;

    $("estado-gestion").textContent =
        "No hay registros para mostrar.";

    $("paginacion").replaceChildren();

    if (modulo !== "inventario" && totalPaginasLocal > 1) {
        const prev=button("Anterior",()=>{paginaLocal--;render();});const next=button("Siguiente",()=>{paginaLocal++;render();});
        prev.disabled=paginaLocal<=1;next.disabled=paginaLocal>=totalPaginasLocal;
        $("paginacion").append(prev,el("span",`Página ${paginaLocal} de ${totalPaginasLocal} · ${rows.length} registros`),next);
    }
    if (modulo === "inventario") {

        const prev = button("Anterior", () => {
            pagina--;
            cargar();
        });

        const next = button("Siguiente", () => {
            pagina++;
            cargar();
        });

        prev.disabled = pagina <= 1;
        next.disabled = pagina >= paginas;

        $("paginacion").append(
            prev,
            el("span", `Página ${pagina} de ${Math.max(1, paginas)}`),
            next
        );
    }
}

function modal(title, action, submit = "Guardar") {

    $("modal-titulo").textContent = title;
    $("campos").replaceChildren();

    aviso("error-modal", "");

    guardarAccion = action;

    $("guardar").hidden = !action;
    $("guardar").textContent = submit;

    if (!$("gestion-modal").open) {
        $("gestion-modal").showModal();
    }
}

function field(
    parent,
    name,
    label,
    type = "text",
    value = "",
    options = [],
    required = true
) {

    const l = el("label", label);

    const i = el(
        type === "select"
            ? "select"
            : type === "textarea"
                ? "textarea"
                : "input",
        undefined,
        "pos-input"
    );

    i.name = name;
    i.required = required;

    if (type === "select") {

        for (const [v, t] of options) {

            const o = el("option", t);

            o.value = v;
            i.append(o);
        }

    } else if (type !== "textarea") {

        i.type = type;

        if (type === "number") {
            i.min = 0;

            i.step = [
                "precio_compra",
                "precio_venta",
                "costo_unitario"
            ].includes(name) ? "0.01" : ["cantidad","stock_minimo"].includes(name) ? "0.0001" : "1";
        }
    }

    i.value = value ?? "";

    l.append(i);
    parent.append(l);
    if (type === "select" && ["producto_id","categoria_id","proveedor_id"].includes(name)) {
        if(name === "proveedor_id") selectorBuscable(i,{nuevo: nuevoProveedor});
        else if (modulo === "compras" && name === "producto_id") selectorBuscable(i,{nuevo:(...args)=>nuevoProducto(...args).catch(e=>aviso("error-modal",e.message)),etiquetaNuevo:"Registrar producto"});
        else selectorBuscable(i);
    }
    return i;
}

function nuevoProveedor(nombre, elegir, select, wrap) {
    wrap.querySelector('.inline-supplier')?.remove();
    const panel=el('div',undefined,'inline-supplier');
    panel.append(el('strong','Nuevo proveedor: '+nombre));
    const input=el('input',undefined,'pos-input');input.type='tel';input.placeholder='Teléfono (obligatorio)';input.maxLength=25;input.setAttribute('aria-label','Teléfono del proveedor');
    const guardar=button('Guardar proveedor',async()=>{
        if(!input.value.trim()){input.focus();return;}
        guardar.disabled=true;
        try{
            const r=await api('/api/proveedores/rapido','POST',{nombre,telefono:input.value.trim()});
            const o=el('option',r.nombre);o.value=r.id;select.append(o);panel.remove();elegir(o);
        }catch(e){aviso('error-modal',e.message);}finally{guardar.disabled=false;}
    });
    panel.append(input,guardar,button('Cancelar',()=>panel.remove()));wrap.append(panel);input.focus();
}

async function nuevoProducto(nombre,elegir,select,wrap) {
    wrap.querySelector('.inline-product')?.remove();
    const panel=el('div',undefined,'inline-supplier inline-product');
    panel.append(el('strong','Nuevo producto: '+nombre));
    const cats=await api('/api/categorias');
    if(!cats.length){aviso('error-modal','Crea una categoría antes de registrar productos.');return;}
    const code=field(panel,'nuevo_codigo','Código','text','');
    const cat=field(panel,'nuevo_cat','Categoría','select','',[["","Seleccionar"],...cats.map(c=>[c.id,c.nombre])]);
    selectorBuscable(cat);
    const unit=field(panel,'nuevo_unidad','Unidad','select','unidad',['unidad','libra','paquete','caja','kg','litro'].map(x=>[x,x]));
    const cost=field(panel,'nuevo_costo','Costo (Q)','number','0.00');
    const price=field(panel,'nuevo_precio','Precio de venta (Q)','number','0.00');
    cost.step='0.01';price.step='0.01';
    const guardar=button('Guardar producto',async()=>{
        if(!code.value.trim()||!cat.value||!cost.validity.valid||!price.validity.valid){aviso('error-modal','Completa código, categoría y precios.');return;}
        guardar.disabled=true;
        try{
            const r=await api('/api/productos','POST',{nombre,codigo:code.value.trim(),categoria_id:Number(cat.value),unidad:unit.value,precio_compra:cost.value,precio_venta:price.value,stock_minimo:5});
            document.querySelectorAll('#campos select[name=producto_id]').forEach(s=>{const o=el('option',r.nombre+' · '+r.codigo);o.value=r.id;s.append(o);});
            const row=select.closest('.detalle-compra');panel.remove();elegir(Array.from(select.options).find(o=>Number(o.value)===r.id));
            if(row){row.querySelector('[name=costo_unitario]').value=r.precio_compra;row.querySelector('[name=precio_venta]').placeholder='Actual: Q'+r.precio_venta;}
        }catch(e){aviso('error-modal',e.message);}finally{guardar.disabled=false;}
    });
    panel.append(guardar,button('Cancelar',()=>panel.remove()));wrap.append(panel);code.focus();
}

function confirmar(titulo, accion) {

    modal(titulo, accion, "Confirmar");

    $("campos").append(
        el(
            "p",
            "Esta operación modificará los registros del sistema. Verifica antes de confirmar.",
            "muted"
        )
    );
}

function abrirModalAnulacion(r) {
    modal("Anular autoconsumo", async () => {
        await api(ruta + "/" + r.id + "/anular", "PATCH", {motivo: $("campos").querySelector("textarea").value});
    }, "Anular y devolver existencias");
    field($("campos"), "motivo", "Motivo obligatorio", "textarea");
}

function imprimirVenta(r) {
    const w = window.open('/comprobante/'+r.id, '_blank', 'noopener');
}
async function ver(r) {

    modal("Detalle del registro", null);

    const c = $("campos");
    if(modulo === "ventas") c.append(button("Ver comprobante",()=>imprimirVenta(r)));
    if(modulo === "proveedores" && r.telefono){const n=String(r.telefono).replace(/\D/g,""); if(n.length===8||n.length===11&&n.startsWith("502")){const a=el("a","Contactar por WhatsApp","secondary-button");a.href="https://wa.me/"+(n.length===8?"502"+n:n);a.target="_blank";a.rel="noopener noreferrer";c.append(a);}}

    for (const [k, v] of Object.entries(r)) {

        if (v === null || typeof v === "object") continue;

        c.append(
            el("p", `${labels[k] || k}: ${valor(r, k)}`)
        );
    }

    if(modulo==='proveedores') {
        try {
            const data=await api('/api/compras');
            if(!$('gestion-modal').open || $('modal-titulo').textContent!=='Detalle del registro')return;
            c.append(el('h3','Historial de compras'));
            const compras=data.filter(x=>x.proveedor_id===r.id);
            for(const x of compras)c.append(el('p',fecha(x.fecha)+' · '+(x.numero_factura||'Sin factura')+' · '+money(x.total)+' · '+x.estado));
            if(!compras.length)c.append(el('p','Sin compras.','muted'));
        }catch(e){aviso('error-modal',e.message);}
    }
    if (Array.isArray(r.detalles)) {

        c.append(el("h3", "Productos"));

        for (const d of r.detalles) {

            c.append(
                el(
                    "p",
                    `${d.cantidad} × ${d.producto || d.producto_id} · ${d.subtotal !== undefined || d.costo_total !== undefined ? money(d.subtotal ?? d.costo_total) : ""}`
                )
            );
        }
    }
}

function valores(form) {
    return Object.fromEntries(new FormData(form));
}

async function abrirFormulario(r = null) {

    let cats = [];
    let prods = [];
    let proveedores = [];

    if (modulo === "productos") {
        cats = await api("/api/categorias");
    }

    if (["compras", "autoconsumos", "inventario"].includes(modulo)) {

        prods = await api(
            "/api/productos" +
            (modulo === "inventario" ? "?todos=true" : "")
        );
    }

    if (modulo === "compras") {
        proveedores = await api("/api/proveedores");
    }

    modal(
        r ? "Editar registro" : $("nuevo").textContent,

        async () => {

            const d = valores($("gestion-form"));

            for (const k of [
                "producto_id",
                "categoria_id",
                "cantidad",
                "stock_minimo",
                "proveedor_id"
            ]) {
                if (k in d) d[k] = Number(d[k]);
            }

            if (["compras","autoconsumos"].includes(modulo)) {

                d.detalles = [
                    ...$("campos").querySelectorAll(".detalle-compra")
                ].map(row => ({
                    producto_id: Number(
                        row.querySelector("[name=producto_id]").value
                    ),

                    cantidad: Number(
                        row.querySelector("[name=cantidad]").value
                    ),

                    ...(modulo === "compras" ? {costo_unitario: row.querySelector("[name=costo_unitario]").value,precio_venta:row.querySelector("[name=precio_venta]").value,confirmar_precio:row.querySelector("[name=confirmar_precio]").checked} : {})
                }));

                delete d.producto_id;
                delete d.cantidad;
                delete d.costo_unitario;
                delete d.precio_venta;
                delete d.confirmar_precio;

                if (!d.detalles.length) {
                    throw Error("Agrega al menos un producto");
                }
            }

            await api(
                ruta + (
                    modulo === "inventario"
                        ? "/ajustes"
                        : r
                            ? "/" + r.id
                            : ""
                ),

                r ? "PUT" : "POST",

                d
            );
        }
    );

    const c = $("campos");

    const f = (
        k,
        t = "text",
        v = "",
        o = [],
        req = true
    ) => field(
        c,
        k,
        labels[k] || k,
        t,
        r?.[k] ?? v,
        o,
        req
    );

    const opts = rows => [
        ["", "Seleccionar..."],
        ...rows.map(x => [x.id, x.nombre + (x.codigo ? " · " + x.codigo : x.nit ? " · NIT " + x.nit : "")])
    ];

    if (modulo === "categorias") {

        f("nombre");
        f("descripcion", "textarea", "", [], false);
    }

    if (modulo === "productos") {

        f("codigo");
        f("nombre");

        field(
            c,
            "categoria_id",
            "Categoría",
            "select",
            r?.categoria_id ?? "",
            opts(cats)
        );

        f("unidad", "select", "unidad", ["unidad","libra","paquete","caja","kg","litro"].map(x=>[x,x]));
        f("precio_compra", "number", "0.00");
        f("precio_venta", "number", "0.00");
        f("stock_minimo", "number", 5);
        f("descripcion", "textarea", "", [], false);
    }

    if (modulo === "proveedores") {

        f("nombre");

        for (const k of [
            "nit",
            "contacto",
            "telefono",
            "correo",
            "direccion"
        ]) {
            f(
                k,
                k === "correo" ? "email" : "text",
                "",
                [],
                false
            );
        }
    }

    if (modulo === "inventario") {

        field(
            c,
            "producto_id",
            "Producto",
            "select",
            "",
            opts(prods)
        );

        f("cantidad", "number", 1).min = 0.0001;

        if (modulo === "autoconsumos") {

            f("responsable");
            f("motivo", "textarea", "", [], false);

        } else {

            f(
                "tipo",
                "select",
                "ajuste_entrada",
                [
                    ["ajuste_entrada", "Entrada"],
                    ["ajuste_salida", "Salida"]
                ]
            );

            f("motivo", "textarea");
        }
    }

    if (modulo === "usuarios") {

        f("nombre");
        f("username");

        const p = field(
            c,
            "password",
            "Contraseña (1 a 128 caracteres)",
            "password"
        );

        p.minLength = 1;
        p.maxLength = 128;
        p.autocomplete = "new-password";
    }

    if (["compras","autoconsumos"].includes(modulo)) {

        if(modulo === "compras") {
        field(
            c,
            "proveedor_id",
            "Proveedor",
            "select",
            "",
            opts(proveedores)
        );

        field(c,"metodo_pago","Método de pago","select","efectivo",[["efectivo","Efectivo"],["transferencia","Transferencia"],["tarjeta","Tarjeta"]]);
        f("numero_factura", "text", "", [], false);

        f("observaciones", "textarea", "", [], false);
        } else { f("responsable"); f("motivo","textarea","",[],false); }

        const lista = el("div");

        c.append(lista);

        const agregar = () => {

            const row = el(
                "div", undefined, "detalle-compra"
            );

            const prodSelect = field(
                row,
                "producto_id",
                "Producto",
                "select",
                "",
                opts(prods)
            );

            field(
                row,
                "cantidad",
                "Cantidad",
                "number",
                1
            ).min = 0.0001;

            if(modulo === "compras") { const costoField=field(
                row,
                "costo_unitario",
                "Costo unitario (Q)",
                "number",
                "0.00"
            );
            const pv=field(row,'precio_venta','Nuevo precio de venta (opcional)','number','',[],false);
            const label=el('label',' Confirmo cambiar el precio de venta');const check=el('input');check.type='checkbox';check.name='confirmar_precio';label.prepend(check);row.append(label);
            prodSelect.addEventListener('change',()=>{const p=prods.find(x=>x.id===Number(prodSelect.value));if(p){costoField.value=p.precio_compra;pv.placeholder='Actual: Q'+p.precio_venta;}pv.value='';check.checked=false;});
            }

            row.append(
                button("Quitar línea", () => row.remove())
            );

            lista.append(row);
        };

        c.append(
            button("Agregar producto", agregar)
        );

        agregar();
    }
}

$("cerrar-modal").addEventListener("click", () => {
    if (!busy) $("gestion-modal").close();
});

$("gestion-modal").addEventListener("cancel", e => {
    if (busy) e.preventDefault();
});

$("gestion-modal").addEventListener("close", () => {
    $("campos").replaceChildren();
    guardarAccion = null;
});

$("gestion-form").addEventListener("submit", async e => {

    e.preventDefault();

    if (busy || !guardarAccion) return;

    busy = true;

    $("guardar").disabled = true;
    $("cerrar-modal").disabled = true;

    aviso("error-modal", "");

    try {

        await guardarAccion();

        $("gestion-modal").close();

        aviso("gestion-ok", "Operación completada.");

        await cargar();

    } catch (err) {

        aviso(
            "error-modal",
            err.message +
            " Si hubo un fallo de conexión, revisa el historial antes de repetir."
        );

    } finally {

        busy = false;

        $("guardar").disabled = false;
        $("cerrar-modal").disabled = false;
    }
});

cargar();

})();