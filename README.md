# Math & Statistics for AI

Curriculo educacional em portugues para estudar matematica, estatistica, machine learning, deep learning, dominios aplicados e MLOps com notebooks Jupyter executaveis.

**Artigo:** [Por onde se aprofundar em IA: matemática, estatística e ML](https://guifav.dev/blog/por-onde-se-aprofundar-em-ia/)

## Estado Atual

- **Notebooks:** 58
- **Celulas:** 2321 (1430 markdown, 891 codigo)
- **Organizacao:** notebooks separados por modulo em `notebooks/`; o modulo 05 agrupa submodulos 05A, 05B, 05C e 05D.
- **Validacao:** `python3 tools/validate_notebooks.py` checa JSON, cabecalho padrao, metadados, referencias internas `.ipynb`, sintaxe Python das celulas e vazamento de caminhos temporarios.
- **Exercicios:** prompts usam `TAREFA DO ALUNO`; celulas de solucao sao marcadas com tag `solution`.

## Estrutura

| Modulo | Pasta | Notebooks | Descricao |
|---|---:|---:|---|
| 00 - Matematica | `notebooks/00-matematica` | 9 | Base matematica para algoritmos de ML. |
| 01 - Estatistica | `notebooks/01-estatistica` | 5 | Estatistica descritiva, inferencial, bayesiana e experimental. |
| 02 - Data Science | `notebooks/02-data-science` | 4 | Python, EDA, SQL, APIs e bancos de dados. |
| 03 - Machine Learning | `notebooks/03-machine-learning` | 7 | Modelos classicos supervisionados e nao-supervisionados. |
| 04 - Deep Learning | `notebooks/04-deep-learning` | 6 | Redes neurais, treinamento, transfer learning e performance. |
| 05 - Dominios Aplicados | `notebooks/05-dominios-aplicados` | 23 | Modulo agregador para visao computacional, NLP, IA generativa e series temporais. |
| 06 - MLOps | `notebooks/06-mlops` | 4 | Deploy, tracking, monitoramento, drift e pipelines. |

### Submodulos do Modulo 05

| Submodulo | Pasta | Notebooks | Descricao |
|---|---:|---:|---|
| 05A - Computer Vision | `notebooks/05-dominios-aplicados/05A-computer-vision` | 5 | CNNs, classificacao, deteccao, segmentacao e ViTs. |
| 05B - NLP | `notebooks/05-dominios-aplicados/05B-nlp` | 7 | NLP classico, embeddings, RNNs, Transformers, LLMs e RAG. |
| 05C - Generative AI | `notebooks/05-dominios-aplicados/05C-generative-ai` | 6 | GANs, VAEs, diffusion, fine-tuning e IA multimodal. |
| 05D - Series Temporais | `notebooks/05-dominios-aplicados/05D-series-temporais` | 5 | Fundamentos, ARIMA/Prophet, ML e deep learning temporal. |

## Pre-requisitos e Trilhas de Estudo por Perfil

**Pre-requisitos minimos:** logica basica de programacao em Python (variaveis, loops, funcoes) e matematica de ensino medio. Os modulos `00` e `01` constroem do zero toda a base necessaria para os modulos seguintes.

Voce nao precisa seguir os 58 notebooks em ordem linear. Escolha a trilha mais proxima do seu objetivo:

| Perfil / Objetivo | Sequencia recomendada | Ambiente necessario |
|---|---|---|
| **Base Matematica e Estatistica** (entender a mecanica dos algoritmos) | `00-matematica` (`0_1`–`0_8`) -> `01-estatistica` (`1_1`–`1_5`) | Google Colab ou `requirements-base.txt` (sem PyTorch) |
| **Dados e Machine Learning Classico** (analise, SQL, APIs e modelos tabulares) | `02-data-science` (`2_1`–`2_4`) -> `03-machine-learning` (`3_0`–`3_6`) -> `05D` (`5D_1`, `5D_3`) | Google Colab ou `requirements-base.txt` (sem PyTorch) |
| **Deep Learning, Visao, NLP e GenAI / LLMs** (PyTorch, Transformers, RAG e LoRA) | `00` (`0_2`, `0_3`, `0_4`, `0_8`) -> `04-deep-learning` (`4_1`–`4_5`) -> `05A` (CV), `05B` (NLP/LLMs/RAG) ou `05C` (GenAI/LoRA/CLIP) | Google Colab ou `requirements.txt` completo |
| **Series Temporais e MLOps em Producao** (previsao, deploy, tracking e pipelines) | `01` (`1_2`, `1_4`) -> `05D-series-temporais` (`5D_1`–`5D_4`) -> `06-mlops` (`6_1`–`6_4`) | Google Colab (com `!pip install`) ou `requirements.txt` completo |

## Como Usar

### Opcao 1: Abrir direto no Google Colab (sem instalacao local)

Cada notebook abaixo traz o botao **Open in Colab** no catalogo e no proprio cabecalho. Essa e a forma mais rapida de comecar — especialmente nos modulos `00` a `03`, evitando criar ambiente virtual local antes de rodar os primeiros graficos.

- Os modulos `00` a `05` executam diretamente no runtime padrao do Colab (em `5C_4_finetuning_generativo.ipynb`, rode `!pip install -q peft` caso nao esteja pre-instalado).
- No modulo `06-mlops` (`6_1`, `6_2`, `6_4`), execute `!pip install -q fastapi httpx mlflow skops` na primeira celula do Colab.

### Opcao 2: Ambiente local (Python 3.11 ou 3.12)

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

Depois, abra o Jupyter Lab:

```bash
jupyter lab notebooks
```

Para uma checagem rapida sem instalar o stack cientifico completo:

```bash
python3 tools/validate_notebooks.py
python3 -m unittest discover -s tests -v
```

## Catalogo dos Notebooks

### 00 - Matematica

| Notebook | Colab | Celulas | Descricao |
|---|---|---:|---|
| [`0_1_pre_calculo_funcoes_ml_parte1.ipynb`](notebooks/00-matematica/0_1_pre_calculo_funcoes_ml_parte1.ipynb) | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/guifav/math-statistics-for-ai/blob/main/notebooks/00-matematica/0_1_pre_calculo_funcoes_ml_parte1.ipynb) | 47 | Revisao de algebra basica, conceitos de funcoes, funcoes lineares, polinomiais, exponenciais, softmax e learning rate decay. |
| [`0_1_pre_calculo_funcoes_ml_parte2.ipynb`](notebooks/00-matematica/0_1_pre_calculo_funcoes_ml_parte2.ipynb) | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/guifav/math-statistics-for-ai/blob/main/notebooks/00-matematica/0_1_pre_calculo_funcoes_ml_parte2.ipynb) | 51 | Funcoes logaritmicas, cross-entropy, entropia, sigmoid, funcoes de ativacao em redes neurais e exercicios praticos. |
| [`0_2_algebra_linear_vetores.ipynb`](notebooks/00-matematica/0_2_algebra_linear_vetores.ipynb) | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/guifav/math-statistics-for-ai/blob/main/notebooks/00-matematica/0_2_algebra_linear_vetores.ipynb) | 50 | Vetores, produto interno, normas, distancias, similaridade e projecoes aplicadas a ML. |
| [`0_3_algebra_linear_matrizes.ipynb`](notebooks/00-matematica/0_3_algebra_linear_matrizes.ipynb) | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/guifav/math-statistics-for-ai/blob/main/notebooks/00-matematica/0_3_algebra_linear_matrizes.ipynb) | 78 | Matrizes, transformacoes lineares, sistemas, autovalores, PCA, SVD e recomendacao. |
| [`0_4_calculo_derivadas.ipynb`](notebooks/00-matematica/0_4_calculo_derivadas.ipynb) | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/guifav/math-statistics-for-ai/blob/main/notebooks/00-matematica/0_4_calculo_derivadas.ipynb) | 69 | Limites, derivadas, gradientes, Jacobiano, Hessiano, gradient descent e backpropagation. |
| [`0_5_calculo_integrais_series.ipynb`](notebooks/00-matematica/0_5_calculo_integrais_series.ipynb) | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/guifav/math-statistics-for-ai/blob/main/notebooks/00-matematica/0_5_calculo_integrais_series.ipynb) | 76 | Integrais, series, metodos numericos, AUC, Taylor, Monte Carlo e conexoes com probabilidade. |
| [`0_6_probabilidade_fundamentos.ipynb`](notebooks/00-matematica/0_6_probabilidade_fundamentos.ipynb) | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/guifav/math-statistics-for-ai/blob/main/notebooks/00-matematica/0_6_probabilidade_fundamentos.ipynb) | 63 | Eventos, probabilidade condicional, Bayes, variaveis aleatorias e distribuicoes fundamentais. |
| [`0_7_probabilidade_avancada.ipynb`](notebooks/00-matematica/0_7_probabilidade_avancada.ipynb) | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/guifav/math-statistics-for-ai/blob/main/notebooks/00-matematica/0_7_probabilidade_avancada.ipynb) | 60 | Distribuicoes conjuntas, MLE, inferencia bayesiana, normal multivariada e GMM. |
| [`0_8_otimizacao_ml.ipynb`](notebooks/00-matematica/0_8_otimizacao_ml.ipynb) | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/guifav/math-statistics-for-ai/blob/main/notebooks/00-matematica/0_8_otimizacao_ml.ipynb) | 56 | Funcoes de custo, convexidade, GD, SGD, Momentum, AdaGrad, RMSprop, Adam e regularizacao. |

