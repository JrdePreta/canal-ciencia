// Espaço e astronomia: foguete, cápsula, satélite, estação espacial, planetas, asteroide, cratera, rover,
// módulo lunar, torre de lançamento, antena parabólica e telescópio espacial.
// Tudo funciona também fora do navegador (o validador monta os assets no Node): nada de canvas/document aqui.
// Os que se mexem sozinhos têm update(t) (contam como "máquina" no validador).

import * as THREE from 'three';
import { register, PAL, bx, cyl, mesh, rbox, sphere, cylinder, ico, rng, wheel } from './kit.js';

const DEG = Math.PI / 180;

// material próprio (brilho, transparência, emissivo) sem mexer no cache compartilhado
function matEsp(cor, extra = {}) {
  return new THREE.MeshStandardMaterial({ color: cor, flatShading: true, roughness: 0.6, metalness: 0.1, ...extra });
}
function malha(geo, material, { pos, rot, scale, parent } = {}) {
  const m = new THREE.Mesh(geo, material);
  if (pos) m.position.set(...pos);
  if (rot) m.rotation.set(...rot);
  if (scale) (Array.isArray(scale) ? m.scale.set(...scale) : m.scale.setScalar(scale));
  if (parent) parent.add(m);
  return m;
}

// chama de motor: cones emissivos que tremem (update)
function chama(parent, raio, comprimento, y) {
  const g = new THREE.Group();
  g.position.y = y;
  parent.add(g);
  const fora = malha(new THREE.ConeGeometry(raio, comprimento, 10, 1, true), matEsp('#ff8a1f', { emissive: '#ff6a00', emissiveIntensity: 1.6, transparent: true, opacity: 0.85, side: THREE.DoubleSide }), { pos: [0, -comprimento / 2, 0], rot: [Math.PI, 0, 0], parent: g });
  const dentro = malha(new THREE.ConeGeometry(raio * 0.55, comprimento * 0.7, 8, 1, true), matEsp('#fff3a0', { emissive: '#ffe066', emissiveIntensity: 2, transparent: true, opacity: 0.95, side: THREE.DoubleSide }), { pos: [0, -comprimento * 0.35, 0], rot: [Math.PI, 0, 0], parent: g });
  for (const m of [fora, dentro]) m.castShadow = false;
  return (t, acesa) => {
    g.visible = !!acesa;
    if (!acesa) { g.scale.set(1, 0.001, 1); return; }
    const k = 1 + 0.12 * Math.sin(t * 37) + 0.08 * Math.sin(t * 23 + 1.3);
    g.scale.set(1 + 0.05 * Math.sin(t * 29), k, 1 + 0.05 * Math.cos(t * 31));
  };
}

// painel solar: grade azul escura com moldura
function painel(parent, w, h, x, y, z, rotY = 0) {
  const g = new THREE.Group();
  g.position.set(x, y, z);
  g.rotation.y = rotY;
  parent.add(g);
  mesh(rbox(w, 0.06, h, 0.01), '#1f3f8f', { parent: g });
  const n = Math.max(2, Math.round(w / 0.8));
  for (let i = 1; i < n; i++) mesh(rbox(0.03, 0.075, h, 0.005), '#a9b8d6', { pos: [-w / 2 + (i * w) / n, 0, 0], parent: g });
  mesh(rbox(w, 0.075, 0.03, 0.005), '#a9b8d6', { parent: g });
  return g;
}

