# Feature Specification: Multi-Provider Speech Synthesis

**Feature Branch**: `002-multi-provider-transcription`

**Created**: 2026-12-15

**Status**: Draft

**Input**: User description: "Expandir a síntese de fala existente, que converte PDFs em audiolivros, para suportar Deepgram além do provedor atual. A seleção do provedor é feita na configuração de deploy; usuários não escolhem o modelo. Padronizar a saída de áudio e o tratamento de erros, mantendo compatibilidade com OpenAI. Esta entrega compõe a versão 0.2.0."

## Clarifications

### Session 2026-12-15

- Q: A funcionalidade deve ampliar a síntese de fala existente ou adicionar transcrição de áudio para texto? → A: Ampliar a síntese TTS existente, mantendo o fluxo de PDF para audiolivro.
- Q: Quais provedores TTS, além da OpenAI, são obrigatórios na versão 0.2.0? → A: Deepgram.
- Q: Quem pode escolher outro provedor por solicitação? → A: A escolha do provedor é feita somente na configuração de deploy; usuários da aplicação não podem escolher o modelo.
- Q: Antes de enviar áudio, o aplicativo deve informar qual provedor configurado o processará? → A: Sim, informar o provedor configurado antes do envio.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Configurar provedor de síntese no deploy (Priority: P1)

Uma pessoa responsável por colocar a aplicação em produção escolhe OpenAI ou Deepgram na configuração do deploy. Todas as conversões desse deploy usam o provedor configurado para transformar o texto do PDF em áudio.

**Why this priority**: A seleção por deploy permite adotar uma alternativa à OpenAI sem mudar o fluxo de conversão nem exigir escolha de modelo das pessoas usuárias.

**Independent Test**: Configurar cada provedor incluído nesta versão e converter um PDF válido; confirmar que o provedor configurado gera um áudio MP3 disponível pelo fluxo existente.

**Acceptance Scenarios**:

1. **Given** um deploy está configurado com OpenAI ou Deepgram e credenciais válidas, **When** uma pessoa envia um PDF compatível, **Then** o worker usa o provedor configurado para gerar o áudio MP3.
2. **Given** a aplicação está configurada para usar OpenAI, **When** uma pessoa utiliza o fluxo existente de conversão, **Then** o comportamento observável e os valores padrão atuais continuam disponíveis.
3. **Given** o provedor ou as credenciais configuradas estão ausentes ou inválidos, **When** a aplicação valida a configuração ou recebe uma solicitação, **Then** informa que a configuração precisa ser corrigida e não apresenta a solicitação como concluída.
4. **Given** um provedor externo está configurado, **When** uma pessoa prepara o envio do PDF, **Then** a aplicação identifica esse provedor antes do envio.
5. **Given** Deepgram e a preparação opcional de texto estão configurados juntos, **When** a aplicação valida a configuração, **Then** informa que essa combinação não é suportada e não declara o serviço pronto.

---

### User Story 2 - Usar o provedor definido pelo deploy (Priority: P2)

Uma pessoa usuária envia um PDF sem escolher o modelo; a aplicação usa o provedor de síntese definido por quem colocou aquele deploy em produção.

**Why this priority**: A escolha centralizada mantém o uso simples e impede que solicitações individuais alterem o provedor que recebe o texto extraído do PDF.

**Independent Test**: Configurar um deploy com um provedor suportado e converter vários PDFs; confirmar que todas as conversões usam esse provedor e a interface não oferece seletor de modelo.

**Acceptance Scenarios**:

1. **Given** um deploy está configurado com um provedor suportado, **When** pessoas diferentes enviam PDFs, **Then** todas as conversões usam o provedor definido para esse deploy.
2. **Given** um provedor externo está configurado, **When** uma pessoa consulta a página de envio, **Then** vê o nome desse provedor antes de enviar o PDF e não pode substituí-lo.

---

### User Story 3 - Receber resultados e falhas consistentes (Priority: P3)

Uma pessoa recebe o áudio gerado ou uma falha compreensível pelo fluxo existente, independentemente do provedor de síntese.

**Why this priority**: Uma saída e tratamento de erros consistentes evitam fluxos distintos para cada provedor e mantêm a compatibilidade das integrações existentes.

**Independent Test**: Converter PDFs e simular falhas representativas em cada provedor; comparar formato de áudio, estados da conversão e códigos de falha seguros.

**Acceptance Scenarios**:

1. **Given** OpenAI ou Deepgram conclui a síntese, **When** o resultado é disponibilizado, **Then** a pessoa recebe um arquivo MP3 pelo mesmo fluxo de download.
2. **Given** um provedor rejeita o texto, as credenciais são inválidas ou o provedor está indisponível, **When** a conversão falha, **Then** a pessoa recebe um código de falha seguro e uma mensagem compreensível.
3. **Given** uma resposta de provedor contém detalhes internos ou credenciais, **When** a aplicação reporta a falha, **Then** não expõe esses dados à pessoa ou integração.

### Edge Cases