### 01 - Estatistica

| Notebook | Colab | Celulas | Descricao |
|---|---|---:|---|
| [`1_1_estatistica_descritiva.ipynb`](notebooks/01-estatistica/1_1_estatistica_descritiva.ipynb) | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/guifav/math-statistics-for-ai/blob/main/notebooks/01-estatistica/1_1_estatistica_descritiva.ipynb) | 47 | Medidas de tendencia, dispersao, outliers, visualizacoes e analise bivariada. |
| [`1_2_estatistica_inferencial.ipynb`](notebooks/01-estatistica/1_2_estatistica_inferencial.ipynb) | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/guifav/math-statistics-for-ai/blob/main/notebooks/01-estatistica/1_2_estatistica_inferencial.ipynb) | 45 | Amostragem, intervalos de confianca, testes, ANOVA, bootstrap e multiplos testes. |
| [`1_3_estatistica_bayesiana.ipynb`](notebooks/01-estatistica/1_3_estatistica_bayesiana.ipynb) | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/guifav/math-statistics-for-ai/blob/main/notebooks/01-estatistica/1_3_estatistica_bayesiana.ipynb) | 43 | Priors, likelihood, posterior, modelos conjugados, Naive Bayes, MAP e regularizacao. |
| [`1_4_regressao_estatistica.ipynb`](notebooks/01-estatistica/1_4_regressao_estatistica.ipynb) | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/guifav/math-statistics-for-ai/blob/main/notebooks/01-estatistica/1_4_regressao_estatistica.ipynb) | 42 | OLS, diagnostico de residuos, multicolinearidade, regularizacao e learning curves. |
| [`1_5_design_experimentos.ipynb`](notebooks/01-estatistica/1_5_design_experimentos.ipynb) | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/guifav/math-statistics-for-ai/blob/main/notebooks/01-estatistica/1_5_design_experimentos.ipynb) | 38 | Randomizacao, poder estatistico, A/B testing, causalidade, DAGs e validacao temporal. |

