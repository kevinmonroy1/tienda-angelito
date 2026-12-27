const shell = document.getElementById("app-shell");
const menuToggle = document.getElementById("menu-toggle");
const themeToggle = document.getElementById("theme-toggle");
const overlay = document.getElementById("sidebar-overlay");
const mobile = window.matchMedia("(max-width: 768px)");

function actualizarMenu() {
    const abierto = mobile.matches
        ? shell.classList.contains("mobile-open")
        : !shell.classList.contains("collapsed");

    menuToggle.setAttribute("aria-expanded", String(abierto));
}

function cerrarMenu() {
    shell.classList.remove("mobile-open");
    overlay.hidden = true;
    actualizarMenu();
}

menuToggle.addEventListener("click", () => {
    if (mobile.matches) {
        const abierto = shell.classList.toggle("mobile-open");
        overlay.hidden = !abierto;
    } else {
        const cerrado = shell.classList.toggle("collapsed");
        localStorage.setItem("sidebar-collapsed", String(cerrado));
    }

    actualizarMenu();
});

overlay.addEventListener("click", cerrarMenu);
mobile.addEventListener("change", cerrarMenu);

document.addEventListener("keydown", evento => {
    if (evento.key === "Escape") cerrarMenu();
});

if (localStorage.getItem("sidebar-collapsed") === "true") {
    shell.classList.add("collapsed");
}

actualizarMenu();

function aplicarTema(tema) {
    document.documentElement.dataset.theme = tema;
    localStorage.setItem("tienda-theme", tema);

    themeToggle.title = tema === "dark"
        ? "Activar modo claro"
        : "Activar modo oscuro";

    themeToggle.setAttribute("aria-label", themeToggle.title);
}

aplicarTema(
    localStorage.getItem("tienda-theme") === "light"
        ? "light"
        : "dark"
);

themeToggle.addEventListener("click", () => {
    const tema = document.documentElement.dataset.theme;

    aplicarTema(tema === "dark" ? "light" : "dark");
});


// Verificamos la conexión sin recargar formularios.
const indicador = document.createElement('span');
indicador.className='connection-indicator';indicador.setAttribute('role','status');
indicador.textContent='Verificando';document.querySelector('.topbar-spacer')?.after(indicador);
async function comprobarConexion(){
    try{const r=await fetch('/health',{cache:'no-store',signal:AbortSignal.timeout(5000)});if(!r.ok)throw Error();indicador.dataset.online='true';indicador.textContent='Conectado';}
    catch{indicador.dataset.online='false';indicador.textContent='Sin conexión';}
}
comprobarConexion();setInterval(comprobarConexion,30000);window.addEventListener('online',comprobarConexion);window.addEventListener('offline',comprobarConexion);