- O provedor de síntese fica indisponível ou excede o tempo de resposta; a aplicação retorna falha padronizada, sem marcar a conversão como concluída.
- O texto preparado para síntese está vazio ou é recusado pelo provedor; a aplicação não publica um áudio vazio ou parcial como resultado concluído.
- O áudio retornado está vazio ou não é MP3 válido; a aplicação não o apresenta como conversão concluída.
- A configuração seleciona um provedor desconhecido ou não contém credenciais obrigatórias; a aplicação informa a configuração inválida sem revelar valores sensíveis.
- Deepgram é selecionado junto com a preparação opcional de texto; a configuração é rejeitada antes de iniciar conversões.
- Se a configuração do deploy mudar, o aviso antes do envio identifica o provedor que receberá o texto para síntese.
- Um provedor retorna um erro desconhecido; a aplicação o apresenta como falha genérica segura, mantendo os detalhes técnicos fora da resposta pública.
- A atualização para a versão 0.2.0 ocorre em uma instalação que já usa OpenAI; as configurações e integrações existentes continuam funcionando sem exigir mudanças.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: A aplicação MUST suportar o provedor OpenAI compatível existente e o provedor Deepgram para síntese de fala a partir do texto extraído de PDFs nesta entrega.
- **FR-002**: A aplicação MUST permitir que quem configura o deploy selecione o provedor de síntese usado por todas as conversões daquele deploy.
- **FR-003**: A seleção do provedor MUST ocorrer exclusivamente na configuração de deploy; usuários da aplicação MUST NOT escolher ou substituir o provedor em uma conversão.
- **FR-004**: A aplicação MUST rejeitar configurações com provedores desconhecidos, não suportados ou não configurados, sem trocar silenciosamente para outro provedor.
- **FR-005**: Todos os provedores suportados MUST produzir áudio MP3 disponível pelo fluxo atual de conclusão e download.
- **FR-006**: A aplicação MUST preservar para OpenAI os fluxos de uso, valores padrão e comportamento observáveis antes desta entrega, mantendo compatibilidade com configurações e integrações existentes.
- **FR-007**: A aplicação MUST mapear falhas dos provedores para os códigos comuns do fluxo de conversão, incluindo provedor indisponível, solicitação rejeitada, síntese falha e tempo limite.
- **FR-008**: A aplicação MUST reportar falhas de forma compreensível sem incluir credenciais, dados de autenticação ou detalhes internos dos provedores.
- **FR-009**: A aplicação MUST validar a configuração de síntese antes de declarar o serviço pronto ou iniciar uma conversão, e não pode apresentar áudio incompleto como concluído.
- **FR-010**: A aplicação MUST manter as credenciais dos provedores fora das respostas públicas, logs e arquivos versionados.
- **FR-011**: A aplicação MUST documentar os provedores disponíveis e a configuração de deploy necessária para cada um.
- **FR-012**: Antes do envio do PDF, a aplicação MUST informar à pessoa usuária qual provedor externo configurado receberá o texto para síntese.
- **FR-013**: A aplicação MUST rejeitar a combinação de Deepgram com preparação de texto opcional enquanto essa etapa depender do endpoint e das credenciais de síntese.

### Key Entities *(include if feature involves data)*

- **Configuração de síntese do deploy**: Provedor selecionado, modelo, voz, endpoint, rótulo público e referência às credenciais protegidas.
- **Conversão**: Solicitação existente de PDF para audiolivro, com estado, progresso, resultado de áudio ou código de falha.
- **Áudio gerado**: Artefato MP3 temporário associado a uma conversão concluída.
- **Falha de síntese**: Erro externo mapeado para um código comum do fluxo de conversão, sem dados sensíveis do provedor.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: OpenAI e Deepgram concluem conversões válidas pelo fluxo existente e disponibilizam áudio MP3 sem exigir uma escolha de provedor pela pessoa usuária.
- **SC-002**: 100% dos resultados bem-sucedidos dos provedores suportados usam o mesmo formato MP3 e o mesmo fluxo de download.
- **SC-003**: Em 100% dos testes de falha dos provedores, a conversão termina com um código de falha comum e nenhuma resposta pública contém credenciais.
- **SC-004**: Em testes de compatibilidade, 100% dos fluxos existentes com OpenAI continuam produzindo os mesmos resultados observáveis sem alteração exigida de configuração ou integração.
- **SC-005**: Em 100% dos testes, todas as conversões usam o provedor definido para o deploy e a interface não oferece escolha de provedor à pessoa usuária.
- **SC-006**: Em 100% dos testes com provedores externos, a pessoa usuária vê o nome do provedor que receberá o texto antes de enviar o PDF.
- **SC-007**: 100% das configurações que combinam Deepgram com preparação opcional de texto são recusadas antes de declarar o serviço pronto.

## Assumptions

- A entrega 0.2.0 inclui o provedor OpenAI compatível existente e Deepgram; outros provedores de síntese ficam fora do escopo desta versão.
- O fluxo continua recebendo PDFs e sintetizando o texto extraído em áudio MP3; entrada de áudio para transcrição não faz parte deste recurso.
- Quem coloca a aplicação em produção escolhe o provedor, modelo e voz na configuração do deploy; a escolha vale para todas as conversões daquele deploy.
- Usuários não escolhem nem substituem provedor ou modelo durante o envio.
- Uma falha do provedor não aciona automaticamente outro provedor; as tentativas e códigos de falha seguem o fluxo atual de conversão.
- O operador fornece credenciais protegidas e configura o rótulo público e a política de privacidade do provedor.
- A preparação de texto opcional continua usando o endpoint e a credencial do provedor de síntese; por isso, não é combinada com Deepgram nesta entrega.
- Não são necessárias alterações no modelo persistido de conversões; as configurações são específicas do deploy e os áudios continuam temporários.
