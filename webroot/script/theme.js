document.addEventListener('DOMContentLoaded', () => {
    const toggleSwitch = document.querySelector('.theme-switch input[type="checkbox"]');
    const currentTheme = localStorage.getItem('theme');

    if (currentTheme) {
        document.documentElement.setAttribute('data-theme', currentTheme);
        if (currentTheme === 'dark') {
            toggleSwitch.checked = true;
        }
    }

    function switchTheme(e) {
        if (e.target.checked) {
            document.documentElement.setAttribute('data-theme', 'dark');
            localStorage.setItem('theme', 'dark');
            document.getElementById("theme-switcher").classList.add("theme-switcher-dark");
            document.getElementById("theme-switcher").classList.remove("theme-switcher-light");
        } else {
            document.documentElement.setAttribute('data-theme', 'light');
            localStorage.setItem('theme', 'light');
            document.getElementById("theme-switcher").classList.remove("theme-switcher-dark");
            document.getElementById("theme-switcher").classList.add("theme-switcher-light");
        }
    }

    toggleSwitch.addEventListener('change', switchTheme);
});
