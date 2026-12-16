# Math & Statistics for AI

Currículo educacional em português para estudar matemática, estatística, machine learning, deep learning, domínios aplicados e MLOps com notebooks Jupyter executáveis.

**Artigo:** [Por onde se aprofundar em IA: matemática, estatística e ML](https://guifav.dev/blog/por-onde-se-aprofundar-em-ia/)

## Estado Atual

- **Notebooks:** 58
- **Células:** 2156 (1284 markdown, 872 código)
- **Organização:** notebooks separados por módulo em `notebooks/`; o módulo 05 agrupa submódulos 05A, 05B, 05C e 05D.
- **Validação:** `python3 tools/validate_notebooks.py` checa JSON, cabeçalho padrão, metadados, referências internas `.ipynb`, sintaxe Python das células, guardas contra placeholders/código comentado/`forward()` vazio, uso de tags `exercise`/`solution` e vazamento de caminhos temporários.
- **Exercícios:** prompts usam `TAREFA DO ALUNO`; células de solução são marcadas com tag `solution`.
- **Catálogo:** `notebooks/catalogo.json` lista os 58 notebooks na ordem de estudo, com módulo, tempo estimado e pré-requisitos. O validador confere o catálogo contra os arquivos e contra o tempo declarado no cabeçalho de cada notebook.

## Estrutura

| Módulo | Pasta | Notebooks | Descrição |
|---|---:|---:|---|
| 00 - Matemática | `notebooks/00-matematica` | 9 | Base matemática para algoritmos de ML. |
| 01 - Estatística | `notebooks/01-estatistica` | 5 | Estatística descritiva, inferencial, bayesiana e experimental. |
| 02 - Data Science | `notebooks/02-data-science` | 4 | Python, EDA, SQL, APIs e bancos de dados. |
| 03 - Machine Learning | `notebooks/03-machine-learning` | 7 | Modelos clássicos supervisionados e não supervisionados. |
| 04 - Deep Learning | `notebooks/04-deep-learning` | 6 | Redes neurais, treinamento, transfer learning e performance. |
| 05 - Domínios Aplicados | `notebooks/05-dominios-aplicados` | 23 | Módulo agregador para visão computacional, NLP, IA generativa e séries temporais. |
| 06 - MLOps | `notebooks/06-mlops` | 4 | Deploy, tracking, monitoramento, drift e pipelines. |

### Submódulos do Módulo 05

| Submódulo | Pasta | Notebooks | Descrição |
|---|---:|---:|---|
| 05A - Computer Vision | `notebooks/05-dominios-aplicados/05A-computer-vision` | 5 | CNNs, classificação, detecção, segmentação e ViTs. |
| 05B - NLP | `notebooks/05-dominios-aplicados/05B-nlp` | 7 | NLP clássico, embeddings, RNNs, Transformers, LLMs e RAG. |
| 05C - Generative AI | `notebooks/05-dominios-aplicados/05C-generative-ai` | 6 | GANs, VAEs, diffusion, fine-tuning e IA multimodal. |
| 05D - Séries Temporais | `notebooks/05-dominios-aplicados/05D-series-temporais` | 5 | Fundamentos, ARIMA/Prophet, ML e deep learning temporal. |

## Pré-requisitos e Trilhas de Estudo por Perfil

**Pré-requisitos mínimos:** lógica básica de programação em Python (variáveis, loops, funções) e matemática de ensino médio. Os módulos `00` e `01` constroem do zero toda a base necessária para os módulos seguintes.

Você não precisa seguir os 58 notebooks em ordem linear. Escolha a trilha mais próxima do seu objetivo:

| Perfil / Objetivo | Sequência recomendada | Ambiente necessário |
|---|---|---|
| **Base Matemática e Estatística** (entender a mecânica dos algoritmos) | `00-matematica` (`0_1`–`0_8`) -> `01-estatistica` (`1_1`–`1_5`) | Google Colab ou `requirements-base.txt` (sem PyTorch) |
| **Dados e Machine Learning Clássico** (análise, SQL, APIs e modelos tabulares) | `02-data-science` (`2_1`–`2_4`) -> `03-machine-learning` (`3_0`–`3_6`) -> `05D` (`5D_1`, `5D_3`) | Google Colab ou `requirements-base.txt` (sem PyTorch) |
| **Deep Learning, Visão, NLP e GenAI / LLMs** (PyTorch, Transformers, RAG e LoRA) | `00` (`0_2`, `0_3`, `0_4`, `0_8`) -> `04-deep-learning` (`4_1`–`4_6`) -> `05A` (CV), `05B` (NLP/LLMs/RAG) ou `05C` (GenAI/LoRA/CLIP) | Google Colab ou `requirements.txt` completo |
| **Séries Temporais e MLOps em Produção** (previsão, deploy, tracking e pipelines) | `01` (`1_2`, `1_4`) -> `05D-series-temporais` (`5D_1`–`5D_4`) -> `06-mlops` (`6_1`–`6_4`) | Google Colab ou `requirements.txt` completo |

## Como Usar

### Opção 1: Abrir direto no Google Colab (sem instalação local)

Cada notebook abaixo traz o botão **Open in Colab** no catálogo e no próprio cabeçalho. Essa é a forma mais rápida de começar — especialmente nos módulos `00` a `03`, evitando criar ambiente virtual local antes de rodar os primeiros gráficos.

- Os módulos `00` a `05` executam diretamente no runtime padrão do Colab (em `5C_4_finetuning_generativo.ipynb`, a primeira célula de código garante `peft>=0.22,<1` automaticamente em sessão limpa no Colab para evitar incompatibilidade com o `torchao` pré-instalado; em sessão reutilizada que já tenha importado `peft` antigo, reinicie o runtime antes de executar).
- No módulo `06-mlops`, a primeira célula de código de `6_1` (`fastapi>=0.115,<1`, `pydantic>=2,<3`, `httpx>=0.27,<1`, `skops>=0.14,<1`), `6_2` (`mlflow>=3.17,<4`, `skops>=0.14,<1`) e `6_4` (`mlflow>=3.17,<4`, `skops>=0.14,<1`) instala automaticamente as dependências extras ao rodar no Colab (`6_3` usa apenas o runtime padrão).

### Opção 2: Ambiente local (Python 3.11 ou 3.12)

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

- Snapshots de resolução reproduzível para Python 3.12 (gerados com `uv pip compile --universal --python-version 3.12` e testados em ambiente Python 3.12): `requirements/base-py312.txt` (ambiente leve) e `requirements/full-py312.txt` (ambiente completo, requer macOS 14+ Apple Silicon `arm64`, Linux ou Windows) fixam um conjunto validado de versões transitivas para instalação determinística:

```bash
python -m pip install -r requirements/full-py312.txt
```

> **Dependências opcionais:** `plotly` é opcional e fica fora de `requirements-base.txt` e `requirements.txt` (`2_1_python_data_science.ipynb` usa Matplotlib estático localmente quando `plotly` não está instalado e Plotly interativo no Colab ou com `pip install plotly`). `umap-learn` também não integra os `requirements*.txt` (`3_6_reducao_dimensionalidade.ipynb` apresenta visão conceitual de UMAP).

Depois, abra o Jupyter Lab:

```bash
jupyter lab notebooks
```

Para uma checagem rápida sem instalar o stack científico completo:

```bash
python3 tools/validate_notebooks.py
python3 -m unittest discover -s tests -v
```

## Catálogo dos Notebooks

### 00 - Matemática

| Notebook | Colab | Células | Descrição |
|---|---|---:|---|
| [`0_1_pre_calculo_funcoes_ml_parte1.ipynb`](notebooks/00-matematica/0_1_pre_calculo_funcoes_ml_parte1.ipynb) | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/guifav/math-statistics-for-ai/blob/main/notebooks/00-matematica/0_1_pre_calculo_funcoes_ml_parte1.ipynb) | 36 | Revisão de álgebra básica, conceitos de funções, funções lineares, polinomiais, exponenciais, softmax e learning rate decay. |
| [`0_1_pre_calculo_funcoes_ml_parte2.ipynb`](notebooks/00-matematica/0_1_pre_calculo_funcoes_ml_parte2.ipynb) | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/guifav/math-statistics-for-ai/blob/main/notebooks/00-matematica/0_1_pre_calculo_funcoes_ml_parte2.ipynb) | 33 | Funções logarítmicas, cross-entropy, entropia, sigmoid, funções de ativação em redes neurais e exercícios práticos. |
| [`0_2_algebra_linear_vetores.ipynb`](notebooks/00-matematica/0_2_algebra_linear_vetores.ipynb) | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/guifav/math-statistics-for-ai/blob/main/notebooks/00-matematica/0_2_algebra_linear_vetores.ipynb) | 41 | Vetores, produto interno, normas, distâncias, similaridade e projeções aplicadas a ML. |
| [`0_3_algebra_linear_matrizes.ipynb`](notebooks/00-matematica/0_3_algebra_linear_matrizes.ipynb) | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/guifav/math-statistics-for-ai/blob/main/notebooks/00-matematica/0_3_algebra_linear_matrizes.ipynb) | 55 | Matrizes, transformações lineares, sistemas, autovalores, PCA, SVD e recomendação. |
| [`0_4_calculo_derivadas.ipynb`](notebooks/00-matematica/0_4_calculo_derivadas.ipynb) | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/guifav/math-statistics-for-ai/blob/main/notebooks/00-matematica/0_4_calculo_derivadas.ipynb) | 55 | Limites, derivadas, gradientes, Jacobiano, Hessiano, gradient descent e backpropagation. |
| [`0_5_calculo_integrais_series.ipynb`](notebooks/00-matematica/0_5_calculo_integrais_series.ipynb) | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/guifav/math-statistics-for-ai/blob/main/notebooks/00-matematica/0_5_calculo_integrais_series.ipynb) | 58 | Integrais, séries, métodos numéricos, AUC, Taylor, Monte Carlo e conexões com probabilidade. |
| [`0_6_probabilidade_fundamentos.ipynb`](notebooks/00-matematica/0_6_probabilidade_fundamentos.ipynb) | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/guifav/math-statistics-for-ai/blob/main/notebooks/00-matematica/0_6_probabilidade_fundamentos.ipynb) | 59 | Eventos, probabilidade condicional, Bayes, variáveis aleatórias e distribuições fundamentais. |
| [`0_7_probabilidade_avancada.ipynb`](notebooks/00-matematica/0_7_probabilidade_avancada.ipynb) | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/guifav/math-statistics-for-ai/blob/main/notebooks/00-matematica/0_7_probabilidade_avancada.ipynb) | 56 | Distribuições conjuntas, MLE, inferência bayesiana, normal multivariada e GMM. |
| [`0_8_otimizacao_ml.ipynb`](notebooks/00-matematica/0_8_otimizacao_ml.ipynb) | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/guifav/math-statistics-for-ai/blob/main/notebooks/00-matematica/0_8_otimizacao_ml.ipynb) | 56 | Funções de custo, convexidade, GD, SGD, Momentum, AdaGrad, RMSprop, Adam e regularização. |

