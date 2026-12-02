// Mostra a data da última atualização dos dados de uma página, no horário de Brasília.
// Uso: mostrarAtualizacao(gerado, '#atualizado', 'Dados atualizados em')
(function () {
  window.mostrarAtualizacao = function (gerado, sel, rotulo) {
    const el = document.querySelector(sel || '#atualizado');
    if (!el || !gerado) return;
    let s = String(gerado);
    if (/T\d\d:\d\d(:\d\d(\.\d+)?)?$/.test(s)) s += 'Z'; // sem fuso: os robôs gravam em UTC
    const g = new Date(s);
    if (isNaN(g)) return;
    const tz = { timeZone: 'America/Sao_Paulo' };
    el.textContent = `${rotulo || 'Dados atualizados em'} ${g.toLocaleDateString('pt-BR', tz)} às ${g.toLocaleTimeString('pt-BR', Object.assign({ hour: '2-digit', minute: '2-digit' }, tz))} (horário de Brasília).`;
    el.hidden = false;
  };
})();
