// Lotes acompanhados até a votação e verificação da fila do robô (sem IA).
//
// 1. Fila parada. Cada pedido que entra na fila ganha uma marca em comparador/fila-aberta/<id>. A cada 15 minutos a
//    tarefa agendada confere essas marcas: apaga as dos pedidos já resolvidos e, se algum pedido espera há mais de
//    10 minutos (ou está "processando" há mais de uma hora) e o robô não está rodando no GitHub, aciona o robô.
//    Cobre o caso em que o acionamento feito no momento do pedido se perde (ex.: durante a publicação do Worker).
//
// 2. Acompanhar até a votação (por enquanto só para as contas isentas, ISENTOS em worker.js). Quem pediu o lote
//    liga o acompanhamento no painel. A cada 15 minutos o Worker lê o projeto na Câmara ou no Senado (vigia.js) e:
//    - espera SILENCIO_MIN minutos sem texto novo e então compara de uma vez todos os textos novos acumulados,
//      acrescentando-os ao mesmo lote (cada texto conta uma vez no teto mensal de quem ligou o acompanhamento);
//    - se a tramitação registra o encerramento da discussão ou a votação do texto, compara na hora o que estiver
//      pendente e desliga o acompanhamento;
//    - desliga sozinho depois de PRAZO_H horas, comparando antes o que estiver pendente.
//    Enquanto o acompanhamento está ligado, os textos novos do lote não entram no e-mail de avisos.
//
// R2:
//   comparador/fila-aberta/<id>          marca de pedido na fila (o valor é a hora em que entrou)
//   comparador/seguir/<lote>.json        {lote, por, desde, ate, ativo, fim, vistos, ultimaChegada, rodadas}

const P = 'comparador/';
const FA = P + 'fila-aberta/';
const PS = P + 'seguir/';
const SILENCIO_MIN = 60;
const PRAZO_H = 48;
const FILA_MIN = 10;
const CAM = 'https://dadosabertos.camara.leg.br/api/v2';
const SEN = 'https://legis.senado.leg.br/dadosabertos';
const UA = { 'user-agent': 'exterminadores.com.br (comparador: acompanhamento; contato@exterminadores.com.br)', accept: 'application/json' };
const ID = /^[0-9a-f]{16}$/;

// Encerramento da discussão ou votação do texto em plenário ou comissão. Requerimentos (urgência, retirada de pauta,
// adiamento) e destaques não contam.
const FIM = /encerrad[ao] a discuss[ãa]o|\b(aprovad[oa]s?|rejeitad[oa]s?)\b[^.;]{0,40}?\b(projeto|substitutivo|subemenda|emenda substitutiva|reda[çc][ãa]o final|mat[ée]ria|proposi[çc][ãa]o)\b/i;
const NAO_FIM = /requerimento|destaque/i;
export function textoEncerra(t) {
  const m = FIM.exec(String(t || ''));
  return !!m && !NAO_FIM.test(m[0]);
}

const dataBr = s => { const m = String(s || '').match(/(\d{4})-(\d{2})-(\d{2})/); return m ? `${m[3]}/${m[2]}/${m[1]}` : String(s || ''); };

