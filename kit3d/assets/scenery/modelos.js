// Modelos 3D importados (GLB/glTF) de pacotes externos: Kenney, Quaternius, KayKit, Poly Pizza...
//
// Os arquivos ficam em assets/modelos/<pacote>/ e são indexados em assets/modelos/modelos.json por
// `npm run modelos`. No storyboard: { "asset": "modelo", "params": { "arquivo": "<pacote>/<nome>" } }.
//
// O player carrega os arquivos usados ANTES de montar as cenas (preloadModelos). Depois disso o asset
// monta uma cópia na hora, como qualquer outro (makeScenery é síncrono). Sem o arquivo carregado
// (ferramentas no Node: catálogo, validador, check) ele vira uma caixa do mesmo tamanho, para medir e validar.
//
// Cada cópia segue as convenções do kit: metros, origem no centro da base (y = 0 é o chão), frente para +Z.
// A escala e o giro de cada pacote vêm do pacote.json da pasta (copiados para o modelos.json).

import * as THREE from 'three';
import { clone as clonarComEsqueleto } from 'three/addons/utils/SkeletonUtils.js';
import { register, CATEGORIES, bx } from './kit.js';

const DEG = Math.PI / 180;
const BASE_PADRAO = '/assets/modelos/';
const noNavegador = typeof document !== 'undefined';

CATEGORIES.modelos = 'Modelos 3D importados (GLB/glTF)';

const CACHE = new Map(); // id do modelo → { scene, animations }
let MANIFESTO = null;

