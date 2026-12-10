(function () {
  var grid = document.querySelector('.reviewer-grid[data-orcid-url]');
  if (!grid) {
    return;
  }

  var primaryUrl = grid.getAttribute('data-orcid-url');
  var fallbackUrl = grid.getAttribute('data-orcid-fallback-url');
  if (!primaryUrl && !fallbackUrl) {
    return;
  }

  function normalizeName(name) {
    return String(name || '')
      .toLowerCase()
      .replace(/&amp;/g, 'and')
      .replace(/&/g, 'and')
      .replace(/[^a-z0-9]+/g, ' ')
      .trim();
  }

  function mergeJournals(data) {
    if (!data || !Array.isArray(data.journals) || !data.journals.length) {
      return;
    }

    var existingItems = Array.prototype.slice.call(grid.querySelectorAll('.reviewer-card'));
    var existingMap = Object.create(null);
    existingItems.forEach(function (li) {
      var n = normalizeName(li.getAttribute('data-journal-name') || li.textContent);
      if (n) {
        existingMap[n] = true;
      }
    });

    var added = false;
    data.journals.forEach(function (entry) {
      var name = typeof entry === 'string' ? entry : (entry && entry.name);
      if (!name) {
        return;
      }
      var norm = normalizeName(name);
      if (!norm || existingMap[norm]) {
        return;
      }
      existingMap[norm] = true;

      var li = document.createElement('li');
      li.className = 'reviewer-card';
      li.setAttribute('data-journal-name', name);

      var span = document.createElement('span');
      span.className = 'reviewer-card__name';
      span.textContent = name;
      li.appendChild(span);

      grid.appendChild(li);
      added = true;
    });

    if (added) {
      var allItems = Array.prototype.slice.call(grid.querySelectorAll('.reviewer-card'));
      allItems.sort(function (a, b) {
        var na = (a.getAttribute('data-journal-name') || '').toLowerCase();
        var nb = (b.getAttribute('data-journal-name') || '').toLowerCase();
        return na.localeCompare(nb);
      });
      allItems.forEach(function (li) {
        grid.appendChild(li);
      });
    }
  }

  var today = new Date().toISOString().slice(0, 10);
  var cacheKey = 'orcid_reviews_v1_' + today;

  try {
    var cached = window.sessionStorage && window.sessionStorage.getItem(cacheKey);
    if (cached) {
      mergeJournals(JSON.parse(cached));
      return;
    }
  } catch (e) {
    // Ignore storage errors.
  }

  function fetchJson(url) {
    var sep = url.indexOf('?') === -1 ? '?' : '&';
    return fetch(url + sep + 'd=' + today, { cache: 'default' }).then(function (res) {
      if (!res.ok) {
        throw new Error('HTTP ' + res.status);
      }
      return res.json();
    });
  }

  var urls = [];
  if (primaryUrl) {
    urls.push(primaryUrl);
  }
  if (fallbackUrl && fallbackUrl !== primaryUrl) {
    urls.push(fallbackUrl);
  }

  function tryNext(index) {
    if (index >= urls.length) {
      return;
    }
    fetchJson(urls[index])
      .then(function (data) {
        try {
          if (window.sessionStorage) {
            window.sessionStorage.setItem(cacheKey, JSON.stringify(data));
          }
        } catch (e) {
          // Ignore storage quota errors.
        }
        mergeJournals(data);
      })
      .catch(function () {
        tryNext(index + 1);
      });
  }

  tryNext(0);
})();
