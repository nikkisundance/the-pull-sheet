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
    var SCALE = 2;
    var EDGE_MARGIN = 8;
    var preview = null;

    function show(img) {
        var rect = img.getBoundingClientRect();
        var width = rect.width * SCALE;
        var height = rect.height * SCALE;
        var left = rect.left + rect.width / 2 - width / 2;
        var top = rect.top + rect.height / 2 - height / 2;
        left = Math.max(EDGE_MARGIN, Math.min(window.innerWidth - width - EDGE_MARGIN, left));
        top = Math.max(EDGE_MARGIN, Math.min(window.innerHeight - height - EDGE_MARGIN, top));

        preview = document.createElement('img');
        preview.className = 'set-hero-preview';
        preview.src = img.src;
        preview.alt = img.alt;
        preview.style.left = left + 'px';
        preview.style.top = top + 'px';
        preview.style.width = width + 'px';
        preview.style.height = height + 'px';
        document.body.appendChild(preview);
        // Force a layout pass so the opacity transition actually animates.
        preview.getBoundingClientRect();
        preview.classList.add('visible');
    }

    function hide() {
        if (!preview) return;
        preview.remove();
        preview = null;
    }

    document.addEventListener('mouseover', function (event) {
        var img = event.target.closest('.set-hero-img');
        if (img && !preview) show(img);
    });

    document.addEventListener('mouseout', function (event) {
        if (event.target.closest('.set-hero-img')) hide();
    });

    document.addEventListener('scroll', hide, { passive: true });
})();

(function () {
    var scrollers = document.querySelectorAll('.table-scroll');
    if (!scrollers.length) return;

    function update(el) {
        var hasMore = el.scrollWidth - el.clientWidth - el.scrollLeft > 1;
        el.classList.toggle('scrollable', hasMore);
    }

    scrollers.forEach(function (el) {
        update(el);
        el.addEventListener('scroll', function () { update(el); }, { passive: true });
    });

    window.addEventListener('resize', function () {
        scrollers.forEach(update);
    });
})();