/** "kaykit/building_A", "./assets/modelos/kaykit/building_A.gltf" e "kaykit\building_A" viram "kaykit/building_A". */
export function normalizarModelo(arquivo) {
  return String(arquivo || '').trim().replace(/\\/g, '/').replace(/^\.?\//, '').replace(/^assets\/modelos\//, '')
    .replace(/\.(glb|gltf)$/i, '');
}

/** Define o índice (conteúdo de assets/modelos/modelos.json). As ferramentas do Node chamam isto ao iniciar. */
export function definirManifesto(m) {
  MANIFESTO = m && Array.isArray(m.modelos) ? m : null;
}

export function manifestoModelos() {
  return MANIFESTO;
}

export function infoModelo(arquivo) {
  const id = normalizarModelo(arquivo);
  return (id && MANIFESTO?.modelos.find((m) => m.arquivo === id)) || null;
}

const pacoteDe = (info) => (info && MANIFESTO?.pacotes?.[info.pacote]) || {};

/**
 * Escolhe a animação embutida pelo nome pedido (sem diferenciar maiúsculas; aceita parte do nome).
 * Retorna o nome encontrado, null (sem animação: "nenhuma", ou "" num modelo sem Idle) ou undefined (não existe).
 */
export function acharAnimacao(nomes, pedido) {
  const n = String(pedido ?? '').trim().toLowerCase();
  if (!nomes.length || n === 'nenhuma') return null;
  const low = nomes.map((x) => x.toLowerCase());
  if (!n) {
    const i = low.findIndex((x) => /idle|parad|repouso/.test(x));
    return i >= 0 ? nomes[i] : null;
  }
  let i = low.indexOf(n);
  if (i < 0) i = low.findIndex((x) => x.split('|').pop() === n);
  if (i < 0) i = low.findIndex((x) => x.includes(n));
  return i >= 0 ? nomes[i] : undefined;
}

/** Carrega o índice (modelos.json). Sem ele, os modelos ainda abrem pelo caminho, mas sem escala/giro do pacote. */
export async function carregarManifesto(base = BASE_PADRAO) {
  if (MANIFESTO) return MANIFESTO;
  try {
    const r = await fetch(`${base}modelos.json`, { cache: 'no-store' });
    if (r.ok) definirManifesto(await r.json());
  } catch { /* sem índice */ }
  return MANIFESTO;
}

/**
 * Carrega (no navegador) os arquivos dos modelos pedidos. Chame antes de makeScenery('modelo', ...).
 * Com { tolerante: true } não interrompe no primeiro erro: devolve a lista de falhas [{ id, erro }].
 */
export async function preloadModelos(arquivos, { base = BASE_PADRAO, tolerante = false } = {}) {
  await carregarManifesto(base);
  const ids = [...new Set(arquivos.map(normalizarModelo).filter(Boolean))].filter((id) => !CACHE.has(id));
  const falhas = [];
  if (!ids.length) return falhas;
  const { GLTFLoader } = await import('three/addons/loaders/GLTFLoader.js');
  const loader = new GLTFLoader();
  const url = (caminho) => base + caminho.split('/').map(encodeURIComponent).join('/');
  await Promise.all(ids.map(async (id) => {
    const info = infoModelo(id);
    const tentativas = info ? [info.caminho] : [`${id}.glb`, `${id}.gltf`];
    let ultimo = null;
    for (const caminho of tentativas) {
      try {
        const gltf = await loader.loadAsync(url(caminho));
        CACHE.set(id, { scene: gltf.scene, animations: gltf.animations || [] });
        return;
      } catch (e) { ultimo = e; }
    }
    const dica = info ? '' : ' Ele não está no assets/modelos/modelos.json: confira o nome no catálogo ou rode "npm run modelos".';
    const erro = `Não consegui carregar o modelo "${id}" (${ultimo?.message || 'arquivo não encontrado'}).${dica}`;
    if (!tolerante) throw new Error(erro);
    falhas.push({ id, erro });
  }));
  return falhas;
}

register('modelo', {
  category: 'modelos',
  label: 'Modelo 3D importado',
  description: 'Modelo 3D de um pacote externo (GLB/glTF) em assets/modelos: escolha o arquivo na seção "Modelos 3D importados" do catálogo; tamanho em metros, base no chão e frente para +Z já acertados pelo pacote',
  params: {
    arquivo: ['', 'modelo no formato "pacote/nome" (lista na seção "Modelos 3D importados" do catálogo)'],
    altura: [0, 'força a altura final em metros (0 = tamanho do pacote)'],
    largura: [0, 'força a largura final (eixo X) em metros, se não houver "altura" (0 = tamanho do pacote)'],
    girar: [0, 'graus extras para acertar a frente do modelo (somados ao giro do pacote)'],
    animacao: ['', 'animação embutida no arquivo ("" = Idle, se houver; "nenhuma" = parado)'],
    velocidade: [1, 'velocidade da animação embutida'],
    fase: [0, 'segundos de adiantamento da animação (para cópias não ficarem sincronizadas)'],
  },
  variants: {},
  make(g, p) {
    const id = normalizarModelo(p.arquivo);
    const info = id ? infoModelo(id) : null;
    const pac = pacoteDe(info);
    const fonte = id ? CACHE.get(id) : null;
    if (id && !fonte && noNavegador) {
      throw new Error(`O modelo "${id}" não foi carregado. Ele está em assets/modelos e no catálogo (npm run modelos)?`);
    }

    let raiz;
    let clip = null;
    if (fonte) {
      raiz = clonarComEsqueleto(fonte.scene);
      raiz.traverse((o) => {
        if (!o.isMesh) return;
        // material próprio por cópia: "opacidade" de um objeto não vaza para as outras cópias
        o.material = Array.isArray(o.material) ? o.material.map((m) => m.clone()) : o.material.clone();
        if (o.isSkinnedMesh) o.frustumCulled = false; // a caixa do esqueleto parado engana o recorte da câmera
      });
      const nome = acharAnimacao(fonte.animations.map((a) => a.name), p.animacao);
      if (nome === undefined) {
        throw new Error(`A animação "${p.animacao}" não existe em "${id}". Opções: ${fonte.animations.map((a) => a.name).join(', ') || 'nenhuma'}.`);
      }
      clip = nome ? fonte.animations.find((a) => a.name === nome) : null;
    } else {
      // caixa do tamanho do arquivo (medido por npm run modelos): é o que as ferramentas do Node enxergam
      const [x, y, z] = info?.tamanho || [1, 1, 1];
      raiz = new THREE.Group();
      bx(raiz, '#c9ced6', x, y, z, 0, 0, 0, Math.min(x, y, z) * 0.04);
    }

    let mixer = null;
    if (clip) {
      mixer = new THREE.AnimationMixer(raiz);
      mixer.clipAction(clip).play();
      mixer.setTime(Math.max(0, p.fase || 0));
    }

    // giro do pacote + extra, escala para metros (ou altura/largura pedidas), base no chão e centro em x/z
    const pivo = new THREE.Group();
    pivo.add(raiz);
    pivo.rotation.y = ((pac.girar || 0) + (p.girar || 0)) * DEG;
    const caixa = new THREE.Box3();
    const medir = () => { pivo.updateMatrixWorld(true); return caixa.setFromObject(pivo); };
    const tam = medir().getSize(new THREE.Vector3());
    let s = pac.escala || 1;
    if (p.altura > 0 && tam.y > 0) s = p.altura / tam.y;
    else if (p.largura > 0 && tam.x > 0) s = p.largura / tam.x;
    pivo.scale.setScalar(s);
    const c = medir().getCenter(new THREE.Vector3());
    pivo.position.set(-c.x, -caixa.min.y, -c.z);
    g.add(pivo);
    g.userData.modelo = id || null;

    if (mixer) {
      const vel = p.velocidade ?? 1;
      const fase = p.fase || 0;
      // função pura de t (o render desenha quadros fora de ordem): setTime zera e avança até o instante pedido
      g.userData.update = (t) => { mixer.setTime(Math.max(0, t * vel + fase)); };
    }
  },
});