// ---------- foguete ----------
register('foguete', {
  category: 'espaco',
  label: 'Foguete',
  description: 'Foguete de pé (estilo SLS: tanque laranja, dois propulsores laterais brancos e a cápsula no topo). "params": { "acesa": true } liga a chama dos motores (tremendo); com a chama, apoie o foguete na base da torre_lancamento (pos y = 1). Para decolar, use "anim": { "pos": [[t0,[x,0,z]],[t1,[x,40,z]]] } junto com "fluxos" de "fogo" e "fumaca" na base.',
  params: {
    altura: [24, 'altura total em metros'], corpo: ['#e8862a', 'cor do tanque central'], topo: ['#f4f4ef', 'cor do topo/cápsula'],
    propulsores: [true, 'propulsores laterais'], acesa: [false, 'chama dos motores ligada'],
  },
  variants: {
    branco: { corpo: '#f4f4ef', topo: '#2b2f36', propulsores: false },
    pequeno: { altura: 12, propulsores: false, corpo: '#f4f4ef', topo: '#d9473a' },
  },
  make(g, p) {
    const s = p.altura / 24;
    const r = 1.1 * s;
    const hT = 15 * s;
    const base = 1.2 * s; // bocais
    cyl(g, '#3a3d44', r * 0.45, r * 0.7, base, -r * 0.35, 0, 0);
    cyl(g, '#3a3d44', r * 0.45, r * 0.7, base, r * 0.35, 0, 0);
    cyl(g, p.corpo, r, r, hT, 0, base, 0, 16);
    for (const y of [base + hT * 0.3, base + hT * 0.75]) cyl(g, '#c86f22', r * 1.01, r * 1.01, 0.18 * s, 0, y, 0, 16);
    // adaptador + estágio superior + cápsula + torre de escape
    cyl(g, '#d9dde3', r * 0.75, r, 1.6 * s, 0, base + hT, 0, 16);
    cyl(g, p.topo, r * 0.75, r * 0.75, 2.2 * s, 0, base + hT + 1.6 * s, 0, 16);
    const yc = base + hT + 3.8 * s;
    mesh(new THREE.ConeGeometry(r * 0.75, 2 * s, 16), p.topo, { pos: [0, yc + s, 0], parent: g });
    cyl(g, '#d9473a', 0.08 * s, 0.12 * s, 1.6 * s, 0, yc + 2 * s, 0, 6);
    const chamas = [chama(g, r * 0.5, 5 * s, 0)];
    if (p.propulsores) {
      for (const sx of [-1, 1]) {
        const x = sx * (r + 0.55 * s);
        cyl(g, '#2f3238', 0.4 * s, 0.6 * s, 0.9 * s, x, 0, 0, 10);
        cyl(g, '#f4f4ef', 0.55 * s, 0.55 * s, hT * 0.95, x, 0.9 * s, 0, 12);
        cyl(g, '#2f3238', 0.56 * s, 0.56 * s, 0.25 * s, x, 0.9 * s + hT * 0.5, 0, 12);
        mesh(new THREE.ConeGeometry(0.55 * s, 1.6 * s, 12), '#f4f4ef', { pos: [x, 0.9 * s + hT * 0.95 + 0.8 * s, 0], parent: g });
        chamas.push(chama(g, 0.45 * s, 4 * s, 0));
        g.children[g.children.length - 1].position.x = x;
      }
    }
    g.userData.update = (t) => { for (const c of chamas) c(t, p.acesa); };
    g.userData.update(0);
  },
});

// ---------- cápsula ----------
register('capsula', {
  category: 'espaco',
  label: 'Cápsula espacial',
  description: 'Cápsula tripulada (estilo Orion) com módulo de serviço e 4 asas de painel solar girando devagar. "paineis": false para a cápsula sozinha (pouso, amerissagem). update(t).',
  params: { paineis: [true, 'módulo de serviço com painéis solares'], cor: ['#e9ecef', 'cor da cápsula'], velocidade: [8, 'graus/s do giro dos painéis'] },
  variants: { pouso: { paineis: false } },
  make(g, p) {
    const y0 = p.paineis ? 2.4 : 0;
    if (p.paineis) {
      cyl(g, '#c9ced6', 1.25, 1.25, 2.4, 0, 0, 0, 14);
      cyl(g, '#3a3d44', 0.35, 0.6, 0.6, 0, -0.2, 0, 10);
      const asas = new THREE.Group();
      asas.position.y = 1.4;
      g.add(asas);
      for (let i = 0; i < 4; i++) {
        const a = new THREE.Group();
        a.rotation.y = (i / 4) * Math.PI * 2 + Math.PI / 4;
        asas.add(a);
        painel(a, 1.4, 3.6, 0, 0, 3.2);
        a.children[0].rotation.y = Math.PI / 2;
        mesh(cylinder(0.05, 0.05, 1.4, 6), '#a9b8d6', { pos: [0, 0, 1.3], rot: [Math.PI / 2, 0, 0], parent: a });
      }
      g.userData.update = (t) => { asas.rotation.y = p.velocidade * t * DEG; };
      g.userData.update(0);
    }
    cyl(g, '#8c6a4a', 1.55, 1.55, 0.25, 0, y0, 0, 16); // escudo térmico
    mesh(new THREE.CylinderGeometry(0.5, 1.5, 1.9, 16), p.cor, { pos: [0, y0 + 0.25 + 0.95, 0], parent: g });
    cyl(g, '#2b2f36', 0.5, 0.5, 0.25, 0, y0 + 2.15, 0, 12);
    for (const a of [-0.5, 0.5]) mesh(rbox(0.32, 0.26, 0.05, 0.02), '#2a3b55', { pos: [Math.sin(a) * 1.05, y0 + 1.5, Math.cos(a) * 1.05], rot: [-0.45, a, 0], parent: g });
  },
});

