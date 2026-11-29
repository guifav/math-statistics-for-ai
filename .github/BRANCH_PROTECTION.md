# Protecao da branch main

Este repositorio deve manter a branch `main` protegida. A protecao nao e
configurada por arquivos versionados; ela precisa ser aplicada nas configuracoes
do GitHub usando **Repository Rulesets**.

## Configuracao recomendada (Repository Rulesets)

Em `Settings > Rules > Rulesets > New branch ruleset` (nome sugerido: `main`):

- **Enforcement status**: `Active`
- **Target branches**: `Include default branch` (`~DEFAULT_BRANCH`, ou seja, `main`)
- **Rules**:
  - `Restrict deletions` (bloqueia delecao da branch)
  - `Block force pushes` (bloqueia force push)
  - `Require a pull request before merging`:
    - `Require conversation resolution before merging` habilitado
    - `Dismiss stale pull request approvals when new commits are pushed` habilitado
    - `Required approvals`: veja a secao abaixo sobre mantenedor unico vs multiplos mantenedores
  - `Require status checks to pass`:
    - Adicionar o check `validate` (workflow `Validate notebooks`)

Nota sobre checks condicionais: o workflow `Execute changed notebooks` (job
`execute`) usa filtro de caminhos (`paths`) em `pull_request` e nao roda em PRs
que alteram apenas documentacao. Por isso, mantenha `validate` como check
obrigatorio universal no ruleset para evitar PRs travados aguardando um check
que nao foi disparado.

## Mantenedor unico vs multiplos mantenedores

O GitHub nao permite que o autor de um PR aprove o proprio pull request.

- **Repositorio com mantenedor unico**: configure `Required approvals` como `0`
  (`required_approving_review_count: 0`) **sem** adicionar o administrador em
  `bypass_actors`. Assim o fluxo de merge nao fica travado, mas PR obrigatorio,
  status check `validate`, resolucao de conversas, bloqueio de force push e
  bloqueio de delecao continuam efetivos para todos (inclusive administradores),
  combinados com revisao independente antes do merge.
- **Cuidado com `bypass_actors`**: adicionar um administrador em `bypass_actors`
  permite ignorar regras e checks daquele ruleset. Caso algum cenario futuro
  exija bypass para regras especificas, mantenha as protecoes que nunca podem
  ser ignoradas (como bloqueio de force push, delecao e status checks criticos)
  em um ruleset separado sem `bypass_actors`.
- **Repositorio com multiplos mantenedores**: eleve `Required approvals` para
  pelo menos `1` e habilite `Require review from Code Owners` para exigir
  aprovacao formal de outro mantenedor.

## Motivo

Essas regras impedem push direto, force push e delecao acidental da branch
principal. Tambem garantem que toda contribuicao passe por pull request e pelo
validador de notebooks no CI antes do merge.
