# Neurorradio · Guia de estudo

Guia de estudo de neurorradiologia que acompanha o **Osborn Encéfalo**. São 239 sessões de segunda a sexta, cada uma com resumo próprio, atualizações da literatura, links de casos reais, questões com revisão espaçada e um podcast de 10 a 15 minutos.

Site: https://rafaelsommer1.github.io/neurorradio/

> Material de estudo entre colegas, sem fins comerciais. Os resumos e as questões são textos próprios e não substituem o livro. Confira sempre as condutas nas fontes originais.

## Como funciona

- `index.html` é o app inteiro. É um site estático, publicado pelo GitHub Pages.
- `data/plano.json` traz o cronograma (capítulos, páginas e datas sugeridas).
- `data/sessoes/AAAA-MM-DD.json` tem o conteúdo de cada sessão, com questões e roteiro do podcast. Uma tarefa agendada publica as sessões novas toda noite.
- `data/audio.json` é o índice dos MP3 dos podcasts. Os arquivos ficam na release `audio` do repositório.
- O progresso fica no aparelho (localStorage). Com o login configurado, também sincroniza pelo Supabase.

## Configuração

### 1. Login (Supabase, opcional)

1. Crie um projeto em https://supabase.com (plano gratuito).
2. No **SQL Editor**, rode o conteúdo de `supabase/schema.sql`.
3. Em **Authentication → URL Configuration**, coloque `https://rafaelsommer1.github.io/neurorradio/` em *Site URL* e em *Redirect URLs*.
4. Em **Project Settings → API**, copie a *Project URL* e a chave *anon public* para o arquivo `config.js`.

### 2. Áudio dos podcasts (Google Cloud Text-to-Speech, opcional)

1. Crie um projeto em https://console.cloud.google.com e ative a **Cloud Text-to-Speech API**. É preciso ativar o faturamento, mas o uso previsto fica dentro da cota gratuita mensal. Crie um alerta de orçamento de 1 dólar.
2. Em **APIs e serviços → Credenciais**, crie uma **chave de API** e restrinja a chave à Text-to-Speech API.
3. No GitHub: **Settings → Secrets and variables → Actions → New repository secret**, com o nome `GOOGLE_TTS_API_KEY`.
4. Opcional: em *Variables*, defina `VOZ_A` e `VOZ_B` para trocar as vozes. O padrão é `pt-BR-Chirp3-HD-Kore` e `pt-BR-Chirp3-HD-Charon`. Se a voz Chirp não estiver disponível, o script usa as Neural2 automaticamente.
5. Em **Actions → Gerar áudio dos podcasts → Run workflow**, gere os episódios que já existem. Depois disso, cada sessão nova dispara a geração sozinha.
