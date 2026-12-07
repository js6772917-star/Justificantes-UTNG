'use strict';
/* Justificantes UTNG - interfaz web (SPA sin dependencias). */

const $ = (s, r = document) => r.querySelector(s);
const $$ = (s, r = document) => [...r.querySelectorAll(s)];
const esc = (s) => String(s ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const ROL = { DIRECTOR: 10, SECRETARIA: 11, TUTOR: 12 };
const CUATRI_TUTORADO = ['En - Abr', 'May - Ago', 'Sep - Dic'];
const ROL_NOMBRE = { 10: 'Director(a)', 11: 'Secretaría', 12: 'Tutor(a)', alumno: 'Alumno' };

let me = null;   // sesión actual
let cat = null;  // catálogos del servidor

// ------------------------------------------------------------------ utilidades
async function api(method, url, body) {
  const opts = { method, headers: {} };
  if (body !== undefined) { opts.headers['Content-Type'] = 'application/json'; opts.body = JSON.stringify(body); }
  const r = await fetch(url, opts);
  let data = null;
  try { data = await r.json(); } catch { /* sin cuerpo */ }
  if (!r.ok) {
    if (r.status === 401 && me && !url.includes('login')) { me = null; location.hash = '#/login'; }
    throw new Error((data && data.error) || `Error ${r.status}`);
  }
  return data;
}
function toast(msg, kind = '') {
  const t = document.createElement('div');
  t.className = 'toast ' + kind;
  t.textContent = msg;
  $('#toasts').append(t);
  setTimeout(() => t.remove(), kind === 'err' ? 6000 : 3200);
}
const fail = (e) => toast(e.message, 'err');
const fmtFecha = (s) => (s && /^\d{4}-\d{2}-\d{2}/.test(s) ? s.slice(8, 10) + '/' + s.slice(5, 7) + '/' + s.slice(0, 4) : s || '');
const nombreCompleto = (o, p = '') => [o[p + 'nombre'] ?? o.alumnoNombre, o[p + 'apellidoPat'], o[p + 'apellidoMat']].filter(Boolean).join(' ');
const dias = (s) => String(s || '').split(',').filter(Boolean).join(', ');
const badge = (e) => `<span class="badge ${esc(e)}">${esc(e)}</span>`;
const opts = (list, sel) => list.map((o) => {
  const [v, l] = Array.isArray(o) ? o : [o, o];
  return `<option value="${esc(v)}"${String(v) === String(sel) ? ' selected' : ''}>${esc(l)}</option>`;
}).join('');
const homeFor = () => (!me ? '#/login' : me.rol === 'alumno' ? '#/justificantes' : me.rol === ROL.SECRETARIA ? '#/solicitudes' : '#/modulos');

// ------------------------------------------------------------------ estructura general
const NAV = {
  10: [['modulos', 'Módulos'], ['solicitudes', 'Solicitudes'], ['justificantes', 'Justificantes'], ['alumnos', 'Alumnos'], ['empleados', 'Empleados'], ['tutorados', 'Tutorados'], ['tipos', 'Tipos de empleado'], ['/reporte', 'Reporte']],
  11: [['solicitudes', 'Solicitudes'], ['/reporte', 'Reporte']],
  12: [['modulos', 'Módulos'], ['justificantes', 'Justificantes'], ['alumnos', 'Alumnos'], ['tutorados', 'Mis grupos'], ['/reporte', 'Reporte']],
  alumno: [['justificantes', 'Mis justificantes']],
};
function shell(html, current) {
  // Las rutas que empiezan con "/" son páginas generadas en el servidor con Jinja2 (por ejemplo /reporte).
  const links = (NAV[me.rol] || []).map(([r, l]) => `<a href="${r.startsWith('/') ? r : '#/' + r}"${current === r ? ' aria-current="page"' : ''}>${l}</a>`).join('');
  $('#app').innerHTML = `
    <header class="topbar"><div class="in">
      <img src="img/logo.jpeg" alt="UTNG">
      <span class="title">Justificantes</span>
      <nav aria-label="Principal">${links}</nav>
      <div class="user"><span>${esc(me.nombre)} · ${esc(ROL_NOMBRE[me.rol])}</span><button id="logout">Cerrar sesión</button></div>
    </div></header>
    <main>${html}</main>`;
  $('#logout').onclick = async () => { try { await api('POST', '/api/logout', {}); } catch { /* ignorar */ } me = null; location.hash = '#/login'; };
}

// ------------------------------------------------------------------ login
function viewLogin() {
  if (me) { location.hash = homeFor(); return; }
  $('#app').innerHTML = `
  <div class="login-shell">
    <section class="login-art"><h1>Sistema de justificantes</h1><p>Solicita, revisa y da seguimiento a los justificantes de los alumnos de la Universidad Tecnológica del Norte de Guanajuato.</p></section>
    <section class="login-form"><div class="login-card card">
      <img src="img/logo.jpeg" alt="Universidad Tecnológica del Norte de Guanajuato">
      <h1>Iniciar sesión</h1>
      <div class="tabs" role="tablist">
        <button role="tab" id="tab-staff" aria-selected="true">Personal</button>
        <button role="tab" id="tab-alu" aria-selected="false">Soy alumno</button>
      </div>
      <form id="f-staff">
        <div class="field"><label for="usuario">Usuario</label><input id="usuario" type="text" autocomplete="username" autocapitalize="none" required></div>
        <div class="field"><label for="contrasena">Contraseña</label><input id="contrasena" type="password" autocomplete="current-password" required></div>
        <button class="btn primary" style="width:100%">Iniciar sesión</button>
      </form>
      <form id="f-alu" hidden>
        <div class="field"><label for="noControl">Número de control</label><input id="noControl" type="text" inputmode="numeric" autocomplete="off" required></div>
        <button class="btn primary" style="width:100%">Entrar como alumno</button>
      </form>
    </div></section>
  </div>`;
  const tabs = { staff: [$('#tab-staff'), $('#f-staff')], alu: [$('#tab-alu'), $('#f-alu')] };
  for (const [k, [tab]] of Object.entries(tabs)) {
    tab.onclick = () => {
      for (const [k2, [t2, f2]] of Object.entries(tabs)) { t2.setAttribute('aria-selected', String(k2 === k)); f2.hidden = k2 !== k; }
      $(k === 'staff' ? '#usuario' : '#noControl').focus();
    };
  }
  const enter = async (fn) => { try { me = await fn(); await loadCat(); location.hash = homeFor(); } catch (e) { fail(e); } };
  $('#f-staff').onsubmit = (ev) => { ev.preventDefault(); enter(() => api('POST', '/api/login', { usuario: $('#usuario').value, contrasena: $('#contrasena').value })); };
  $('#f-alu').onsubmit = (ev) => { ev.preventDefault(); enter(() => api('POST', '/api/login-alumno', { noControl: $('#noControl').value })); };
  $('#usuario').focus();
}

// ------------------------------------------------------------------ módulos
function viewModulos() {
  const all = [
    ['solicitudes', '📋', 'Justificantes solicitados', 'Revisa, valida o rechaza solicitudes.', [10]],
    ['justificantes', '📝', 'Generar justificante', 'Registra y consulta justificantes.', [10, 12]],
    ['alumnos', '🎓', 'Alumnos', 'Alta, cambios y consulta de alumnos.', [10, 12]],
    ['empleados', '👤', 'Empleados', 'Administra cuentas del personal.', [10]],
    ['tutorados', '👥', 'Tutorados', 'Grupos asignados a cada tutor.', [10, 12]],
    ['tipos', '🏷️', 'Tipos de empleado', 'Áreas y cargos.', [10]],
  ].filter((m) => m[4].includes(me.rol));
  shell(`<div class="page-head"><div><h1>Módulos</h1><p>Bienvenido(a), ${esc(me.nombre)}.</p></div></div>
    <div class="modules">${all.map(([r, i, t, d]) => `<a class="module" href="#/${r}"><div class="ico" aria-hidden="true">${i}</div><h3>${t}</h3><p>${d}</p></a>`).join('')}</div>`, 'modulos');
}

// ------------------------------------------------------------------ CRUD genérico
// cfg: titulo, sub, nav, list(), fields[], columns[], keyOf(row), keyFields[], create(body), update(row, body), remove(row), canEdit
async function viewCrud(cfg) {
  const rows = await cfg.list();
  let selected = null;
  const editable = cfg.canEdit !== false;
  const fieldHtml = (f) => {
    const id = 'f_' + f.name;
    let control;
    if (f.type === 'select') control = `<select id="${id}">${f.placeholder ? `<option value="">${esc(f.placeholder)}</option>` : ''}${opts(f.options, '')}</select>`;
    else control = `<input id="${id}" type="${f.type || 'text'}" ${f.inputmode ? `inputmode="${f.inputmode}"` : ''} autocomplete="off" ${f.type === 'password' ? 'autocomplete="new-password"' : ''}>`;
    return `<div class="field"><label for="${id}">${esc(f.label)}</label>${control}${f.hint ? `<span class="hint">${esc(f.hint)}</span>` : ''}</div>`;
  };
  const tableHtml = (list) => list.length
    ? `<div class="table-wrap"><table><thead><tr>${cfg.columns.map((c) => `<th>${esc(c.label)}</th>`).join('')}</tr></thead><tbody>${list.map((r, i) =>
      `<tr class="clickable" data-i="${i}" tabindex="0">${cfg.columns.map((c) => `<td>${c.html ? c.html(r) : esc(r[c.name])}</td>`).join('')}</tr>`).join('')}</tbody></table></div>`
    : '<div class="empty">Sin registros.</div>';

  shell(`<div class="page-head"><div><h1>${esc(cfg.titulo)}</h1><p>${esc(cfg.sub)}</p></div></div>
    <div class="${editable ? 'grid-2' : ''}">
      ${editable ? `<form class="card" id="crud-form" novalidate>
        <h2 id="form-title" style="margin-bottom:14px">Nuevo registro</h2>
        ${cfg.fields.map(fieldHtml).join('')}
        <div class="btns">
          <button class="btn primary" type="submit" id="b-add">Registrar</button>
          <button class="btn" type="button" id="b-upd" disabled>Actualizar</button>
          <button class="btn danger" type="button" id="b-del" disabled>Eliminar</button>
          <button class="btn" type="button" id="b-clr">Limpiar</button>
        </div>
      </form>` : ''}
      <section class="card">
        <div class="toolbar"><input type="search" id="q" placeholder="Buscar…" aria-label="Buscar"><span class="hint" id="count"></span></div>
        <div id="tbl"></div>
      </section>
    </div>`, cfg.nav);

  let shown = rows;
  const drawTable = () => {
    const q = $('#q').value.trim().toLowerCase();
    shown = q ? rows.filter((r) => JSON.stringify(Object.values(r)).toLowerCase().includes(q)) : rows;
    $('#tbl').innerHTML = tableHtml(shown);
    $('#count').textContent = `${shown.length} registro(s)`;
    if (editable) $$('#tbl tbody tr').forEach((tr) => {
      const pick = () => select(shown[Number(tr.dataset.i)]);
      tr.onclick = pick;
      tr.onkeydown = (e) => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); pick(); } };
      if (selected && cfg.keyOf(shown[Number(tr.dataset.i)]) === cfg.keyOf(selected)) tr.classList.add('sel');
    });
  };
  const readForm = () => Object.fromEntries(cfg.fields.map((f) => [f.name, $('#f_' + f.name).value]));
  const setForm = (row) => {
    for (const f of cfg.fields) {
      const el = $('#f_' + f.name);
      el.value = row ? (f.type === 'password' ? '' : row[f.name] ?? '') : '';
      el.readOnly = !!(row && cfg.keyFields.includes(f.name));
      if (el.tagName === 'SELECT') el.disabled = !!(row && cfg.keyFields.includes(f.name));
      if (f.type === 'password') el.placeholder = row ? 'Dejar vacío para no cambiarla' : '';
    }
    $('#form-title').textContent = row ? 'Editar registro' : 'Nuevo registro';
    $('#b-add').disabled = !!row; $('#b-upd').disabled = !row; $('#b-del').disabled = !row;
  };
  const select = (row) => { selected = row; setForm(row); drawTable(); };
  const reload = async () => { rows.splice(0, rows.length, ...(await cfg.list())); drawTable(); };

  $('#q').oninput = drawTable;
  drawTable();
  if (!editable) return;
  setForm(null);
  const run = async (fn, okMsg, clear = true) => {
    try { await fn(); toast(okMsg, 'ok'); await reload(); if (clear) { selected = null; setForm(null); drawTable(); } } catch (e) { fail(e); }
  };
  $('#crud-form').onsubmit = (e) => { e.preventDefault(); run(() => cfg.create(readForm()), 'Registro agregado con éxito.'); };
  $('#b-upd').onclick = () => run(() => cfg.update(selected, readForm()), 'Registro actualizado con éxito.');
  $('#b-del').onclick = () => { if (confirm('¿Seguro que desea eliminar el registro?')) run(() => cfg.remove(selected), 'Registro eliminado.'); };
  $('#b-clr').onclick = () => select(null);
}