### 01 - Estatística

| Notebook | Colab | Células | Descrição |
|---|---|---:|---|
| [`1_1_estatistica_descritiva.ipynb`](notebooks/01-estatistica/1_1_estatistica_descritiva.ipynb) | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/guifav/math-statistics-for-ai/blob/main/notebooks/01-estatistica/1_1_estatistica_descritiva.ipynb) | 47 | Medidas de tendência, dispersão, outliers, visualizações e análise bivariada. |
| [`1_2_estatistica_inferencial.ipynb`](notebooks/01-estatistica/1_2_estatistica_inferencial.ipynb) | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/guifav/math-statistics-for-ai/blob/main/notebooks/01-estatistica/1_2_estatistica_inferencial.ipynb) | 45 | Amostragem, intervalos de confiança, testes, ANOVA, bootstrap e múltiplos testes. |
| [`1_3_estatistica_bayesiana.ipynb`](notebooks/01-estatistica/1_3_estatistica_bayesiana.ipynb) | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/guifav/math-statistics-for-ai/blob/main/notebooks/01-estatistica/1_3_estatistica_bayesiana.ipynb) | 43 | Priors, likelihood, posterior, modelos conjugados, Naive Bayes, MAP e regularização. |
| [`1_4_regressao_estatistica.ipynb`](notebooks/01-estatistica/1_4_regressao_estatistica.ipynb) | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/guifav/math-statistics-for-ai/blob/main/notebooks/01-estatistica/1_4_regressao_estatistica.ipynb) | 42 | OLS, diagnóstico de resíduos, multicolinearidade, regularização e learning curves. |
| [`1_5_design_experimentos.ipynb`](notebooks/01-estatistica/1_5_design_experimentos.ipynb) | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/guifav/math-statistics-for-ai/blob/main/notebooks/01-estatistica/1_5_design_experimentos.ipynb) | 38 | Randomização, poder estatístico, A/B testing, causalidade, DAGs e validação temporal. |

