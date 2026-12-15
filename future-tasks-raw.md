`SPEECH_PROVIDER_API_KEY` é o segredo do serviço de voz; o PodPost não gera essa chave. **Do jeito que está configurado agora, o app espera uma API compatível com a OpenAI** (`https://api.openai.com/v1`, modelo `gpt-4o-mini-tts`). Para testar sem alterar o código, você precisaria de uma chave da plataforma de API da OpenAI — mas o uso da API é cobrado à parte; uma assinatura do ChatGPT não inclui esse uso.

**Como obter a chave OpenAI:** entre em [API Keys](https://platform.openai.com/api-keys), crie uma chave secreta e configure o faturamento da API em [Billing](https://platform.openai.com/settings/organization/billing/overview). Depois, coloque-a em `.env.local`:

```dotenv
SPEECH_PROVIDER_API_KEY=sua_chave
```

Não a envie pelo chat nem a inclua no Git. Se o app já estiver instalado no Kubernetes, também será preciso atualizar o Secret usado pelo worker. **Atenção:** a documentação da OpenAI informa que `gpt-4o-mini-tts` e a rota de fala atual serão descontinuados em **6 de janeiro de 2027**; essa configuração serve para um teste imediato, mas precisará ser atualizada para continuar funcionando depois dessa data. [Documentação de TTS da OpenAI](https://developers.openai.com/api/docs/guides/text-to-speech) · [Cobrança da API e ChatGPT são separadas](https://help.openai.com/en/articles/9039756-managing-billing-for-chatgpt-and-the-api-platform)

**Alternativas gratuitas ou com cota gratuita:** o Google Cloud Text-to-Speech oferece até **4 milhões de caracteres por mês** nos modelos Standard e WaveNet, mas exige ativar o faturamento e cobra o excedente. O ElevenLabs anuncia um plano gratuito com **10 mil créditos mensais**. Nenhum dos dois pode ser usado apenas trocando a chave: o PodPost ainda não implementa os formatos de API deles. [Preços do Google Cloud TTS](https://cloud.google.com/text-to-speech/pricing) · [Preços do ElevenLabs](https://elevenlabs.io/pricing)

Para evitar custo por uso, também é possível hospedar um modelo de voz de código aberto; nesse caso, você paga pelo computador/servidor e precisa adaptar a integração. Em resumo: **OpenAI é o caminho para testar a configuração atual; as opções gratuitas exigem mudanças no PodPost.**