const viewAlumnos = () => viewCrud({
  nav: 'alumnos', titulo: 'Alumnos', sub: 'Alta, cambios y consulta de alumnos.',
  list: () => api('GET', '/api/alumnos'),
  keyOf: (r) => r.noControl, keyFields: ['noControl'],
  fields: [
    { name: 'noControl', label: 'Número de control', inputmode: 'numeric' },
    { name: 'nombre', label: 'Nombres' }, { name: 'apellidoPat', label: 'Apellido paterno' }, { name: 'apellidoMat', label: 'Apellido materno' },
    { name: 'telefono', label: 'Teléfono', inputmode: 'tel' },
  ],
  columns: [{ name: 'noControl', label: 'No. control' }, { name: 'nombre', label: 'Nombres' }, { name: 'apellidoPat', label: 'Apellido P.' }, { name: 'apellidoMat', label: 'Apellido M.' }, { name: 'telefono', label: 'Teléfono' }],
  create: (b) => api('POST', '/api/alumnos', b),
  update: (r, b) => api('PUT', '/api/alumnos/' + encodeURIComponent(r.noControl), b),
  remove: (r) => api('DELETE', '/api/alumnos/' + encodeURIComponent(r.noControl)),
});

async function viewTipos() {
  return viewCrud({
    nav: 'tipos', titulo: 'Tipos de empleado', sub: 'Áreas y cargos. Las claves 10, 11 y 12 definen los permisos (Director, Secretaría, Tutor).',
    list: () => api('GET', '/api/tipos'),
    keyOf: (r) => r.idTipoEmpleado, keyFields: ['idTipoEmpleado'],
    fields: [{ name: 'idTipoEmpleado', label: 'Clave', type: 'number' }, { name: 'area', label: 'Área' }, { name: 'cargo', label: 'Cargo' }],
    columns: [{ name: 'idTipoEmpleado', label: 'Clave' }, { name: 'area', label: 'Área' }, { name: 'cargo', label: 'Cargo' }],
    create: (b) => api('POST', '/api/tipos', b),
    update: (r, b) => api('PUT', '/api/tipos/' + r.idTipoEmpleado, b),
    remove: (r) => api('DELETE', '/api/tipos/' + r.idTipoEmpleado),
  });
}