### 02 - Data Science

| Notebook | Colab | Células | Descrição |
|---|---|---:|---|
| [`2_1_python_data_science.ipynb`](notebooks/02-data-science/2_1_python_data_science.ipynb) | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/guifav/math-statistics-for-ai/blob/main/notebooks/02-data-science/2_1_python_data_science.ipynb) | 42 | NumPy, Pandas, visualização, limpeza, feature engineering e pipeline exploratório. |
| [`2_2_eda_completa.ipynb`](notebooks/02-data-science/2_2_eda_completa.ipynb) | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/guifav/math-statistics-for-ai/blob/main/notebooks/02-data-science/2_2_eda_completa.ipynb) | 42 | Framework de EDA, missing values, outliers, relações multivariadas e leakage. |
| [`2_3_sql_e_apis.ipynb`](notebooks/02-data-science/2_3_sql_e_apis.ipynb) | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/guifav/math-statistics-for-ai/blob/main/notebooks/02-data-science/2_3_sql_e_apis.ipynb) | 42 | SQL, joins, window functions, REST APIs, paginação, retry, JSON e scraping básico. |
| [`2_4_acesso_banco_dados.ipynb`](notebooks/02-data-science/2_4_acesso_banco_dados.ipynb) | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/guifav/math-statistics-for-ai/blob/main/notebooks/02-data-science/2_4_acesso_banco_dados.ipynb) | 41 | SQLite, PostgreSQL, ORM, feature store, Parquet, pipelines e segurança de dados. |

