# Canal de ciência automatizado

Todo dia, sem ninguém mexer:

1. Lê os feeds dos podcasts liberados (por padrão, os três podcasts da NASA, que são de domínio público).
2. Escolhe um episódio novo ou, se não houver, um do acervo, alternando entre os podcasts.
3. Transcreve o áudio (Whisper).
4. O Claude escolhe o melhor trecho para um **vídeo longo** (8 a 20 min) e **4 Shorts** (30 a 59 s), escreve títulos, descrições e tags e traduz as falas para português.
5. Monta os vídeos: imagem da NASA Image Library (domínio público), onda sonora animada e legendas em PT-BR queimadas no vídeo. Gera também a thumbnail do vídeo longo.
6. Envia tudo para o YouTube já **agendado**:

| Vídeo | Horário (Brasília) |
|---|---|
| Short 1 | 08:45 |
| Short 2 | 12:15 |
| Short 3 | 17:30 |
| Vídeo longo | 19:00 |
| Short 4 | 21:00 |

A rotina roda de graça no **GitHub Actions** às 04:30. Se algo der errado, o GitHub manda um e-mail para você.

Cada execução leva de 40 a 60 minutos. Um repositório privado no plano gratuito tem 2.000 minutos por mês, o que fica no limite. Se faltar, há duas saídas:
- Tornar o repositório **público**: os minutos ficam ilimitados e as senhas (secrets) continuam protegidas.
- Trocar `whisper: "small"` por `"base"` no `config.yaml`, o que deixa a transcrição mais rápida.

## Personalizar
Tudo fica no `config.yaml`:
- **Canal**: nome, @handle e aviso que vai na descrição.
- **Horários**: horários de publicação de cada vídeo.
- **Durações**: tamanho do vídeo longo e dos Shorts.
- **Fontes**: lista de podcasts.

**Para adicionar um podcast**, inclua o RSS na lista `fontes`. Só entram fontes com uso liberado (domínio público, Creative Commons com atribuição ou autorização por escrito do produtor). Guarde a prova da autorização.

## Testar sem publicar
Em **Actions → Publicação diária → Run workflow**, deixe marcado "Só gerar os vídeos". Quando terminar, baixe o pacote `saida-...` no fim da página da execução.

## Cuidados que já estão no código
- **Crédito e licença**: toda descrição traz a fonte, a licença, o link do episódio completo e o trecho usado.
- **Sem vínculo com a NASA**: o aviso deixa claro que o canal é independente. O logo da NASA não é usado, e as thumbnails não mostram pessoas.
- **Imagens**: imagens marcadas com copyright de terceiros na biblioteca da NASA são descartadas automaticamente.
- **Valor próprio**: tradução, legendas, curadoria e contextualização.
