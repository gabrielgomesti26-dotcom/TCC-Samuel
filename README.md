# Samuel — assistente local para acessibilidade no Windows

Protótipo acadêmico com **front-end Tkinter**, execução de IA por **Ollama**, inspeção de componentes de interface pela **UI Automation**, automação com **PyAutoGUI** e reconhecimento/síntese de voz local **opcionais**.

## Requisitos

- Windows 10 ou 11; Python 3.10+; Ollama instalado e funcionando. Não execute com privilégios de administrador sem necessidade.
- O modelo padrão é `qwen2.5:7b`. Se seu PC já tem `llama3.1:8b`, selecione-o no menu da interface. Para tarefas visuais, instale o `qwen2.5vl:3b` opcional.
- Memória e desempenho dependem do modelo escolhido. Sem Ollama, a interface abre, mas o agente não interpreta comandos.

## Instalar e executar (PowerShell ou CMD)

```powershell
cd "CAMINHO_PARA_A_PASTA\Samuel_TCC"
py -m venv .venv
.venv\Scripts\activate
python -m pip install -r requirements.txt
ollama pull qwen2.5:7b
python iniciar_samuel.py
```

Deixe o aplicativo Ollama rodando; se necessário, inicie `ollama serve` em outra janela. Você também pode dar dois cliques em `iniciar_windows.bat` após instalar tudo (desde que o Python esteja no PATH).

## Recursos implementados

1. Abre programas encontrados no PATH, Menu Iniciar, arquivos `.exe/.lnk/.url` autorizados, ou pesquisa pelo nome no Iniciar como alternativa.
2. Pesquisa no navegador padrão; lista janelas, ativa uma janela e inspeciona botões/campos com nomes expostos pelo Windows UI Automation.
3. Clica por ID de componente ou coordenadas, digita textos, pressiona teclas, rola e aguarda carregamento de telas.
4. Encadeia várias ações por comando de linguagem natural, com limite de 18 ações por solicitação.
5. Lista e gerencia arquivos nas pastas conhecidas, com envio para Lixeira, confirmação antes de mover/renomear/remover e proteção contra sobrescritas.
6. Captura tela localmente. Se habilitada uma IA visual, ela descreve a tela para apoiar a navegação quando não existem controles acessíveis.
7. Interface em português, contraste elevado, zoom de fonte, atalhos `Ctrl+Enter` (enviar), `F6` (focar campo de mensagem), `Ctrl++` e `Ctrl+-` (aumentar/diminuir fonte).
8. Síntese de voz opcional usando `pyttsx3`, que funciona sem serviço de nuvem; reconhecimento de fala opcional via Vosk em português (o modelo de voz precisa ser baixado separadamente).

## Ativar visão local (opcional)

```powershell
ollama pull qwen2.5vl:3b
$env:SAMUEL_VISAO="qwen2.5vl:3b"
python iniciar_samuel.py
```

As capturas de tela ficam em `%USERPROFILE%\Documents\Samuel_Capturas`. Elas **não são enviadas à nuvem pelo Samuel**; a análise visual, quando configurada, utiliza o Ollama local. Mas buscas na web abrem serviços externos do navegador, e outros aplicativos também têm suas próprias políticas de privacidade.

## Ativar comando por voz offline (opcional)

```powershell
pip install -r requirements_voz_opcional.txt
```

Baixe um modelo do Vosk para português em https://alphacephei.com/vosk/models e extraia a pasta no diretório do projeto com o nome `modelo-voz-pt`, ou defina a variável `VOSK_MODEL_PATH`. Clique **Falar (offline)**. O texto reconhecido aparece no campo para revisão; **nenhuma ação começa só por ouvir a frase**.

## Exemplos de uso

- "Abra a calculadora."
- "Abra o Bloco de Notas e escreva 'Meu projeto Samuel'."
- "Abra o navegador, pesquise como fazer um gráfico de pizza no Excel."
- "Liste as janelas abertas e ative o Word."
- "Crie uma pasta chamada TCC em Documentos."
- "Inspecione os botões da janela ativa."
- "Veja a tela e me diga quais botões aparecem." (requer modelo visual)

