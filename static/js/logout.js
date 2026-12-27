const boton = document.getElementById("logout-button");
const mensaje = document.getElementById("logout-error");

boton.addEventListener("click", async () => {
    boton.disabled = true;
    mensaje.hidden = true;

    try {
        const token = document.querySelector(
            'meta[name="csrf-token"]'
        ).content;

        const respuesta = await fetch("/auth/logout", {
            method: "POST",
            credentials: "same-origin",
            headers: {
                "X-CSRFToken": token
            }
        });

        if (!respuesta.ok && respuesta.status !== 401) {
            throw new Error("No se pudo cerrar sesión.");
        }

        window.location.replace("/login");

    } catch (error) {
        mensaje.textContent = error.message;
        mensaje.hidden = false;
        boton.disabled = false;
    }
});
