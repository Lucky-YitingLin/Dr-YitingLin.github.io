(function () {
  var scriptEl = document.currentScript;
  if (!scriptEl) {
    return;
  }

  var badges = document.querySelectorAll('.publication-label--citations[data-scholar-title]');
  var footerDataEl = document.getElementById('footer-data-updated');
  if (!badges.length && !footerDataEl) {
    return;
  }

  var primaryUrl = scriptEl.getAttribute('data-scholar-url');
  var fallbackUrl = scriptEl.getAttribute('data-scholar-fallback-url');

  function formatDateOnly(raw) {
    if (!raw) {
      return '';
    }
    var m = String(raw).match(/(\d{4}-\d{2}-\d{2})/);
    return m ? m[1] : '';
  }

  function renderFooterDataUpdated(dateStr, tooltip) {
    if (!footerDataEl || !dateStr) {
      return;
    }
    var dateNode = footerDataEl.querySelector('.footer-data-updated__date');
    if (dateNode) {
      dateNode.textContent = dateStr;
    }
    if (tooltip) {
      footerDataEl.setAttribute('title', tooltip);
    }
    footerDataEl.hidden = false;
  }

  function normalizeTitle(title) {
    return String(title || '')
      .replace(/\[ESI [^\]]+\]/gi, '')
      .toLowerCase()
      .replace(/[^a-z0-9]+/g, ' ')
      .trim();
  }

  function renderCitations(data) {
    if (!data) {
      return;
    }

    // Fallback footer date from gs_data.json if data_status.json hasn't populated it yet
    if (footerDataEl && footerDataEl.hidden && data.updated) {
      var gsDate = formatDateOnly(data.updated);
      if (gsDate) {
        renderFooterDataUpdated(gsDate, '');
      }
    }

    if (!badges.length || !data.publications) {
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

  function fetchJson(url) {
    var sep = url.indexOf('?') === -1 ? '?' : '&';
    return fetch(url + sep + 't=' + hourBucket, { cache: 'no-cache' }).then(function (res) {
      if (!res.ok) {
        throw new Error('HTTP ' + res.status);
      }
      return res.json();
    });
  }

  function fetchWithFallback(urls, storageKey, onSuccess) {
    try {
      var cached = window.sessionStorage && window.sessionStorage.getItem(storageKey);
      if (cached) {
        onSuccess(JSON.parse(cached));
        return;
      }
    } catch (e) {
      // Ignore storage errors (e.g. private browsing).
    }

    function tryNext(index) {
      if (index >= urls.length) {
        return;
      }
      fetchJson(urls[index])
        .then(function (data) {
          try {
            if (window.sessionStorage) {
              window.sessionStorage.setItem(storageKey, JSON.stringify(data));
            }
          } catch (e) {
            // Ignore storage quota errors.
          }
          onSuccess(data);
        })
        .catch(function () {
          tryNext(index + 1);
        });
    }

    tryNext(0);
  }

  // 1. Load live data_status.json for the footer "Data updated" timestamp
  if (footerDataEl) {
    var statusUrls = [];
    var sPrimary = footerDataEl.getAttribute('data-status-url');
    var sFallback = footerDataEl.getAttribute('data-status-fallback-url');
    if (sPrimary) statusUrls.push(sPrimary);
    if (sFallback && sFallback !== sPrimary) statusUrls.push(sFallback);
    if (statusUrls.length) {
      fetchWithFallback(statusUrls, 'gs_data_status_v1_' + hourBucket, function (status) {
        var lastDate = formatDateOnly(status.last_updated || status.citations_updated || status.orcid_updated);
        if (!lastDate) return;
        var isZh = footerDataEl.getAttribute('data-lang') === 'zh';
        var parts = [];
        if (status.citations_updated) {
          parts.push((isZh ? '引用数据：' : 'Citations: ') + formatDateOnly(status.citations_updated));
        }
        if (status.orcid_updated) {
          parts.push((isZh ? '审稿记录：' : 'ORCID reviews: ') + formatDateOnly(status.orcid_updated));
        }
        renderFooterDataUpdated(lastDate, parts.join(' · '));
      });
    }
  }

  // 2. Load gs_data.json for per-paper citations (and fallback footer date)
  var gsUrls = [];
  if (primaryUrl) gsUrls.push(primaryUrl);
  if (fallbackUrl && fallbackUrl !== primaryUrl) gsUrls.push(fallbackUrl);
  if (gsUrls.length) {
    fetchWithFallback(gsUrls, 'gs_citations_v2_' + hourBucket, renderCitations);
  }
})();