async function viewEmpleados() {
  const tipos = await api('GET', '/api/tipos');
  const tipoNombre = Object.fromEntries(tipos.map((t) => [t.idTipoEmpleado, t.cargo]));
  return viewCrud({
    nav: 'empleados', titulo: 'Empleados', sub: 'Cuentas del personal. Las contraseñas se guardan cifradas.',
    list: () => api('GET', '/api/empleados'),
    keyOf: (r) => r.idEmpleado, keyFields: [],
    fields: [
      { name: 'nombre', label: 'Nombre' }, { name: 'apellidoPat', label: 'Apellido paterno' }, { name: 'apellidoMat', label: 'Apellido materno' },
      { name: 'extensionTel', label: 'Extensión de teléfono', type: 'number' },
      { name: 'nombreUsuario', label: 'Nombre de usuario' },
      { name: 'contrasena', label: 'Contraseña', type: 'password', hint: 'Mínimo 6 caracteres.' },
      { name: 'idTipoEmpleado', label: 'Tipo de empleado', type: 'select', placeholder: '-- Seleccione --', options: tipos.map((t) => [t.idTipoEmpleado, `${t.cargo} (${t.idTipoEmpleado})`]) },
    ],
    columns: [
      { name: 'idEmpleado', label: 'ID' }, { name: 'nombre', label: 'Nombre' }, { name: 'apellidoPat', label: 'Apellido P.' }, { name: 'apellidoMat', label: 'Apellido M.' },
      { name: 'extensionTel', label: 'Ext.' }, { name: 'nombreUsuario', label: 'Usuario' },
      { label: 'Tipo', html: (r) => esc(tipoNombre[r.idTipoEmpleado] || r.idTipoEmpleado) }, { name: 'fechaRegistro', label: 'Registro' }, { name: 'fechaUltimoAcc', label: 'Último acceso' },
    ],
    create: (b) => api('POST', '/api/empleados', b),
    update: (r, b) => api('PUT', '/api/empleados/' + r.idEmpleado, b),
    remove: (r) => api('DELETE', '/api/empleados/' + r.idEmpleado),
  });
}

