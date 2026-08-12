# Auditoria de design e funcionalidades do Granola

Data: 3 de agosto de 2026
Objetivo: entender o Granola como referência de produto para a evolução do CapyVoice, sem copiar marca, identidade visual proprietária ou fluxo comercial.

## 1. Veredito

O Granola não é essencialmente um transcritor. É um ambiente de trabalho centrado na **reunião como objeto**. O produto combina cinco momentos em uma mesma nota:

1. agenda e preparação;
2. anotações humanas durante a conversa;
3. transcrição silenciosa em segundo plano;
4. síntese e ações produzidas pela IA;
5. memória pesquisável e compartilhável depois da reunião.

A principal lição para o CapyVoice é arquitetural: não basta acrescentar uma página “Notas IA” ao histórico. Para chegar ao valor do Granola, o produto precisa de uma entidade de reunião, um estado antes/durante/depois e uma superfície de nota que reúna editor, transcrição, enhancement, template e chat.

## 2. Linguagem visual

### Identidade

- branco quente/off-white como área de trabalho;
- verde-lima como cor de marca e sinal de IA/processamento;
- preto quase puro para títulos e controles principais;
- serif editorial nos títulos, sans-serif neutra no conteúdo;
- grandes áreas de respiro e poucos elementos simultâneos;
- janelas/cartões arredondados com sombras suaves;
- textura verde irregular aparece nas peças de marca, não no conteúdo diário.

### Hierarquia

O título da reunião é sempre o elemento dominante. Data, participantes, pasta e compartilhamento ficam na segunda camada. Editor e conteúdo ocupam o centro. Transcrição e Chat ficam disponíveis, mas comprimidos em uma barra flutuante no rodapé. Isso mantém o foco na conversa e na nota, não na tecnologia.

### Princípios de interação

- **divulgação progressiva:** sidebar recolhe ao abrir uma nota; transcript e Chat aparecem sob demanda;
- **mesma tela, vários estados:** a nota muda de preparação para captura e depois para síntese;
- **humano no circuito:** o que a pessoa escreve orienta a IA;
- **ações contextuais:** template, follow-up e Chat aparecem onde há conteúdo para processar;
- **privado por padrão:** compartilhamento é uma ação explícita;
- **feedback ambiental:** indicador flutuante e waveform informam gravação sem ocupar uma janela inteira.

## 3. Fluxo visual observado

### Passo 1 — Proposta e modelo mental — saúde: forte

A home explica o produto em uma frase e mostra o editor ao lado de uma chamada. A promessa “notepad, não bot” é traduzida visualmente, não apenas declarada.

![Home pública do Granola](C:/Users/Arthur/.codex/visualizations/2026/08/03/019fc805-fc09-7173-993c-7fcb7a697a7e/granola-design-audit/01-home-hero.png)

### Passo 2 — Antes da reunião — saúde: forte

O Brief aparece dentro da futura nota, sem criar uma página separada. O usuário já pode escrever contexto antes de entrar na chamada. A interface preserva continuidade temporal.

![Brief antes da reunião](C:/Users/Arthur/.codex/visualizations/2026/08/03/019fc805-fc09-7173-993c-7fcb7a697a7e/granola-design-audit/02-before-during-after.png)

### Passo 3 — Durante a reunião — saúde: forte

O editor domina a tela e o estado “Transcribing” é discreto. A pessoa pode escrever pouco, mantendo atenção na conversa. O risco é o estado de captura ficar sutil demais em ambientes com baixa visão ou distração.

![Granola durante uma reunião](C:/Users/Arthur/.codex/visualizations/2026/08/03/019fc805-fc09-7173-993c-7fcb7a697a7e/granola-design-audit/03-during-meeting.png)

### Passo 4 — Depois da reunião — saúde: forte

A nota passa a oferecer resultados, não apenas texto: listar ações, redigir follow-up e criar plano. O ganho é transformar a transcrição em trabalho executável. A interface deve sempre diferenciar sugestões de ações já realizadas.

![Ações depois da reunião](C:/Users/Arthur/.codex/visualizations/2026/08/03/019fc805-fc09-7173-993c-7fcb7a697a7e/granola-design-audit/04-after-meeting.png)

### Passo 5 — Editor de notas humanas — saúde: boa

Há uma tela quase vazia, com título, participantes, compartilhamento, notas cruas e barra de comando. A simplicidade é intencional. Ações secundárias e textos cinza, porém, têm contraste e descobribilidade limitados.