### 02 - Data Science

| Notebook | Colab | Celulas | Descricao |
|---|---|---:|---|
| [`2_1_python_data_science.ipynb`](notebooks/02-data-science/2_1_python_data_science.ipynb) | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/guifav/math-statistics-for-ai/blob/main/notebooks/02-data-science/2_1_python_data_science.ipynb) | 42 | NumPy, Pandas, visualizacao, limpeza, feature engineering e pipeline exploratorio. |
| [`2_2_eda_completa.ipynb`](notebooks/02-data-science/2_2_eda_completa.ipynb) | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/guifav/math-statistics-for-ai/blob/main/notebooks/02-data-science/2_2_eda_completa.ipynb) | 42 | Framework de EDA, missing values, outliers, relacoes multivariadas e leakage. |
| [`2_3_sql_e_apis.ipynb`](notebooks/02-data-science/2_3_sql_e_apis.ipynb) | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/guifav/math-statistics-for-ai/blob/main/notebooks/02-data-science/2_3_sql_e_apis.ipynb) | 42 | SQL, joins, window functions, REST APIs, paginacao, retry, JSON e scraping basico. |
| [`2_4_acesso_banco_dados.ipynb`](notebooks/02-data-science/2_4_acesso_banco_dados.ipynb) | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/guifav/math-statistics-for-ai/blob/main/notebooks/02-data-science/2_4_acesso_banco_dados.ipynb) | 41 | SQLite, PostgreSQL, ORM, feature store, Parquet, pipelines e seguranca de dados. |