async function viewTutorados() {
  const isDir = me.rol === ROL.DIRECTOR;
  const tutores = isDir ? await api('GET', '/api/tutores') : [];
  return viewCrud({
    nav: 'tutorados', titulo: isDir ? 'Tutorados' : 'Mis grupos', sub: 'Grupos y cuatrimestre asignados a cada tutor.',
    canEdit: isDir,
    list: () => api('GET', '/api/tutorados'),
    keyOf: (r) => r.idEmpleado + '|' + r.grupo, keyFields: ['idEmpleado'],
    fields: [
      { name: 'idEmpleado', label: 'Tutor', type: 'select', placeholder: '-- Seleccione --', options: tutores.map((t) => [t.idEmpleado, `${t.idEmpleado} · ${nombreCompleto(t)}`]) },
      { name: 'grupo', label: 'Grupo', hint: 'Ej. A, B, 3C' },
      { name: 'cuatrimestre', label: 'Cuatrimestre', type: 'select', placeholder: '-- Seleccione --', options: CUATRI_TUTORADO },
    ],
    columns: [{ name: 'idEmpleado', label: 'ID tutor' }, { label: 'Tutor', html: (r) => esc(`${r.tutorNombre} ${r.tutorApellidoPat}`) }, { name: 'grupo', label: 'Grupo' }, { name: 'cuatrimestre', label: 'Cuatrimestre' }],
    create: (b) => api('POST', '/api/tutorados', b),
    update: (r, b) => api('PUT', `/api/tutorados/${r.idEmpleado}/${encodeURIComponent(r.grupo)}`, { ...b, idEmpleado: r.idEmpleado }),
    remove: (r) => api('DELETE', `/api/tutorados/${r.idEmpleado}/${encodeURIComponent(r.grupo)}`),
  });
}

