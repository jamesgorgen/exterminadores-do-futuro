// Seletor de legislatura das páginas públicas.
// A legislatura atual usa os arquivos de dados/. Uma legislatura encerrada fica congelada em dados/leg<n>/ (cópia fixa
// feita na virada) e é aberta com ?leg=<n> no endereço. As legislaturas e as cópias disponíveis vêm de legislaturas.json:
// a entrada com "arquivo" tem cópia. Enquanto nenhuma tiver, o seletor não aparece.
// Uso nas páginas: fetch(LEG.dados('indice.json')) no lugar de fetch('dados/indice.json').
(function () {
  const q = new URLSearchParams(location.search);
  const pedida = /^\d{2}$/.test(q.get('leg') || '') ? +q.get('leg') : null;
  const FIXOS = /^(proposicoes|votacoes|votacoes-simbolicas)-\d{4}\.json$|^municipios|^populacao/;
  const LEG = window.LEG = {
    escolhida: pedida,                 // null = legislatura atual
    arquivo: pedida !== null,
    // Arquivos por ano e do mapa não mudam de legislatura e ficam sempre em dados/.
    dados(nome) { return (pedida !== null && !FIXOS.test(nome) ? `dados/leg${pedida}/` : 'dados/') + nome; },
    // Endereço da mesma página em outra legislatura (null = atual).
    link(n) { const u = new URL(location.href); if (n === null) u.searchParams.delete('leg'); else u.searchParams.set('leg', n); return u.pathname.split('/').pop() + u.search + u.hash; }
  };
  // As páginas que reescrevem o endereço (ex.: ?bancada=agro) mantêm a legislatura escolhida.
  if (pedida !== null) ['pushState', 'replaceState'].forEach(m => {
    const orig = history[m].bind(history);
    history[m] = (st, t, url) => {
      if (url != null) { const u = new URL(url, location.href); if (!u.searchParams.has('leg')) u.searchParams.set('leg', pedida); url = u.pathname.split('/').pop() + u.search + u.hash; }
      return orig(st, t, url);
    };
  });
  const PUBLICAS = /^(index\.html|bancadas\.html|dossie\.html|posicoes\.html|emendas\.html|)$/;

  function montar(cfg) {
    const lista = (cfg && cfg.legislaturas) || [];
    const hoje = new Date().toISOString().slice(0, 10);
    const atual = lista.find(l => l.inicio <= hoje && hoje <= l.fim) || lista[lista.length - 1];
    const comCopia = lista.filter(l => l.arquivo && (!atual || l.n !== atual.n));
    // Endereço com uma legislatura sem cópia (ou com a atual): volta para a página normal.
    if (pedida !== null && !comCopia.some(l => l.n === pedida)) { location.replace(LEG.link(null)); return; }
    if (!comCopia.length || !atual) return;
    // Links internos para as páginas públicas mantêm a legislatura escolhida.
    if (pedida !== null) document.querySelectorAll('a[href]').forEach(a => {
      const h = a.getAttribute('href'); if (/^(https?:|mailto:|#)/.test(h)) return;
      const u = new URL(h, location.href); if (u.origin !== location.origin || !PUBLICAS.test(u.pathname.split('/').pop())) return;
      u.searchParams.set('leg', pedida); a.setAttribute('href', u.pathname.split('/').pop() + u.search + u.hash);
    });
    const barra = document.createElement('div');
    barra.className = 'barra-legislatura' + (pedida !== null ? ' arquivo' : '');
    const opcoes = [atual, ...comCopia.slice().reverse()].map(l => `<option value="${l.n === atual.n ? '' : l.n}"${(pedida === null ? l.n === atual.n : l.n === pedida) ? ' selected' : ''}>${l.rotulo || l.n + 'ª legislatura'}${l.n === atual.n ? ' (atual)' : ''}</option>`).join('');
    barra.innerHTML = `<div class="wrap"><label>Legislatura <select aria-label="Legislatura">${opcoes}</select></label>` +
      (pedida !== null ? `<span>Você está vendo dados congelados de uma legislatura encerrada. <a href="${LEG.link(null)}">Ver a atual</a>.</span>` : '') + `</div>`;
    barra.querySelector('select').addEventListener('change', e => { location.href = LEG.link(e.target.value ? +e.target.value : null); });
    const est = document.createElement('style');
    est.textContent = '.barra-legislatura{font:14px/1.4 inherit;background:#F2F4F1;border-bottom:1px solid #d8dcd6;color:#1d2a24}' +
      '.barra-legislatura .wrap{display:flex;gap:14px;align-items:center;flex-wrap:wrap;padding-top:6px;padding-bottom:6px}' +
      '.barra-legislatura select{margin-left:6px;font:inherit;padding:2px 4px}.barra-legislatura.arquivo{background:#FBF1DC}';
    document.head.appendChild(est);
    document.body.insertBefore(barra, document.body.firstChild);
  }
  const iniciar = () => fetch('legislaturas.json', { cache: 'no-cache' }).then(r => r.ok ? r.json() : null).then(montar).catch(() => {});
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', iniciar); else iniciar();
})();