### 03 - Machine Learning

| Notebook | Colab | Celulas | Descricao |
|---|---|---:|---|
| [`3_0_tutorial_from_scratch.ipynb`](notebooks/03-machine-learning/3_0_tutorial_from_scratch.ipynb) | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/guifav/math-statistics-for-ai/blob/main/notebooks/03-machine-learning/3_0_tutorial_from_scratch.ipynb) | 53 | Fluxo completo de classificacao, da preparacao dos dados a avaliacao de modelos. |
| [`3_1_classificacao_completa.ipynb`](notebooks/03-machine-learning/3_1_classificacao_completa.ipynb) | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/guifav/math-statistics-for-ai/blob/main/notebooks/03-machine-learning/3_1_classificacao_completa.ipynb) | 51 | Regressao logistica, arvores, Random Forest, metricas, ROC, PR curve e validacao. |
| [`3_2_regressao_modelos.ipynb`](notebooks/03-machine-learning/3_2_regressao_modelos.ipynb) | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/guifav/math-statistics-for-ai/blob/main/notebooks/03-machine-learning/3_2_regressao_modelos.ipynb) | 46 | Regressao linear, regularizacao, arvores, boosting, metricas e diagnostico de modelos. |
| [`3_3_arvores_ensemble.ipynb`](notebooks/03-machine-learning/3_3_arvores_ensemble.ipynb) | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/guifav/math-statistics-for-ai/blob/main/notebooks/03-machine-learning/3_3_arvores_ensemble.ipynb) | 41 | Decision trees, bagging, Random Forest, AdaBoost, Gradient Boosting e trade-offs. |
| [`3_4_svm_kernel.ipynb`](notebooks/03-machine-learning/3_4_svm_kernel.ipynb) | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/guifav/math-statistics-for-ai/blob/main/notebooks/03-machine-learning/3_4_svm_kernel.ipynb) | 40 | Margens, vetores de suporte, kernels, gamma, C e classificacao nao-linear. |
| [`3_5_clustering.ipynb`](notebooks/03-machine-learning/3_5_clustering.ipynb) | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/guifav/math-statistics-for-ai/blob/main/notebooks/03-machine-learning/3_5_clustering.ipynb) | 38 | K-Means, DBSCAN, clustering hierarquico, GMM e avaliacao de clusters. |
| [`3_6_reducao_dimensionalidade.ipynb`](notebooks/03-machine-learning/3_6_reducao_dimensionalidade.ipynb) | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/guifav/math-statistics-for-ai/blob/main/notebooks/03-machine-learning/3_6_reducao_dimensionalidade.ipynb) | 38 | Maldicao da dimensionalidade, PCA, t-SNE, UMAP, interpretacao e visualizacao. |

### 04 - Deep Learning