### 03 - Machine Learning

| Notebook | Colab | Células | Descrição |
|---|---|---:|---|
| [`3_0_tutorial_from_scratch.ipynb`](notebooks/03-machine-learning/3_0_tutorial_from_scratch.ipynb) | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/guifav/math-statistics-for-ai/blob/main/notebooks/03-machine-learning/3_0_tutorial_from_scratch.ipynb) | 53 | Fluxo completo de classificação, da preparação dos dados à avaliação de modelos. |
| [`3_1_classificacao_completa.ipynb`](notebooks/03-machine-learning/3_1_classificacao_completa.ipynb) | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/guifav/math-statistics-for-ai/blob/main/notebooks/03-machine-learning/3_1_classificacao_completa.ipynb) | 51 | Regressão logística, árvores, Random Forest, métricas, ROC, PR curve e validação. |
| [`3_2_regressao_modelos.ipynb`](notebooks/03-machine-learning/3_2_regressao_modelos.ipynb) | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/guifav/math-statistics-for-ai/blob/main/notebooks/03-machine-learning/3_2_regressao_modelos.ipynb) | 46 | Regressão linear, regularização, árvores, boosting, métricas e diagnóstico de modelos. |
| [`3_3_arvores_ensemble.ipynb`](notebooks/03-machine-learning/3_3_arvores_ensemble.ipynb) | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/guifav/math-statistics-for-ai/blob/main/notebooks/03-machine-learning/3_3_arvores_ensemble.ipynb) | 41 | Decision trees, bagging, Random Forest, AdaBoost, Gradient Boosting e trade-offs. |
| [`3_4_svm_kernel.ipynb`](notebooks/03-machine-learning/3_4_svm_kernel.ipynb) | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/guifav/math-statistics-for-ai/blob/main/notebooks/03-machine-learning/3_4_svm_kernel.ipynb) | 40 | Margens, vetores de suporte, kernels, gamma, C e classificação não linear. |
| [`3_5_clustering.ipynb`](notebooks/03-machine-learning/3_5_clustering.ipynb) | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/guifav/math-statistics-for-ai/blob/main/notebooks/03-machine-learning/3_5_clustering.ipynb) | 38 | K-Means, DBSCAN, clustering hierárquico, GMM e avaliação de clusters. |
| [`3_6_reducao_dimensionalidade.ipynb`](notebooks/03-machine-learning/3_6_reducao_dimensionalidade.ipynb) | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/guifav/math-statistics-for-ai/blob/main/notebooks/03-machine-learning/3_6_reducao_dimensionalidade.ipynb) | 38 | Maldição da dimensionalidade, PCA, t-SNE, visão conceitual de UMAP, interpretação e visualização. |

### 04 - Deep Learning