![Editor da nota](C:/Users/Arthur/.codex/visualizations/2026/08/03/019fc805-fc09-7173-993c-7fcb7a697a7e/granola-design-audit/05-note-editor.png)

### Passo 6 — Nota enriquecida — saúde: forte

O resultado parece documento, não “resposta de IA”: seções, bullets, metadados e hierarquia editorial. Trechos que vieram das notas humanas recebem ênfase, e a origem pode ser investigada no transcript.

![Nota enriquecida](C:/Users/Arthur/.codex/visualizations/2026/08/03/019fc805-fc09-7173-993c-7fcb7a697a7e/granola-design-audit/06-enhanced-notes.png)

### Passo 7 — Granola Chat — saúde: média

O Chat é persistente e contextual. Sugestões curtas reduzem o esforço inicial. A seleção de muitos modelos adiciona poder, mas aumenta complexidade e pode deslocar a decisão do objetivo para a tecnologia.

![Granola Chat e modelos](C:/Users/Arthur/.codex/visualizations/2026/08/03/019fc805-fc09-7173-993c-7fcb7a697a7e/granola-design-audit/07-granola-chat.png)

### Passo 8 — Criação de pasta — saúde: boa

O modal combina nome, ícone, descrição e visibilidade. A descrição também orienta o contexto do Chat, conectando organização e IA. A fronteira entre “Team”, workspace e permissões pode exigir explicação para usuários novos.

![Criação de pasta](C:/Users/Arthur/.codex/visualizations/2026/08/03/019fc805-fc09-7173-993c-7fcb7a697a7e/granola-design-audit/08-spaces-folders.png)

### Passo 9 — Home, agenda e organização — saúde: forte

“Coming up” ocupa o topo, histórico aparece em seguida, e a sidebar organiza notas privadas, compartilhadas e pastas. Seleção em massa e Chat usam o mesmo contexto. Os metadados são pequenos e de baixo contraste.

![Home e sidebar do Granola](C:/Users/Arthur/.codex/visualizations/2026/08/03/019fc805-fc09-7173-993c-7fcb7a697a7e/granola-design-audit/09-sidebar-notes.png)

### Passo 10 — Mobile — saúde: boa

O mobile reduz o produto a quatro ações: ver agenda, abrir notas, conversar e criar/capturar. Essa priorização é correta; organização avançada permanece no desktop. O Android ainda tem menos capacidades de Chat que o iPhone.

![Granola no iPhone](C:/Users/Arthur/.codex/visualizations/2026/08/03/019fc805-fc09-7173-993c-7fcb7a697a7e/granola-design-audit/10-mobile-ios.png)

## 4. Arquitetura funcional atual

### 4.1 Conta, calendário e entrada

- login Google, Microsoft ou SSO;
- conexão com Google Calendar ou Outlook;
- “Coming up” com reuniões futuras;
- nova nota vinculada ao evento ou nota ad-hoc;
- notificações de reunião;
- perfil, cargo e contexto pessoal usados na geração das notas.

### 4.2 Captura e transcrição

- desktop macOS e Windows;
- captura de microfone e áudio do sistema, sem bot na chamada;
- início somente quando o usuário abre/inicia uma nota;
- transcript ao vivo com mic e system audio visualmente separados;
- pausar/retomar, buscar, copiar tudo e copiar/excluir trechos;
- indicador flutuante fora da janela;
- parada manual ou automática por sinais da chamada, inatividade e sleep;
- speaker tags em Google Meet e Zoom quando configurados;
- transcrição multi-idioma;
- web apenas para visualizar/editar, sem capturar.

### 4.3 Nota e IA

- editor de notas cruas com Markdown básico;
- enhancement automático ao terminar;
- fusão de transcript, notas humanas e calendário;
- edição direta do resultado;
- retorno às notas cruas e regeneração;
- templates prontos e personalizados;
- troca de template com nova geração;
- rastreabilidade entre bullet e trecho-fonte;
- exclusão, lixeira e restauração.

### 4.4 Antes e depois da reunião

- Briefs gerados antes de reuniões externas;
- contexto de reuniões passadas, workspace, web, calendário e Gmail opcional;
- ações e outputs pós-reunião;
- rascunho de follow-up no Gmail;
- editor de destinatários, assunto, corpo, anexos e undo de envio.

### 4.5 Chat e automações intelectuais