// ---------- satélite ----------
register('satelite', {
  category: 'espaco',
  label: 'Satélite',
  description: 'Satélite com corpo dourado, duas asas de painel solar e antena parabólica; gira devagar em torno de si (update). Bom flutuando: use "pos" com y alto e "anim" "oscila".',
  params: { corpo: ['#d9a93c', 'cor do corpo (folha dourada)'], velocidade: [12, 'graus/s do giro'], envergadura: [7, 'largura com os painéis (m)'] },
  variants: { prata: { corpo: '#c9ced6' }, parado: { velocidade: 0 } },
  make(g, p) {
    const gir = new THREE.Group();
    gir.position.y = 1.2;
    g.add(gir);
    mesh(rbox(1.3, 1.3, 1.3, 0.06), p.corpo, { parent: gir });
    const asa = (p.envergadura - 1.4) / 2;
    for (const sx of [-1, 1]) {
      mesh(cylinder(0.05, 0.05, 0.5, 6), '#a9b8d6', { pos: [sx * 0.9, 0, 0], rot: [0, 0, Math.PI / 2], parent: gir });
      const pn = painel(gir, asa, 1.2, sx * (1.15 + asa / 2), 0, 0);
      pn.rotation.x = Math.PI / 2;
    }
    const prato = mesh(new THREE.SphereGeometry(0.7, 12, 6, 0, Math.PI * 2, 0, 0.9), '#f4f4ef', { pos: [0, 0.75, 0.7], rot: [-0.6, 0, 0], parent: gir });
    prato.material = matEsp('#f4f4ef', { side: THREE.DoubleSide });
    mesh(cylinder(0.03, 0.03, 0.5, 5), '#7b8794', { pos: [0, 1.0, 0.95], rot: [-0.6, 0, 0], parent: gir });
    g.userData.update = (t) => { gir.rotation.y = p.velocidade * t * DEG; };
    g.userData.update(0);
  },
});

// ---------- estação espacial ----------
register('estacao_espacial', {
  category: 'espaco',
  label: 'Estação espacial',
  description: 'Estação espacial (estilo ISS): treliça comprida, módulos cilíndricos e 8 grandes painéis solares que giram devagar (update). Use em cena de "órbita" com a câmera longe.',
  params: { velocidade: [6, 'graus/s dos painéis'] },
  make(g, p) {
    const c = new THREE.Group();
    c.position.y = 6;
    g.add(c);
    mesh(rbox(26, 0.6, 0.6, 0.05), '#b9bfc8', { parent: c });
    for (const x of [-3, 3]) mesh(cylinder(1, 1, 7, 12), '#e9ecef', { pos: [x, 0, 0], rot: [Math.PI / 2, 0, 0], parent: c });
    mesh(cylinder(0.9, 0.9, 8, 12), '#dfe3e8', { pos: [0, -1.1, 0], rot: [0, 0, Math.PI / 2], parent: c });
    const asas = [];
    for (const x of [-12, -9, 9, 12]) {
      const eixo = new THREE.Group();
      eixo.position.set(x, 0, 0);
      c.add(eixo);
      for (const sz of [-1, 1]) { const pn = painel(eixo, 2.2, 7, 0, 0, sz * 4); pn.rotation.x = Math.PI / 2; pn.rotation.z = 0; }
      asas.push(eixo);
    }
    for (const sx of [-1, 1]) mesh(rbox(3, 0.1, 2, 0.02), '#f4f4ef', { pos: [sx * 5, 1.2, 0], parent: c });
    g.userData.update = (t) => { for (const a of asas) a.rotation.x = p.velocidade * t * DEG; };
    g.userData.update(0);
  },
});

