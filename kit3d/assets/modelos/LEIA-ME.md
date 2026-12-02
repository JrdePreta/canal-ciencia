# Modelos 3D importados (GLB/glTF)

Esta pasta recebe modelos 3D de pacotes de fora do kit (Kenney, Quaternius, KayKit, Poly Pizza...) para completar o que os assets nativos não têm: animais, móveis, trens, barcos, plantações etc. Depois de indexados, eles aparecem no catálogo e o agente usa como qualquer outro objeto do storyboard.

## Começo rápido

1. Crie uma pasta por pacote e copie os arquivos `.glb` ou `.gltf` para ela, junto com os `.bin` e as texturas que vierem ao lado:

   ```
   assets/modelos/
     kaykit-cidade/        ← os .gltf, os .bin e a textura .png do pacote
     quaternius-fazenda/   ← os .glb do pacote
   ```

2. Rode:

   ```bash
   npm run modelos
   ```

   Na primeira vez ele cria um `pacote.json` em cada pasta, mede todos os modelos, lista as animações, grava o índice `modelos.json` e atualiza o catálogo (`catalog/RESUMO.md`).

3. Abra o `pacote.json` de cada pasta, ajuste os campos abaixo e rode `npm run modelos` de novo.

4. Confira no navegador: `npm run preview` → **Cenário** → categoria **Modelos 3D importados**. Marque "Mostrar escala" para comparar com o boneco do kit (1,72 m).

## pacote.json

```json
{
  "nome": "KayKit City Builder Bits",
  "fonte": "https://github.com/KayKit-Game-Assets/KayKit-City-Builder-Bits-1.0",
  "licenca": "CC0",
  "credito": "",
  "escala": 5,
  "girar": 0
}
```

| Campo | O que é |
|---|---|
| `escala` | quanto multiplicar para o modelo ficar em metros. A saída do `npm run modelos` mostra a altura típica do pacote: uma casa tem uns 5–8 m, um carro uns 1,5 m de altura, um adulto 1,72 m. O KayKit City Builder Bits, por exemplo, fica certo com `5`. |
| `girar` | graus (0, 90, 180 ou -90) para a frente dos modelos apontar para +Z, como no kit. Se no preview o modelo aparece de costas, use `180`. |
| `licenca` | a licença do pacote (CC0, CC-BY 4.0...). |
| `credito` | o texto de crédito exigido quando a licença não é CC0. O catálogo avisa o agente para pôr esse crédito na descrição do vídeo. |

## No storyboard

```json
{ "id": "taxi", "asset": "modelo", "params": { "arquivo": "kaykit-cidade/car_taxi" }, "pos": [-12, 1.5],
  "movimentos": [{ "de": 0.3, "ate": 3.8, "para": [12, 1.5] }] }
```

Parâmetros opcionais: `altura` ou `largura` (tamanho final em metros), `girar` (corrige a frente de um modelo só), `animacao` (`Walk`, `Run`, `Idle`... ou `nenhuma`), `velocidade` e `fase`. A referência completa está em `docs/storyboard.md` e na seção 9 do `catalog/CATALOG.md`.

## Onde achar pacotes

| Fonte | Licença | Formato | Observação |
|---|---|---|---|
| Kenney (kenney.nl) | CC0 | GLB/glTF | use a pasta `Models/GLB format` |
| Quaternius (quaternius.com) | CC0 | glTF/GLB nos pacotes novos | pacotes antigos só têm FBX/Blend: abra no Blender e exporte como glTF 2.0 (.glb), com "Animation" marcado |
| KayKit (kaylousberg.itch.io e GitHub) | CC0 | glTF | copie a pasta `gltf` inteira (.gltf, .bin e a textura) |
| Poly Pizza (poly.pizza) | a maioria CC-BY | GLB | exige crédito: preencha `licenca` e `credito` |

Prefira CC0 para canais monetizados. Confira a licença de cada pacote antes de publicar.

## Limites

- Compressão Draco ou Meshopt não é suportada: reexporte o modelo sem compressão (no Blender, desmarque "Compression").
- Modelos importados não têm etapas de obra (`etapa`) e as rodas não giram. Para isso, use os assets nativos.
- Personagens importados fazem só as animações do próprio arquivo: não falam, não mudam de expressão e não usam os clips do kit.
- O `modelos.json` é gerado: não edite à mão. Mudou arquivo ou `pacote.json`? Rode `npm run modelos`.