| Notebook | Colab | Celulas | Descricao |
|---|---|---:|---|
| [`4_1_fundamentos_redes_neurais.ipynb`](notebooks/04-deep-learning/4_1_fundamentos_redes_neurais.ipynb) | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/guifav/math-statistics-for-ai/blob/main/notebooks/04-deep-learning/4_1_fundamentos_redes_neurais.ipynb) | 37 | Neuronios, ativacoes, perceptron, MLP, backpropagation e treinamento basico. |
| [`4_2_arquiteturas_deep.ipynb`](notebooks/04-deep-learning/4_2_arquiteturas_deep.ipynb) | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/guifav/math-statistics-for-ai/blob/main/notebooks/04-deep-learning/4_2_arquiteturas_deep.ipynb) | 41 | CNNs, RNNs, Transformers, profundidade, conectividade e hierarquia de features. |
| [`4_3_treinamento_deep.ipynb`](notebooks/04-deep-learning/4_3_treinamento_deep.ipynb) | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/guifav/math-statistics-for-ai/blob/main/notebooks/04-deep-learning/4_3_treinamento_deep.ipynb) | 39 | Inicializacao, otimizadores, regularizacao, normalizacao, schedules e diagnostico. |
| [`4_4_transfer_learning.ipynb`](notebooks/04-deep-learning/4_4_transfer_learning.ipynb) | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/guifav/math-statistics-for-ai/blob/main/notebooks/04-deep-learning/4_4_transfer_learning.ipynb) | 35 | Feature extraction, fine-tuning, congelamento de camadas e adaptacao de modelos. |
| [`4_5_aceleracao_hardware.ipynb`](notebooks/04-deep-learning/4_5_aceleracao_hardware.ipynb) | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/guifav/math-statistics-for-ai/blob/main/notebooks/04-deep-learning/4_5_aceleracao_hardware.ipynb) | 36 | GPU, batching, precisao mista, memoria, paralelismo e otimizacao de treino. |
| [`4_6_otimizacao_python.ipynb`](notebooks/04-deep-learning/4_6_otimizacao_python.ipynb) | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/guifav/math-statistics-for-ai/blob/main/notebooks/04-deep-learning/4_6_otimizacao_python.ipynb) | 35 | Profiling, vetorizacao, memoria, paralelismo e melhoria de performance em pipelines. |

### 05 - Dominios Aplicados

#### 05A - Computer Vision

| Notebook | Colab | Celulas | Descricao |
|---|---|---:|---|
| [`5A_1_cnn_fundamentos.ipynb`](notebooks/05-dominios-aplicados/05A-computer-vision/5A_1_cnn_fundamentos.ipynb) | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/guifav/math-statistics-for-ai/blob/main/notebooks/05-dominios-aplicados/05A-computer-vision/5A_1_cnn_fundamentos.ipynb) | 43 | Convolucao, pooling, feature maps, receptive field e blocos de CNNs. |
| [`5A_2_classificacao_imagens.ipynb`](notebooks/05-dominios-aplicados/05A-computer-vision/5A_2_classificacao_imagens.ipynb) | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/guifav/math-statistics-for-ai/blob/main/notebooks/05-dominios-aplicados/05A-computer-vision/5A_2_classificacao_imagens.ipynb) | 35 | Dados de imagem, augmentations, desbalanceamento, avaliacao e interpretabilidade. |
| [`5A_3_deteccao_objetos.ipynb`](notebooks/05-dominios-aplicados/05A-computer-vision/5A_3_deteccao_objetos.ipynb) | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/guifav/math-statistics-for-ai/blob/main/notebooks/05-dominios-aplicados/05A-computer-vision/5A_3_deteccao_objetos.ipynb) | 44 | Bounding boxes, IoU, NMS, anchor boxes, YOLO, R-CNN e metricas de deteccao. |
| [`5A_4_segmentacao.ipynb`](notebooks/05-dominios-aplicados/05A-computer-vision/5A_4_segmentacao.ipynb) | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/guifav/math-statistics-for-ai/blob/main/notebooks/05-dominios-aplicados/05A-computer-vision/5A_4_segmentacao.ipynb) | 40 | Segmentacao semantica, instance segmentation, panoptic segmentation, U-Net e metricas. |
| [`5A_5_vision_transformers.ipynb`](notebooks/05-dominios-aplicados/05A-computer-vision/5A_5_vision_transformers.ipynb) | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/guifav/math-statistics-for-ai/blob/main/notebooks/05-dominios-aplicados/05A-computer-vision/5A_5_vision_transformers.ipynb) | 37 | Patches, self-attention visual, ViT, Swin, DETR e modelos vision-language. |

#### 05B - NLP