// ---------- planetas ----------
// cores por face com "manchas" de ruído (continentes, faixas, crateras) usando cor de vértice
const PLANETAS = {
  terra: { cor: '#2f7fd6', cor2: '#4fae5a', cor3: '#f4f4ef', modo: 'manchas' },
  marte: { cor: '#c4643a', cor2: '#9c4a2a', cor3: '#e8d0b8', modo: 'manchas' },
  lua: { cor: '#b8b8bd', cor2: '#8e8e95', cor3: '#d4d4d8', modo: 'crateras' },
  jupiter: { cor: '#d9b48a', cor2: '#b9805a', cor3: '#f2e2c8', modo: 'faixas' },
  saturno: { cor: '#e6cf98', cor2: '#c9a86a', cor3: '#f4e8c8', modo: 'faixas', aneis: true },
  netuno: { cor: '#3d6fd6', cor2: '#2a4fae', cor3: '#8fb4f2', modo: 'faixas' },
  venus: { cor: '#e8c27a', cor2: '#d9a95a', cor3: '#f4e2b0', modo: 'faixas' },
  sol: { cor: '#ffd23f', cor2: '#ff9a1f', cor3: '#fff3a0', modo: 'manchas', emissivo: true },
};
register('planeta', {
  category: 'espaco',
  label: 'Planeta / Lua / Sol',
  description: 'Esfera de planeta que gira devagar (update): variantes terra, marte, lua, jupiter, saturno (com anéis), netuno, venus e sol (brilha). Fica pairando um pouco acima do ponto "pos"; para flutuar alto no céu use "pos": [x, y, z] com y alto. "raio" em metros (para fundo, use 6–20 e longe da câmera).',
  params: {
    raio: [3, 'raio (m)'], cor: ['#2f7fd6', 'cor principal'], cor2: ['#4fae5a', 'manchas/faixas'], cor3: ['#f4f4ef', 'polos/detalhes'],
    modo: ['manchas', "'manchas' | 'faixas' | 'crateras'"], aneis: [false, 'anéis (Saturno)'], emissivo: [false, 'brilha sozinho (Sol)'],
    velocidade: [10, 'graus/s de rotação'], inclinacao: [20, 'inclinação do eixo (graus)'], semente: [3, 'variação do desenho'],
  },
  variants: PLANETAS,
  make(g, p) {
    const eixo = new THREE.Group();
    eixo.position.y = p.raio * (p.aneis ? 1.75 : 1.4); // flutua um pouco (planeta inclinado não encosta no chão)
    eixo.rotation.z = p.inclinacao * DEG;
    g.add(eixo);
    const geo = new THREE.IcosahedronGeometry(p.raio, p.raio > 10 ? 5 : 3); // planeta enorme (fundo) com mais detalhe
    const pos = geo.attributes.position;
    const cores = new Float32Array(pos.count * 3);
    const c1 = new THREE.Color(p.cor), c2 = new THREE.Color(p.cor2), c3 = new THREE.Color(p.cor3), c = new THREE.Color();
    const R = rng(p.semente);
    const centros = Array.from({ length: p.modo === 'crateras' ? 14 : 9 }, () => {
      const v = new THREE.Vector3(R() - 0.5, R() - 0.5, R() - 0.5).normalize();
      return { v, r: p.modo === 'crateras' ? 0.12 + R() * 0.18 : 0.16 + R() * 0.24 };
    });
    const fase = R() * 10;
    const v = new THREE.Vector3();
    for (let f = 0; f < pos.count; f += 3) {
      v.set(0, 0, 0);
      for (let k = 0; k < 3; k++) v.add(new THREE.Vector3().fromBufferAttribute(pos, f + k));
      v.normalize();
      if (p.modo === 'faixas') {
        const b = Math.sin(v.y * 9 + fase + Math.sin(v.x * 3) * 0.6);
        c.copy(b > 0.45 ? c2 : b < -0.6 ? c3 : c1);
      } else {
        let perto = 0;
        for (const ct of centros) if (v.distanceTo(ct.v) < ct.r) perto++;
        c.copy(perto ? c2 : c1);
        if (p.modo === 'manchas' && Math.abs(v.y) > 0.86) c.copy(c3);
        if (p.modo === 'crateras' && perto > 1) c.copy(c3);
      }
      for (let k = 0; k < 3; k++) cores.set([c.r, c.g, c.b], (f + k) * 3);
    }
    geo.setAttribute('color', new THREE.BufferAttribute(cores, 3));
    const m = malha(geo, new THREE.MeshStandardMaterial({
      vertexColors: true, flatShading: true, roughness: 0.9,
      ...(p.emissivo ? { emissive: '#ffb020', emissiveIntensity: 0.9 } : {}),
    }), { parent: eixo });
    if (p.emissivo) m.castShadow = false;
    if (p.modo === 'manchas' && !p.emissivo && p.cor === '#2f7fd6') {
      // atmosfera azulada
      malha(new THREE.IcosahedronGeometry(p.raio * 1.04, 2), matEsp('#9fd3ff', { transparent: true, opacity: 0.18, roughness: 1 }), { parent: eixo }).castShadow = false;
    }
    if (p.aneis) {
      const anel = malha(new THREE.RingGeometry(p.raio * 1.35, p.raio * 2.1, 48, 1), matEsp('#e2cf9e', { side: THREE.DoubleSide, transparent: true, opacity: 0.9 }), { rot: [Math.PI / 2 - 0.25, 0, 0], parent: eixo });
      anel.castShadow = false;
    }
    g.userData.update = (t) => { m.rotation.y = p.velocidade * t * DEG; };
    g.userData.update(0);
  },
});