## Limites e segurança

**Não há garantia de que funcione com 'qualquer aplicativo ou qualquer tarefa'.** Muitos programas usam controles personalizados, exibem solicitações de acesso de administrador (UAC), tecnologias antiautomação ou conteúdos não acessíveis a agentes externos. Coordenadas dependem da resolução/escala e a API UIA depende da acessibilidade do aplicativo-alvo. A visão é opcional e pode errar nomes e posições. O Samuel não contorna bloqueios, não digita senhas, não possui execução arbitrária de shell e não é recomendado para transações financeiras ou tarefas críticas sem supervisão humana.

Use o botão **Parar** para interromper entre etapas; mover o cursor para um dos **cantos do monitor principal** ativa o fail-safe do PyAutoGUI. O comando já em execução pode demorar a parar, especialmente chamadas ao Ollama.

## Testes

```powershell
python -m unittest discover -s tests -v
```

Os testes incluídos são *unitários* para validação de nomes, manipulação de arquivos fictícios e restrições de segurança. **Eles não provam funcionamento de interfaces reais**. Use o quadro de avaliação do TCC e acrescente os resultados após executar cenários reais no seu Windows.

## Estrutura

- `iniciar_samuel.py`: entrada da aplicação
- `samuel/gui.py`: interface visual e interação opcional por voz
- `samuel/core.py`: integra Ollama e ferramentas de automação
- `tests/test_core.py`: testes automatizados locais
- `original/tcc_original.py`: cópia preservada do código enviado

## Referências das APIs

- Ollama / API compatível OpenAI: https://github.com/ollama/ollama/blob/main/docs/api/openai-compatibility.mdx
- PyAutoGUI / fail-safe: https://pyautogui.readthedocs.io/en/latest/
- pywinauto / UIA: https://pywinauto.readthedocs.io/en/latest/
- Qwen2.5-VL no Ollama: https://ollama.com/library/qwen2.5vl

**Status:** estrutura e testes de lógica preparados; a integração real com Windows + Ollama precisa ser verificada no equipamento do autor do TCC.

## Revisão conforme parecer do orientador Mori (14/11/2026)

- A suíte de testes foi ampliada de 10 para **42 casos unitários**: os originais em `tests/test_core.py` e 32 adicionais em `tests/test_ampliado.py`.
- Na primeira execução da nova suíte, foram encontradas **8 falhas de asserção**: sete subcasos com nomes de dispositivo reservados do Windows e um caso com ponto final. O código `samuel/core.py` foi corrigido em `sanitize_filename` e os 42 testes passaram na segunda execução.
- Os arquivos `teste_mori_primeira_tentativa.log` e `testes_mori_final.log` preservam os registros. Os testes utilizam mocks e arquivos temporários: **não são medições do desempenho do Samuel no Windows**.
- O `roteiro_testes_windows.csv` contém **24 cenários funcionais ainda pendentes de execução**, com campos para evidências, erros, intervenções e repetição.
- Os documentos `TCC_Samuel_corrigido_Mori.docx` (editável) e PDF correspondente incorporam fundamentação de IA/ML/DL, justificativa de Python/Windows, resultados verificáveis e espaços para capturas reais.

Para os testes Windows, use **arquivos de demonstração**, não dados importantes. Preencha a coluna de resultados apenas após conferir o estado final no próprio aplicativo.

## Publicação no GitHub

Repositório recomendado: `gabrielgomesti26-dotcom/TCC-Samuel` com visibilidade **privada** enquanto o trabalho acadêmico estiver em revisão. A publicação final deve ser autorizada pelo autor.

O projeto não inclui tokens de API reais. `api_key="ollama"` é apenas um valor fictício exigido pela biblioteca OpenAI para a API local do Ollama. O arquivo `.gitignore` evita incluir capturas reais de usuários, ambientes virtuais e segredos locais.