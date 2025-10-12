// ==================== LÓGICA DE CAMBIO DE TEMA (theme.js) ====================

// 1. Obtener elementos necesarios
const themeToggle = document.getElementById('theme-toggle'); 
// Ahora trabajamos con el elemento raíz (<html>)
const htmlElement = document.documentElement; 
const storageKey = 'user-theme'; // Clave para localStorage

// 2. Función principal para cambiar el tema y guardarlo
function toggleTheme() {
    // Alterna la clase 'dark-theme' en el elemento HTML
    htmlElement.classList.toggle('dark-theme');

    // Guarda la preferencia en localStorage
    if (htmlElement.classList.contains('dark-theme')) {
        localStorage.setItem(storageKey, 'dark');
        console.log("Tema cambiado a Oscuro");
    } else {
        localStorage.setItem(storageKey, 'light');
        console.log("Tema cambiado a Claro");
    }
}

// 3. Aplicar el listener al botón después de que el DOM esté cargado
document.addEventListener('DOMContentLoaded', () => {
    if (themeToggle) {
        themeToggle.addEventListener('click', toggleTheme);
    }
});