// ------------------------------------------------------------------ solicitudes (secretaría / director)
async function viewSolicitudes() {
  const all = await api('GET', '/api/justificantes');
  shell(`<div class="page-head"><div><h1>Justificantes solicitados</h1><p>Selecciona una solicitud para revisarla.</p></div></div>
    <section class="card">
      <div class="toolbar">
        <input type="search" id="q" placeholder="Buscar por alumno o número de control…" aria-label="Buscar">
        <select id="est" aria-label="Filtrar por estatus"><option value="">Todos los estatus</option>${opts(cat.estatus, '')}</select>
        <span class="hint" id="count"></span>
      </div>
      <div id="tbl"></div>
    </section>`, 'solicitudes');
  const draw = () => {
    const q = $('#q').value.trim().toLowerCase(), est = $('#est').value;
    const list = all.filter((j) => (!est || j.estatusJustificante === est) &&
      (!q || `${j.noControl} ${nombreCompleto({ nombre: j.alumnoNombre, apellidoPat: j.alumnoApellidoPat, apellidoMat: j.alumnoApellidoMat })}`.toLowerCase().includes(q)));
    $('#count').textContent = `${list.length} solicitud(es)`;
    $('#tbl').innerHTML = list.length ? `<div class="table-wrap"><table>
      <thead><tr><th></th><th>ID</th><th>Fecha</th><th>Alumno</th><th>Teléfono</th><th>Cuatrimestre</th><th>Estatus</th><th>Tutor</th><th>Días</th><th>Motivo</th><th title="Anteriores">Ant.</th><th title="Actual">Act.</th><th title="Restantes">Rest.</th></tr></thead>
      <tbody>${list.map((j) => `<tr>
        <td><a class="btn small" href="#/justificante/${j.idJustificante}">Ver detalles</a></td><td>${j.idJustificante}</td><td>${fmtFecha(j.fechaSolicitud)}</td>
        <td>${esc(nombreCompleto({ nombre: j.alumnoNombre, apellidoPat: j.alumnoApellidoPat, apellidoMat: j.alumnoApellidoMat }))}<br><span class="hint">${esc(j.noControl)}</span></td>
        <td>${esc(j.alumnoTelefono)}</td><td>${esc(j.cuatrimestre)}</td><td>${badge(j.estatusJustificante)}</td>
        <td>${esc(j.tutorNombre + ' ' + j.tutorApellidoPat)}</td><td>${esc(dias(j.diaJustificados))}</td><td>${esc(j.motivo)}</td>
        <td>${j.justAnt}</td><td>${j.justAct}</td><td>${j.justRest}</td></tr>`).join('')}</tbody></table></div>`
      : '<div class="empty">No hay solicitudes con esos criterios.</div>';
  };
  $('#q').oninput = draw; $('#est').onchange = draw; draw();
}

// ------------------------------------------------------------------ detalle de un justificante
async function viewDetalle(id) {
  const j = await api('GET', '/api/justificantes/' + id);
  const revisa = me.rol === ROL.DIRECTOR || me.rol === ROL.SECRETARIA;
  const puedeCorregir = me.rol === ROL.TUTOR && ['Error', 'Revisando'].includes(j.estatusJustificante);
  const volver = me.rol === ROL.TUTOR || me.rol === 'alumno' ? '#/justificantes' : '#/solicitudes';
  shell(`<div class="page-head"><div><h1>Justificante #${j.idJustificante}</h1><p>${badge(j.estatusJustificante)}</p></div>
      <div class="btns"><a class="btn" href="${volver}">← Regresar</a><button class="btn" id="print">Imprimir</button>${puedeCorregir ? `<a class="btn primary" href="#/justificantes/${j.idJustificante}">Corregir</a>` : ''}</div></div>
    ${j.estatusJustificante === 'Error' && j.observaciones ? `<div class="notice err"><b>Correcciones solicitadas:</b> ${esc(j.observaciones)}</div>` : ''}
    <div class="${revisa ? 'grid-2' : ''}" style="grid-template-columns:${revisa ? '1fr minmax(300px,380px)' : '1fr'}">
      <section class="card"><h2 style="margin-bottom:14px">Datos de la solicitud</h2>
        <dl class="dl">
          <dt>Alumno</dt><dd>${esc(nombreCompleto({ nombre: j.alumnoNombre, apellidoPat: j.alumnoApellidoPat, apellidoMat: j.alumnoApellidoMat }))}</dd>
          <dt>No. de control</dt><dd>${esc(j.noControl)}</dd>
          <dt>Teléfono</dt><dd>${esc(j.alumnoTelefono) || '—'}</dd>
          <dt>Tutor</dt><dd>${esc(j.tutorNombre + ' ' + j.tutorApellidoPat)} (ID ${j.idEmpleado})</dd>
          <dt>Fecha de solicitud</dt><dd>${fmtFecha(j.fechaSolicitud)}</dd>
          <dt>Cuatrimestre</dt><dd>${esc(j.cuatrimestre)}</dd>
          <dt>Motivo</dt><dd>${esc(j.motivo)}</dd>
          <dt>Días justificados</dt><dd>${esc(dias(j.diaJustificados))}</dd>
          <dt>Justificantes</dt><dd>Anteriores: <b>${j.justAnt}</b> · Actual: <b>${j.justAct}</b> · Restantes: <b>${j.justRest}</b></dd>
          <dt>Observaciones</dt><dd>${esc(j.observaciones) || '—'}</dd>
        </dl></section>
      ${revisa ? `<section class="card"><h2 style="margin-bottom:14px">Revisión</h2>
        <div class="field"><label for="est">Estatus</label><select id="est">${opts(cat.estatus, j.estatusJustificante)}</select></div>
        <div class="field"><label for="obs">Observaciones</label><textarea id="obs" maxlength="1000">${esc(j.observaciones)}</textarea>
          <span class="hint">Obligatorias si lo marcas con error: el tutor las verá para corregir.</span></div>
        <div class="btns"><button class="btn primary" id="save">Actualizar estatus</button><button class="btn danger" id="err">Marcar con error</button></div></section>` : ''}
    </div>`, 'solicitudes');
  $('#print').onclick = () => window.print();
  if (revisa) {
    const send = async (estatus) => {
      try { await api('PUT', `/api/justificantes/${j.idJustificante}/estatus`, { estatusJustificante: estatus, observaciones: $('#obs').value }); toast(estatus === 'Error' ? 'Justificante marcado con error.' : 'Justificante actualizado correctamente.', 'ok'); location.hash = '#/solicitudes'; }
      catch (e) { fail(e); }
    };
    $('#save').onclick = () => send($('#est').value);
    $('#err').onclick = () => send('Error');
  }
}