| Notebook | Colab | Celulas | Descricao |
|---|---|---:|---|
| [`5B_1_nlp_classico.ipynb`](notebooks/05-dominios-aplicados/05B-nlp/5B_1_nlp_classico.ipynb) | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/guifav/math-statistics-for-ai/blob/main/notebooks/05-dominios-aplicados/05B-nlp/5B_1_nlp_classico.ipynb) | 37 | Tokenizacao, normalizacao, bag-of-words, TF-IDF, n-grams e classificacao classica. |
| [`5B_2_word_embeddings.ipynb`](notebooks/05-dominios-aplicados/05B-nlp/5B_2_word_embeddings.ipynb) | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/guifav/math-statistics-for-ai/blob/main/notebooks/05-dominios-aplicados/05B-nlp/5B_2_word_embeddings.ipynb) | 27 | Word2Vec, GloVe, similaridade semantica, analogias e representacoes distribuidas. |
| [`5B_3_rnn_lstm_nlp.ipynb`](notebooks/05-dominios-aplicados/05B-nlp/5B_3_rnn_lstm_nlp.ipynb) | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/guifav/math-statistics-for-ai/blob/main/notebooks/05-dominios-aplicados/05B-nlp/5B_3_rnn_lstm_nlp.ipynb) | 24 | Sequencias, RNN, LSTM, GRU, vanishing gradients e tarefas NLP sequenciais. |
| [`5B_4_transformers_bert.ipynb`](notebooks/05-dominios-aplicados/05B-nlp/5B_4_transformers_bert.ipynb) | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/guifav/math-statistics-for-ai/blob/main/notebooks/05-dominios-aplicados/05B-nlp/5B_4_transformers_bert.ipynb) | 28 | Self-attention, multi-head attention, positional encoding, BERT e fine-tuning. |
| [`5B_5_large_language_models.ipynb`](notebooks/05-dominios-aplicados/05B-nlp/5B_5_large_language_models.ipynb) | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/guifav/math-statistics-for-ai/blob/main/notebooks/05-dominios-aplicados/05B-nlp/5B_5_large_language_models.ipynb) | 26 | Scaling laws, prompting, zero-shot, few-shot, alinhamento e capacidades emergentes. |
| [`5B_6_rag_aplicacoes_llm_parte1.ipynb`](notebooks/05-dominios-aplicados/05B-nlp/5B_6_rag_aplicacoes_llm_parte1.ipynb) | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/guifav/math-statistics-for-ai/blob/main/notebooks/05-dominios-aplicados/05B-nlp/5B_6_rag_aplicacoes_llm_parte1.ipynb) | 13 | Fundamentos de RAG, document chunking, embeddings para retrieval, vector databases e pipelines RAG completos. |
| [`5B_6_rag_aplicacoes_llm_parte2.ipynb`](notebooks/05-dominios-aplicados/05B-nlp/5B_6_rag_aplicacoes_llm_parte2.ipynb) | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/guifav/math-statistics-for-ai/blob/main/notebooks/05-dominios-aplicados/05B-nlp/5B_6_rag_aplicacoes_llm_parte2.ipynb) | 31 | Tecnicas avancadas de RAG, agents e tool use, metricas de avaliacao, aplicacoes praticas e exercicios. |

#### 05C - Generative AI

