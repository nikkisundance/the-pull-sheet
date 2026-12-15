(function () {
    var button = document.getElementById('back-to-top');
    if (!button) return;

    var SHOW_AFTER_PX = 400;
    var DURATION_MS = 450;

    function toggleVisibility() {
        button.classList.toggle('visible', window.scrollY > SHOW_AFTER_PX);
    }

    window.addEventListener('scroll', toggleVisibility, { passive: true });
    toggleVisibility();

    function easeOutCubic(t) { return 1 - Math.pow(1 - t, 3); }

    // The browser's native scrollTo({behavior: 'smooth'}) takes a fixed
    // ~1.7s on this site regardless of distance (measured on pages from
    // 13K to 113K px tall) — sluggish for what should be a quick jump.
    // Animating it ourselves keeps the duration short and constant.
    function scrollToTop() {
        var start = window.scrollY;
        if (!start) return;
        var startTime = null;

        function step(timestamp) {
            if (startTime === null) startTime = timestamp;
            var progress = Math.min((timestamp - startTime) / DURATION_MS, 1);
            window.scrollTo(0, Math.round(start * (1 - easeOutCubic(progress))));
            if (progress < 1) requestAnimationFrame(step);
        }

        requestAnimationFrame(step);
    }

    button.addEventListener('click', function () {
        if (window.matchMedia('(prefers-reduced-motion: reduce)').matches) {
            window.scrollTo(0, 0);
        } else {
            scrollToTop();
        }
    });
})();

(function () {
    var SCALE = 2;
    var EDGE_MARGIN = 8;
    var preview = null;
    var pinnedImg = null;

    function show(img) {
        if (preview && preview._img === img) return;
        hide();

        var rect = img.getBoundingClientRect();
        var width = rect.width * SCALE;
        var height = rect.height * SCALE;
        var left = rect.left + rect.width / 2 - width / 2;
        var top = rect.top + rect.height / 2 - height / 2;
        left = Math.max(EDGE_MARGIN, Math.min(window.innerWidth - width - EDGE_MARGIN, left));
        top = Math.max(EDGE_MARGIN, Math.min(window.innerHeight - height - EDGE_MARGIN, top));

        preview = document.createElement('img');
        preview._img = img;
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
        pinnedImg = null;
    }

    document.addEventListener('mouseover', function (event) {
        var img = event.target.closest('.set-hero-img');
        if (img && !pinnedImg && !preview) show(img);
    });

    document.addEventListener('mouseout', function (event) {
        if (pinnedImg) return;
        if (event.target.closest('.set-hero-img')) hide();
    });

    // Touch devices have no hover, so tapping an image pins the preview
    // open; a second tap, or a tap outside it, closes it again.
    document.addEventListener('click', function (event) {
        var img = event.target.closest('.set-hero-img');
        if (img) {
            if (pinnedImg === img) {
                hide();
            } else {
                show(img);
                pinnedImg = img;
            }
            return;
        }
        if (pinnedImg && !event.target.closest('.set-hero-preview')) hide();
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

    // A table-scroll inside a closed <details> (e.g. a long parallel list)
    // measures as zero-width while hidden, so it never picks up "scrollable"
    // on load — recheck once its <details> is opened.
    document.querySelectorAll('details').forEach(function (details) {
        details.addEventListener('toggle', function () {
            if (!details.open) return;
            details.querySelectorAll('.table-scroll').forEach(update);
        });
    });
})();

(function () {
    var input = document.getElementById('checklist-filter-input');
    if (!input) return;

    var rcCheckbox = document.getElementById('checklist-filter-rc');
    var autoCheckbox = document.getElementById('checklist-filter-auto');
    var relicCheckbox = document.getElementById('checklist-filter-relic');

    var checklistGroups = document.querySelectorAll('.checklist-group');
    var categoryGroups = document.querySelectorAll('.category-group');

    // Strip accents (e.g. "Dončić" -> "doncic") so a plain-ASCII search
    // still matches, same as the unaccent()-backed global search.
    function normalize(text) {
        return text.normalize('NFD').replace(/[̀-ͯ]/g, '').toLowerCase();
    }

    function applyFilter() {
        var query = normalize(input.value.trim());
        var needRc = !!(rcCheckbox && rcCheckbox.checked);
        var needAuto = !!(autoCheckbox && autoCheckbox.checked);
        var needRelic = !!(relicCheckbox && relicCheckbox.checked);
        var active = !!(query || needRc || needAuto || needRelic);

        checklistGroups.forEach(function (group) {
            var anyVisible = false;
            group.querySelectorAll('tbody tr').forEach(function (row) {
                var match = !query || normalize(row.textContent).indexOf(query) !== -1;
                if (match && needRc) match = !!row.querySelector('.chip-rookie');
                if (match && needAuto) match = !!row.querySelector('.chip-auto');
                if (match && needRelic) match = !!row.querySelector('.chip-relic');
                row.style.display = match ? '' : 'none';
                if (match) anyVisible = true;
            });
            group.style.display = anyVisible ? '' : 'none';
        });

        categoryGroups.forEach(function (catGroup) {
            var anyVisible = Array.prototype.some.call(
                catGroup.querySelectorAll('.checklist-group'),
                function (group) { return group.style.display !== 'none'; }
            );
            catGroup.style.display = anyVisible ? '' : 'none';
            // The "Browse by Team" section is a collapsed <details> by
            // default (it's a full duplicate of the checklist, grouped by
            // team, and heavy to render) — force it open when a filter
            // match lives inside it, so results aren't hidden from view.
            if (active && anyVisible && 'open' in catGroup) catGroup.open = true;
        });
    }

    input.addEventListener('input', applyFilter);
    [rcCheckbox, autoCheckbox, relicCheckbox].forEach(function (cb) {
        if (cb) cb.addEventListener('change', applyFilter);
    });
})();
