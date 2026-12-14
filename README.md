# Canal de ciência automatizado

Todo dia, sem ninguém mexer:

1. Escolhe um vídeo ou episódio novo da NASA (domínio público), alternando entre as fontes.
2. Transcreve o áudio (Whisper).
3. **2 Shorts por dia em animação 3D HD (1080×1920)**: a IA tira do episódio ideias diferentes e escreve a narração em português.
4. **Vídeo longo animado (6 a 8 min, 1920×1080) na quarta e no domingo**, em 6 capítulos narrados, com thumbnail e capítulos na descrição.
5. Para montar as cenas, a IA só escolhe o **tipo de cena** de cada trecho (apresentador, objeto, lançamento, órbita, dentro da estação, Lua, Marte, comparação, alerta, conversa, destaque, pensando); a câmera, o enquadramento e o movimento vêm de cenas-modelo prontas (`pipeline/diretor.py`). Se a IA falhar, uma regra automática escolhe as cenas, e o vídeo sai do mesmo jeito.
6. Os personagens têm vida própria: boca seguindo a voz, piscar, olhar, sobrancelhas, humor por frase e gravidade zero na estação.
7. Envia tudo para o YouTube já **agendado**: Shorts às 12:15 e 17:30, vídeo longo às 19:00.

A rotina roda no **GitHub Actions** à 01:30 (reserva às 04:30), em três etapas:

| Etapa | O que faz | Tempo |
|---|---|---|
| preparar | episódio, transcrição, roteiros, vozes e cenas do longo e dos Shorts | 30–60 min |
| render (até 20 ao mesmo tempo) | cada vídeo é dividido em pedaços de 12 s, desenhados em máquinas separadas | ~20–30 min cada pedaço |
| publicar | junta os pedaços e os capítulos e agenda no YouTube | ~5 min |

Se um Short falhar, os outros e o vídeo longo saem mesmo assim. Se algo der errado, o GitHub manda um e-mail.

**O repositório precisa ser público.** O render 3D gasta umas 2–3 h de máquina por dia, bem acima dos 2.000 min/mês do plano gratuito para repositórios privados. Em repositório público os minutos são ilimitados, e as chaves (secrets) continuam escondidas.

### Como as cenas são feitas
Para cada vídeo, a narração é dividida em trechos de 3 a 5 segundos. A IA escolhe o tipo de cena de cada trecho, o que aparece e o humor; o `pipeline/diretor.py` transforma isso num `storyboard.json` com câmera e composição prontas, e o validador do kit confere desenhando um quadro de cada cena. Para ver o que foi gerado, baixe o pacote `lote` da execução: lá estão a narração, as frases com o tempo e o storyboard de cada vídeo.

Para voltar ao modo antigo (trechos legendados do episódio), troque `modo: "3d"` por `modo: "recorte"` em `config.yaml`, em `shorts` e/ou em `video_longo`. Se algum capítulo do longo falhar, o vídeo sai sem ele (desde que pelo menos 60% dos capítulos fiquem prontos).

## Personalizar
Tudo fica no `config.yaml`:
- **Canal**: nome, @handle e aviso que vai na descrição.
- **Horários**: horários de publicação de cada vídeo.
- **Durações**: tamanho do vídeo longo e dos Shorts.
- **Shorts**: quantidade, modo (`3d` ou `recorte`), voz (`pm_alex`, `pf_dora`, `pm_santa`) e velocidade da fala.
- **Fontes**: lista de podcasts.

**Para adicionar um podcast**, inclua o RSS na lista `fontes`. Só entram fontes com uso liberado (domínio público, Creative Commons com atribuição ou autorização por escrito do produtor). Guarde a prova da autorização.

## Testar sem publicar
Em **Actions → Publicação diária → Run workflow**, deixe marcado "Só gerar os vídeos". Quando terminar, baixe o pacote `saida-...` no fim da página da execução (tem o vídeo longo e os Shorts).

## Cuidados que já estão no código
- **Crédito e licença**: toda descrição traz a fonte, a licença, o link do episódio completo e o trecho usado.
- **Sem vínculo com a NASA**: o aviso deixa claro que o canal é independente. O logo da NASA não é usado, e as thumbnails não mostram pessoas.
- **Imagens**: imagens marcadas com copyright de terceiros na biblioteca da NASA são descartadas automaticamente.
- **Valor próprio**: tradução, legendas, curadoria e contextualização.
