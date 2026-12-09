// API pública do site: comparador de textos (comparador.html) e área do usuário (conta.html).
// Guarda pedidos e PDFs enviados no bucket privado do R2 (prefixo comparador/); quem processa é o robô
// robo/comparador/fila.py (workflow "Comparador"). A busca de proposições é feita no navegador, direto nas APIs da Câmara e do Senado.
//
// GET  /api/lista                 comparações prontas (comparador/indice.json)
// GET  /api/comparacao?id=…       uma comparação pronta
// GET  /api/pedido?id=…           situação de um pedido (fila, processando, pronta, erro)
// GET  /api/cota                  se a pessoa (com sessão) ainda pode pedir uma comparação nova nesta semana
// PUT  /api/envio?sha=…           envio de um PDF (corpo = o arquivo; exige sessão); devolve a referência arquivo:<sha256>
// POST /api/comparar              cria o pedido {a:{ref,…}, b:{ref,…}, titulo, proposicao}
// POST /api/comparar-lote         compara uma versão A com várias versões B de uma vez {a:{…}, bs:[{…}], proposicao}
//                                 (ex.: o projeto e as suas emendas); cada par vira um pedido comum, agrupado em comparador/lotes/<id>.json
// GET  /api/lote?id=…             o lote, com a situação e o resumo de cada comparação e os textos novos ainda não
//                                 comparados (vigia.js: conferidos a cada hora, sem IA; aviso por e-mail a quem pediu o lote)
//                                 POST /api/comparar-lote com {lote: id} acrescenta versões B a um lote existente
//
// Área do usuário (login por link no e-mail, sem senha; sessão no cabeçalho Authorization: Bearer <token>):
// POST   /api/conta/link          {email, consentimento:true} envia o link de acesso (vale 20 minutos, uma vez)
// POST   /api/conta/entrar        {token} troca o link por uma sessão (90 dias, renovados a cada uso)
// GET    /api/conta               dados da conta, cota e comparações pedidas
// POST   /api/conta/sair          encerra a sessão
// GET    /api/conta/dados         tudo o que a plataforma guarda sobre a conta (LGPD)
// DELETE /api/conta               apaga a conta e as sessões
// POST /api/lote/seguir           {lote, ligar:true|false} liga ou desliga o acompanhamento do lote até a votação
//                                 (seguir.js; por enquanto só para as contas isentas)
// Acompanhamento de projetos (acomp.js): /api/acomp/*, /api/push/*, /api/avisos e a tarefa agendada (a cada hora).
// A cada 15 minutos (seguir.js): confere se há pedido parado na fila e aciona o robô; compara os textos novos dos lotes
// acompanhados até a votação.
// R2 (privado), prefixo contas/: usuarios/<id>.json, links/<hash>.json, sessoes/<hash>.json, limite/…
//
// Limites: comparação nova só com cadastro, uma por semana (segunda a domingo, horário de Brasília) por conta.
// Abrir comparações prontas e pedir uma comparação que já existe não exigem cadastro. Teto mensal geral
// (LIMITE_GLOBAL_MES), contado em comparador/global/AAAA-MM/. O e-mail é guardado para o login; o IP só como hash
// com sal, para limitar pedidos de link.

import { criarAcomp } from './acomp.js';
import { criarVigia } from './vigia.js';
import { criarSeguir } from './seguir.js';

const P = 'comparador/';
const ORIGENS = ['https://exterminadores.com.br', 'https://www.exterminadores.com.br', 'https://jamesgorgen.github.io'];
const MAX_PDF = 15 * 1024 * 1024;

function cors(req) {
  const o = req.headers.get('origin') || '';
  return {
    'access-control-allow-origin': ORIGENS.includes(o) ? o : '*',
    'access-control-allow-methods': 'GET, POST, PUT, DELETE, OPTIONS',
    'access-control-allow-headers': 'content-type, authorization',
    'access-control-max-age': '86400', 'vary': 'origin',
  };
}
const json = (req, obj, status = 200, cache = 'no-store') => new Response(JSON.stringify(obj), {
  status, headers: { 'content-type': 'application/json; charset=utf-8', 'cache-control': cache, 'x-robots-tag': 'noindex', ...cors(req) },
});
const erro = (req, msg, status = 400, extra = {}) => json(req, { erro: msg, ...extra }, status);

const hex = buf => [...new Uint8Array(buf)].map(b => b.toString(16).padStart(2, '0')).join('');
const sha256 = async s => hex(await crypto.subtle.digest('SHA-256', new TextEncoder().encode(s)));
const limpa = (s, n) => String(s == null ? '' : s).replace(/[\u0000-\u001f<>]/g, ' ').replace(/\s+/g, ' ').trim().slice(0, n);

// mês e semana (de segunda a domingo) no horário de Brasília (UTC-3)
const brasilia = () => new Date(Date.now() - 3 * 3600e3);
function mes() { return brasilia().toISOString().slice(0, 7); }
function segunda() { const d = brasilia(); d.setUTCDate(d.getUTCDate() - (d.getUTCDay() + 6) % 7); return d; }
function semana() { return 'semana-' + segunda().toISOString().slice(0, 10); }
function proximaSemana() { const d = segunda(); d.setUTCDate(d.getUTCDate() + 7); return d.toISOString().slice(0, 10); }

