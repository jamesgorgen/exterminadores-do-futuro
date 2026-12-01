// Ícones das bancadas temáticas (traço, 24×24, cor do texto). Usados em bancadas.html e na ficha do parlamentar (index.html).
// Uso: iconeBancada('agro') devolve o SVG; a cor vem de currentColor e o tamanho, do CSS (.ico-b).
(function () {
  const A = 'xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false" class="ico-b"';
  const P = {
    // espiga de trigo
    agro: '<path d="M12 22V9"/><path d="M12 9c-2.2-.6-3.4-2.4-3.4-4.6 2.2.6 3.4 2.4 3.4 4.6z"/><path d="M12 9c2.2-.6 3.4-2.4 3.4-4.6-2.2.6-3.4 2.4-3.4 4.6z"/><path d="M12 14c-2.2-.6-3.4-2.4-3.4-4.6 2.2.6 3.4 2.4 3.4 4.6z"/><path d="M12 14c2.2-.6 3.4-2.4 3.4-4.6-2.2.6-3.4 2.4-3.4 4.6z"/><path d="M12 19c-2.2-.6-3.4-2.4-3.4-4.6 2.2.6 3.4 2.4 3.4 4.6z"/><path d="M12 19c2.2-.6 3.4-2.4 3.4-4.6-2.2.6-3.4 2.4-3.4 4.6z"/><path d="M12 9V2.5"/>',
    // templo com cruz
    religiosa: '<path d="M12 2v5"/><path d="M9.8 4h4.4"/><path d="M5 21V12l7-4.5 7 4.5v9"/><path d="M3 21h18"/><path d="M10 21v-3.5a2 2 0 0 1 4 0V21"/>',
    // escudo com estrela
    seguranca: '<path d="M12 2.8l7.5 3v5.6c0 4.8-3.2 8.4-7.5 9.9-4.3-1.5-7.5-5.1-7.5-9.9V5.8z"/><path d="M12 8.2l1.2 2.5 2.7.4-2 1.9.5 2.7-2.4-1.3-2.4 1.3.5-2.7-2-1.9 2.7-.4z"/>',
    // torre de transmissão
    midia: '<circle cx="12" cy="8" r="1.6"/><path d="M8.6 4.6a4.8 4.8 0 0 0 0 6.8"/><path d="M15.4 4.6a4.8 4.8 0 0 1 0 6.8"/><path d="M5.8 2a8.6 8.6 0 0 0 0 12"/><path d="M18.2 2a8.6 8.6 0 0 1 0 12"/><path d="M12 9.6L8 22"/><path d="M12 9.6L16 22"/><path d="M9.3 18h5.4"/>',
    // picareta
    mineracao: '<path d="M3 9.5C6.5 5.5 12 4 17 5.2c2 .5 3.4 1.8 4 3.8"/><path d="M12.2 4.8L4.5 21"/><path d="M10.4 8.6l2.6 1.2"/>',
    // pilha de toras
    madeira_garimpo: '<circle cx="7.5" cy="16" r="3.8"/><circle cx="16.5" cy="16" r="3.8"/><circle cx="12" cy="8.2" r="3.8"/><circle cx="7.5" cy="16" r="1.1"/><circle cx="16.5" cy="16" r="1.1"/><circle cx="12" cy="8.2" r="1.1"/>',
    // banco
    financeiro: '<path d="M3 9.5L12 4l9 5.5"/><path d="M4 9.5h16"/><path d="M6 10v7.5"/><path d="M10 10v7.5"/><path d="M14 10v7.5"/><path d="M18 10v7.5"/><path d="M3 20.5h18"/>',
    // cruz da saúde
    saude: '<rect x="3.5" y="3.5" width="17" height="17" rx="4"/><path d="M12 7.8v8.4"/><path d="M7.8 12h8.4"/>',
    // capelo
    educacao: '<path d="M2 9.5L12 4.5l10 5-10 5z"/><path d="M6 11.6v4.6c3.3 2.4 8.7 2.4 12 0v-4.6"/><path d="M22 9.5v5.5"/>',
    // dado
    bets: '<rect x="3.5" y="3.5" width="17" height="17" rx="3.5"/><circle cx="8.5" cy="8.5" r="1.1" fill="currentColor" stroke="none"/><circle cx="12" cy="12" r="1.1" fill="currentColor" stroke="none"/><circle cx="15.5" cy="15.5" r="1.1" fill="currentColor" stroke="none"/>',
    // rede de nós
    plataformas: '<circle cx="6" cy="12" r="2.4"/><circle cx="18" cy="5.5" r="2.4"/><circle cx="18" cy="18.5" r="2.4"/><path d="M8.2 10.9l7.6-4.2"/><path d="M8.2 13.1l7.6 4.2"/>',
  };
  window.ICONES_BANCADAS = P;
  window.iconeBancada = id => P[id] ? `<svg ${A}>${P[id]}</svg>` : '';
})();
