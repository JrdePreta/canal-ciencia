# Canal de ciência automatizado

Todo dia, sem ninguém mexer:

1. Escolhe um vídeo ou episódio novo da NASA (domínio público), alternando entre as fontes.
2. Transcreve o áudio (Whisper).
3. **Vídeo longo animado** (6 a 8 min): a IA escreve um roteiro completo a partir do episódio, dividido em 6 capítulos narrados em português. Cada capítulo vira uma animação 3D horizontal, e no fim eles são juntados num vídeo só, com thumbnail e capítulos na descrição.
4. **5 Shorts em animação 3D**: a IA tira do episódio 5 ideias diferentes, escreve uma narração em português para cada uma e monta as cenas no motor 3D da pasta `kit3d/` (astronautas, foguetes, planetas, rovers, satélites). A voz é grátis (Kokoro) e as legendas aparecem palavra por palavra.
5. Envia tudo para o YouTube já **agendado**:

| Vídeo | Horário (Brasília) |
|---|---|
| Short 1 | 08:45 |
| Short 2 | 12:15 |
| Short 3 | 15:00 |
| Short 4 | 17:30 |
| Vídeo longo | 19:00 |
| Short 5 | 21:00 |

A rotina roda no **GitHub Actions** às 04:30, em três etapas:

| Etapa | O que faz | Tempo |
|---|---|---|
| preparar | episódio, transcrição, roteiros, vozes e cenas do longo e dos Shorts | 30–60 min |
| render (×11, ao mesmo tempo) | desenha cada capítulo do longo e cada Short quadro a quadro | 20–90 min cada |
| publicar | junta os capítulos do longo e agenda no YouTube | ~5 min |

Se um Short falhar, os outros e o vídeo longo saem mesmo assim. Se algo der errado, o GitHub manda um e-mail.

**O repositório precisa ser público.** O render 3D gasta umas 2–3 h de máquina por dia, bem acima dos 2.000 min/mês do plano gratuito para repositórios privados. Em repositório público os minutos são ilimitados, e as chaves (secrets) continuam escondidas.

### Como os Shorts 3D são feitos
Para cada ideia, a IA escreve o `storyboard.json` (cenas, personagens, câmera, efeitos) lendo o catálogo do kit. O validador do kit confere o storyboard. Se reprovar, a IA recebe a lista de erros e corrige, em até 3 tentativas. Se ainda assim falhar, entra um storyboard de reserva pronto (Lua, órbita, laboratório, lançamento, Marte) para o Short não se perder. Para ver o que foi gerado, baixe o pacote `lote` da execução: lá estão a narração, as frases com o tempo e o storyboard de cada Short.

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
