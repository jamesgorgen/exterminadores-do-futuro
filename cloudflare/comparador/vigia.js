// Textos novos em projetos já comparados em lote (sem IA, sem custo de créditos).
//
// A cada hora, na tarefa agendada do Worker, confere nas APIs da Câmara e do Senado os projetos de cada lote do
// comparador e marca os textos com inteiro teor publicados depois do lote (emendas, pareceres, substitutivos) que
// ainda não foram comparados. Nada é comparado sozinho: o painel do lote mostra os textos novos e um botão para
// compará-los, que usa a cota normal da conta. Texto que aparece na tramitação sem o PDF ainda não conta: o robô
// tenta de novo a cada seis horas.
//
// Quem pediu o lote recebe um e-mail que junta os textos novos de todos os seus lotes. Ele sai no horário do resumo
// diário (19h de Brasília) quando há TEXTOS_MIN_EMAIL textos acumulados ou quando o mais antigo espera há
// TEXTOS_DIAS_EMAIL dias (wrangler.toml). Respeita a preferência de e-mail da conta e o link de descadastro.
//
// R2:
//   comparador/vigia/projetos/<casa>_<id>.json   versões com texto já lidas {v: {ref: {nome, data, tipo, emenda, url}}, sem: {ref: quando}}
//   comparador/vigia/lotes/<lote>.json           {novos: [...], avisados: [refs], verificado}
//   comparador/vigia/ultima-execucao.json
//   acomp/email-textos/<conta>.json              textos novos à espera do e-mail

const PV = 'comparador/vigia/';
const CAM = 'https://dadosabertos.camara.leg.br/api/v2';
const SEN = 'https://legis.senado.leg.br/dadosabertos';
const TIPOS_CAM = new Set(['PRLP', 'PRL', 'PAR', 'PPP', 'SBT', 'SBT-A', 'SBE', 'SBR', 'EMC', 'EMC-A', 'EMP', 'EMR', 'EMS', 'ESB', 'EMA', 'RDF', 'PEP', 'PES', 'EMD']);
const TIPOS_SEN = /^(PROJETO|PARECER|RELATORIO|EMENDA|TEXTO|SUBSTITUTIVO|AUTOGRAFO|REDACAO)/;
const UA = { 'user-agent': 'exterminadores.com.br (comparador: textos novos; contato@exterminadores.com.br)', accept: 'application/json' };
const PROJ = /^(camara:\d{1,9}|senado:\d{1,12})$/;
const MAX_CHAMADAS = 250;   // chamadas externas por hora; o que não couber fica para a próxima
const SITE = 'https://exterminadores.com.br';

// data em AAAA-MM-DD, aceitando também DD/MM/AAAA
function dia(s) {
  s = String(s || '');
  let m = s.match(/(\d{4})-(\d{2})-(\d{2})/); if (m) return `${m[1]}-${m[2]}-${m[3]}`;
  m = s.match(/(\d{2})\/(\d{2})\/(\d{4})/); return m ? `${m[3]}-${m[2]}-${m[1]}` : '';
}
const dataBr = s => { const m = String(s || '').match(/(\d{4})-(\d{2})-(\d{2})/); return m ? `${m[3]}/${m[2]}/${m[1]}` : ''; };
const esc = s => String(s || '').replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));