// ------------------------------------------------------------------ formulario de justificantes (tutor / director / alumno)
async function viewJustificantes(preloadId) {
  const esAlumno = me.rol === 'alumno', esDir = me.rol === ROL.DIRECTOR, esTutor = me.rol === ROL.TUTOR;
  const [rows, tutores, alumnos] = await Promise.all([
    api('GET', '/api/justificantes'),
    api('GET', '/api/tutores'),
    esAlumno ? Promise.resolve([]) : api('GET', '/api/alumnos'),
  ]);
  let cur = null;
  shell(`<div class="page-head"><div><h1>${esAlumno ? 'Mis justificantes' : 'Generar justificante'}</h1>
      <p>Cada alumno puede tener hasta ${cat.maxJustificantes} justificantes por cuatrimestre.</p></div></div>
    <div class="grid-2">
      <form class="card" id="jf" novalidate>
        <h2 id="jf-title" style="margin-bottom:14px">Nuevo justificante</h2>
        <div id="jf-note"></div>
        <div class="row">
          <div class="field"><label for="j_id">ID</label><input id="j_id" type="text" readonly value="Nuevo"></div>
          <div class="field"><label for="j_fecha">Fecha de solicitud</label><input id="j_fecha" type="text" readonly></div>
        </div>
        <div class="field"><label for="j_nc">Número de control</label>
          <input id="j_nc" type="text" inputmode="numeric" autocomplete="off" list="dl-alumnos" ${esAlumno ? `readonly value="${esc(me.noControl)}"` : ''}>
          <datalist id="dl-alumnos">${alumnos.map((a) => `<option value="${esc(a.noControl)}">${esc(nombreCompleto(a))}</option>`).join('')}</datalist>
          <span class="hint" id="j_alu"></span></div>
        <div class="field"><label for="j_emp">Tutor</label>
          <select id="j_emp" ${esTutor ? 'disabled' : ''}>${esTutor ? '' : '<option value="">-- Seleccione --</option>'}${opts(tutores.map((t) => [t.idEmpleado, `${t.idEmpleado} · ${nombreCompleto(t)}`]), esTutor ? me.idEmpleado : '')}</select></div>
        <div class="row">
          <div class="field"><label for="j_cu">Cuatrimestre</label><select id="j_cu"><option value="">-- Seleccione --</option>${opts(cat.cuatrimestres, '')}</select></div>
          <div class="field"><label for="j_mo">Motivo</label><select id="j_mo">${opts(cat.motivos, '')}</select></div>
        </div>
        <div class="field"><span class="legend" id="lg-dias">Días justificados</span>
          <div class="checks" role="group" aria-labelledby="lg-dias">${cat.dias.map((d) => `<label><input type="checkbox" name="dia" value="${d}"> ${d === 'Miercoles' ? 'Miércoles' : d}</label>`).join('')}</div></div>
        <div class="counters" id="counters" aria-live="polite">
          <div class="counter"><b id="c_ant">0</b><span>Anteriores</span></div>
          <div class="counter"><b id="c_act">0</b><span>Actual</span></div>
          <div class="counter" id="c_rest_box"><b id="c_rest">${cat.maxJustificantes}</b><span>Restantes</span></div>
        </div>
        ${esDir ? `<div class="field"><label for="j_es">Estatus</label><select id="j_es">${opts(cat.estatus, 'Revisando')}</select></div>` : ''}
        <div class="field"><label for="j_ob">Observaciones</label><textarea id="j_ob" maxlength="1000"></textarea></div>
        <div class="btns">
          <button class="btn primary" type="submit" id="b-add">Registrar</button>
          ${esAlumno ? '' : '<button class="btn" type="button" id="b-upd" disabled>Actualizar</button><button class="btn danger" type="button" id="b-del" disabled>Eliminar</button>'}
          <button class="btn" type="button" id="b-clr">Limpiar</button>
        </div>
      </form>
      <section class="card">
        <div class="toolbar">
          <input type="search" id="q" placeholder="Buscar por alumno o número de control…" aria-label="Buscar">
          <select id="fest" aria-label="Filtrar por estatus"><option value="">Todos los estatus</option>${opts(cat.estatus, '')}</select>
          <span class="hint" id="count"></span>
        </div>
        <div id="tbl"></div>
      </section>
    </div>`, 'justificantes');

  const val = (id) => $(id).value.trim();
  const getDias = () => $$('input[name=dia]:checked').map((c) => c.value);
  const readForm = () => ({
    noControl: val('#j_nc'), idEmpleado: esTutor ? me.idEmpleado : val('#j_emp'), cuatrimestre: val('#j_cu'), motivo: val('#j_mo'),
    diaJustificados: getDias(), observaciones: $('#j_ob').value, ...(esDir ? { estatusJustificante: val('#j_es') } : {}),
  });
  const puedeModificar = (j) => esDir || (esTutor && ['Error', 'Revisando'].includes(j.estatusJustificante));

  const setCounters = (ant, act, rest) => {
    $('#c_ant').textContent = ant; $('#c_act').textContent = act; $('#c_rest').textContent = rest;
    $('#c_rest_box').classList.toggle('low', rest <= 0);
  };
  const refreshCounters = async () => {
    if (cur) { setCounters(cur.justAnt, cur.justAct, cur.justRest); return; }
    const nc = val('#j_nc'), cu = val('#j_cu');
    if (!nc || !cu) { setCounters(0, 0, cat.maxJustificantes); $('#b-add').disabled = false; return; }
    try {
      const c = await api('GET', `/api/justificantes-cuenta?noControl=${encodeURIComponent(nc)}&cuatrimestre=${encodeURIComponent(cu)}`);
      setCounters(c.justAnt, 0, c.justRest);
      $('#b-add').disabled = c.restantes <= 0;
      $('#jf-note').innerHTML = c.restantes <= 0 ? '<div class="notice err">No quedan justificantes disponibles para este alumno en este cuatrimestre.</div>' : '';
    } catch { /* ignorar */ }
  };
  const showAlumno = () => {
    const a = alumnos.find((x) => x.noControl === val('#j_nc'));
    $('#j_alu').textContent = a ? nombreCompleto(a) : (esAlumno ? me.nombre : '');
  };

  const setForm = (j) => {
    cur = j;
    $('#jf-title').textContent = j ? `Justificante #${j.idJustificante}` : 'Nuevo justificante';
    $('#j_id').value = j ? j.idJustificante : 'Nuevo';
    $('#j_fecha').value = j ? fmtFecha(j.fechaSolicitud) : '';
    if (!esAlumno) $('#j_nc').value = j ? j.noControl : '';
    if (!esTutor) $('#j_emp').value = j ? j.idEmpleado : '';
    $('#j_cu').value = j ? j.cuatrimestre : '';
    $('#j_mo').value = j ? j.motivo : cat.motivos[0];
    $$('input[name=dia]').forEach((c) => { c.checked = !!j && String(j.diaJustificados).split(',').includes(c.value); });
    $('#j_ob').value = j ? j.observaciones : '';
    if (esDir) $('#j_es').value = j ? j.estatusJustificante : 'Revisando';
    $('#jf-note').innerHTML = j && j.estatusJustificante === 'Error'
      ? `<div class="notice err"><b>La secretaría pidió correcciones:</b> ${esc(j.observaciones) || 'sin detalle'}. Al guardar, el justificante vuelve a revisión.</div>`
      : j ? `<div class="notice">Estatus actual: ${esc(j.estatusJustificante)}.</div>` : '';
    $('#b-add').disabled = !!j;
    if (!esAlumno) {
      const editable = !!j && puedeModificar(j);
      $('#b-upd').disabled = !editable; $('#b-del').disabled = !editable;
      if (j && !editable) $('#jf-note').innerHTML += '<div class="notice">Este justificante ya fue resuelto; solo puede consultarse.</div>';
    }
    showAlumno();
    refreshCounters();
    drawTable();
  };

  const drawTable = () => {
    const q = $('#q').value.trim().toLowerCase(), est = $('#fest').value;
    const list = rows.filter((j) => (!est || j.estatusJustificante === est) &&
      (!q || `${j.noControl} ${j.alumnoNombre} ${j.alumnoApellidoPat} ${j.alumnoApellidoMat}`.toLowerCase().includes(q)));
    $('#count').textContent = `${list.length} registro(s)`;
    $('#tbl').innerHTML = list.length ? `<div class="table-wrap"><table>
      <thead><tr><th>ID</th><th>Fecha</th><th>Alumno</th><th>Cuatrimestre</th><th>Motivo</th><th>Días</th><th>Estatus</th><th></th></tr></thead>
      <tbody>${list.map((j) => `<tr class="clickable${cur && cur.idJustificante === j.idJustificante ? ' sel' : ''}" data-id="${j.idJustificante}" tabindex="0">
        <td>${j.idJustificante}</td><td>${fmtFecha(j.fechaSolicitud)}</td><td>${esc(j.noControl)}<br><span class="hint">${esc(nombreCompleto({ nombre: j.alumnoNombre, apellidoPat: j.alumnoApellidoPat, apellidoMat: j.alumnoApellidoMat }))}</span></td>
        <td>${esc(j.cuatrimestre)}</td><td>${esc(j.motivo)}</td><td>${esc(dias(j.diaJustificados))}</td><td>${badge(j.estatusJustificante)}</td>
        <td><a class="btn small" href="#/justificante/${j.idJustificante}">Detalles</a></td></tr>`).join('')}</tbody></table></div>`
      : '<div class="empty">Sin justificantes.</div>';
    $$('#tbl tbody tr').forEach((tr) => {
      const pick = () => setForm(rows.find((r) => r.idJustificante === Number(tr.dataset.id)));
      tr.onclick = (e) => { if (!e.target.closest('a')) pick(); };
      tr.onkeydown = (e) => { if ((e.key === 'Enter' || e.key === ' ') && !e.target.closest('a')) { e.preventDefault(); pick(); } };
    });
  };
  const reload = async () => { rows.splice(0, rows.length, ...(await api('GET', '/api/justificantes'))); };
  const run = async (fn, msg) => {
    try { const r = await fn(); toast(msg, 'ok'); await reload(); return r; } catch (e) { fail(e); return null; }
  };

  $('#q').oninput = drawTable; $('#fest').onchange = drawTable;
  $('#j_nc').oninput = () => { showAlumno(); if (!cur) refreshCounters(); };
  $('#j_cu').onchange = () => { if (!cur) refreshCounters(); };
  $('#b-clr').onclick = () => setForm(null);
  $('#jf').onsubmit = async (e) => {
    e.preventDefault();
    const r = await run(() => api('POST', '/api/justificantes', readForm()), 'Registro agregado con éxito.');
    if (r) setForm(r);
  };
  if (!esAlumno) {
    $('#b-upd').onclick = async () => {
      const r = await run(() => api('PUT', '/api/justificantes/' + cur.idJustificante, readForm()), 'Registro actualizado con éxito.');
      if (r) setForm(rows.find((x) => x.idJustificante === r.idJustificante) || null);
    };
    $('#b-del').onclick = async () => {
      if (!confirm('¿Seguro que desea eliminar el registro?')) return;
      const r = await run(() => api('DELETE', '/api/justificantes/' + cur.idJustificante), 'Registro eliminado.');
      if (r) setForm(null);
    };
  }
  setForm(null);
  if (esAlumno) showAlumno();
  if (preloadId) {
    const j = rows.find((x) => x.idJustificante === Number(preloadId));
    if (j) setForm(j); else toast('No se encontró ese justificante.', 'err');
  }
}

