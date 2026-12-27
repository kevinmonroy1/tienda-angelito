const formulario = document.getElementById("login-form");
const boton = document.getElementById("login-button");
const mensaje = document.getElementById("login-error");
const password = document.getElementById("password");
const togglePassword = document.getElementById("toggle-password");

togglePassword.addEventListener("click", () => {
    const visible = password.type === "password";

    password.type = visible ? "text" : "password";
    togglePassword.textContent = visible ? "Ocultar" : "Mostrar";

    togglePassword.setAttribute("aria-pressed", String(visible));
    togglePassword.setAttribute(
        "aria-label",
        visible ? "Ocultar contraseña" : "Mostrar contraseña"
    );
});

formulario.addEventListener("submit", async (evento) => {
    evento.preventDefault();

    if (boton.disabled) return;

    mensaje.hidden = true;
    boton.disabled = true;
    boton.textContent = "Iniciando sesión...";

    try {
        // Solicitamos un token actualizado antes de autenticarnos
        const respuestaToken = await fetch("/auth/csrf", {
            credentials: "same-origin",
            cache: "no-store"
        });

        if (!respuestaToken.ok) {
            throw new Error("No se pudo iniciar una sesión segura.");
        }

        const token = await respuestaToken.json();

        const respuesta = await fetch("/auth/login", {
            method: "POST",
            credentials: "same-origin",
            headers: {
                "Content-Type": "application/json",
                "X-CSRFToken": token.csrf_token
            },
            body: JSON.stringify({
                username: document.getElementById("username").value.trim(),
                password: password.value
            })
        });

        if (respuesta.status === 429) {
            throw new Error(
                "Demasiados intentos. Intenta nuevamente más tarde."
            );
        }

        if (respuesta.status === 401) {
            throw new Error("Usuario o contraseña incorrectos.");
        }

        if (!respuesta.ok) {
            throw new Error("No se pudo iniciar sesión.");
        }

        window.location.replace("/dashboard");

    } catch (error) {
        mensaje.textContent = error.message;
        mensaje.hidden = false;

    } finally {
        boton.disabled = false;
        boton.textContent = "Iniciar sesión";
    }
});
