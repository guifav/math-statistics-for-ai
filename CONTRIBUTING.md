# Contribuindo

Obrigado por ajudar a melhorar o Math & Statistics for AI. Este repositório é
um currículo educacional em português, baseado em notebooks Jupyter. O objetivo
das contribuições é manter o material correto, executável, didático e fácil de
revisar.

## Tipos de contribuição

Contribuições bem-vindas:

- Correção de erros conceituais, matemáticos, estatísticos ou de código.
- Melhorias de clareza em explicações, exemplos e exercícios.
- Novos exercícios acompanhados de soluções de referência.
- Correções em links, referências internas e dependências.
- Melhorias no validador, CI e organização do material.

Antes de adicionar um notebook novo, abra uma issue descrevendo o objetivo, o
módulo afetado e como ele se encaixa no currículo.

## Ambiente local

Clone o repositório com `--depth 1` (evita baixar os cerca de 146 MB do histórico completo) e entre na pasta:

```bash
git clone --depth 1 https://github.com/guifav/math-statistics-for-ai.git
cd math-statistics-for-ai
```

Use **Python 3.11 ou 3.12** (versões suportadas pelos wheels PyTorch CUDA 12.4). Crie o ambiente virtual e atualize o `pip`:

- **Linux / macOS (bash/zsh):**

```bash
python3.12 -m venv .venv   # ou python3.11 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
```

- **Windows (PowerShell):**

```powershell
py -3.12 -m venv .venv    # ou py -3.11 -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
```

Escolha o perfil de instalação:

- Ambiente completo (padrão PyPI, todos os 58 notebooks — no macOS Apple Silicon/Windows instala CPU/MPS; no Linux o PyPI distribui wheels PyTorch com dependências CUDA padrão. Como `torch>=2.6` não possui wheels oficiais para macOS Intel `x86_64`, use o Google Colab ou `requirements-base.txt` em Macs Intel):

```bash
python -m pip install -r requirements.txt
```

- Ambiente leve (32/58 notebooks, sem PyTorch/HF/Prophet/MLOps):

```bash
python -m pip install -r requirements-base.txt
```

- Ambiente completo CPU-only no Linux (todos os 58 notebooks, sem bibliotecas NVIDIA):

```bash
python -m pip install -r requirements-base.txt
python -m pip install 'torch>=2.6,<3' 'torchvision>=0.21,<1' --index-url https://download.pytorch.org/whl/cpu
python -m pip install 'transformers>=4.43,<6' 'tokenizers>=0.19,<1' 'peft>=0.22,<1' 'packaging>=24,<27' 'prophet>=1.6,<2' 'fastapi>=0.115,<1' 'pydantic>=2,<3' 'httpx>=0.27,<1' 'mlflow>=3.17,<4' 'skops>=0.14,<1'
```

- Ambiente completo com GPU NVIDIA (CUDA 12.4, Linux/Windows, Python 3.11 ou 3.12):

```bash
python -m pip install -r requirements-base.txt
python -m pip install -r requirements-gpu.txt
python -m pip install 'transformers>=4.43,<6' 'tokenizers>=0.19,<1' 'peft>=0.22,<1' 'packaging>=24,<27' 'prophet>=1.6,<2' 'fastapi>=0.115,<1' 'pydantic>=2,<3' 'httpx>=0.27,<1' 'mlflow>=3.17,<4' 'skops>=0.14,<1'
```

- Snapshots de resolução reproduzível para Python 3.12 (gerados com `uv pip compile --universal --python-version 3.12` e testados em ambiente Python 3.12): `requirements/base-py312.txt` (ambiente leve) e `requirements/full-py312.txt` (ambiente completo, requer macOS 14+ Apple Silicon `arm64`, Linux ou Windows) fixam um conjunto validado de versões transitivas:

```bash
python -m pip install -r requirements/full-py312.txt
```

> **Dependências opcionais:** `plotly` não faz parte de `requirements-base.txt` nem de `requirements.txt`. Em `2_1_python_data_science.ipynb`, o notebook usa Matplotlib estático localmente quando `plotly` não está instalado e Plotly interativo no Google Colab ou após `python -m pip install plotly`. Da mesma forma, `umap-learn` não é necessário (`3_6_reducao_dimensionalidade.ipynb` apresenta apenas visão conceitual de UMAP).

Depois, abra os notebooks com:

```bash
jupyter lab notebooks
```

## Validação obrigatória

O repositório aplica dois níveis complementares de verificação no CI:

### 1. Validação leve (obrigatória em todo PR)

Antes de abrir um pull request, execute:

```bash
python3 tools/validate_notebooks.py
python3 -m unittest discover -s tests -v
```

O validador e a suíte de testes unitários (workflow `Validate notebooks`, matriz Python 3.11 e 3.12 com check agregador `validate`) verificam rapidamente todos os notebooks e ferramentas sem executar o kernel:

