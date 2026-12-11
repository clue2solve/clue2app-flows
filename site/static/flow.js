/* Flow page behaviour: the "Use this flow for your app" panel, tabs, copy buttons, replay.
 *
 * The server renders every {{var}} as <span class="v" data-var="name" data-kind="...">example</span>.
 * This script swaps in what the reader types. Rules match site/flowsite/render.py:
 * a typed value wins; a required var left empty shows as a <name> placeholder; otherwise the example.
 * Values never leave the page. localStorage only remembers what was typed (shared across flow
 * pages, so "project" carries over), wrapped in try/catch so private windows just forget.
 * The download is built here, in the browser, from the flow file embedded in the page.
 */
(function () {
  'use strict';

  var STORAGE_KEY = 'c2a.cliFlows.vars.v1';
  var dataEl = document.getElementById('flow-data');
  if (!dataEl) return;
  var flow;
  try {
    flow = JSON.parse(dataEl.textContent);
  } catch (e) {
    return;
  }
  var byName = {};
  flow.vars.forEach(function (v) { byName[v.name] = v; });

  // ------------------------------------------------------------------ storage
  function readStored() {
    try {
      var v = JSON.parse(window.localStorage.getItem(STORAGE_KEY) || '{}');
      return v && typeof v === 'object' ? v : {};
    } catch (e) {
      return {};
    }
  }
  function writeStored(update) {
    try {
      var next = readStored();
      Object.keys(update).forEach(function (k) {
        if (update[k] == null) delete next[k];
        else next[k] = update[k];
      });
      window.localStorage.setItem(STORAGE_KEY, JSON.stringify(next));
    } catch (e) { /* storage unavailable: values just aren't remembered */ }
  }

  // ------------------------------------------------------------------ values
  var values = {};
  flow.vars.forEach(function (v) { values[v.name] = v.example; });
  var stored = readStored();
  flow.vars.forEach(function (v) {
    if (typeof stored[v.name] === 'string') values[v.name] = stored[v.name];
  });

  function effective(v) {
    var typed = values[v.name];
    if (typed != null && typed !== '') return { text: typed, kind: typed === v.example ? 'example' : 'user' };
    if (v.required) return { text: '<' + v.name + '>', kind: 'missing' };
    return { text: v.example, kind: 'example' };
  }

  function shellQuote(s) {
    if (s === '' || /^[A-Za-z0-9_./:@%+=,~-]+$/.test(s)) return s;
    if (/^<[A-Za-z0-9_]+>$/.test(s)) return s; // placeholder, left visible on purpose
    return "'" + s.replace(/'/g, "'\\''") + "'";
  }

  var YAML_PLAIN = /^[A-Za-z0-9_][A-Za-z0-9_./@+-]*$/;
  var YAML_RESERVED = /^(true|false|yes|no|on|off|null|~|[-+]?\d[\d_.eE+-]*)$/i;
  function yamlScalar(s) {
    return YAML_PLAIN.test(s) && !YAML_RESERVED.test(s) ? s : JSON.stringify(s);
  }

  /** The flow file with the reader's values written into its top-level vars: block. */
  function customizeYaml() {
    var lines = flow.yaml.split('\n');
    var start = -1;
    for (var i = 0; i < lines.length; i++) {
      if (/^vars:\s*(#.*)?$/.test(lines[i])) { start = i; break; }
    }
    var set = {};
    flow.vars.forEach(function (v) {
      var e = effective(v);
      set[v.name] = e.kind === 'missing' ? '' : e.text;
    });
    if (start >= 0) {
      for (var j = start + 1; j < lines.length; j++) {
        var line = lines[j];
        if (line.trim() === '' || /^\s+#/.test(line)) continue;
        if (!/^\s/.test(line)) break; // end of the vars block
        var m = line.match(/^(\s+)([A-Za-z0-9_]+):(\s*)(.*)$/);
        if (!m || !Object.prototype.hasOwnProperty.call(set, m[2])) continue;
        var rest = m[4];
        var quoted = rest.match(/^(["'])(?:\\.|(?!\1).)*\1(.*)$/);
        var tail = quoted ? quoted[2] : rest;
        var hash = tail.search(/\s#/);
        var comment = hash >= 0 ? '  ' + tail.slice(hash).replace(/^\s*/, '') : '';
        lines[j] = m[1] + m[2] + ': ' + yamlScalar(set[m[2]]) + comment;
      }
    }
    return [
      '# Customized from ' + window.location.origin + '/flows/' + flow.id,
      '# Your values are the defaults in vars: below. Run it with: showrun play ' + flow.yamlFile + ' --keep',
      '',
    ].join('\n') + lines.join('\n');
  }

  // ------------------------------------------------------------------ render
  function varSpan(name, e) {
    var span = document.createElement('span');
    span.className = 'v';
    span.setAttribute('data-var', name);
    span.setAttribute('data-kind', e.kind);
    span.textContent = e.text;
    if (e.kind === 'missing') span.title = 'Fill in ' + name + ' above';
    else if (e.kind === 'user') span.title = 'Your ' + name;
    return span;
  }

  function renderShowrun(el) {
    var verb = el.getAttribute('data-showrun');
    var sep = flow.vars.length > 2 ? ' \\\n    -v ' : ' -v ';
    var frag = document.createDocumentFragment();
    // play: keep what the flow makes (it's your app); check: clean up afterwards.
    frag.appendChild(document.createTextNode('showrun ' + verb + ' ' + flow.yamlFile + (verb === 'play' ? ' --keep' : '')));
    flow.vars.forEach(function (v) {
      var e = effective(v);
      frag.appendChild(document.createTextNode(sep + v.name + '='));
      frag.appendChild(varSpan(v.name, { kind: e.kind, text: e.kind === 'missing' ? e.text : shellQuote(e.text) }));
    });
    el.textContent = '';
    el.appendChild(frag);
  }

  var missingNote = document.getElementById('missing-note');
  var resetBtn = document.getElementById('reset');
  var yamlEl = document.getElementById('flow-yaml');

  function render() {
    document.querySelectorAll('.v[data-var]').forEach(function (span) {
      if (span.closest('[data-showrun]')) return;
      var v = byName[span.getAttribute('data-var')];
      if (!v) return;
      var e = effective(v);
      span.textContent = e.text;
      span.setAttribute('data-kind', e.kind);
      span.title = e.kind === 'missing' ? 'Fill in ' + v.name + ' above' : e.kind === 'user' ? 'Your ' + v.name : '';
    });
    document.querySelectorAll('[data-showrun]').forEach(renderShowrun);
    if (yamlEl) yamlEl.textContent = customizeYaml();

    var missing = flow.vars.filter(function (v) { return effective(v).kind === 'missing'; }).map(function (v) { return v.name; });
    if (missingNote) missingNote.textContent = missing.length ? 'Fill in ' + missing.join(', ') + ' to complete the commands.' : '';
    flow.vars.forEach(function (v) {
      var input = document.getElementById('var-' + v.name);
      if (!input) return;
      var bad = v.required && !values[v.name];
      input.classList.toggle('input-missing', bad);
      if (bad) input.setAttribute('aria-invalid', 'true');
      else input.removeAttribute('aria-invalid');
    });
    if (resetBtn) resetBtn.disabled = flow.vars.every(function (v) { return values[v.name] === v.example; });
  }

  flow.vars.forEach(function (v) {
    var input = document.getElementById('var-' + v.name);
    if (!input) return;
    input.value = values[v.name];
    input.addEventListener('input', function () {
      values[v.name] = input.value;
      var u = {};
      u[v.name] = input.value;
      writeStored(u);
      render();
    });
  });
  var form = document.getElementById('vars-form');
  if (form) form.addEventListener('submit', function (ev) { ev.preventDefault(); });

  if (resetBtn) {
    resetBtn.addEventListener('click', function () {
      var u = {};
      flow.vars.forEach(function (v) {
        values[v.name] = v.example;
        u[v.name] = null;
        var input = document.getElementById('var-' + v.name);
        if (input) input.value = v.example;
      });
      writeStored(u);
      render();
    });
  }

  // ------------------------------------------------------------------ download
  function download() {
    var blob = new Blob([customizeYaml()], { type: 'application/x-yaml' });
    var url = URL.createObjectURL(blob);
    var a = document.createElement('a');
    a.href = url;
    a.download = flow.yamlFile;
    document.body.appendChild(a);
    a.click();
    a.remove();
    setTimeout(function () { URL.revokeObjectURL(url); }, 1000);
  }
  document.querySelectorAll('#download, [data-download]').forEach(function (b) {
    b.addEventListener('click', download);
  });

  // ------------------------------------------------------------------ copy
  document.querySelectorAll('.copy').forEach(function (btn) {
    btn.addEventListener('click', function () {
      var src = btn.parentNode.querySelector('[data-copy]');
      if (!src) return;
      var text = src.textContent;
      var done = function (label) {
        btn.textContent = label;
        btn.classList.add('copy-active');
        setTimeout(function () { btn.textContent = 'Copy'; btn.classList.remove('copy-active'); }, 1600);
      };
      if (navigator.clipboard && navigator.clipboard.writeText) {
        navigator.clipboard.writeText(text).then(function () { done('Copied'); }, function () { done('Select to copy'); });
      } else {
        done('Select to copy');
      }
    });
  });

  // ------------------------------------------------------------------ replay
  var playerEl = document.getElementById('player');
  var playerStarted = false;
  function startPlayer() {
    if (!playerEl || playerStarted) return;
    playerStarted = true;
    var fallback = document.getElementById('player-fallback');
    function fail() {
      playerEl.hidden = true;
      if (fallback) fallback.hidden = false;
    }
    if (!window.AsciinemaPlayer || typeof window.AsciinemaPlayer.create !== 'function') return fail();
    var d = playerEl.dataset;
    playerEl.textContent = '';
    try {
      var player = window.AsciinemaPlayer.create(d.src, playerEl, {
        cols: Number(d.cols) || 100,
        rows: Number(d.rows) || 30,
        fit: 'width',
        idleTimeLimit: Number(d.idle) || 1.5,
        poster: 'npt:' + (d.poster || '0:3'),
        theme: 'c2a',
        controls: true,
        preload: true,
        terminalFontFamily: "'JetBrains Mono', ui-monospace, 'SF Mono', Menlo, Consolas, monospace",
      });
      if (player && player.addEventListener) player.addEventListener('error', fail);
    } catch (e) {
      fail();
    }
  }

  // ------------------------------------------------------------------ tabs
  var tabs = Array.prototype.slice.call(document.querySelectorAll('[role="tab"]'));
  function select(view, focus) {
    tabs.forEach(function (t) {
      var on = t.getAttribute('data-view') === view;
      t.setAttribute('aria-selected', on ? 'true' : 'false');
      t.tabIndex = on ? 0 : -1;
      var panel = document.getElementById(t.getAttribute('aria-controls'));
      if (panel) panel.hidden = !on;
      if (on && focus) t.focus();
    });
    try {
      var url = new URL(window.location.href);
      if (view === 'commands') url.searchParams.delete('view');
      else url.searchParams.set('view', view);
      window.history.replaceState(null, '', url.pathname + url.search + url.hash);
    } catch (e) { /* old browser: the tab still switches */ }
    if (view === 'replay') startPlayer();
  }
  tabs.forEach(function (t, i) {
    t.addEventListener('click', function (ev) {
      ev.preventDefault();
      select(t.getAttribute('data-view'), false);
    });
    t.addEventListener('keydown', function (ev) {
      var next = null;
      if (ev.key === 'ArrowRight') next = tabs[(i + 1) % tabs.length];
      else if (ev.key === 'ArrowLeft') next = tabs[(i - 1 + tabs.length) % tabs.length];
      else if (ev.key === 'Home') next = tabs[0];
      else if (ev.key === 'End') next = tabs[tabs.length - 1];
      else if (ev.key === ' ' || ev.key === 'Spacebar') {
        ev.preventDefault();
        select(t.getAttribute('data-view'), false);
        return;
      }
      if (next) {
        ev.preventDefault();
        select(next.getAttribute('data-view'), true);
      }
    });
  });
  document.querySelectorAll('[data-view-link]').forEach(function (a) {
    a.addEventListener('click', function (ev) {
      ev.preventDefault();
      select(a.getAttribute('data-view-link'), true);
    });
  });

  render();
  var initial = tabs.filter(function (t) { return t.getAttribute('aria-selected') === 'true'; })[0];
  if (initial && initial.getAttribute('data-view') === 'replay') startPlayer();
})();
