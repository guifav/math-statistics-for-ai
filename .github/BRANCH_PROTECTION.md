# Proteção da branch main

Este repositório deve manter a branch `main` protegida. A proteção não é
configurada por arquivos versionados; ela precisa ser aplicada nas configurações
do GitHub usando **Repository Rulesets**.

## Configuração recomendada (Repository Rulesets)

Em `Settings > Rules > Rulesets > New branch ruleset` (nome sugerido: `main`):

- **Enforcement status**: `Active`
- **Target branches**: `Include default branch` (`~DEFAULT_BRANCH`, ou seja, `main`)
- **Rules**:
  - `Restrict deletions` (bloqueia deleção da branch)
  - `Block force pushes` (bloqueia force push)
  - `Require a pull request before merging`:
    - `Require conversation resolution before merging` habilitado
    - `Dismiss stale pull request approvals when new commits are pushed` habilitado
    - `Required approvals`: veja a seção abaixo sobre mantenedor único vs múltiplos mantenedores
  - `Require status checks to pass`:
    - Adicionar o check `validate` (workflow `Validate notebooks`)

Nota sobre checks condicionais: o workflow `Execute changed notebooks` (job
`execute`) usa filtro de caminhos (`paths`) em `pull_request` e não roda em PRs
que alteram apenas documentação. Por isso, mantenha `validate` como check
obrigatório universal no ruleset para evitar PRs travados aguardando um check
que não foi disparado.

## Mantenedor único vs múltiplos mantenedores

O GitHub não permite que o autor de um PR aprove o próprio pull request.

- **Repositório com mantenedor único**: configure `Required approvals` como `0`
  (`required_approving_review_count: 0`) **sem** adicionar o administrador em
  `bypass_actors`. Assim o fluxo de merge não fica travado, mas PR obrigatório,
  status check `validate`, resolução de conversas, bloqueio de force push e
  bloqueio de deleção continuam efetivos para todos (inclusive administradores),
  combinados com revisão independente antes do merge.
- **Cuidado com `bypass_actors`**: adicionar um administrador em `bypass_actors`
  permite ignorar regras e checks daquele ruleset. Caso algum cenário futuro
  exija bypass para regras específicas, mantenha as proteções que nunca podem
  ser ignoradas (como bloqueio de force push, deleção e status checks críticos)
  em um ruleset separado sem `bypass_actors`.
- **Repositório com múltiplos mantenedores**: eleve `Required approvals` para
  pelo menos `1` e habilite `Require review from Code Owners` para exigir
  aprovação formal de outro mantenedor.

## Motivo

Essas regras impedem push direto, force push e deleção acidental da branch
principal. Também garantem que toda contribuição passe por pull request e pelo
validador de notebooks no CI antes do merge.
