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
    var emptyState = document.getElementById('checklist-filter-empty');

    var checklistGroups = document.querySelectorAll('.checklist-group');
    var categoryGroups = document.querySelectorAll('.category-group');

    // The "Jump to subset" and "Jump to team" lists are two separate
    // <details class="subset-toc"> elements — the team one lives inside
    // Browse by Team — each with its own "(N)" count to keep live too.
    var mainSubsetTocCountEl = null;
    var teamSubsetTocCountEl = null;
    document.querySelectorAll('.subset-toc').forEach(function (toc) {
        var countEl = toc.querySelector('.subset-toc-count');
        if (toc.closest('.browse-by-team')) {
            teamSubsetTocCountEl = countEl;
        } else {
            mainSubsetTocCountEl = countEl;
        }
    });
    var browseByTeamCountEl = document.querySelector('.browse-by-team-summary .subset-count');

    // Snapshot each subset/team group's full (unfiltered) row count and the
    // elements that display it, so a filter can show how many rows actually
    // match right now instead of leaving every count frozen at its original
    // total — confusingly implying nothing was filtered at all.
    var groupMeta = [];
    var fullSubsetCount = 0;
    var fullTeamCount = 0;
    checklistGroups.forEach(function (group) {
        var heading = group.querySelector('.subset-heading');
        var isTeamGroup = !!group.closest('.browse-by-team');
        var tocLink = heading && heading.id
            ? document.querySelector('a[href="#' + CSS.escape(heading.id) + '"]')
            : null;
        groupMeta.push({
            fullCount: group.querySelectorAll('tbody tr').length,
            isTeamGroup: isTeamGroup,
            headingCountEl: heading ? heading.querySelector('.subset-count') : null,
            tocCountEl: tocLink ? tocLink.querySelector('.subset-count') : null,
        });
        if (isTeamGroup) fullTeamCount++; else fullSubsetCount++;
    });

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

        var visibleSubsetCount = 0;
        var visibleTeamCount = 0;
        var anyMatchAtAll = false;

        checklistGroups.forEach(function (group, i) {
            var meta = groupMeta[i];
            var visibleRows = 0;
            group.querySelectorAll('tbody tr').forEach(function (row) {
                var match = !query || normalize(row.textContent).indexOf(query) !== -1;
                if (match && needRc) match = !!row.querySelector('.chip-rookie');
                if (match && needAuto) match = !!row.querySelector('.chip-auto');
                if (match && needRelic) match = !!row.querySelector('.chip-relic');
                row.style.display = match ? '' : 'none';
                if (match) visibleRows++;
            });
            var anyVisible = visibleRows > 0;
            group.style.display = anyVisible ? '' : 'none';

            var displayCount = active ? visibleRows : meta.fullCount;
            if (meta.headingCountEl) meta.headingCountEl.textContent = '(' + displayCount + ')';
            if (meta.tocCountEl) meta.tocCountEl.textContent = '(' + displayCount + ')';

            if (anyVisible) {
                anyMatchAtAll = true;
                if (meta.isTeamGroup) visibleTeamCount++; else visibleSubsetCount++;
            }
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

        if (mainSubsetTocCountEl) {
            mainSubsetTocCountEl.textContent = '(' + (active ? visibleSubsetCount : fullSubsetCount) + ')';
        }
        if (teamSubsetTocCountEl) {
            teamSubsetTocCountEl.textContent = '(' + (active ? visibleTeamCount : fullTeamCount) + ')';
        }
        if (browseByTeamCountEl) {
            browseByTeamCountEl.textContent = '(' + (active ? visibleTeamCount : fullTeamCount) + ')';
        }
        if (emptyState) emptyState.hidden = !(active && !anyMatchAtAll);
    }

    input.addEventListener('input', applyFilter);
    [rcCheckbox, autoCheckbox, relicCheckbox].forEach(function (cb) {
        if (cb) cb.addEventListener('change', applyFilter);
    });
})();

