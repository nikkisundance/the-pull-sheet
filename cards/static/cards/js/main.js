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

(function () {
    var overlay = null;

    function close() {
        if (!overlay) return;
        overlay.remove();
        overlay = null;
        document.body.style.overflow = '';
        document.removeEventListener('keydown', onKeydown);
    }

    function onKeydown(event) {
        if (event.key === 'Escape') close();
    }

    function open(img) {
        overlay = document.createElement('div');
        overlay.className = 'lightbox-overlay';

        var closeButton = document.createElement('button');
        closeButton.className = 'lightbox-close';
        closeButton.type = 'button';
        closeButton.setAttribute('aria-label', 'Close');
        closeButton.textContent = '×';

        var fullImg = document.createElement('img');
        fullImg.className = 'lightbox-img';
        fullImg.src = img.src;
        fullImg.alt = img.alt;

        overlay.appendChild(closeButton);
        overlay.appendChild(fullImg);

        if (img.title) {
            var caption = document.createElement('p');
            caption.className = 'lightbox-caption';
            caption.textContent = img.title;
            overlay.appendChild(caption);
        }

        overlay.addEventListener('click', function (event) {
            if (event.target === fullImg) return;
            close();
        });
        closeButton.addEventListener('click', close);
        document.addEventListener('keydown', onKeydown);

        document.body.appendChild(overlay);
        document.body.style.overflow = 'hidden';
    }

    document.addEventListener('click', function (event) {
        var img = event.target.closest('.set-hero-img');
        if (img) open(img);
    });
})();
