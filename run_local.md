# Rodar o MVP do PodPost localmente

Este guia sobe o PodPost em um cluster Kubernetes local `kind`, com PostgreSQL,
RabbitMQ, armazenamento S3 local RustFS, API, worker e aplicação web. Os
comandos abaixo devem ser executados a partir da raiz do repositório.

Uma chave válida do provedor de fala configurado (`openai-compatible` ou
`deepgram`) é necessária para o worker ficar pronto e para converter PDFs. A
escolha vale para todo o deploy local; a página informa qual provedor receberá
o texto antes do envio. Não é preciso instalar Python ou Node.js para este
fluxo: os serviços rodam em contêineres.

## 1. Instalar e iniciar os pré-requisitos (macOS)

Instale Docker Desktop e as ferramentas Kubernetes:

```bash
brew install --cask docker
brew install kind kubectl helm
```

Abra o Docker Desktop e espere o mecanismo iniciar:

```bash
open -a Docker
```

Confirme que o Docker está disponível:

```bash
docker info
kind version
kubectl version --client
helm version
```

## 2. Preparar as configurações locais

Crie o arquivo de configuração local e abra-o no TextEdit:

```bash
cp .env.example .env.local
open -e .env.local
```

Em `deploy/local/values.yaml`, mantenha o padrão OpenAI ou selecione Deepgram
para todo o deploy:

```yaml
speechProvider: deepgram
speechModel: aura-2-thalia-en
speechEndpoint: https://api.deepgram.com/v1
providerDisplayName: Deepgram
textProvider: ""
textModel: ""
```

Para OpenAI, mantenha os valores existentes. Em `.env.local`:

1. Defina `SPEECH_PROVIDER_API_KEY` com uma chave válida do provedor selecionado.
2. Gere uma chave local para `RUSTFS_SSE_S3_MASTER_KEY` executando
   `openssl rand -base64 32` no Terminal; substitua o valor de exemplo por ela.

Salve o arquivo. Os outros valores são credenciais descartáveis para o ambiente
local. `.env.local` é ignorado pelo Git; não compartilhe nem faça commit dele.

## 3. Iniciar o ambiente local

Na raiz do repositório, execute:

```bash
./scripts/start-local.sh
```

O script cria o cluster `kind` se necessário, aplica as configurações locais,
inicia PostgreSQL, RabbitMQ e RustFS, constrói e instala API, worker e web, e
inicia o port-forward em segundo plano. Ele aguarda a API responder antes de
terminar. Pode ser executado novamente para reconstruir e atualizar os serviços.

Para conferir os pods:

```bash
kubectl --context kind-podpost get pods --namespace podpost-local
```

## 4. Usar o app no browser

Abra a aplicação:

```bash
open http://localhost:8080
```

Na página, selecione ou arraste um PDF com texto selecionável e inicie a
conversão. O perfil local aceita PDFs de até 20 MB e 30 páginas. A conversão
envia o texto extraído ao provedor de fala configurado e exige uma chave
válida. Deepgram usa o modelo configurado para selecionar voz e não pode ser
combinado com preparação opcional de texto.

Para verificar a API, em outro Terminal:

```bash
curl --fail http://localhost:8080/health/ready
curl --fail http://localhost:8080/api/v1/config
```

## Se algo não iniciar

Confira os pods e os logs dos serviços da aplicação:

```bash
kubectl --context kind-podpost get pods --namespace podpost-local
kubectl --context kind-podpost logs --namespace podpost-local deployment/podpost-api
kubectl --context kind-podpost logs --namespace podpost-local deployment/podpost-worker
```

Se o worker não ficar pronto, confira se `SPEECH_PROVIDER_API_KEY` está
preenchida no `.env.local`, se o modelo e endpoint correspondem ao provedor
selecionado e recrie o Secret com o comando da etapa 3. Para
mais comandos de diagnóstico, testes e detalhes do chart, consulte
[`deploy/local/README.md`](deploy/local/README.md).

## 5. Parar todos os serviços locais

Na raiz do repositório, execute:

```bash
./scripts/stop-local.sh
```

O script encerra o port-forward e remove o cluster `kind` `podpost`, parando
todos os serviços do PodPost. **Isso também apaga os dados locais** armazenados
no cluster, incluindo bancos de dados e arquivos. O Docker Desktop permanece
em execução; outros clusters e contêineres não são afetados.