| Notebook | Colab | Células | Descrição |
|---|---|---:|---|
| [`4_1_fundamentos_redes_neurais.ipynb`](notebooks/04-deep-learning/4_1_fundamentos_redes_neurais.ipynb) | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/guifav/math-statistics-for-ai/blob/main/notebooks/04-deep-learning/4_1_fundamentos_redes_neurais.ipynb) | 38 | Neurônios, ativações, perceptron, MLP, backpropagation e treinamento básico. |
| [`4_2_arquiteturas_deep.ipynb`](notebooks/04-deep-learning/4_2_arquiteturas_deep.ipynb) | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/guifav/math-statistics-for-ai/blob/main/notebooks/04-deep-learning/4_2_arquiteturas_deep.ipynb) | 41 | CNNs, RNNs, Transformers, profundidade, conectividade e hierarquia de features. |
| [`4_3_treinamento_deep.ipynb`](notebooks/04-deep-learning/4_3_treinamento_deep.ipynb) | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/guifav/math-statistics-for-ai/blob/main/notebooks/04-deep-learning/4_3_treinamento_deep.ipynb) | 39 | Inicialização, otimizadores, regularização, normalização, schedules e diagnóstico. |
| [`4_4_transfer_learning.ipynb`](notebooks/04-deep-learning/4_4_transfer_learning.ipynb) | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/guifav/math-statistics-for-ai/blob/main/notebooks/04-deep-learning/4_4_transfer_learning.ipynb) | 35 | Feature extraction, fine-tuning, congelamento de camadas e adaptação de modelos. |
| [`4_5_aceleracao_hardware.ipynb`](notebooks/04-deep-learning/4_5_aceleracao_hardware.ipynb) | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/guifav/math-statistics-for-ai/blob/main/notebooks/04-deep-learning/4_5_aceleracao_hardware.ipynb) | 36 | GPU, batching, precisão mista, memória, paralelismo e otimização de treino. |
| [`4_6_otimizacao_python.ipynb`](notebooks/04-deep-learning/4_6_otimizacao_python.ipynb) | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/guifav/math-statistics-for-ai/blob/main/notebooks/04-deep-learning/4_6_otimizacao_python.ipynb) | 35 | Profiling, vetorização, memória, paralelismo e melhoria de performance em pipelines. |

### 05 - Domínios Aplicados

#### 05A - Computer Vision

| Notebook | Colab | Células | Descrição |
|---|---|---:|---|
| [`5A_1_cnn_fundamentos.ipynb`](notebooks/05-dominios-aplicados/05A-computer-vision/5A_1_cnn_fundamentos.ipynb) | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/guifav/math-statistics-for-ai/blob/main/notebooks/05-dominios-aplicados/05A-computer-vision/5A_1_cnn_fundamentos.ipynb) | 43 | Convolução, pooling, feature maps, receptive field e blocos de CNNs. |
| [`5A_2_classificacao_imagens.ipynb`](notebooks/05-dominios-aplicados/05A-computer-vision/5A_2_classificacao_imagens.ipynb) | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/guifav/math-statistics-for-ai/blob/main/notebooks/05-dominios-aplicados/05A-computer-vision/5A_2_classificacao_imagens.ipynb) | 35 | Transfer learning, training recipes, loss functions, desbalanceamento, métricas e calibração. |
| [`5A_3_deteccao_objetos.ipynb`](notebooks/05-dominios-aplicados/05A-computer-vision/5A_3_deteccao_objetos.ipynb) | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/guifav/math-statistics-for-ai/blob/main/notebooks/05-dominios-aplicados/05A-computer-vision/5A_3_deteccao_objetos.ipynb) | 44 | Bounding boxes, IoU, NMS, anchor boxes, YOLO, R-CNN e métricas de detecção. |
| [`5A_4_segmentacao.ipynb`](notebooks/05-dominios-aplicados/05A-computer-vision/5A_4_segmentacao.ipynb) | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/guifav/math-statistics-for-ai/blob/main/notebooks/05-dominios-aplicados/05A-computer-vision/5A_4_segmentacao.ipynb) | 40 | Segmentação semântica, instance segmentation, panoptic segmentation, U-Net e métricas. |
| [`5A_5_vision_transformers.ipynb`](notebooks/05-dominios-aplicados/05A-computer-vision/5A_5_vision_transformers.ipynb) | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/guifav/math-statistics-for-ai/blob/main/notebooks/05-dominios-aplicados/05A-computer-vision/5A_5_vision_transformers.ipynb) | 37 | Patches, self-attention visual, ViT, DeiT, Swin, MAE, self-supervised learning, CLIP e foundation models (SAM). |

#### 05B - NLP