async function sal(env) {
  const o = await env.R2.get(P + 'config/sal');
  if (o) return o.text();
  const s = hex(crypto.getRandomValues(new Uint8Array(32)));
  await env.R2.put(P + 'config/sal', s);
  return s;
}
async function hashIp(req, env) {
  return (await sha256((await sal(env)) + '|' + (req.headers.get('cf-connecting-ip') || 'sem-ip'))).slice(0, 32);
}
async function cotaLivre(usuario, env) {
  const k = `cota/${semana()}/u-${usuario.id}`;
  return { k, livre: !(await env.R2.head(P + k)) };
}

// ---------------------------------------------------------------- contas
const C = 'contas/';
const CONSENTIMENTO = '2026-11-25';
const SITE = 'https://exterminadores.com.br';
const REMETENTE = { email: 'acesso@exterminadores.com.br', name: 'Observatório da Direita no Congresso' };
const novoToken = () => hex(crypto.getRandomValues(new Uint8Array(32)));
const lerJ = async (env, k) => { const o = await env.R2.get(k); return o ? o.json() : null; };
const gravarJ = (env, k, v) => env.R2.put(k, JSON.stringify(v), { httpMetadata: { contentType: 'application/json' } });
const agoraIso = () => new Date().toISOString().slice(0, 19) + '+00:00';
const EMAIL_OK = /^[^\s@<>()",;:]{1,64}@[a-z0-9.-]{1,190}\.[a-z]{2,24}$/;
async function idDoEmail(email) { return (await sha256('conta|' + email)).slice(0, 32); }
// Contas sem limite pessoal de uso (a do responsável pelo observatório), com teto mensal próprio (LIMITE_DONO_MES),
// separado do teto dos demais usuários (LIMITE_GLOBAL_MES), pelo id da conta, que é um hash do e-mail.
const ISENTOS = new Set(['c296536fce9b354fca37feacb296beea']);
const isento = u => !!u && ISENTOS.has(u.id);
const isentoId = id => ISENTOS.has(id);

async function sessao(req, env) {
  const m = (req.headers.get('authorization') || '').match(/^Bearer ([0-9a-f]{64})$/);
  if (!m) return null;
  const sh = await sha256(m[1]), ks = `${C}sessoes/${sh}.json`;
  const s = await lerJ(env, ks);
  if (!s || Date.parse(s.expira) < Date.now()) return null;
  const u = await lerJ(env, `${C}usuarios/${s.usuario}.json`);
  if (!u) return null;
  // sessão deslizante: cada uso devolve a validade a 90 dias (no máximo uma gravação por dia)
  if (Date.parse(s.expira) - Date.now() < 89 * 864e5) { s.expira = new Date(Date.now() + 90 * 864e5).toISOString(); await gravarJ(env, ks, s); }
  return { ...u, sessaoHash: sh, sessaoExpira: s.expira };
}

// conta pedidos numa janela (ex.: por hora) e diz se passou do limite
async function excedeu(env, chave, max) {
  const k = `${C}limite/${new Date().toISOString().slice(0, 13)}/${chave}`;
  const o = await env.R2.get(k); const n = o ? Number(await o.text()) || 0 : 0;
  if (n >= max) return true;
  await env.R2.put(k, String(n + 1));
  return false;
}

async function pedirLink(req, env) {
  let corpo; try { corpo = await req.json(); } catch { return erro(req, 'Pedido inválido.'); }
  const email = String(corpo.email || '').trim().toLowerCase();
  if (!EMAIL_OK.test(email)) return erro(req, 'Informe um e-mail válido.');
  const id = await idDoEmail(email);
  const existe = await env.R2.head(`${C}usuarios/${id}.json`);
  if (!existe && corpo.consentimento !== true) return erro(req, 'Para criar a conta, é preciso concordar com a política de privacidade.');
  if (!ISENTOS.has(id) && (await excedeu(env, 'ip-' + await hashIp(req, env), 10) || await excedeu(env, 'em-' + id, 4)))
    return erro(req, 'Muitos pedidos de link em pouco tempo. Tente de novo em uma hora.', 429);
  const token = novoToken();
  await gravarJ(env, `${C}links/${await sha256(token)}.json`, { email, id, consentimento: existe ? null : CONSENTIMENTO, criado: agoraIso(), expira: new Date(Date.now() + 20 * 60e3).toISOString() });
  const link = `${SITE}/conta.html#entrar=${token}`;
  try {
    await env.EMAIL.send({
      to: email, from: REMETENTE, subject: 'Seu link de acesso ao Observatório da Direita no Congresso',
      text: `Para entrar na sua área no Observatório da Direita no Congresso, abra este link (vale por 20 minutos e só uma vez):\n\n${link}\n\nSe você não pediu este acesso, ignore esta mensagem.\n\nexterminadores.com.br`,
      html: `<div style="font-family:Arial,sans-serif;font-size:16px;line-height:1.5;color:#1B2523;max-width:560px">
<p>Para entrar na sua área no <b>Observatório da Direita no Congresso</b>, use o botão abaixo. O link vale por 20 minutos e só uma vez.</p>
<p><a href="${link}" style="display:inline-block;background:#123B40;color:#ffffff;text-decoration:none;font-weight:bold;padding:12px 20px;border-radius:4px">Entrar na minha área</a></p>
<p style="font-size:13px;color:#5F6B68">Se o botão não funcionar, copie este endereço no navegador:<br>${link}</p>
<p style="font-size:13px;color:#5F6B68">Se você não pediu este acesso, ignore esta mensagem.</p></div>`,
    });
  } catch (e) {
    // a mensagem da Cloudflare (sem dados pessoais) ajuda a diagnosticar problemas de configuração do envio
    const motivo = String(e && (e.code || e.message) || e).replace(/[^\w .:,;()\/-]/g, ' ').replace(/\S+@\S+/g, '[e-mail]').slice(0, 200);
    console.log('falha no envio do e-mail:', motivo);
    return erro(req, 'Não foi possível enviar o e-mail agora. Tente de novo em alguns minutos.', 503, { motivo });
  }
  return json(req, { ok: true });
}

async function entrar(req, env) {
  let corpo; try { corpo = await req.json(); } catch { return erro(req, 'Pedido inválido.'); }
  const token = String(corpo.token || '');
  if (!/^[0-9a-f]{64}$/.test(token)) return erro(req, 'Link inválido.');
  const kl = `${C}links/${await sha256(token)}.json`;
  const l = await lerJ(env, kl);
  if (!l) return erro(req, 'Este link já foi usado ou não existe. Peça um novo.', 410);
  await env.R2.delete(kl);
  if (Date.parse(l.expira) < Date.now()) return erro(req, 'Este link expirou. Peça um novo.', 410);
  const ku = `${C}usuarios/${l.id}.json`;
  let u = await lerJ(env, ku);
  const agora = agoraIso();
  if (!u) u = { id: l.id, email: l.email, criado: agora, consentimento: { versao: l.consentimento || CONSENTIMENTO, data: agora }, sessoes: [], pedidos: [] };
  const sessaoTok = novoToken(), sh = await sha256(sessaoTok);
  const expira = new Date(Date.now() + 90 * 864e5).toISOString();
  await gravarJ(env, `${C}sessoes/${sh}.json`, { usuario: u.id, criado: agora, expira });
  u.sessoes = [...(u.sessoes || []).slice(-9), sh]; u.ultimoAcesso = agora;
  await gravarJ(env, ku, u);
  return json(req, { sessao: sessaoTok, email: u.email, expira });
}

async function minhaConta(req, env, u) {
  const { livre } = isento(u) ? { livre: true } : await cotaLivre(u, env);
  return json(req, { email: u.email, isento: isento(u), sessaoExpira: u.sessaoExpira, criado: u.criado, consentimento: u.consentimento, cota: { disponivel: livre, renova: proximaSemana(), porSemana: isento(u) ? null : 1 }, pedidos: (u.pedidos || []).slice(-30).reverse() });
}

async function sair(req, env, u) {
  await env.R2.delete(`${C}sessoes/${u.sessaoHash}.json`);
  const { sessaoHash, sessaoExpira, ...resto } = u;
  await gravarJ(env, `${C}usuarios/${u.id}.json`, { ...resto, sessoes: (u.sessoes || []).filter(x => x !== sessaoHash) });
  return json(req, { ok: true });
}

async function exportar(req, env, u) {
  const { sessaoHash, sessaoExpira, ...dados } = u;
  return json(req, { geradoEm: agoraIso(), conta: { ...dados, sessoes: `${(u.sessoes || []).length} sessão(ões) ativa(s)` },
    observacao: 'Além disso, as comparações pedidas ficam públicas na lista do comparador, sem o seu e-mail. Para limitar abusos, a plataforma guarda por uma hora um código derivado do seu IP, nunca o endereço em si.' });
}

async function excluir(req, env, u) {
  await acomp.apagarConta(env, u);
  for (const sh of u.sessoes || []) await env.R2.delete(`${C}sessoes/${sh}.json`);
  await env.R2.delete(`${C}usuarios/${u.id}.json`);
  return json(req, { ok: true });
}
// Contagem do mês: a dos usuários em global/AAAA-MM/ e a da conta sem limite pessoal, à parte, em global-dono/AAAA-MM/.
const prefixoMes = dono => `${P}${dono ? 'global-dono' : 'global'}/${mes()}/`;
async function totalMes(env, dono = false) {
  let n = 0, cursor;
  do {
    const r = await env.R2.list({ prefix: prefixoMes(dono), cursor, limit: 1000 });
    n += r.objects.length; cursor = r.truncated ? r.cursor : undefined;
  } while (cursor);
  return n;
}

const REF = /^(camara:\d{1,9}|senado:\d{1,12}:[0-9a-f-]{36}|arquivo:[0-9a-f]{64})$/;
const ID = /^[0-9a-f]{16}$/;

function lado(x) {
  if (!x || typeof x !== 'object' || !REF.test(String(x.ref || ''))) return null;
  const o = { ref: String(x.ref), nome: limpa(x.nome, 120), autor: limpa(x.autor, 120), data: limpa(x.data, 10) };
  if (x.emenda === true) o.emenda = true;   // a página indica que é emenda: o robô compara só o que ela altera
  return o;
}

async function comparar(req, env) {
  let corpo;
  try { corpo = await req.json(); } catch { return erro(req, 'Pedido inválido.'); }
  const a = lado(corpo.a), b = lado(corpo.b);
  if (!a || !b) return erro(req, 'Escolha duas versões válidas.');
  if (a.ref === b.ref) return erro(req, 'Escolha duas versões diferentes.');
  for (const x of [a, b]) {
    if (x.ref.startsWith('arquivo:') && !(await env.R2.head(`${P}envios/${x.ref.slice(8)}.pdf`))) return erro(req, 'Um dos PDFs não chegou. Envie de novo.');
  }
  const id = (await sha256(`${a.ref}|${b.ref}`)).slice(0, 16);
  // já existe? não conta para o limite
  if (await env.R2.head(`${P}resultados/${id}.json`)) return json(req, { id, estado: 'pronta', existente: true });
  const antigo = await env.R2.get(`${P}pedidos/${id}.json`);
  if (antigo) {
    const p = await antigo.json();
    if (p.estado === 'fila' || p.estado === 'processando') return json(req, { id, estado: p.estado, existente: true });
    if (p.estado === 'removida') return erro(req, 'Esta comparação foi retirada da plataforma pela equipe.', 410);
  }
  const u = await sessao(req, env);
  if (!u) return erro(req, 'Para pedir uma comparação nova, entre com o seu e-mail na Minha área. As comparações prontas continuam abertas a todos.', 401);
  const livre_ = isento(u) ? { k: null, livre: true } : await cotaLivre(u, env);
  const k = livre_.k;
  if (!livre_.livre) return erro(req, 'Você já usou a sua comparação desta semana. As comparações prontas continuam abertas.', 429, { renova: proximaSemana() });
  const dono = isento(u);
  if ((await totalMes(env, dono)) >= Number((dono ? env.LIMITE_DONO_MES : env.LIMITE_GLOBAL_MES) || 300)) return erro(req, dono ? 'Você atingiu o seu teto de comparações novas deste mês. Ele renova no dia 1º.' : 'O limite geral de comparações novas deste mês foi atingido. Tente no mês que vem.', 429);
  const agora = new Date().toISOString().slice(0, 19) + '+00:00';
  if (k) await env.R2.put(P + k, JSON.stringify({ id, criado: agora }));
  await env.R2.put(prefixoMes(dono) + id, agora);
  const pedido = { id, estado: 'fila', criado: agora, atualizado: agora, origem: 'site', a, b, titulo: limpa(corpo.titulo, 140), proposicao: limpa(corpo.proposicao, 60), tentativas: 0, cota: k, usuario: u.id };
  await env.R2.put(`${P}pedidos/${id}.json`, JSON.stringify(pedido), { httpMetadata: { contentType: 'application/json' } });
  await seguir.marcarFila(env, id);
  const { sessaoHash, sessaoExpira, ...semSessao } = u;
  await gravarJ(env, `${C}usuarios/${u.id}.json`, { ...semSessao, pedidos: [...(u.pedidos || []), { id, titulo: pedido.titulo || pedido.proposicao, criado: agora }].slice(-100) });
  await acionarRobo(env);
  return json(req, { id, estado: 'fila' }, 201);
}

// Aciona o robô (workflow "Comparador") na hora, em vez de esperar o agendamento do GitHub, que atrasa horas.
// Exige o segredo GH_TOKEN (gravado pelo workflow de publicação). No máximo um acionamento a cada 2 minutos.
async function acionarRobo(env) {
  if (!env.GH_TOKEN) return;
  try {
    const k = P + 'config/acionado', o = await env.R2.head(k);
    if (o && Date.now() - o.uploaded.getTime() < 120e3) return;
    await env.R2.put(k, new Date().toISOString());
    const r = await fetch('https://api.github.com/repos/jamesgorgen/exterminadores-do-futuro/actions/workflows/comparador.yml/dispatches', {
      method: 'POST', body: JSON.stringify({ ref: 'main' }),
      headers: { authorization: 'Bearer ' + env.GH_TOKEN, accept: 'application/vnd.github+json', 'x-github-api-version': '2022-11-28', 'user-agent': 'comparador-exterminadores', 'content-type': 'application/json' } });
    if (!r.ok) console.log('acionar o robô falhou:', r.status);
  } catch (e) { console.log('acionar o robô falhou:', String(e).slice(0, 200)); }
}

// ---------------------------------------------------------------- rotinas do GitHub em horário fixo
// O agendamento do GitHub atrasa horas (a atualização das 6h17 rodava entre 8h e 19h). A tarefa agendada do Worker
// (minuto 17 de cada hora) dispara os workflows sem IA no horário marcado e, nas horas seguintes da lista, confere se a
// execução saiu (na fila, rodando ou concluída com sucesso desde o início do período) e, se não saiu ou falhou,
// dispara de novo. Horas em UTC (Brasília = UTC-3). Execuções disparadas por push não contam.
// Biografias (usa a IA) continua no agendamento do GitHub.
const ROTINAS = [
  { wf: 'posicoes.yml', nome: 'Posições (modelo de votos)', horas: [8, 11], semana: 1 },          // segunda, 5h17
  { wf: 'atualizar.yml', nome: 'Atualizar dados', horas: [9, 12, 15] },                            // 6h17
  { wf: 'bancadas.yml', nome: 'Bancadas', horas: [10, 13, 16] },                                    // 7h17, depois da atualização
  { wf: 'relatorias-camara.yml', nome: 'Relatorias da Câmara', horas: [11, 14, 17] },               // 8h17
  { wf: 'situacoes.yml', nome: 'Situações das proposições', horas: [12, 15, 18] },                 // 9h17
  { wf: 'emendas.yml', nome: 'Emendas parlamentares', horas: [13, 16], semana: 1 },                 // segunda, 10h17
  { wf: 'dossies.yml', nome: 'Dossiês estaduais em PDF', horas: [12, 15, 18], dias: [1, 2, 3], mes: true }, // dia 1 (2 e 3 de reserva)
  { wf: 'espelho-r2.yml', nome: 'Espelho no R2', horas: [7, 10], dias: [18, 28] },                  // 4h17
];
const GH_WF = 'https://api.github.com/repos/jamesgorgen/exterminadores-do-futuro/actions/workflows/';
const ghCab = env => ({ authorization: 'Bearer ' + env.GH_TOKEN, accept: 'application/vnd.github+json', 'x-github-api-version': '2022-11-28', 'user-agent': 'comparador-exterminadores', 'content-type': 'application/json' });
async function rotinasFixas(env, quando) {
  if (!env.GH_TOKEN) return;
  const utc = new Date(quando), br = new Date(quando - 3 * 3600e3);
  const hoje = br.toISOString().slice(0, 10);
  const estado = (await lerJ(env, 'agenda/rotinas.json')) || {};
  let mudou = false;
  for (const r of ROTINAS) {
    if (!r.horas.includes(utc.getUTCHours())) continue;
    if (r.semana !== undefined && br.getUTCDay() !== r.semana) continue;
    if (r.dias && !r.dias.includes(br.getUTCDate())) continue;
    // início do período em Brasília: o dia, ou o dia 1 do mês nas rotinas mensais (as reservas não repetem o que já saiu)
    const desde = (r.mes ? hoje.slice(0, 8) + '01' : hoje) + 'T03:00:00Z';
    try {
      const q = await fetch(`${GH_WF}${r.wf}/runs?per_page=20&created=%3E%3D${desde}`, { headers: ghCab(env) });
      if (!q.ok) { console.log('rotina', r.wf, 'consulta falhou', q.status); continue; }
      const runs = ((await q.json()).workflow_runs || []).filter(x => x.event !== 'push');
      if (runs.some(x => x.status !== 'completed' || x.conclusion === 'success')) continue;
      const d = await fetch(`${GH_WF}${r.wf}/dispatches`, { method: 'POST', headers: ghCab(env), body: JSON.stringify({ ref: 'main' }) });
      estado[r.wf] = { nome: r.nome, disparado: d.ok, status: d.status, em: utc.toISOString() }; mudou = true;
      console.log('rotina', r.wf, JSON.stringify(estado[r.wf]));
    } catch (e) { console.log('rotina', r.wf, String(e).slice(0, 200)); }
  }
  if (mudou) await gravarJ(env, 'agenda/rotinas.json', estado);
}

// ---------------------------------------------------------------- lotes (uma versão A, várias versões B)
// Cada par é um pedido comum (mesmo identificador de /api/comparar, então o que já existe é reaproveitado).
// Cota: o lote inteiro conta como a comparação nova da semana. Teto mensal: cada comparação nova do lote conta uma.
// Os limites de tamanho do lote não valem para as contas isentas (a do responsável pelo observatório), que seguem com o teto mensal próprio.
const MAX_LOTE = 50, MAX_LOTE_TOTAL = 100;
const PROJ = /^(camara:\d{1,9}|senado:\d{1,12})$/;
async function situacaoPar(env, id) {
  if (await env.R2.head(`${P}resultados/${id}.json`)) return 'pronta';
  const o = await env.R2.get(`${P}pedidos/${id}.json`);
  if (!o) return 'nova';
  const p = await o.json();
  return p.estado === 'fila' || p.estado === 'processando' || p.estado === 'removida' ? p.estado : 'nova';
}

async function compararLote(req, env) {
  let corpo;
  try { corpo = await req.json(); } catch { return erro(req, 'Pedido inválido.'); }
  const a = lado(corpo.a);
  const vistos = new Set();
  const bs = (Array.isArray(corpo.bs) ? corpo.bs : []).map(lado);
  if (!a || !bs.length || bs.some(x => !x)) return erro(req, 'Escolha a versão A e ao menos uma versão B válidas.');
  const u0 = await sessao(req, env), semTamanho = isento(u0);
  if (!semTamanho && bs.length > MAX_LOTE) return erro(req, `Escolha no máximo ${MAX_LOTE} versões B por vez.`);
  // Acréscimo a um lote que já existe (textos novos do projeto): mantém o lote e junta as versões B antigas.
  let base = null;
  if (corpo.lote !== undefined) {
    if (!ID.test(String(corpo.lote))) return erro(req, 'Lote inválido.');
    base = await lerJ(env, `${P}lotes/${corpo.lote}.json`);
    if (!base || !base.a || base.a.ref !== a.ref) return erro(req, 'Lote não encontrado para esta versão A.', 404);
  }
  const antigas = base ? base.itens.map(x => ({ ref: x.ref, nome: x.nome, autor: '', data: x.data, ...(x.emenda ? { emenda: true } : {}) })) : [];
  const lista = [...antigas, ...bs].filter(b => b.ref !== a.ref && !vistos.has(b.ref) && vistos.add(b.ref));
  if (!lista.length) return erro(req, 'Escolha versões B diferentes da versão A.');
  if (!semTamanho && lista.length > (base ? MAX_LOTE_TOTAL : MAX_LOTE)) return erro(req, base ? `Um lote reúne no máximo ${MAX_LOTE_TOTAL} versões B.` : `Escolha no máximo ${MAX_LOTE} versões B por vez.`);
  if (a.ref.startsWith('arquivo:') && !(await env.R2.head(`${P}envios/${a.ref.slice(8)}.pdf`))) return erro(req, 'O PDF da versão A não chegou. Envie de novo.');
  const itens = await Promise.all(lista.map(async b => { const id = (await sha256(`${a.ref}|${b.ref}`)).slice(0, 16); return { id, b, estado: await situacaoPar(env, id) }; }));
  const novas = itens.filter(x => x.estado === 'nova');
  const loteId = base ? base.id : (await sha256('lote|' + a.ref + '|' + lista.map(b => b.ref).sort().join('|'))).slice(0, 16);
  const proposicao = limpa(corpo.proposicao, 60) || (base && base.proposicao) || '';
  const agora = agoraIso();
  let u = null;
  if (novas.length) {
    u = u0;
    const prontas = itens.length - novas.length;
    if (!u) return erro(req, `${prontas ? `${prontas} das ${itens.length} comparações já existem. ` : ''}Para pedir comparações novas, entre com o seu e-mail na Minha área. As comparações prontas continuam abertas a todos.`, 401);
    const livre_ = isento(u) ? { k: null, livre: true } : await cotaLivre(u, env);
    if (!livre_.livre) return erro(req, 'Você já usou a sua comparação desta semana. Um lote de emendas conta como uma comparação. As comparações prontas continuam abertas.', 429, { renova: proximaSemana() });
    const dono = isento(u);
    const teto = Number((dono ? env.LIMITE_DONO_MES : env.LIMITE_GLOBAL_MES) || 300);
    const resta = teto - await totalMes(env, dono);
    if (novas.length > resta) return erro(req, resta > 0
      ? `Este lote pede ${novas.length} comparações novas, mas ${dono ? 'o seu teto' : 'o teto geral'} deste mês só tem espaço para ${resta}. Escolha menos versões B.`
      : (dono ? 'Você atingiu o seu teto de comparações novas deste mês. Ele renova no dia 1º.' : 'O limite geral de comparações novas deste mês foi atingido. Tente no mês que vem.'), 429);
    if (livre_.k) await env.R2.put(P + livre_.k, JSON.stringify({ lote: loteId, criado: agora }));
    for (const x of novas) {
      await env.R2.put(prefixoMes(dono) + x.id, agora);
      const titulo = limpa(`${proposicao ? proposicao + ': ' : ''}${a.nome || 'versão A'} × ${x.b.nome || 'versão B'}`, 140);
      // sem "cota": se um pedido do lote falhar, a cota da semana não volta (o resto do lote foi feito)
      await env.R2.put(`${P}pedidos/${x.id}.json`, JSON.stringify({ id: x.id, estado: 'fila', criado: agora, atualizado: agora, origem: 'site', lote: loteId,
        a, b: x.b, titulo, proposicao, tentativas: 0, usuario: u.id }), { httpMetadata: { contentType: 'application/json' } });
      await seguir.marcarFila(env, x.id);
      x.estado = 'fila';
    }
  }
  if (novas.length) await acionarRobo(env);
  const antigo = base || await lerJ(env, `${P}lotes/${loteId}.json`);
  const titulo = limpa(corpo.titulo, 140) || `${proposicao ? proposicao + ': ' : ''}${a.nome || 'versão A'} × ${itens.length} versões`;
  // Para avisar de textos novos (vigia.js): os projetos de onde vieram as versões, as versões que a pessoa via ao
  // pedir (o que não estava lá é novo) e as contas que pediram o lote.
  if (!u) u = await sessao(req, env);
  const projetos = [...new Set([...((antigo && antigo.projetos) || []), ...(Array.isArray(corpo.projetos) ? corpo.projetos : []).map(String).filter(k => PROJ.test(k))])].slice(0, 4);
  const doCorpo = Array.isArray(corpo.conhecidas) ? corpo.conhecidas.map(String).filter(r => REF.test(r)).slice(0, 400) : null;
  const conhecidas = antigo && antigo.conhecidas ? [...new Set([...antigo.conhecidas, ...(doCorpo || [])])].slice(-600) : (antigo ? null : doCorpo);
  const usuarios = [...new Set([...((antigo && antigo.usuarios) || []), ...(u ? [u.id] : [])])].slice(-50);
  await gravarJ(env, `${P}lotes/${loteId}.json`, { id: loteId, criado: antigo ? antigo.criado : agora, atualizado: agora, titulo: antigo && !corpo.titulo ? antigo.titulo : titulo, proposicao, a,
    itens: itens.map(x => ({ id: x.id, ref: x.b.ref, nome: x.b.nome, data: x.b.data, ...(x.b.emenda ? { emenda: true } : {}) })),
    ...(projetos.length ? { projetos } : {}), ...(conhecidas ? { conhecidas } : {}), ...(usuarios.length ? { usuarios } : {}) });
  if (u && novas.length) {
    const { sessaoHash, sessaoExpira, ...semSessao } = u;
    const tit = antigo && !corpo.titulo ? antigo.titulo : titulo;
    await gravarJ(env, `${C}usuarios/${u.id}.json`, { ...semSessao, pedidos: [...(u.pedidos || []).filter(p => p.lote !== loteId), { lote: loteId, titulo: tit, criado: agora, n: itens.length }].slice(-100) });
  }
  return json(req, { lote: loteId, total: itens.length, novas: novas.length, existentes: itens.length - novas.length }, novas.length ? 201 : 200);
}

async function verLote(req, env, url) {
  const id = url.searchParams.get('id') || '';
  if (!ID.test(id)) return erro(req, 'Identificador inválido.');
  const l = await lerJ(env, `${P}lotes/${id}.json`);
  if (!l) return erro(req, 'Lote não encontrado.', 404);
  const ind = (await lerJ(env, P + 'indice.json')) || { itens: [] };
  const porId = new Map(ind.itens.map(x => [x.id, x]));
  const itens = await Promise.all(l.itens.map(async x => {
    const r = porId.get(x.id);
    if (r) return { ...x, estado: 'pronta', conclusao: r.conclusao || '', contagem: r.contagem || {}, tocados: r.tocados || null, pontual: !!r.pontual };
    const p = await lerJ(env, `${P}pedidos/${x.id}.json`);
    return { ...x, estado: p ? p.estado : 'desconhecido', erro: p && p.estado === 'erro' ? p.erro || null : null };
  }));
  const { novos, verificado } = await vigia.novosParaPainel(env, l);
  const acompanhamento = await seguir.estado(env, l.id);
  // não expõe as contas que pediram o lote nem a lista interna de versões conhecidas
  const { usuarios, conhecidas, semProjeto, ...publico } = l;
  return json(req, { ...publico, itens, novos, novosVerificado: verificado, seguir: acompanhamento });
}

async function envio(req, env, url) {
  const sha = url.searchParams.get('sha') || '';
  if (!/^[0-9a-f]{64}$/.test(sha)) return erro(req, 'Envio inválido.');
  const tam = Number(req.headers.get('content-length') || 0);
  if (!tam) return erro(req, 'Arquivo vazio.');
  if (tam > MAX_PDF) return erro(req, 'O PDF passa de 15 MB.', 413);
  const chave = `${P}envios/${sha}.pdf`;
  if (await env.R2.head(chave)) return json(req, { ref: 'arquivo:' + sha });
  const u = await sessao(req, env);
  if (!u) return erro(req, 'Para enviar PDFs, entre com o seu e-mail na Minha área.', 401);
  const { livre } = await cotaLivre(u, env);
  if (!livre) return erro(req, 'Você já usou a sua comparação desta semana.', 429, { renova: proximaSemana() });
  await env.R2.put(chave, req.body, { httpMetadata: { contentType: 'application/pdf' } });
  return json(req, { ref: 'arquivo:' + sha }, 201);
}

const acomp = criarAcomp({ json, erro, sha256, lerJ, gravarJ, agoraIso, limpa, sessao, isento });
// o robô do comparador está rodando ou na fila do GitHub?
async function roboRodando(env) {
  if (!env.GH_TOKEN) return false;
  try {
    const q = await fetch(`${GH_WF}comparador.yml/runs?per_page=5`, { headers: ghCab(env) });
    if (!q.ok) return false;
    return ((await q.json()).workflow_runs || []).some(x => x.status !== 'completed');
  } catch { return false; }
}
let seguir;
const vigia = criarVigia({ lerJ, gravarJ, tokenSaida: acomp.tokenSaida, seguindo: (env, id) => seguir.ativo(env, id) });
seguir = criarSeguir({ lerJ, gravarJ, sha256, limpa, agoraIso, acionarRobo, roboRodando, situacaoPar, totalMes, prefixoMes, isentoId, vigia });

async function seguirLote(req, env) {
  let corpo;
  try { corpo = await req.json(); } catch { return erro(req, 'Pedido inválido.'); }
  const u = await sessao(req, env);
  if (!u) return erro(req, 'Entre com o seu e-mail na Minha área.', 401);
  const r = await seguir.ligar(env, String(corpo.lote || ''), u, corpo.ligar !== false);
  if (r.erro) return erro(req, r.erro, r.status || 400);
  return json(req, r);
}

export default {
  async scheduled(event, env, ctx) {
    ctx.waitUntil((async () => {
      // minuto 17: tudo; minutos 2, 32 e 47: só a fila do robô e os lotes acompanhados até a votação
      if (!event.cron || event.cron === '17 * * * *') {
        try { await rotinasFixas(env, event.scheduledTime); } catch (e) { console.log('rotinas falharam:', String(e).slice(0, 200)); }
        try { await acomp.rodar(env, event.scheduledTime); } catch (e) { console.log('acompanhamento falhou:', String(e).slice(0, 200)); }
        try { await vigia.rodar(env, event.scheduledTime); } catch (e) { console.log('textos novos falhou:', String(e).slice(0, 200)); }
      }
      try { await seguir.rodar(env, event.scheduledTime); } catch (e) { console.log('lotes acompanhados falharam:', String(e).slice(0, 200)); }
      try { await seguir.conferirFila(env, event.scheduledTime); } catch (e) { console.log('conferência da fila falhou:', String(e).slice(0, 200)); }
    })());
  },
  async fetch(req, env) {
    const url = new URL(req.url);
    if (req.method === 'OPTIONS') return new Response(null, { status: 204, headers: cors(req) });
    const o = req.headers.get('origin');
    if ((req.method === 'POST' || req.method === 'PUT' || req.method === 'DELETE') && o && !ORIGENS.includes(o)) return erro(req, 'Origem não autorizada.', 403);
    try {
      if (req.method === 'GET' && url.pathname === '/api/lista') {
        const r = await env.R2.get(P + 'indice.json');
        return new Response(r ? r.body : '{"itens":[]}', { headers: { 'content-type': 'application/json; charset=utf-8', 'cache-control': 'public, max-age=60', ...cors(req) } });
      }
      if (req.method === 'GET' && url.pathname === '/api/comparacao') {
        const id = url.searchParams.get('id') || '';
        if (!ID.test(id)) return erro(req, 'Identificador inválido.');
        const r = await env.R2.get(`${P}resultados/${id}.json`);
        if (!r) return erro(req, 'Comparação não encontrada.', 404);
        return new Response(r.body, { headers: { 'content-type': 'application/json; charset=utf-8', 'cache-control': 'public, max-age=300', ...cors(req) } });
      }
      if (req.method === 'GET' && url.pathname === '/api/pedido') {
        const id = url.searchParams.get('id') || '';
        if (!ID.test(id)) return erro(req, 'Identificador inválido.');
        const r = await env.R2.get(`${P}pedidos/${id}.json`);
        if (!r) return erro(req, 'Pedido não encontrado.', 404);
        const p = await r.json();
        return json(req, { id, estado: p.estado, erro: p.erro || null, criado: p.criado, atualizado: p.atualizado, titulo: p.titulo || p.proposicao || '' });
      }
      if (req.method === 'GET' && url.pathname === '/api/cota') {
        const u = await sessao(req, env);
        if (!u) return json(req, { logado: false, disponivel: false, renova: proximaSemana() });
        const { livre } = isento(u) ? { livre: true } : await cotaLivre(u, env);
        return json(req, { logado: true, email: u.email, isento: isento(u), sessaoExpira: u.sessaoExpira, disponivel: livre, renova: proximaSemana() });
      }
      if (req.method === 'GET' && url.pathname === '/api/push/chave') return acomp.chavePublica(req, env);
      if (req.method === 'POST' && url.pathname === '/api/push/inscrever') return acomp.inscrever(req, env);
      if (req.method === 'POST' && url.pathname === '/api/push/cancelar') return acomp.cancelar(req, env);
      if (req.method === 'POST' && url.pathname === '/api/push/teste') return acomp.teste(req, env);
      if (req.method === 'POST' && url.pathname === '/api/avisos') return acomp.avisos(req, env);
      if ((req.method === 'GET' || req.method === 'POST') && url.pathname === '/api/acomp/lista') return acomp.lista(req, env);
      if (req.method === 'POST' && url.pathname === '/api/acomp/seguir') return acomp.seguir(req, env);
      if (req.method === 'POST' && url.pathname === '/api/acomp/deixar') return acomp.deixar(req, env);
      if (req.method === 'POST' && url.pathname === '/api/acomp/email') return acomp.preferenciaEmail(req, env);
      if (req.method === 'GET' && url.pathname === '/api/acomp/sair-email') return acomp.sairEmail(req, env, url);
      if (req.method === 'GET' && url.pathname === '/api/agenda/status') { const o = await env.R2.get('agenda/rotinas.json'); return json(req, o ? await o.json() : { em: null }); }
      if (req.method === 'GET' && url.pathname === '/api/vigia/status') { const o = await env.R2.get('comparador/vigia/ultima-execucao.json'); return json(req, o ? await o.json() : { em: null }); }
      if (req.method === 'GET' && url.pathname === '/api/acomp/status') { const o = await env.R2.get('acomp/ultima-execucao.json'); return json(req, o ? await o.json() : { em: null }); }
      if (req.method === 'POST' && url.pathname === '/api/conta/link') return pedirLink(req, env);
      if (req.method === 'POST' && url.pathname === '/api/conta/entrar') return entrar(req, env);
      if (url.pathname === '/api/conta' || url.pathname.startsWith('/api/conta/')) {
        const u = await sessao(req, env);
        if (!u) return erro(req, 'Sessão encerrada. Entre de novo com o seu e-mail.', 401);
        if (req.method === 'GET' && url.pathname === '/api/conta') return minhaConta(req, env, u);
        if (req.method === 'POST' && url.pathname === '/api/conta/sair') return sair(req, env, u);
        if (req.method === 'GET' && url.pathname === '/api/conta/dados') return exportar(req, env, u);
        if (req.method === 'DELETE' && url.pathname === '/api/conta') return excluir(req, env, u);
      }
      if (req.method === 'PUT' && url.pathname === '/api/envio') return envio(req, env, url);
      if (req.method === 'POST' && url.pathname === '/api/comparar') return comparar(req, env);
      if (req.method === 'POST' && url.pathname === '/api/comparar-lote') return compararLote(req, env);
      if (req.method === 'GET' && url.pathname === '/api/lote') return verLote(req, env, url);
      if (req.method === 'POST' && url.pathname === '/api/lote/seguir') return seguirLote(req, env);
      return erro(req, 'Não encontrado.', 404);
    } catch (e) {
      return erro(req, 'Erro interno. Tente de novo em instantes.', 500);
    }
  },
};