// ---------- asteroide ----------
register('asteroide', {
  category: 'espaco',
  label: 'Asteroide / meteoro',
  description: 'Rocha espacial irregular que gira sozinha (update). Para uma chuva de meteoros, use vários com "anim" "pos" e "fluxos" "fogo" atrás.',
  params: { raio: [1.5, 'raio (m)'], cor: ['#7d7268', 'cor'], velocidade: [25, 'graus/s'], semente: [5, 'formato'] },
  variants: { grande: { raio: 4 }, escuro: { cor: '#4a4540' } },
  make(g, p) {
    const geo = new THREE.IcosahedronGeometry(p.raio, 1);
    const pos = geo.attributes.position;
    const R = rng(p.semente);
    const mapa = new Map();
    for (let i = 0; i < pos.count; i++) {
      const k = `${pos.getX(i).toFixed(3)},${pos.getY(i).toFixed(3)},${pos.getZ(i).toFixed(3)}`;
      if (!mapa.has(k)) mapa.set(k, 0.72 + R() * 0.5);
      const f = mapa.get(k);
      pos.setXYZ(i, pos.getX(i) * f, pos.getY(i) * f * 0.85, pos.getZ(i) * f);
    }
    geo.computeVertexNormals();
    const eixo = new THREE.Group();
    eixo.position.y = p.raio;
    g.add(eixo);
    const m = malha(geo, matEsp(p.cor, { roughness: 1 }), { parent: eixo });
    g.userData.update = (t) => { m.rotation.set(p.velocidade * t * DEG * 0.6, p.velocidade * t * DEG, 0); };
    g.userData.update(0);
  },
});

