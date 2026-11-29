# Contribuindo

Obrigado por ajudar a melhorar o Math & Statistics for AI. Este repositorio e
um curriculo educacional em portugues, baseado em notebooks Jupyter. O objetivo
das contribuicoes e manter o material correto, executavel, didatico e facil de
revisar.

## Tipos de contribuicao

Contribuicoes bem-vindas:

- Correcao de erros conceituais, matematicos, estatisticos ou de codigo.
- Melhorias de clareza em explicacoes, exemplos e exercicios.
- Novos exercicios acompanhados de solucoes de referencia.
- Correcoes em links, referencias internas e dependencias.
- Melhorias no validador, CI e organizacao do material.

Antes de adicionar um notebook novo, abra uma issue descrevendo o objetivo, o
modulo afetado e como ele se encaixa no curriculo.

## Ambiente local

Use **Python 3.11 ou 3.12** (versoes suportadas pelos wheels PyTorch CUDA 12.4). Crie o ambiente virtual e atualize o `pip`:

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
```

Escolha o perfil de instalacao:

- Ambiente completo (padrao PyPI, todos os 58 notebooks — no macOS/Windows instala CPU/MPS; no Linux o PyPI distribui wheels PyTorch com dependencias CUDA padrao):

```bash
python -m pip install -r requirements.txt
```

- Ambiente leve (31/58 notebooks, sem PyTorch/HF/Prophet/MLOps):

```bash
python -m pip install -r requirements-base.txt
```

- Ambiente completo CPU-only no Linux (todos os 58 notebooks, sem bibliotecas NVIDIA):

```bash
python -m pip install -r requirements-base.txt
python -m pip install 'torch>=2.2,<3' 'torchvision>=0.17,<1' --index-url https://download.pytorch.org/whl/cpu
python -m pip install 'transformers>=4.40,<6' 'tokenizers>=0.19,<1' 'peft>=0.12,<1' 'prophet>=1.1,<2' 'fastapi>=0.115,<1' 'httpx>=0.27,<1' 'mlflow>=3.17,<4' 'skops>=0.10,<1'
```

- Ambiente completo com GPU NVIDIA (CUDA 12.4, Linux/Windows, Python 3.11 ou 3.12):

```bash
python -m pip install -r requirements-base.txt
python -m pip install -r requirements-gpu.txt
python -m pip install 'transformers>=4.40,<6' 'tokenizers>=0.19,<1' 'peft>=0.12,<1' 'prophet>=1.1,<2' 'fastapi>=0.115,<1' 'httpx>=0.27,<1' 'mlflow>=3.17,<4' 'skops>=0.10,<1'
```

Depois, abra os notebooks com:

```bash
jupyter lab notebooks
```

## Validacao obrigatoria

O repositorio aplica dois niveis complementares de verificacao no CI:

### 1. Validacao leve (obrigatoria em todo PR)

Antes de abrir um pull request, execute:

```bash
python3 tools/validate_notebooks.py
python3 -m unittest discover -s tests -v
```

O validador e a suite de testes unitarios (workflow `Validate notebooks`, matriz Python 3.11 e 3.12 com check agregador `validate`) verificam rapidamente todos os notebooks e ferramentas sem executar o kernel:

- JSON valido nos notebooks.
- Cabecalho padrao na primeira celula.
- Metadados obrigatorios do curso.
- Sintaxe Python das celulas de codigo.
- Referencias internas para notebooks existentes.
- Tags `exercise` e `solution` consistentes e mutuamente exclusivas (sem tag dupla na mesma celula; `TAREFA DO ALUNO` em codigo apenas em celulas `exercise`).
- Ausencia de placeholders genericos e caminhos temporarios.
- Ausencia de outputs de erro (`output_type: error`) versionados.
- Celulas com tag `exercise` permanecem sem outputs nem `execution_count`.

### 2. Gate de execucao (notebooks alterados e dependencias)

Em pull requests que alteram notebooks (`notebooks/**/*.ipynb`), arquivos
`requirements*.txt`, o proprio runner (`tools/run_notebooks.py`) ou `tests/**`, o workflow
`Execute changed notebooks` roda a suite unitaria completa (incluindo testes
reais de execucao com `nbclient`) e executa os notebooks afetados de ponta a ponta em
modo estrito e sem gravar alteracoes no checkout. Quando o PR nao altera nenhum
notebook (por exemplo, apenas dependencias), o CI executa um smoke test minimo.

Para reproduzir localmente o que o CI executa **sem modificar os arquivos `.ipynb`**:

```bash
python3 tools/run_notebooks.py --strict --no-write --files notebooks/<modulo>/<arquivo>.ipynb
```

Para **atualizar os outputs versionados** antes do commit (reescrevendo o `.ipynb`
com a execucao limpa e removendo outputs de celulas `exercise` sem `solution`),
rode o runner sem `--no-write`:

```bash
python3 tools/run_notebooks.py --strict --single notebooks/<modulo>/<arquivo>.ipynb
```

Use `--report <caminho>` se quiser salvar o relatorio JSONL em outro destino
(padrao: `.nb_run_report.jsonl`, ignorado pelo `.gitignore`).

## Politica de notebooks

Os notebooks deste repositorio sao materiais didaticos: commitamos os outputs
(graficos, prints, tabelas) para que o GitHub renderize os resultados sem
precisar executar localmente. Esse e um diferencial pedagogico do projeto.

Regras especificas:

- Celulas de aula e de `solution` devem trazer os outputs gerados pela
  execucao limpa do notebook.
- Celulas `exercise` (scaffolds para o aluno) **nao** devem carregar outputs.
- Nenhum output committado pode ser de erro (traceback). Re-execute ate sair
  limpo antes de commitar.

Antes de submeter mudancas, re-execute o notebook afetado de ponta a ponta
para garantir que os outputs versionados refletem o codigo atual. Pode usar:

```bash
python3 tools/run_notebooks.py --single notebooks/<modulo>/<arquivo>.ipynb
```

ou rodar pelo Jupyter normalmente.

## Padrao de exercicios

- Enunciados de pratica devem usar a expressao `TAREFA DO ALUNO`.
- Celulas de pratica devem receber exclusivamente a tag `exercise` (sem outputs nem `execution_count`).
- Celulas com implementacao de referencia devem receber exclusivamente a tag `solution` (nunca combinada com `exercise` na mesma celula e sem `TAREFA DO ALUNO`).
- Cada grupo de celulas `exercise` deve ter uma solucao adjacente em ate 3 celulas depois.

## Estilo de conteudo

- Escreva em portugues.
- Prefira exemplos pequenos, reprodutiveis e didaticos.
- Evite depender de credenciais, caminhos locais ou datasets privados.
- Mantenha links relativos quando apontar para arquivos do repositorio.
- Evite mudancas mecanicas em muitos notebooks no mesmo PR quando a alteracao
  conceitual for pequena.

## Fluxo de pull request

1. Crie uma branch a partir de `main`.
2. Faca mudancas focadas em um unico tema.
3. Rode `python3 tools/validate_notebooks.py` e `python3 -m unittest discover -s tests -v`.
4. Abra um pull request usando o template do repositorio.
5. Aguarde CI verde e revisao.

Pull requests para `main` devem passar pelo CI e por revisao antes do merge.