(function () {
    // The "Jump to subset"/"Jump to team" lists can run 60+ entries on a
    // big set — a plain scrollable list with no search of its own means
    // scanning the whole thing by eye to find one name. Each gets its own
    // small filter input, scoped to just that list.
    var filters = document.querySelectorAll('.subset-toc-filter');
    if (!filters.length) return;

    function normalize(text) {
        return text.normalize('NFD').replace(/[̀-ͯ]/g, '').toLowerCase();
    }

    filters.forEach(function (input) {
        var details = input.closest('.subset-toc');
        var links = details.querySelectorAll('.subset-toc-grid a');
        var emptyState = details.querySelector('.subset-toc-empty');

        input.addEventListener('input', function () {
            var query = normalize(input.value.trim());
            var anyVisible = false;
            links.forEach(function (link) {
                var match = !query || normalize(link.textContent).indexOf(query) !== -1;
                link.style.display = match ? '' : 'none';
                if (match) anyVisible = true;
            });
            if (emptyState) emptyState.hidden = anyVisible;
        });
    });
})();

(function () {
    // "Browse by team" links to the #browse-by-team <details> itself, not
    // to something inside it — so the browser's native forced-open (which
    // only opens closed ANCESTOR <details> of a jump target) never kicks
    // in, and the section lands still collapsed. Open it and its nested
    // "Jump to team" list ourselves whenever that link is used.
    var link = document.querySelector('.jump-to-team');
    var section = document.getElementById('browse-by-team');
    if (!link || !section) return;

    var toc = section.querySelector('.subset-toc');

    function openTeamSection() {
        section.open = true;
        if (toc) toc.open = true;
    }

    link.addEventListener('click', openTeamSection);
    if (window.location.hash === '#browse-by-team') openTeamSection();
    window.addEventListener('hashchange', function () {
        if (window.location.hash === '#browse-by-team') openTeamSection();
    });
})();

(function () {
    // The homepage set filter searches across all sets, not just the ~50
    // rendered on the current page, so it can't be a pure client-side
    // filter like the checklist page's. A plain form submit worked but
    // reloaded the whole page on every search, which killed focus and cut
    // off typing mid-word. Fetching the same URL in the background and
    // swapping in just the results keeps the input alive the whole time —
    // you can keep typing straight through a search.
    var form = document.querySelector('form.filters');
    var resultsEl = document.getElementById('set-results');
    if (!form || !resultsEl) return;

    var manufacturerSelect = form.querySelector('select[name="manufacturer"]');
    var queryInput = form.querySelector('input[name="set_q"]');
    var debounceTimer = null;
    var activeController = null;

    function applyFilters() {
        clearTimeout(debounceTimer);
        if (activeController) activeController.abort();
        activeController = new AbortController();

        var params = new URLSearchParams();
        new FormData(form).forEach(function (value, key) {
            if (value) params.append(key, value);
        });
        var qs = params.toString();
        var url = window.location.pathname + (qs ? '?' + qs : '');

        resultsEl.classList.add('is-loading');
        fetch(url, { signal: activeController.signal })
            .then(function (response) { return response.text(); })
            .then(function (html) {
                var fresh = new DOMParser().parseFromString(html, 'text/html').getElementById('set-results');
                if (fresh) {
                    resultsEl.innerHTML = fresh.innerHTML;
                    resultsEl.classList.remove('is-loading');
                }
                history.replaceState(null, '', url);
            })
            .catch(function (err) {
                if (err.name === 'AbortError') return;
                // A real network failure — fall back to a normal page load
                // rather than leaving the results stuck and silently stale.
                window.location.href = url;
            });
    }

    form.addEventListener('submit', function (e) {
        e.preventDefault();
        applyFilters();
    });

    if (manufacturerSelect) {
        manufacturerSelect.addEventListener('change', applyFilters);
    }

    if (queryInput) {
        queryInput.addEventListener('input', function () {
            clearTimeout(debounceTimer);
            debounceTimer = setTimeout(applyFilters, 250);
        });
    }
})();