// ---------- cratera e rochas ----------
register('cratera', {
  category: 'espaco',
  label: 'Cratera',
  description: 'Cratera no chão (borda elevada e fundo mais escuro). Combine com o fundo "espaco" (chão "lua") ou "marte".',
  params: { raio: [3, 'raio (m)'], cor: ['#9d9da4', 'cor da borda'], fundo: ['#7f7f87', 'cor do fundo'] },
  variants: { grande: { raio: 7 }, marte: { cor: '#b4583a', fundo: '#8f4128' } },
  make(g, p) {
    const tubo = Math.min(p.raio * 0.18, 0.8);
    const borda = mesh(new THREE.TorusGeometry(p.raio, tubo, 5, 20), p.cor, { pos: [0, tubo * 0.2, 0], rot: [Math.PI / 2, 0, 0], scale: [1, 1, 0.45], parent: g });
    borda.receiveShadow = true;
    mesh(new THREE.CircleGeometry(p.raio * 0.98, 20), p.fundo, { pos: [0, 0.015, 0], rot: [-Math.PI / 2, 0, 0], parent: g });
  },
});

register('rocha', {
  category: 'espaco',
  label: 'Rochas',
  description: 'Grupo de pedras facetadas espalhadas (solo lunar, Marte, deserto).',
  params: { quantidade: [6, 'pedras'], raio: [2.5, 'espalhamento (m)'], cor: ['#8e8e95', 'cor'], semente: [7, 'arranjo'] },
  variants: { marte: { cor: '#a5532f' }, grande: { quantidade: 10, raio: 5 } },
  make(g, p) {
    const R = rng(p.semente);
    for (let i = 0; i < p.quantidade; i++) {
      const a = R() * Math.PI * 2, d = R() * p.raio, s = 0.2 + R() * 0.6;
      mesh(ico(0), p.cor, { pos: [Math.cos(a) * d, s * 0.62, Math.sin(a) * d], scale: [s, s * 0.7, s * 0.9], rot: [0, R() * 3, 0], parent: g });
    }
  },
});

// ---------- rover ----------
register('rover', {
  category: 'espaco',
  label: 'Rover (jipe robô)',
  description: 'Jipe robô de 6 rodas (estilo Curiosity/Perseverance) com mastro de câmera que gira (update) e braço robótico. As rodas giram ao mover ("movimentos").',
  params: { cor: ['#f4f4ef', 'corpo'], velocidade: [30, 'graus/s do giro da câmera'] },
  variants: { dourado: { cor: '#d9a93c' } },
  make(g, p) {
    for (const x of [-1.1, 1.1]) for (const z of [-1.1, 0, 1.1]) wheel(g, x, 0.38, z, 0.38, 0.3, '#3a3d44', '#9aa3ad');
    for (const x of [-1.1, 1.1]) mesh(rbox(0.12, 0.12, 2.4, 0.02), '#7b8794', { pos: [x, 0.85, 0], parent: g });
    bx(g, p.cor, 1.8, 0.6, 2.4, 0, 0.85, 0);
    bx(g, '#2b2f36', 1.6, 0.06, 1.2, 0, 1.45, -0.5);
    const mastro = new THREE.Group();
    mastro.position.set(0.6, 1.45, 0.9);
    g.add(mastro);
    mesh(cylinder(0.06, 0.06, 1.2, 6), '#c9ced6', { pos: [0, 0.6, 0], parent: mastro });
    const cab = new THREE.Group();
    cab.position.y = 1.25;
    mastro.add(cab);
    mesh(rbox(0.45, 0.25, 0.25, 0.04), '#c9ced6', { parent: cab });
    mesh(cylinder(0.07, 0.07, 0.06, 8), '#1d2a44', { pos: [0.1, 0, 0.14], rot: [Math.PI / 2, 0, 0], parent: cab });
    mesh(cylinder(0.07, 0.07, 0.06, 8), '#1d2a44', { pos: [-0.1, 0, 0.14], rot: [Math.PI / 2, 0, 0], parent: cab });
    mesh(rbox(0.1, 0.1, 1.0, 0.02), '#c9ced6', { pos: [-0.6, 1.0, 1.55], rot: [0.5, 0, 0], parent: g });
    g.userData.update = (t) => { cab.rotation.y = Math.sin(p.velocidade * t * DEG) * 0.9; };
    g.userData.update(0);
  },
});