| Notebook | Colab | Células | Descrição |
|---|---|---:|---|
| [`5B_1_nlp_classico.ipynb`](notebooks/05-dominios-aplicados/05B-nlp/5B_1_nlp_classico.ipynb) | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/guifav/math-statistics-for-ai/blob/main/notebooks/05-dominios-aplicados/05B-nlp/5B_1_nlp_classico.ipynb) | 37 | Tokenização, normalização, bag-of-words, TF-IDF, n-grams e classificação clássica. |
| [`5B_2_word_embeddings.ipynb`](notebooks/05-dominios-aplicados/05B-nlp/5B_2_word_embeddings.ipynb) | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/guifav/math-statistics-for-ai/blob/main/notebooks/05-dominios-aplicados/05B-nlp/5B_2_word_embeddings.ipynb) | 27 | Word2Vec, GloVe, similaridade semântica, analogias e representações distribuídas. |
| [`5B_3_rnn_lstm_nlp.ipynb`](notebooks/05-dominios-aplicados/05B-nlp/5B_3_rnn_lstm_nlp.ipynb) | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/guifav/math-statistics-for-ai/blob/main/notebooks/05-dominios-aplicados/05B-nlp/5B_3_rnn_lstm_nlp.ipynb) | 24 | Sequências, RNN, LSTM, GRU, vanishing gradients e tarefas NLP sequenciais. |
| [`5B_4_transformers_bert.ipynb`](notebooks/05-dominios-aplicados/05B-nlp/5B_4_transformers_bert.ipynb) | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/guifav/math-statistics-for-ai/blob/main/notebooks/05-dominios-aplicados/05B-nlp/5B_4_transformers_bert.ipynb) | 28 | Self-attention, multi-head attention, positional encoding, BERT e fine-tuning. |
| [`5B_5_large_language_models.ipynb`](notebooks/05-dominios-aplicados/05B-nlp/5B_5_large_language_models.ipynb) | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/guifav/math-statistics-for-ai/blob/main/notebooks/05-dominios-aplicados/05B-nlp/5B_5_large_language_models.ipynb) | 26 | Scaling laws, prompting, zero-shot, few-shot, alinhamento e capacidades emergentes. |
| [`5B_6_rag_aplicacoes_llm_parte1.ipynb`](notebooks/05-dominios-aplicados/05B-nlp/5B_6_rag_aplicacoes_llm_parte1.ipynb) | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/guifav/math-statistics-for-ai/blob/main/notebooks/05-dominios-aplicados/05B-nlp/5B_6_rag_aplicacoes_llm_parte1.ipynb) | 13 | Fundamentos de RAG, document chunking, embeddings para retrieval, vector databases e pipelines RAG completos. |
| [`5B_6_rag_aplicacoes_llm_parte2.ipynb`](notebooks/05-dominios-aplicados/05B-nlp/5B_6_rag_aplicacoes_llm_parte2.ipynb) | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/guifav/math-statistics-for-ai/blob/main/notebooks/05-dominios-aplicados/05B-nlp/5B_6_rag_aplicacoes_llm_parte2.ipynb) | 31 | Técnicas avançadas de RAG, agents e tool use, métricas de avaliação, aplicações práticas e exercícios. |

#### 05C - Generative AI

| Notebook | Colab | Células | Descrição |
|---|---|---:|---|
| [`5C_1_gans.ipynb`](notebooks/05-dominios-aplicados/05C-generative-ai/5C_1_gans.ipynb) | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/guifav/math-statistics-for-ai/blob/main/notebooks/05-dominios-aplicados/05C-generative-ai/5C_1_gans.ipynb) | 24 | Gerador, discriminador, treinamento adversarial, instabilidade e aplicações generativas. |
| [`5C_2_vaes.ipynb`](notebooks/05-dominios-aplicados/05C-generative-ai/5C_2_vaes.ipynb) | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/guifav/math-statistics-for-ai/blob/main/notebooks/05-dominios-aplicados/05C-generative-ai/5C_2_vaes.ipynb) | 24 | Encoder, decoder, espaço latente, ELBO, KL divergence, beta-VAE e interpolação. |
| [`5C_3_diffusion_models_parte1.ipynb`](notebooks/05-dominios-aplicados/05C-generative-ai/5C_3_diffusion_models_parte1.ipynb) | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/guifav/math-statistics-for-ai/blob/main/notebooks/05-dominios-aplicados/05C-generative-ai/5C_3_diffusion_models_parte1.ipynb) | 14 | Processo forward e reverse, noise schedules, DDPM, U-Net, DDIM, Classifier-Free Guidance, Latent Diffusion e comparativo com GANs e VAEs. |
| [`5C_3_diffusion_models_parte2.ipynb`](notebooks/05-dominios-aplicados/05C-generative-ai/5C_3_diffusion_models_parte2.ipynb) | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/guifav/math-statistics-for-ai/blob/main/notebooks/05-dominios-aplicados/05C-generative-ai/5C_3_diffusion_models_parte2.ipynb) | 14 | Exercícios práticos de diffusion models, erros comuns, conexões com o currículo, resumo hierárquico e soluções. |
| [`5C_4_finetuning_generativo.ipynb`](notebooks/05-dominios-aplicados/05C-generative-ai/5C_4_finetuning_generativo.ipynb) | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/guifav/math-statistics-for-ai/blob/main/notebooks/05-dominios-aplicados/05C-generative-ai/5C_4_finetuning_generativo.ipynb) | 22 | Transfer learning, LoRA, adapters, datasets, avaliação e riscos de overfitting. |
| [`5C_5_multimodal_ai.ipynb`](notebooks/05-dominios-aplicados/05C-generative-ai/5C_5_multimodal_ai.ipynb) | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/guifav/math-statistics-for-ai/blob/main/notebooks/05-dominios-aplicados/05C-generative-ai/5C_5_multimodal_ai.ipynb) | 21 | Representações multimodais, texto-imagem, áudio, vídeo, alinhamento e avaliação. |

