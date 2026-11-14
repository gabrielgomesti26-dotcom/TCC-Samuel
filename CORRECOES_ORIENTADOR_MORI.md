# Atendimento aos comentários do professor Alexandre Mori

Data desta revisão: 14/11/2026.

| Pedido do orientador | Atendimento | Onde conferir |
|---|---|---|
| Conceituar IA, machine learning, deep learning, LLM, modelos e plataformas | Adicionada explicação com referência bibliográfica; evita atribuir ao deep learning a criação das redes neurais | TCC 2.3.1, Quadro 3 |
| Justificar a escolha de Python | Adicionada justificativa técnica e limitações da comparação com outras linguagens | TCC 2.3.7 |
| Justificar a escolha do Windows | Delimitação metodológica ligada a UI Automation e bibliotecas Windows | TCC 2.3.8 |
| Apresentar resultados detalhados, inclusive erros | Descrito conflito de modelos no código e uma rodada de testes reprovada com correção/reteste | TCC 2.5.1 e 2.5.2; logs |
| Aumentar a bateria de testes | 42 testes unitários executados e 24 cenários Windows elaborados. Não confundir ambos | tests/, roteiro_testes_windows.csv, TCC 2.5.3 |
| Incluir imagens em sequência | Inserida prévia real da GUI (em desenvolvimento) e campos numerados para evidências reais do Windows, incluindo 4 etapas de uma tarefa | TCC 2.4.3, 2.5.4 |
| Remover texto instrucional do template | Mantido texto de pesquisa e desenvolvimento, sem instruções de redação acadêmica herdadas do modelo | TCC 2 e 2.1 |
| Evitar universalidade e alegações de acessibilidade sem comprovação | Objetivos e conclusão delimitam viabilidade da implementação versus testes futuros com participantes e apps reais | TCC 1.2, 2.5.5, 2.6 e 3 |

## Evidências disponíveis

- Execução inicial do código ampliado: 10/10 testes aprovados, conforme documento de versão anterior.
- Primeira execução da suíte ampliada: `Ran 42 tests`, `FAILED (failures=8)` (subtestes de nomes reservados e ponto final).
- Segunda execução após correção: `Ran 42 tests`, `OK`.
- Ambiente: testes unitários em ambiente de desenvolvimento não-Windows, sem Ollama funcional nem aplicativos Windows de terceiros.

## Informações que só o autor pode fornecer

1. Fotos de comando, ação e estado final em Windows, com versões e configuração da máquina.
2. Eventuais logs históricos de outras ferramentas de inferência e comparações entre Qwen e Llama; os arquivos originais apenas mostram a discrepância de modelo configurado, não medições comparativas.
3. Participação de pessoas com deficiência em avaliações reais, caso o projeto venha a realizar estudo de usabilidade.

Não registrar como “aprovado” um teste manual que não ocorreu.