// ---------- módulo lunar ----------
register('modulo_lunar', {
  category: 'espaco',
  label: 'Módulo lunar',
  description: 'Módulo de pouso lunar (estilo Apollo): base dourada octogonal com 4 pernas e cabine prateada no topo. "acesa": true liga a chama do motor de descida/subida.',
  params: { acesa: [false, 'chama do motor'] },
  make(g, p) {
    for (let i = 0; i < 4; i++) {
      const a = (i / 4) * Math.PI * 2 + Math.PI / 4;
      const x = Math.cos(a) * 2.2, z = Math.sin(a) * 2.2;
      const topo = new THREE.Vector3(x * 0.55, 2.0, z * 0.55);
      const pe = new THREE.Vector3(x, 0.12, z);
      const perna = mesh(cylinder(0.07, 0.07, topo.distanceTo(pe), 6), '#c9ced6', { parent: g });
      perna.position.copy(topo).add(pe).multiplyScalar(0.5);
      perna.quaternion.setFromUnitVectors(new THREE.Vector3(0, 1, 0), topo.clone().sub(pe).normalize());
      cyl(g, '#c9ced6', 0.35, 0.35, 0.08, x, 0, z, 10);
    }
    mesh(new THREE.CylinderGeometry(1.5, 1.5, 1.4, 8), '#d9a93c', { pos: [0, 2.1, 0], parent: g });
    mesh(new THREE.DodecahedronGeometry(1.3, 0), '#c9ced6', { pos: [0, 3.6, 0], scale: [1, 0.8, 1], parent: g });
    mesh(rbox(0.5, 0.35, 0.05, 0.02), '#1d2a44', { pos: [0.4, 3.7, 1.08], rot: [-0.2, 0.3, 0], parent: g });
    mesh(rbox(0.5, 0.35, 0.05, 0.02), '#1d2a44', { pos: [-0.4, 3.7, 1.08], rot: [-0.2, -0.3, 0], parent: g });
    mesh(new THREE.SphereGeometry(0.4, 10, 5, 0, Math.PI * 2, 0, 1.2), '#f4f4ef', { pos: [0.8, 4.6, -0.3], rot: [-0.6, 0, 0.3], parent: g });
    cyl(g, '#3a3d44', 0.3, 0.5, 0.6, 0, 0.9, 0, 10);
    const fogo = chama(g, 0.5, 2.2, 0.9);
    g.userData.update = (t) => fogo(t, p.acesa);
    g.userData.update(0);
  },
});

// ---------- torre de lançamento ----------
register('torre_lancamento', {
  category: 'espaco',
  label: 'Torre de lançamento',
  description: 'Torre de treliça vermelha e cinza com braços de acesso, para ficar ao lado do "foguete" (a ~4 m dele, no eixo X) na plataforma de lançamento. Base de concreto inclusa.',
  params: { altura: [28, 'altura (m)'], cor: ['#c0392b', 'cor da treliça'] },
  make(g, p) {
    bx(g, '#9aa0a6', 14, 1, 10, 3, 0, 0, 0.05);
    const h = p.altura;
    for (const x of [-1, 1]) for (const z of [-1, 1]) mesh(rbox(0.25, h, 0.25, 0.02), p.cor, { pos: [6 + x * 1.2, 1 + h / 2, z * 1.2], parent: g });
    for (let y = 3; y < h; y += 2.5) {
      for (const z of [-1.2, 1.2]) mesh(rbox(2.6, 0.15, 0.15, 0.01), '#7b8794', { pos: [6, 1 + y, z], parent: g });
      for (const x of [-1.2, 1.2]) mesh(rbox(0.15, 0.15, 2.6, 0.01), '#7b8794', { pos: [6 + x, 1 + y, 0], parent: g });
    }
    for (const y of [h * 0.55, h * 0.82]) mesh(rbox(3.6, 0.35, 0.8, 0.03), '#7b8794', { pos: [3.3, 1 + y, 0], parent: g });
    bx(g, '#5f6670', 3, 1.2, 3, 6, 1 + h, 0);
  },
});

