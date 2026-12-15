### Alteração 1

> *Expandir a funcionalidade de transcrição de áudio existente para suportar múltiplos provedores além da OpenAI (ex.: Groq, Deepgram e AssemblyAI). O sistema deve permitir selecionar qual provedor usar via configuração (e/ou por requisição), padronizar o formato de retorno da transcrição e o tratamento de erros entre provedores, e manter compatibilidade total com o comportamento atual da OpenAI. Esta entrega compõe a versão 0.2.0 da aplicação."*

`SPEECH_PROVIDER_API_KEY` é o segredo do serviço de voz; o PodPost não gera essa chave. **Do jeito que está configurado agora, o app espera uma API compatível com a OpenAI** 

**Alternativas gratuitas ou com cota gratuita:** o Google Cloud Text-to-Speech oferece até **4 milhões de caracteres por mês** nos modelos Standard e WaveNet, mas exige ativar o faturamento e cobra o excedente. O ElevenLabs anuncia um plano gratuito com **10 mil créditos mensais**. Nenhum dos dois pode ser usado apenas trocando a chave: o PodPost ainda não implementa os formatos de API deles. [Preços do Google Cloud TTS](https://cloud.google.com/text-to-speech/pricing) · [Preços do ElevenLabs](https://elevenlabs.io/pricing)

Para evitar custo por uso, também é possível hospedar um modelo de voz de código aberto; nesse caso, você paga pelo computador/servidor e precisa adaptar a integração. Em resumo: **OpenAI é o caminho para testar a configuração atual; as opções gratuitas exigem mudanças no PodPost.**

### Alteração 2

Melhorar interface gráfica

### Alteração 3

Esteira de deploy em ambiente de prd.

Usar **Oracle Cloud Always Free + k3s** (US$ 0 dentro da cota: até 2 OCPU e 12 GB de RAM em Arm). Menor custo e mantém Kubernetes, mas você administra a VM, o cluster, atualizações e backups. É um nó único, sem alta disponibilidade; a Oracle pode recuperar VMs consideradas ociosas e pode haver falta de capacidade. Cota e condições