| Notebook | Colab | Celulas | Descricao |
|---|---|---:|---|
| [`5C_1_gans.ipynb`](notebooks/05-dominios-aplicados/05C-generative-ai/5C_1_gans.ipynb) | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/guifav/math-statistics-for-ai/blob/main/notebooks/05-dominios-aplicados/05C-generative-ai/5C_1_gans.ipynb) | 24 | Gerador, discriminador, treinamento adversarial, instabilidade e aplicacoes generativas. |
| [`5C_2_vaes.ipynb`](notebooks/05-dominios-aplicados/05C-generative-ai/5C_2_vaes.ipynb) | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/guifav/math-statistics-for-ai/blob/main/notebooks/05-dominios-aplicados/05C-generative-ai/5C_2_vaes.ipynb) | 24 | Encoder, decoder, espaco latente, ELBO, KL divergence, beta-VAE e interpolacao. |
| [`5C_3_diffusion_models_parte1.ipynb`](notebooks/05-dominios-aplicados/05C-generative-ai/5C_3_diffusion_models_parte1.ipynb) | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/guifav/math-statistics-for-ai/blob/main/notebooks/05-dominios-aplicados/05C-generative-ai/5C_3_diffusion_models_parte1.ipynb) | 14 | Processo forward e reverse, noise schedules, DDPM, U-Net, DDIM, Classifier-Free Guidance, Latent Diffusion e comparativo com GANs e VAEs. |
| [`5C_3_diffusion_models_parte2.ipynb`](notebooks/05-dominios-aplicados/05C-generative-ai/5C_3_diffusion_models_parte2.ipynb) | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/guifav/math-statistics-for-ai/blob/main/notebooks/05-dominios-aplicados/05C-generative-ai/5C_3_diffusion_models_parte2.ipynb) | 14 | Exercicios praticos de diffusion models, erros comuns, conexoes com o curriculo, resumo hierarquico e solucoes. |
| [`5C_4_finetuning_generativo.ipynb`](notebooks/05-dominios-aplicados/05C-generative-ai/5C_4_finetuning_generativo.ipynb) | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/guifav/math-statistics-for-ai/blob/main/notebooks/05-dominios-aplicados/05C-generative-ai/5C_4_finetuning_generativo.ipynb) | 22 | Transfer learning, LoRA, adapters, datasets, avaliacao e riscos de overfitting. |
| [`5C_5_multimodal_ai.ipynb`](notebooks/05-dominios-aplicados/05C-generative-ai/5C_5_multimodal_ai.ipynb) | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/guifav/math-statistics-for-ai/blob/main/notebooks/05-dominios-aplicados/05C-generative-ai/5C_5_multimodal_ai.ipynb) | 21 | Representacoes multimodais, texto-imagem, audio, video, alinhamento e avaliacao. |

#### 05D - Series Temporais

| Notebook | Colab | Celulas | Descricao |
|---|---|---:|---|
| [`5D_1_series_temporais_fundamentos.ipynb`](notebooks/05-dominios-aplicados/05D-series-temporais/5D_1_series_temporais_fundamentos.ipynb) | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/guifav/math-statistics-for-ai/blob/main/notebooks/05-dominios-aplicados/05D-series-temporais/5D_1_series_temporais_fundamentos.ipynb) | 52 | Componentes temporais, estacionariedade, ACF, PACF, diferenciacao e suavizacao. |
| [`5D_2_arima_prophet.ipynb`](notebooks/05-dominios-aplicados/05D-series-temporais/5D_2_arima_prophet.ipynb) | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/guifav/math-statistics-for-ai/blob/main/notebooks/05-dominios-aplicados/05D-series-temporais/5D_2_arima_prophet.ipynb) | 31 | ARIMA, SARIMA, Prophet, decomposicao, sazonalidade e validacao temporal. |
| [`5D_3_ml_series_temporais_parte1.ipynb`](notebooks/05-dominios-aplicados/05D-series-temporais/5D_3_ml_series_temporais_parte1.ipynb) | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/guifav/math-statistics-for-ai/blob/main/notebooks/05-dominios-aplicados/05D-series-temporais/5D_3_ml_series_temporais_parte1.ipynb) | 43 | Feature engineering temporal, lag features, rolling windows, sliding window, modelos de regressao, validacao walk-forward e erros comuns. |
| [`5D_3_ml_series_temporais_parte2.ipynb`](notebooks/05-dominios-aplicados/05D-series-temporais/5D_3_ml_series_temporais_parte2.ipynb) | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/guifav/math-statistics-for-ai/blob/main/notebooks/05-dominios-aplicados/05D-series-temporais/5D_3_ml_series_temporais_parte2.ipynb) | 48 | Resumo, checklist de boas praticas, conexoes com o curriculo e praticas avancadas de lags, rolling features e walk-forward com Scikit-Learn. |
| [`5D_4_dl_series_temporais.ipynb`](notebooks/05-dominios-aplicados/05D-series-temporais/5D_4_dl_series_temporais.ipynb) | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/guifav/math-statistics-for-ai/blob/main/notebooks/05-dominios-aplicados/05D-series-temporais/5D_4_dl_series_temporais.ipynb) | 83 | RNN, LSTM, GRU, TCN, Transformers e previsao sequencial multi-step. |