export function criarSeguir({ lerJ, gravarJ, sha256, limpa, agoraIso, acionarRobo, roboRodando, situacaoPar, totalMes, prefixoMes, isentoId, vigia }) {
  const marcarFila = (env, id) => env.R2.put(FA + id, agoraIso());

  // Uma vez só: marca os pedidos que já estavam na fila antes de as marcas existirem.
  async function indexarFila(env) {
    if (await env.R2.head(P + 'fila-indexada')) return;
    let cursor;
    do {
      const l = await env.R2.list({ prefix: P + 'pedidos/', cursor }); cursor = l.truncated ? l.cursor : undefined;
      for (const o of l.objects) {
        const p = await lerJ(env, o.key);
        if (p && p.id && (p.estado === 'fila' || p.estado === 'processando')) await env.R2.put(FA + p.id, p.criado || agoraIso());
      }
    } while (cursor);
    await env.R2.put(P + 'fila-indexada', agoraIso());
  }

  async function conferirFila(env, quando = Date.now()) {
    await indexarFila(env);
    let parados = 0, abertos = 0, cursor;
    do {
      const l = await env.R2.list({ prefix: FA, cursor }); cursor = l.truncated ? l.cursor : undefined;
      for (const o of l.objects) {
        const id = o.key.slice(FA.length);
        const p = await lerJ(env, `${P}pedidos/${id}.json`);
        if (!p || (p.estado !== 'fila' && p.estado !== 'processando')) { await env.R2.delete(o.key); continue; }
        abertos++;
        const desde = Date.parse(p.atualizado || p.criado) || o.uploaded.getTime();
        if ((p.estado === 'fila' && quando - desde > FILA_MIN * 60e3) || (p.estado === 'processando' && quando - desde > 3600e3)) parados++;
      }
    } while (cursor);
    const r = { abertos, parados, acionado: false, em: new Date(quando).toISOString() };
    if (parados && !(await roboRodando(env))) { await acionarRobo(env); r.acionado = true; }
    if (parados) console.log('fila:', JSON.stringify(r));
    await gravarJ(env, P + 'fila-ultima-conferencia.json', r);
    return r;
  }

  // ---------------------------------------------------------------- acompanhamento
  const chave = id => `${PS}${id}.json`;
  const publico = s => s ? { ativo: !!s.ativo, desde: s.desde, ate: s.ate, fim: s.fim || null, ultimaChegada: s.ultimaChegada || null,
    rodadas: (s.rodadas || []).length, comparados: (s.rodadas || []).reduce((t, x) => t + (x.n || 0), 0), silencioMin: SILENCIO_MIN } : null;
  const estado = async (env, id) => publico(await lerJ(env, chave(id)));
  const ativo = async (env, id) => { const s = await lerJ(env, chave(id)); return !!(s && s.ativo); };

  async function ligar(env, loteId, u, ligado) {
    if (!ID.test(String(loteId))) return { erro: 'Lote inválido.', status: 400 };
    if (!u || !isentoId(u.id)) return { erro: 'Por enquanto, o acompanhamento até a votação está disponível só para a conta do Observatório.', status: 403 };
    const L = await lerJ(env, `${P}lotes/${loteId}.json`);
    if (!L) return { erro: 'Lote não encontrado.', status: 404 };
    const agora = new Date();
    const antigo = await lerJ(env, chave(loteId));
    if (!ligado) {
      if (antigo) await gravarJ(env, chave(loteId), { ...antigo, ativo: false, fim: 'desligado', terminou: agora.toISOString() });
      return { seguir: await estado(env, loteId) };
    }
    if (!(L.projetos || []).length) return { erro: 'Este lote foi feito com PDFs enviados e não tem projeto da Câmara ou do Senado para acompanhar.', status: 400 };
    // já conhece o que existe agora, para que só conte como chegada o que aparecer depois de ligar
    const s = { lote: loteId, por: u.id, desde: agora.toISOString(), ate: new Date(agora.getTime() + PRAZO_H * 3600e3).toISOString(),
      ativo: true, fim: null, vistos: [], ultimaChegada: null, rodadas: (antigo && antigo.rodadas) || [] };
    await gravarJ(env, chave(loteId), s);
    return { seguir: publico(s) };
  }

  async function getJ(url) {
    const r = await fetch(url, { headers: UA });
    if (!r.ok) throw new Error(`HTTP ${r.status} em ${url.replace(/^https:\/\/[^/]+/, '')}`);
    return r.json();
  }

  // a discussão foi encerrada ou o texto foi votado depois de "desde"?
  async function encerrou(k, desde) {
    const [casa, id] = k.split(':');
    const t0 = Date.parse(desde);
    if (casa === 'camara') {
      const dados = (await getJ(`${CAM}/proposicoes/${id}/tramitacoes?dataInicio=${desde.slice(0, 10)}`)).dados || [];
      return dados.some(x => (Date.parse(String(x.dataHora || '') + '-03:00') || 0) >= t0 - 60e3 && textoEncerra(`${x.despacho || ''} ${x.descricaoTramitacao || ''}`));
    }
    const d = await getJ(`${SEN}/processo/${id}`);
    for (const au of d.autuacoes || []) for (const inf of au.informesLegislativos || []) {
      const dt = Date.parse(String(inf.data || '').slice(0, 10) + 'T23:59:59-03:00') || 0;
      if (dt >= t0 && textoEncerra(inf.descricao)) return true;
    }
    return false;
  }

  // acrescenta os textos novos ao lote e põe na fila as comparações que ainda não existem
  async function acrescentar(env, L, novos, uid) {
    const a = L.a, ja = new Set((L.itens || []).map(i => i.ref));
    const add = novos.filter(n => n.ref !== a.ref && !ja.has(n.ref));
    if (!add.length) return { n: 0 };
    const itens = await Promise.all(add.map(async n => {
      const id = (await sha256(`${a.ref}|${n.ref}`)).slice(0, 16);
      const b = { ref: n.ref, nome: limpa(n.nome, 120), autor: '', data: dataBr(n.data), ...(n.emenda ? { emenda: true } : {}) };
      return { id, b, estado: await situacaoPar(env, id) };
    }));
    const novas = itens.filter(x => x.estado === 'nova');
    const dono = isentoId(uid);
    const teto = Number((dono ? env.LIMITE_DONO_MES : env.LIMITE_GLOBAL_MES) || 300);
    const resta = teto - await totalMes(env, dono);
    if (novas.length > resta) return { erro: 'teto', n: 0, pedidas: novas.length, resta };
    const agora = agoraIso();
    for (const x of novas) {
      await env.R2.put(prefixoMes(dono) + x.id, agora);
      const titulo = limpa(`${L.proposicao ? L.proposicao + ': ' : ''}${a.nome || 'versão A'} × ${x.b.nome || 'versão B'}`, 140);
      await env.R2.put(`${P}pedidos/${x.id}.json`, JSON.stringify({ id: x.id, estado: 'fila', criado: agora, atualizado: agora, origem: 'acompanhamento',
        lote: L.id, a, b: x.b, titulo, proposicao: L.proposicao || '', tentativas: 0, usuario: uid }), { httpMetadata: { contentType: 'application/json' } });
      await marcarFila(env, x.id);
    }
    // relê o lote logo antes de gravar, para não perder o que o site tenha acrescentado nesse meio-tempo
    const atual = (await lerJ(env, `${P}lotes/${L.id}.json`)) || L;
    const jaAgora = new Set((atual.itens || []).map(i => i.ref));
    const extra = itens.filter(x => !jaAgora.has(x.b.ref)).map(x => ({ id: x.id, ref: x.b.ref, nome: x.b.nome, data: x.b.data, ...(x.b.emenda ? { emenda: true } : {}) }));
    const conhecidas = atual.conhecidas ? [...new Set([...atual.conhecidas, ...add.map(n => n.ref)])].slice(-600) : atual.conhecidas;
    await gravarJ(env, `${P}lotes/${L.id}.json`, { ...atual, atualizado: agora, itens: [...(atual.itens || []), ...extra], ...(conhecidas ? { conhecidas } : {}) });
    if (novas.length) await acionarRobo(env);
    return { n: extra.length, novas: novas.length };
  }

  async function rodar(env, quando = Date.now()) {
    const resumo = { lotes: 0, rodadas: 0, comparados: 0, encerrados: 0, erros: 0 };
    let cursor;
    do {
      const l = await env.R2.list({ prefix: PS, cursor }); cursor = l.truncated ? l.cursor : undefined;
      for (const o of l.objects) {
        const s = await lerJ(env, o.key);
        if (!s || !s.ativo) continue;
        resumo.lotes++;
        try {
          const L = await lerJ(env, `${P}lotes/${s.lote}.json`);
          if (!L || !(L.projetos || []).length) { await gravarJ(env, o.key, { ...s, ativo: false, fim: 'sem-projeto', terminou: new Date(quando).toISOString() }); continue; }
          const cont = { n: 0, max: 60 };
          const ests = [];
          for (const k of L.projetos) ests.push(await vigia.lerProjeto(env, k, cont));
          const novos = vigia.novosDoLote(L, ests);
          const vistos = new Set(s.vistos || []);
          const chegaram = novos.filter(n => !vistos.has(n.ref));
          if (chegaram.length) { s.ultimaChegada = new Date(quando).toISOString(); chegaram.forEach(n => vistos.add(n.ref)); }
          s.vistos = [...vistos].slice(-600);
          let fim = null;
          for (const k of L.projetos) { if (await encerrou(k, s.desde)) { fim = 'encerrada'; break; } }
          if (!fim && quando > Date.parse(s.ate)) fim = 'prazo';
          const silencio = s.ultimaChegada && quando - Date.parse(s.ultimaChegada) >= SILENCIO_MIN * 60e3;
          if (novos.length && (fim || silencio)) {
            const r = await acrescentar(env, L, novos, s.por);
            if (r.erro === 'teto') fim = 'teto';
            else if (r.n) { s.rodadas = [...(s.rodadas || []), { em: new Date(quando).toISOString(), n: r.n }].slice(-100); resumo.rodadas++; resumo.comparados += r.n; }
          }
          if (fim) { s.ativo = false; s.fim = fim; s.terminou = new Date(quando).toISOString(); resumo.encerrados++; }
          s.verificado = new Date(quando).toISOString();
          await gravarJ(env, o.key, s);
        } catch (e) { resumo.erros++; console.log('acompanhamento do lote', s.lote, String(e).slice(0, 200)); }
      }
    } while (cursor);
    if (resumo.lotes) await gravarJ(env, P + 'seguir-ultima-execucao.json', { ...resumo, em: new Date(quando).toISOString() });
    return resumo;
  }

  return { marcarFila, conferirFila, ligar, estado, ativo, rodar };
}