#### 05D - Séries Temporais

| Notebook | Colab | Células | Descrição |
|---|---|---:|---|
| [`5D_1_series_temporais_fundamentos.ipynb`](notebooks/05-dominios-aplicados/05D-series-temporais/5D_1_series_temporais_fundamentos.ipynb) | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/guifav/math-statistics-for-ai/blob/main/notebooks/05-dominios-aplicados/05D-series-temporais/5D_1_series_temporais_fundamentos.ipynb) | 52 | Componentes temporais, estacionariedade, ACF, PACF, diferenciação e suavização. |
| [`5D_2_arima_prophet.ipynb`](notebooks/05-dominios-aplicados/05D-series-temporais/5D_2_arima_prophet.ipynb) | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/guifav/math-statistics-for-ai/blob/main/notebooks/05-dominios-aplicados/05D-series-temporais/5D_2_arima_prophet.ipynb) | 31 | ARIMA, SARIMA, Prophet, decomposição, sazonalidade e validação temporal. |
| [`5D_3_ml_series_temporais_parte1.ipynb`](notebooks/05-dominios-aplicados/05D-series-temporais/5D_3_ml_series_temporais_parte1.ipynb) | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/guifav/math-statistics-for-ai/blob/main/notebooks/05-dominios-aplicados/05D-series-temporais/5D_3_ml_series_temporais_parte1.ipynb) | 43 | Feature engineering temporal, lag features, rolling windows, sliding window, modelos de regressão, validação walk-forward e erros comuns. |
| [`5D_3_ml_series_temporais_parte2.ipynb`](notebooks/05-dominios-aplicados/05D-series-temporais/5D_3_ml_series_temporais_parte2.ipynb) | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/guifav/math-statistics-for-ai/blob/main/notebooks/05-dominios-aplicados/05D-series-temporais/5D_3_ml_series_temporais_parte2.ipynb) | 17 | Resumo, checklist de boas práticas, conexões com o currículo e práticas avançadas de lags, rolling features e walk-forward com Scikit-Learn. |
| [`5D_4_dl_series_temporais.ipynb`](notebooks/05-dominios-aplicados/05D-series-temporais/5D_4_dl_series_temporais.ipynb) | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/guifav/math-statistics-for-ai/blob/main/notebooks/05-dominios-aplicados/05D-series-temporais/5D_4_dl_series_temporais.ipynb) | 49 | RNN, LSTM, GRU, TCN, Transformers e previsão sequencial multi-step. |

### 06 - MLOps

| Notebook | Colab | Células | Descrição |
|---|---|---:|---|
| [`6_1_deploy_modelos.ipynb`](notebooks/06-mlops/6_1_deploy_modelos.ipynb) | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/guifav/math-statistics-for-ai/blob/main/notebooks/06-mlops/6_1_deploy_modelos.ipynb) | 26 | Serialização, API, contratos, versionamento, health checks e preparação para produção. |
| [`6_2_mlflow_tracking.ipynb`](notebooks/06-mlops/6_2_mlflow_tracking.ipynb) | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/guifav/math-statistics-for-ai/blob/main/notebooks/06-mlops/6_2_mlflow_tracking.ipynb) | 25 | Experimentos, parâmetros, métricas, artifacts, model registry e comparação de runs. |
| [`6_3_monitoramento_drift.ipynb`](notebooks/06-mlops/6_3_monitoramento_drift.ipynb) | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/guifav/math-statistics-for-ai/blob/main/notebooks/06-mlops/6_3_monitoramento_drift.ipynb) | 24 | Data drift, concept drift, PSI, KS test, thresholds, alertas e retraining. |
| [`6_4_pipelines_automatizados.ipynb`](notebooks/06-mlops/6_4_pipelines_automatizados.ipynb) | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/guifav/math-statistics-for-ai/blob/main/notebooks/06-mlops/6_4_pipelines_automatizados.ipynb) | 23 | CI/CD, testes, orquestração DAG, quality gates, MLflow registry, princípio do DVC e pipelines end-to-end. |