- Chat na home, reunião, pasta, pessoa, empresa ou seleção de reuniões;
- perguntas, sínteses, busca, ações e reescrita de trechos;
- arquivos adicionais como contexto;
- escolha automática ou manual de modelos;
- prompts salvos chamados Recipes;
- recipes pessoais, do workspace e compartilhadas por link;
- tipos distintos para uma ou várias reuniões.

### 4.6 Organização e colaboração

- workspaces pessoais e de equipe;
- spaces privados, do time e customizados;
- folders e um nível de subfolders;
- uma nota pode pertencer a mais de uma pasta;
- seleção em massa e drag-and-drop;
- pessoas e empresas derivadas dos participantes do calendário;
- Chat dentro de qualquer conjunto;
- proprietários, membros, viewers e collaborators;
- compartilhamento direto e por link;
- exportação histórica e transferência entre contas/workspaces.

### 4.7 Integrações e plataforma

- Slack, Notion, Zapier, HubSpot, Attio e Affinity;
- automações por pasta;
- MCP com OAuth para ChatGPT, Claude e outros clientes;
- API pública para notas, transcripts, summaries e folders;
- webhooks de atualização;
- exportação CSV e cópia em Markdown.

### 4.8 Mobile e outros dispositivos

- iPhone e Android para reuniões presenciais;
- Chat no iPhone;
- chamadas telefônicas no iOS;
- sincronização com desktop;
- Apple Watch como controle rápido;
- push quando a nota termina de gerar.

### 4.9 Privacidade, retenção e transparência

- notas privadas por padrão;
- chat pessoal não compartilhado junto com a nota;
- retenção configurável de transcript sem apagar a nota;
- mensagem automática no chat da reunião;
- watermark visível na câmera;
- controles de workspace e grupos;
- dados em AWS nos EUA, criptografados em trânsito e repouso;
- cache local de notas;
- SOC 2 Type II declarado pela empresa.

## 5. Avaliação de UX

### O que funciona muito bem

1. **Uma reunião, uma superfície.** O usuário não precisa saltar entre gravador, histórico, gerador e chat.
2. **A IA respeita a intenção humana.** A nota crua funciona como sinal de relevância.
3. **O transcript é infraestrutura, não protagonista.** Ele fica disponível para confiança e busca, mas o documento final é o produto.
4. **O fluxo temporal é natural.** Agenda, captura e follow-up pertencem ao mesmo objeto.
5. **Ações são contextuais.** Chat, template e follow-up aparecem quando podem produzir valor.
6. **A organização aumenta o contexto da IA.** Pasta, pessoa e empresa não são só filtros; são escopos de consulta.
7. **Privacidade é visível no modelo mental.** “My notes” e compartilhamento explícito reduzem ambiguidade.

### Riscos e atritos

1. **Baixo contraste e microtexto.** Metadados, placeholders, bordas e ícones podem ficar abaixo de uma leitura confortável.
2. **Muitos controles invisíveis.** Hover, menu de três pontos, atalhos e ícones sem rótulo reduzem descoberta.
3. **Modelo mental de permissões complexo.** Workspace, space, folder, note e link têm camadas diferentes.
4. **Seleção de modelos expõe complexidade técnica.** “Auto” deveria permanecer o padrão e a lista avançada ficar escondida.
5. **Captura sem bot exige transparência reforçada.** O silêncio operacional é uma vantagem de UX, mas aumenta o risco de consentimento inadequado.
6. **A automação pós-reunião pode parecer ação concluída.** Rascunho, sugestão e envio precisam de estados muito claros.
7. **Falhas podem quebrar a narrativa.** Se calendário, áudio, transcript ou enhancement falham, o usuário pode perder a confiança em todo o objeto reunião.

## 6. Acessibilidade: riscos visíveis

- cinzas claros sobre fundo creme;
- alvos pequenos em ícones e metadados;
- controles dependentes de hover;
- estados de captura comunicados parcialmente por cor/animação;
- hierarquia com boa tipografia, mas títulos serifados grandes podem ocupar muito espaço com zoom;
- menus flutuantes extensos podem ultrapassar o viewport;
- Chat e indicador de transcrição precisam de anúncios de estado para tecnologias assistivas;
- rearranjo por drag-and-drop precisa de alternativa por teclado.

Não foi possível confirmar sem o app autenticado: ordem de foco, semântica, contraste calculado, leitor de tela, redução de movimento, zoom, erros e recuperação.

## 7. O que o CapyVoice deve aproveitar

### Aproveitar como arquitetura