- JSON válido nos notebooks.
- Cabeçalho padrão na primeira célula.
- Metadados obrigatórios do curso.
- Sintaxe Python das células de código.
- Referências internas para notebooks existentes.
- Tags `exercise` e `solution` consistentes e mutuamente exclusivas (sem tag dupla na mesma célula; `TAREFA DO ALUNO` em código apenas em células `exercise`).
- Ausência de placeholders genéricos e caminhos temporários.
- Ausência de outputs de erro (`output_type: error`) versionados.
- Células com tag `exercise` permanecem sem outputs nem `execution_count`.
- Catálogo `notebooks/catalogo.json` completo: cada notebook aparece uma vez, no módulo da sua pasta e na ordem de estudo; os pré-requisitos apontam para notebooks (nome do arquivo sem `.ipynb`) ou módulos inteiros que vêm antes; o tempo estimado é igual ao declarado no cabeçalho do notebook, quando houver (`tempo_origem: notebook`), e marcado como `estimativa` quando o cabeçalho não declara. Notebook novo, renomeado ou removido exige a mesma mudança no catálogo.

### 2. Gate de execução (notebooks alterados e dependências)

Em pull requests que alteram notebooks (`notebooks/**/*.ipynb`), arquivos
`requirements*.txt`, o próprio runner (`tools/run_notebooks.py`) ou `tests/**`, o workflow
`Execute changed notebooks` roda a suíte unitária completa (incluindo testes
reais de execução com `nbclient`) e executa os notebooks afetados de ponta a ponta em
modo estrito e sem gravar alterações no checkout. Quando o PR não altera nenhum
notebook (por exemplo, apenas dependências), o CI executa um smoke test mínimo.

Para reproduzir localmente o que o CI executa **sem modificar os arquivos `.ipynb`**:

```bash
python3 tools/run_notebooks.py --strict --no-write --files notebooks/<modulo>/<arquivo>.ipynb
```

Para **atualizar os outputs versionados** antes do commit (reescrevendo o `.ipynb`
com a execução limpa e removendo outputs de células `exercise` sem `solution`),
rode o runner sem `--no-write`:

```bash
python3 tools/run_notebooks.py --strict --single notebooks/<modulo>/<arquivo>.ipynb
```

Use `--report <caminho>` se quiser salvar o relatório JSONL em outro destino
(padrão: `.nb_run_report.jsonl`, ignorado pelo `.gitignore`).

## Política de notebooks

Os notebooks deste repositório são materiais didáticos: commitamos os outputs
(gráficos, prints, tabelas) para que o GitHub renderize os resultados sem
precisar executar localmente. Esse é um diferencial pedagógico do projeto.

Regras específicas:

- Células de aula e de `solution` devem trazer os outputs gerados pela
  execução limpa do notebook.
- Células `exercise` (scaffolds para o aluno) **não** devem carregar outputs.
- Nenhum output commitado pode ser de erro (traceback). Reexecute até sair
  limpo antes de commitar.

Antes de submeter mudanças, reexecute o notebook afetado de ponta a ponta
para garantir que os outputs versionados refletem o código atual. Use sempre o
modo `--strict`:

```bash
python3 tools/run_notebooks.py --strict --single notebooks/<modulo>/<arquivo>.ipynb
```

Se editar ou executar o notebook manualmente pelo Jupyter, limpe todos os
`outputs` e o `execution_count` das células com tag `exercise` (sem `solution`)
antes de commitar — ou finalize executando o comando com `--strict --single`
acima, que limpa esses campos automaticamente ao gravar.

## Padrão de exercícios

- Enunciados de prática devem usar a expressão `TAREFA DO ALUNO`.
- Todo scaffold `exercise` deve executar sem lançar exceção (usando valores neutros seguros e `print` orientando o que implementar), garantindo que o "Run All" no Jupyter ou Google Colab chegue ao fim sem interrupções.
- Sob `--strict`, `tools/run_notebooks.py` falha (código de saída 1) caso qualquer célula `exercise` lance exceção.
- Células de prática devem receber exclusivamente a tag `exercise` e permanecem gravadas sem outputs nem `execution_count` (Regras 6(b) e 14 do validador; o runner limpa esses campos automaticamente ao gravar).
- Células com implementação de referência devem receber exclusivamente a tag `solution` (nunca combinada com `exercise` na mesma célula e sem `TAREFA DO ALUNO`).
- Cada grupo de células `exercise` deve ter uma solução adjacente em até 3 células depois.

## Estilo de conteúdo

- Escreva em português.
- Prefira exemplos pequenos, reprodutíveis e didáticos.
- Evite depender de credenciais, caminhos locais ou datasets privados.
- Mantenha links relativos quando apontar para arquivos do repositório.
- Evite mudanças mecânicas em muitos notebooks no mesmo PR quando a alteração
  conceitual for pequena.

## Fluxo de pull request

1. Crie uma branch a partir de `main`.
2. Faça mudanças focadas em um único tema.
3. Rode `python3 tools/validate_notebooks.py` e `python3 -m unittest discover -s tests -v`.
4. Abra um pull request usando o template do repositório.
5. Aguarde CI verde e revisão.

Pull requests para `main` devem passar pelo CI e por revisão antes do merge.