// ---------- antena parabólica ----------
register('antena_parabolica', {
  category: 'espaco',
  label: 'Antena parabólica / radiotelescópio',
  description: 'Antena parabólica grande sobre um pedestal, que varre o céu devagar (update). Para comunicação com sondas e radioastronomia.',
  params: { raio: [3, 'raio do prato (m)'], velocidade: [10, 'graus/s'] },
  variants: { grande: { raio: 6 } },
  make(g, p) {
    const s = p.raio / 3;
    cyl(g, '#d9dde3', 0.6 * s, 0.9 * s, 3 * s, 0, 0, 0, 10);
    const giro = new THREE.Group();
    giro.position.y = 3.2 * s;
    g.add(giro);
    const incl = new THREE.Group();
    giro.add(incl);
    const prato = malha(new THREE.SphereGeometry(p.raio, 18, 6, 0, Math.PI * 2, 0, 0.75), matEsp('#f4f4ef', { side: THREE.DoubleSide, roughness: 0.8 }), { pos: [0, -p.raio * 0.8, 0], parent: incl });
    prato.rotation.x = Math.PI;
    prato.position.y = p.raio * 0.95;
    mesh(cylinder(0.05 * s, 0.05 * s, 2.4 * s, 5), '#7b8794', { pos: [0, 1.2 * s, 0], parent: incl });
    mesh(sphere(0.18 * s), '#3a3d44', { pos: [0, 2.4 * s, 0], parent: incl });
    g.userData.update = (t) => { giro.rotation.y = Math.sin(p.velocidade * t * DEG * 0.3) * 1.2; incl.rotation.x = -0.6 + 0.2 * Math.sin(t * 0.3); };
    g.userData.update(0);
  },
});

// ---------- telescópio espacial ----------
register('telescopio_espacial', {
  category: 'espaco',
  label: 'Telescópio espacial',
  description: 'Telescópio espacial (estilo James Webb): espelho de hexágonos dourados sobre um grande escudo solar em camadas. Gira devagar (update). Use flutuando, com câmera "geral".',
  params: { velocidade: [6, 'graus/s'] },
  make(g, p) {
    const c = new THREE.Group();
    c.position.y = 4;
    g.add(c);
    for (let k = 0; k < 4; k++) {
      const esc = mesh(new THREE.CylinderGeometry(6 - k * 0.3, 6 - k * 0.3, 0.05, 6), k % 2 ? '#d7c6f0' : '#c9b4e8', { pos: [0, -1.5 + k * 0.25, 0], scale: [1.4, 1, 0.8], parent: c });
      esc.castShadow = false;
    }
    const espelho = new THREE.Group();
    espelho.position.set(0, 1.4, 0);
    espelho.rotation.x = -1.2;
    c.add(espelho);
    const hx = new THREE.CylinderGeometry(0.62, 0.62, 0.12, 6);
    const ouro = matEsp('#e8b93c', { metalness: 0.7, roughness: 0.25, emissive: '#7a5a10', emissiveIntensity: 0.25 });
    const cel = [[0, 0], [1.07, 0.62], [1.07, -0.62], [-1.07, 0.62], [-1.07, -0.62], [0, 1.24], [0, -1.24], [2.14, 0], [-2.14, 0], [1.07, 1.86], [-1.07, 1.86], [1.07, -1.86], [-1.07, -1.86], [2.14, 1.24], [-2.14, 1.24], [2.14, -1.24], [-2.14, -1.24], [0, 2.48]];
    for (const [x, z] of cel) malha(hx, ouro, { pos: [x, 0, z], rot: [0, Math.PI / 6, 0], parent: espelho });
    for (const sx of [-1, 1]) mesh(cylinder(0.04, 0.04, 3, 5), '#7b8794', { pos: [sx * 0.8, 1.5, 0.4], rot: [0, 0, sx * 0.25], parent: espelho });
    mesh(rbox(0.5, 0.5, 0.5, 0.04), '#3a3d44', { pos: [0, 3, 0.2], parent: espelho });
    g.userData.update = (t) => { c.rotation.y = p.velocidade * t * DEG; };
    g.userData.update(0);
  },
});