### 06 - MLOps

| Notebook | Colab | Celulas | Descricao |
|---|---|---:|---|
| [`6_1_deploy_modelos.ipynb`](notebooks/06-mlops/6_1_deploy_modelos.ipynb) | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/guifav/math-statistics-for-ai/blob/main/notebooks/06-mlops/6_1_deploy_modelos.ipynb) | 26 | Serializacao, API, contratos, versionamento, health checks e preparacao para producao. |
| [`6_2_mlflow_tracking.ipynb`](notebooks/06-mlops/6_2_mlflow_tracking.ipynb) | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/guifav/math-statistics-for-ai/blob/main/notebooks/06-mlops/6_2_mlflow_tracking.ipynb) | 25 | Experimentos, parametros, metricas, artifacts, model registry e comparacao de runs. |
| [`6_3_monitoramento_drift.ipynb`](notebooks/06-mlops/6_3_monitoramento_drift.ipynb) | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/guifav/math-statistics-for-ai/blob/main/notebooks/06-mlops/6_3_monitoramento_drift.ipynb) | 24 | Data drift, concept drift, PSI, KS test, thresholds, alertas e retraining. |
| [`6_4_pipelines_automatizados.ipynb`](notebooks/06-mlops/6_4_pipelines_automatizados.ipynb) | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/guifav/math-statistics-for-ai/blob/main/notebooks/06-mlops/6_4_pipelines_automatizados.ipynb) | 23 | CI/CD, testes, orquestracao, feature stores, DVC e pipelines end-to-end. |

## Politica de Exercicios

Os notebooks combinam aula, pratica guiada e solucoes executaveis. Para evitar confusao entre material incompleto e exercicio intencional:

- Enunciados usam a expressao `TAREFA DO ALUNO`, nao marcadores genericos de backlog.
- Celulas de pratica recebem exclusivamente a tag `exercise` (e permanecem sem outputs/execution_count).
- Celulas com implementacao de referencia recebem exclusivamente a tag `solution` (executadas com outputs), sempre separadas das celulas `exercise`.
- O validador falha se encontrar tags duplas `["exercise", "solution"]`, `TAREFA DO ALUNO` em celulas de codigo sem tag `exercise`, marcadores genericos de backlog, sintaxe Python invalida, referencias internas quebradas ou caminhos temporarios de geracao.

## Desenvolvimento e Qualidade

- `requirements-base.txt` define o stack cientifico comum (31/58 notebooks, com Jupyter e sem PyTorch/HF/Prophet/MLOps); `requirements.txt` adiciona `torch`, `torchvision`, o stack NLP/Generative AI (`transformers`, `tokenizers`, `peft`), `prophet` e o stack MLOps (`fastapi`, `httpx`, `mlflow`, `skops`) via PyPI padrao (todos os 58 notebooks; para Linux CPU-only sem bibliotecas NVIDIA, use o indice `whl/cpu` sobre `requirements-base.txt`); `requirements-gpu.txt` instala os wheels NVIDIA CUDA 12.4 (Python 3.11/3.12) sobre `requirements-base.txt`.
- `.github/workflows/validate.yml` executa a validacao leve e a suite unitaria (`tests/`) em matriz Python 3.11 e 3.12 em push e pull request.
- `.gitignore` exclui caches, ambientes virtuais e checkpoints de notebooks.
- `LICENSE` define a licenca MIT para o material deste repositorio.

## Contribuicoes

Contribuicoes sao bem-vindas por pull request. Antes de contribuir, leia
[`CONTRIBUTING.md`](CONTRIBUTING.md), rode `python3 tools/validate_notebooks.py`
e `python3 -m unittest discover -s tests -v`,
e re-execute os notebooks afetados para manter os outputs versionados consistentes.

Para problemas de seguranca, consulte [`SECURITY.md`](SECURITY.md). Para regras
de convivencia do projeto, consulte [`CODE_OF_CONDUCT.md`](CODE_OF_CONDUCT.md).

## Licenca

Distribuido sob a licenca MIT. Veja [`LICENSE`](LICENSE).
