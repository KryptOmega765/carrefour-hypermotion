/* Cuenta atrás local a la fecha publicada. No descarga canciones ni revela contenido. */
(() => {
    const counter = document.querySelector(".spicy-contador");
    if (!counter) return;
    const target = Date.parse(counter.dataset.lanzamiento);
    const display = counter.querySelector(".spicy-tiempo");
    if (!Number.isFinite(target) || !display) return;
    const pad = (n) => String(n).padStart(2, "0");
    let timer;
    function tick() {
        const remaining = Math.ceil((target - Date.now()) / 1000);
        if (remaining <= 0) {
            display.textContent = "¡Ha llegado el día!";
            display.setAttribute("aria-label", "La fecha de lanzamiento ha llegado");
            if (timer !== undefined) clearInterval(timer);
            return false;
        }
        const days = Math.floor(remaining / 86400);
        const hours = Math.floor(remaining / 3600) % 24;
        const minutes = Math.floor(remaining / 60) % 60;
        const seconds = remaining % 60;
        display.textContent = days + " D " + pad(hours) + " H " + pad(minutes) + " M " + pad(seconds) + " S";
        display.setAttribute("aria-label", days + " días, " + hours + " horas, " + minutes + " minutos y " + seconds + " segundos");
        return true;
    }
    if (tick()) timer = setInterval(tick, 1000);
})();
