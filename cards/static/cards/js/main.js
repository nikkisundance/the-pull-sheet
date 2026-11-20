(function () {
    var button = document.getElementById('back-to-top');
    if (!button) return;

    var SHOW_AFTER_PX = 400;

    function toggleVisibility() {
        button.classList.toggle('visible', window.scrollY > SHOW_AFTER_PX);
    }

    window.addEventListener('scroll', toggleVisibility, { passive: true });
    toggleVisibility();

    button.addEventListener('click', function () {
        window.scrollTo({ top: 0, behavior: 'smooth' });
    });
})();