export function criarVigia({ lerJ, gravarJ, tokenSaida, seguindo = async () => false }) {
  async function getJ(url, cont) {
    cont.n++;
    const r = await fetch(url, { headers: UA });
    if (!r.ok) throw new Error(`HTTP ${r.status} em ${url.replace(/^https:\/\/[^/]+/, '')}`);
    return r.json();
  }

  // Versões com texto publicado de um projeto. Só busca o detalhe das que ainda não conhece.
  async function lerProjeto(env, k, cont) {
    const kp = `${PV}projetos/${k.replace(':', '_')}.json`;
    const est = (await lerJ(env, kp)) || { v: {}, sem: {} };
    est.v = est.v || {}; est.sem = est.sem || {};
    const [casa, id] = k.split(':');
    if (casa === 'camara') {
      const rel = ((await getJ(`${CAM}/proposicoes/${id}/relacionadas`, cont)).dados || []).filter(x => TIPOS_CAM.has(x.siglaTipo));
      for (const x of rel) {
        const ref = 'camara:' + x.id;
        if (est.v[ref]) continue;
        if (est.sem[ref] && Date.now() - Date.parse(est.sem[ref]) < 6 * 36e5) continue;
        if (cont.n >= cont.max) break;
        let d = null;
        try { d = (await getJ(`${CAM}/proposicoes/${x.id}`, cont)).dados; } catch (e) { continue; }
        if (!d || !d.urlInteiroTeor) { est.sem[ref] = new Date().toISOString(); continue; }
        delete est.sem[ref];
        est.v[ref] = { nome: +d.ano ? `${d.siglaTipo} ${d.numero}/${d.ano}` : `${d.siglaTipo} ${d.numero}`, data: dia(d.dataApresentacao), tipo: d.descricaoTipo || '',
          emenda: /^EM|^ESB/.test(d.siglaTipo || ''), url: String(d.urlInteiroTeor).replace('http://', 'https://') };
      }
    } else {
      const d = await getJ(`${SEN}/processo/${id}`, cont);
      for (const au of d.autuacoes || []) for (const inf of au.informesLegislativos || []) for (const x of inf.documentosAssociados || []) {
        if (!x.url || !TIPOS_SEN.test(x.siglaTipo || '')) continue;
        const uuid = x.url.split('/').pop();
        if (!/^[0-9a-f-]{36}$/.test(uuid)) continue;
        const ref = `senado:${id}:${uuid}`;
        if (est.v[ref]) continue;
        est.v[ref] = { nome: x.identificacao || x.tipo || 'Documento', data: dia(x.data), tipo: x.tipo || '',
          emenda: /^EMENDA/.test(x.siglaTipo || '') && !/^\s*(emenda\s+)?substitutiv/i.test(x.descricao || ''), url: x.url };
      }
    }
    est.verificado = new Date().toISOString();
    await gravarJ(env, kp, est);
    return est;
  }

  // Lotes antigos não guardam os projetos: deduz das referências (Senado) e do rótulo "PL 6155/2026" (Câmara).
  async function deduzirProjetos(L, cont) {
    const refs = [L.a && L.a.ref, ...(L.itens || []).map(i => i.ref)].filter(Boolean);
    const ks = new Set();
    for (const r of refs) { const m = r.match(/^senado:(\d+):/); if (m) ks.add('senado:' + m[1]); }
    if (refs.some(r => r.startsWith('camara:'))) {
      const m = String(L.proposicao || '').match(/^([A-Z]{2,5})\s+(\d+)\/(\d{4})/);
      if (m) {
        const l = (await getJ(`${CAM}/proposicoes?siglaTipo=${m[1]}&numero=${m[2]}&ano=${m[3]}`, cont)).dados || [];
        if (l.length) ks.add('camara:' + l[0].id);
      }
    }
    return [...ks];
  }

  // Quem pediu o lote: guardado no lote desde 9/12/2026; nos antigos, o autor dos pedidos das comparações.
  async function donos(env, L) {
    if (Array.isArray(L.usuarios) && L.usuarios.length) return L.usuarios;
    const us = new Set();
    for (const it of (L.itens || []).slice(0, 60)) { const p = await lerJ(env, `comparador/pedidos/${it.id}.json`); if (p && p.usuario) us.add(p.usuario); }
    return [...us];
  }

  // Textos novos de um lote, a partir das versões já lidas dos projetos.
  function novosDoLote(L, projetos) {
    const feitas = new Set([L.a && L.a.ref, ...(L.itens || []).map(i => i.ref)]);
    const conhecidas = new Set(L.conhecidas || []);
    const desde = dia(L.criado);
    const novos = [];
    for (const est of projetos) for (const [ref, v] of Object.entries(est.v || {})) {
      if (feitas.has(ref) || conhecidas.has(ref)) continue;
      // Lote com a lista do que a pessoa via ao pedir: tudo o que não estava lá é novo.
      // Lote antigo, sem a lista: emendas ainda não comparadas, e os demais textos do dia do lote em diante.
      if (!L.conhecidas && !v.emenda && v.data && v.data < desde) continue;
      novos.push({ ref, ...v });
    }
    return novos.sort((a, b) => (a.data || '').localeCompare(b.data || '') || String(a.nome).localeCompare(String(b.nome), 'pt', { numeric: true }));
  }

  async function rodar(env, quando = Date.now()) {
    const cont = { n: 0, max: MAX_CHAMADAS };
    const resumo = { lotes: 0, projetos: 0, textosNovos: 0, emailsAcumulados: 0, emails: 0, erros: 0 };
    const projCache = new Map();
    const contas = new Map();
    const conta = async uid => { if (!contas.has(uid)) contas.set(uid, await lerJ(env, `contas/usuarios/${uid}.json`)); return contas.get(uid); };
    let cursor;
    do {
      const l = await env.R2.list({ prefix: 'comparador/lotes/', cursor }); cursor = l.truncated ? l.cursor : undefined;
      for (const o of l.objects) {
        if (cont.n >= cont.max) { resumo.adiados = (resumo.adiados || 0) + 1; continue; }
        const L = await lerJ(env, o.key); if (!L || !L.id) continue;
        resumo.lotes++;
        try {
          let projetos = (L.projetos || []).filter(k => PROJ.test(k));
          if (!projetos.length) {
            if (L.semProjeto) continue;   // lote só com PDFs enviados: não há projeto para conferir
            projetos = await deduzirProjetos(L, cont);
            if (projetos.length) L.projetos = projetos; else L.semProjeto = true;
            await gravarJ(env, o.key, L);
            if (!projetos.length) continue;
          }
          const ests = [];
          for (const k of projetos) {
            if (!projCache.has(k)) { projCache.set(k, await lerProjeto(env, k, cont)); resumo.projetos++; }
            ests.push(projCache.get(k));
          }
          const kl = `${PV}lotes/${L.id}.json`;
          const st = (await lerJ(env, kl)) || { avisados: [] };
          const novos = novosDoLote(L, ests);
          const avisados = new Set(st.avisados || []);
          const ineditos = novos.filter(n => !avisados.has(n.ref));
          await gravarJ(env, kl, { novos, avisados: [...new Set([...avisados, ...novos.map(n => n.ref)])].slice(-500), verificado: new Date(quando).toISOString() });
          if (!ineditos.length) continue;
          resumo.textosNovos += ineditos.length;
          // lote acompanhado até a votação (seguir.js): os textos novos são comparados sozinhos, sem e-mail de aviso
          if (await seguindo(env, L.id)) continue;
          // e-mail: acumula para cada conta que pediu o lote
          if (!(L.usuarios || []).length) { L.usuarios = await donos(env, L); await gravarJ(env, o.key, L); }
          for (const uid of L.usuarios) {
            const u = await conta(uid);
            if (!u || u.avisosEmail === false) continue;
            const ke = `acomp/email-textos/${uid}.json`;
            const fila = (await lerJ(env, ke)) || [];
            const em = new Date(quando).toISOString();
            for (const n of ineditos) fila.push({ lote: L.id, titulo: L.titulo || '', proposicao: L.proposicao || '', ref: n.ref, nome: n.nome, tipo: n.tipo, data: n.data, emenda: !!n.emenda, url: n.url, em });
            await gravarJ(env, ke, fila.slice(-300));
            resumo.emailsAcumulados += ineditos.length;
          }
        } catch (e) { resumo.erros++; console.log('textos novos, lote', L.id, String(e).slice(0, 200)); }
      }
    } while (cursor);
    if (new Date(quando).getUTCHours() === 22) resumo.emails = await enviarEmails(env, quando);
    await gravarJ(env, PV + 'ultima-execucao.json', { ...resumo, chamadas: cont.n, em: new Date(quando).toISOString() });
    return resumo;
  }

  async function enviarEmails(env, quando) {
    const min = Number(env.TEXTOS_MIN_EMAIL || 3), dias = Number(env.TEXTOS_DIAS_EMAIL || 3);
    let n = 0, cursor;
    do {
      const l = await env.R2.list({ prefix: 'acomp/email-textos/', cursor }); cursor = l.truncated ? l.cursor : undefined;
      for (const o of l.objects) {
        const uid = o.key.slice('acomp/email-textos/'.length, -5);
        let itens = (await lerJ(env, o.key)) || [];
        const u = await lerJ(env, `contas/usuarios/${uid}.json`);
        if (!u || u.avisosEmail === false) { await env.R2.delete(o.key); continue; }
        // tira o que a pessoa já comparou nesse meio-tempo
        const lotes = new Map();
        for (const i of itens) if (!lotes.has(i.lote)) lotes.set(i.lote, await lerJ(env, `comparador/lotes/${i.lote}.json`));
        itens = itens.filter(i => { const L = lotes.get(i.lote); return L && !(L.itens || []).some(x => x.ref === i.ref); });
        if (!itens.length) { await env.R2.delete(o.key); continue; }
        const maisAntigo = Math.min(...itens.map(i => Date.parse(i.em) || quando));
        if (itens.length < min && quando - maisAntigo < dias * 864e5 - 36e5) { await gravarJ(env, o.key, itens); continue; }
        const porLote = new Map(); itens.forEach(i => porLote.set(i.lote, [...(porLote.get(i.lote) || []), i]));
        const saida = `https://comparador-exterminadores.gorgen-james.workers.dev/api/acomp/sair-email?u=${uid}&t=${await tokenSaida(env, uid)}`;
        const rotulo = i => `${i.nome}${i.emenda ? ' (emenda)' : i.tipo ? ` (${i.tipo.toLowerCase()})` : ''}${i.data ? `, de ${dataBr(i.data)}` : ''}`;
        const blocos = [...porLote.entries()].map(([id, lst]) => `<h3 style="font-size:17px;margin:18px 0 4px">${esc(lst[0].proposicao || lst[0].titulo)}</h3>
<p style="margin:0 0 4px;font-size:13px;color:#5F6B68">${esc(lst[0].titulo)}</p>
<ul style="margin:0;padding-left:18px">${lst.map(i => `<li style="margin:4px 0">${esc(rotulo(i))}${i.url ? ` <a href="${esc(i.url)}">texto</a>` : ''}</li>`).join('')}</ul>
<p style="margin:6px 0 0"><a href="${SITE}/comparador.html?l=${esc(id)}">Abrir o painel e comparar os textos novos</a></p>`).join('');
        const texto = [...porLote.entries()].map(([id, lst]) => `${lst[0].proposicao || lst[0].titulo}\n` + lst.map(i => `- ${rotulo(i)}`).join('\n') + `\nPainel: ${SITE}/comparador.html?l=${id}`).join('\n\n');
        const q = itens.length;
        try {
          await env.EMAIL.send({ to: u.email, from: { email: 'avisos@exterminadores.com.br', name: 'Observatório da Direita no Congresso' },
            subject: `${q} ${q > 1 ? 'textos novos' : 'texto novo'} em projetos que você comparou`,
            text: `Saíram textos novos (emendas, pareceres ou substitutivos) em projetos que você comparou no Observatório da Direita no Congresso. Eles ainda não foram comparados: no painel de cada lote há um botão para isso, que usa a sua comparação da semana.\n\n${texto}\n\nParar de receber e-mails de avisos: ${saida}`,
            html: `<div style="font-family:Arial,sans-serif;font-size:15px;line-height:1.5;color:#1B2523;max-width:600px"><p>Saíram textos novos (emendas, pareceres ou substitutivos) em projetos que você comparou no <b>Observatório da Direita no Congresso</b>. Eles ainda não foram comparados: no painel de cada lote há um botão para isso, que usa a sua comparação da semana.</p>${blocos}
<p style="font-size:12px;color:#5F6B68;margin-top:24px">Você recebe este aviso porque pediu essas comparações na sua conta. Os textos novos são reunidos em um só e-mail. <a href="${saida}">Parar de receber e-mails de avisos</a>.</p></div>`,
            headers: { 'List-Unsubscribe': `<${saida}>` } });
          await env.R2.delete(o.key); n++;
        } catch (err) { console.log('e-mail de textos novos falhou:', String(err && err.message || err).slice(0, 200)); }
      }
    } while (cursor);
    return n;
  }

  // Para o painel: os textos novos do lote que continuam sem comparação.
  async function novosParaPainel(env, L) {
    const st = await lerJ(env, `${PV}lotes/${L.id}.json`);
    if (!st) return { novos: [], verificado: null };
    const feitas = new Set([L.a && L.a.ref, ...(L.itens || []).map(i => i.ref)]);
    return { novos: (st.novos || []).filter(n => !feitas.has(n.ref)), verificado: st.verificado || null };
  }

  return { rodar, novosParaPainel, lerProjeto, novosDoLote };
}
