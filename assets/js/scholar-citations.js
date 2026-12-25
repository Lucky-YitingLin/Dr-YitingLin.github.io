(function () {
  var scriptEl = document.currentScript;
  if (!scriptEl) {
    return;
  }

  var badges = document.querySelectorAll('.publication-label--citations[data-scholar-title]');
  if (!badges.length) {
    return;
  }

  var primaryUrl = scriptEl.getAttribute('data-scholar-url');
  var fallbackUrl = scriptEl.getAttribute('data-scholar-fallback-url');
  if (!primaryUrl && !fallbackUrl) {
    return;
  }

  function normalizeTitle(title) {
    return String(title || '')
      .replace(/\[ESI [^\]]+\]/gi, '')
      .toLowerCase()
      .replace(/[^a-z0-9]+/g, ' ')
      .trim();
  }

  function renderCitations(data) {
    if (!data || !data.publications) {
      return;
    }

    var pubs = data.publications;
    var byNormalizedTitle = Object.create(null);

    Object.keys(pubs).forEach(function (pubId) {
      var pub = pubs[pubId];
      if (!pub || !pub.bib || !pub.bib.title) {
        return;
      }
      var norm = normalizeTitle(pub.bib.title);
      if (norm && !byNormalizedTitle[norm]) {
        byNormalizedTitle[norm] = pub;
      }
    });

    badges.forEach(function (el) {
      var pubId = el.getAttribute('data-scholar-id');
      var title = el.getAttribute('data-scholar-title');
      var pub = (pubId && pubs[pubId]) || byNormalizedTitle[normalizeTitle(title)];
      if (!pub) {
        el.hidden = true;
        return;
      }

      var count = parseInt(pub.num_citations, 10);
      if (!count || count <= 0) {
        el.hidden = true;
        return;
      }

      var countEl = el.querySelector('.publication-label__cit-count');
      if (countEl) {
        countEl.textContent = String(count);
      } else {
        var label = el.getAttribute('data-citation-label') || 'Citations';
        el.textContent = label + ': ' + count;
      }

      if (pub.citedby_url) {
        el.setAttribute('href', pub.citedby_url);
      } else {
        el.removeAttribute('href');
      }

      el.hidden = false;
    });
  }

  var hourBucket = new Date().toISOString().slice(0, 13);
  var cacheKey = 'gs_citations_v2_' + hourBucket;

  try {
    var cached = window.sessionStorage && window.sessionStorage.getItem(cacheKey);
    if (cached) {
      renderCitations(JSON.parse(cached));
      return;
    }
  } catch (e) {
    // Ignore storage errors (e.g. private browsing).
  }

  function fetchJson(url) {
    var sep = url.indexOf('?') === -1 ? '?' : '&';
    return fetch(url + sep + 't=' + hourBucket, { cache: 'no-cache' }).then(function (res) {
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
        renderCitations(data);
      })
      .catch(function () {
        tryNext(index + 1);
      });
  }

  tryNext(0);
})();