## Política de Exercícios

Os notebooks combinam aula, prática guiada e soluções executáveis. Para evitar confusão entre material incompleto e exercício intencional:

- Enunciados usam a expressão `TAREFA DO ALUNO`, não marcadores genéricos de backlog.
- Células de prática recebem exclusivamente a tag `exercise`, devem executar sem lançar exceção (para não interromper o "Run All" no Jupyter ou Google Colab) e permanecem sem outputs/`execution_count` no repositório (Regras 6(b) e 14 do validador).
- O runner (`tools/run_notebooks.py --strict`) falha com código de saída 1 diante de qualquer exceção em células `exercise`, mas limpa `outputs` e `execution_count` dessas células ao gravar.
- Células com implementação de referência recebem exclusivamente a tag `solution` (executadas com outputs), sempre separadas das células `exercise`.
- O validador falha se encontrar tags duplas `["exercise", "solution"]`, `TAREFA DO ALUNO` em células de código sem tag `exercise`, marcadores genéricos de backlog, sintaxe Python inválida, referências internas quebradas ou caminhos temporários de geração.

## Desenvolvimento e Qualidade

- `requirements-base.txt` define o stack científico comum (32/58 notebooks, com Jupyter, `nbformat`, `nbclient`, `joblib` e `statsmodels>=0.15,<1`, sem PyTorch/HF/Prophet/MLOps); `requirements.txt` adiciona `torch>=2.6,<3`, `torchvision>=0.21,<1`, o stack NLP/Generative AI (`transformers>=4.43,<6`, `tokenizers`, `peft>=0.22,<1`, `packaging`), `prophet>=1.6,<2` e o stack MLOps (`fastapi`, `pydantic>=2,<3`, `httpx`, `mlflow`, `skops>=0.14,<1`) via PyPI padrão (todos os 58 notebooks em Linux, Windows e macOS Apple Silicon `arm64`; Macs Intel `x86_64` devem usar Google Colab ou `requirements-base.txt`; para Linux CPU-only sem bibliotecas NVIDIA, use o índice `whl/cpu` sobre `requirements-base.txt`); `requirements-gpu.txt` instala os wheels NVIDIA CUDA 12.4 (Python 3.11/3.12) sobre `requirements-base.txt`. Snapshots de resolução reproduzível para Python 3.12 ficam em `requirements/base-py312.txt` e `requirements/full-py312.txt` (gerados com `uv pip compile --universal --python-version 3.12`).
- `.github/workflows/validate.yml` executa a validação leve e a suíte unitária (`tests/`) em matriz Python 3.11 e 3.12 em push e pull request.
- `.github/workflows/execute-notebooks.yml` roda em pull requests que alteram `notebooks/**/*.ipynb`, `requirements*.txt`, `tools/run_notebooks.py`, `tests/**` ou o próprio workflow (executando a suíte unitária completa com `nbclient` e os notebooks alterados via `tools/run_notebooks.py --strict --no-write`, ou um smoke test mínimo quando nenhum notebook foi alterado) e também aceita disparo manual via `workflow_dispatch` por módulo ou currículo completo.
- `.gitignore` exclui caches, ambientes virtuais e checkpoints de notebooks.
- `LICENSE` define a licença MIT para o material deste repositório.

## Contribuições

Contribuições são bem-vindas por pull request. Antes de contribuir, leia
[`CONTRIBUTING.md`](CONTRIBUTING.md), rode `python3 tools/validate_notebooks.py`
e `python3 -m unittest discover -s tests -v`,
e reexecute os notebooks afetados para manter os outputs versionados consistentes.

Para problemas de segurança, consulte [`SECURITY.md`](SECURITY.md). Para regras
de convivência do projeto, consulte [`CODE_OF_CONDUCT.md`](CODE_OF_CONDUCT.md).

## Licença

Distribuído sob a licença MIT. Veja [`LICENSE`](LICENSE).