- modo “Ditado rápido” separado do modo “Reunião”;
- reunião como entidade, não apenas uma linha do histórico;
- editor de notas humanas durante a captura;
- estado antes/durante/depois;
- transcript em drawer, não como página principal;
- nota enriquecida com seções e fonte rastreável;
- barra inferior contextual para Chat e ações;
- template aplicado à nota;
- organização por nota/pasta depois que o núcleo estiver pronto;
- indicador flutuante capaz de reabrir a reunião.

### Preservar do CapyVoice

- identidade visual própria;
- ditado por hotkey e inserção universal;
- opção de transcrição local/offline;
- aplicação Windows enxuta;
- histórico local;
- ausência de checkout e pagamento dentro do app;
- transparência explícita quando conteúdo for enviado à Groq.

### Não copiar

- nome, logotipo, cor/texture exatos, tipografia e composição proprietária;
- complexidade de workspace/enterprise antes do fluxo de nota funcionar;
- seletor extenso de modelos na experiência básica;
- dependência total da nuvem;
- captura silenciosa sem indicadores e consentimento;
- planos, billing e qualquer compra dentro do aplicativo.

## 8. Roadmap recomendado para o CapyVoice

### Fase 1 — transformar o backend atual em produto

1. Adicionar navegação **Notas**.
2. Listar `notes.py` com título, data, template e resumo.
3. Criar editor com **Notas cruas** e **Nota enriquecida**.
4. Conectar templates existentes.
5. Conectar `enhance_and_save_note` com loading, cancelamento e erro.
6. Mostrar claramente o que será enviado à Groq.
7. Permitir editar/regenerar e copiar Markdown.

### Fase 2 — experiência de reunião

1. Criar estado de reunião: preparada, gravando, processando, pronta, erro.
2. Capturar áudio do sistema com WASAPI loopback além do microfone.
3. Salvar transcript por segmentos e fonte.
4. Criar painel ao vivo com pausar/retomar/parar.
5. Evoluir o overlay mini para indicador clicável que reabre a nota.
6. Não bloquear todo o fluxo por carregamento do modelo local.

### Fase 3 — contexto e memória

1. Calendário e reuniões futuras.
2. Busca unificada em notas e transcripts.
3. Pastas simples, sem workspace complexo inicialmente.
4. Chat por reunião e por pasta.
5. Fonte/rastreabilidade para cada seção gerada.
6. Retenção configurável de transcript.

### Fase 4 — colaboração e extensões

1. Compartilhamento/exportação;
2. pessoas/empresas;
3. integrações;
4. MCP/API;
5. mobile;
6. controles de time e enterprise.

## 9. Proposta de estrutura visual para o CapyVoice

### Home

- **Ditado rápido** como ação primária;
- **Reunião nova** como segunda ação;
- próximas reuniões, quando houver calendário;
- notas recentes;
- barra de busca;
- Chat global apenas quando houver corpus suficiente.

### Tela da reunião

- título, data e participantes;
- tabs: `Minhas notas`, `Nota IA`, `Transcript`;
- template no cabeçalho;
- editor no centro;
- estado da captura na barra inferior;
- ações contextuais: melhorar, extrair ações, copiar Markdown;
- Chat lateral ou inferior, fechado por padrão.

### Overlay

- modo mini como padrão;
- estado + duração + nível de áudio;
- pausar/parar;
- clique para abrir a nota;
- erro e fallback com texto, não só cor;
- opção “nenhum” realmente desabilitada.

## 10. Evidência e limites

As capturas desta auditoria foram produzidas nesta execução a partir do site e das imagens oficiais atuais da documentação. Não houve acesso a uma conta autenticada do Granola; portanto, a análise é uma combinação de auditoria visual das superfícies públicas e pesquisa funcional da documentação oficial. Interações reais, latência, estados de erro, onboarding, permissões e acessibilidade técnica precisam de uma sessão autenticada para validação completa.

Fontes principais: [home oficial](https://www.granola.ai/), [transcrição](https://docs.granola.ai/help-center/taking-notes/transcription), [notas enriquecidas](https://docs.granola.ai/help-center/taking-notes/ai-enhanced-notes), [Granola Chat](https://docs.granola.ai/help-center/getting-more-from-your-notes/chatting-with-your-meetings), [spaces e folders](https://docs.granola.ai/help-center/sharing/folders/spaces-and-folders), [integrações](https://docs.granola.ai/help-center/sharing/integrations/integrations-with-granola), [mobile](https://docs.granola.ai/help-center/ios/getting-started) e [transparência](https://docs.granola.ai/help-center/consent-security-privacy/transparency-solutions/introduction).