// ------------------------------------------------------------------ enrutador
async function loadCat() { cat = await api('GET', '/api/catalogos'); }

const ROUTES = [
  [/^#\/login$/, () => viewLogin(), null],
  [/^#\/modulos$/, () => viewModulos(), [10, 12]],
  [/^#\/solicitudes$/, () => viewSolicitudes(), [10, 11]],
  [/^#\/justificante\/(\d+)$/, (id) => viewDetalle(id), [10, 11, 12, 'alumno']],
  [/^#\/justificantes(?:\/(\d+))?$/, (id) => viewJustificantes(id), [10, 12, 'alumno']],
  [/^#\/alumnos$/, () => viewAlumnos(), [10, 12]],
  [/^#\/empleados$/, () => viewEmpleados(), [10]],
  [/^#\/tipos$/, () => viewTipos(), [10]],
  [/^#\/tutorados$/, () => viewTutorados(), [10, 12]],
];

async function render() {
  const hash = location.hash || '#/login';
  if (hash !== '#/login' && !me) { location.hash = '#/login'; return; }
  for (const [re, fn, roles] of ROUTES) {
    const m = re.exec(hash);
    if (!m) continue;
    if (roles && !roles.includes(me.rol)) { location.hash = homeFor(); return; }
    try { await fn(...m.slice(1)); window.scrollTo(0, 0); }
    catch (e) {
      if (!me) return;
      shell(`<div class="notice err">${esc(e.message)}</div><a class="btn" href="${homeFor()}">Ir al inicio</a>`, '');
    }
    return;
  }
  location.hash = me ? homeFor() : '#/login';
}

window.addEventListener('hashchange', render);
(async function init() {
  try {
    const s = await api('GET', '/api/me');
    if (s.autenticado) { me = s; await loadCat(); }
  } catch { /* sin sesión */ }
  if (!location.hash || location.hash === '#/' || location.hash === '#') location.hash = homeFor();
  else render();
})();
