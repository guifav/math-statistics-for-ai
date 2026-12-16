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
    - Adicionar o check agregador `execute-status` (workflow `Execute changed notebooks`)

Nota sobre checks condicionais e agregador universal: o workflow
`Execute changed notebooks` dispara em todo `pull_request` com um job inicial
`changes` (que detecta alterações em `notebooks/**/*.ipynb`, `requirements*.txt`,
`requirements/*.txt`, `tools/run_notebooks.py`, `tests/**` ou no próprio
workflow). Quando há alterações nesse escopo, o job `execute` (matriz Python
3.11 e 3.12) é obrigatório e `execute-status` falha caso `execute` falhe ou
seja cancelado. Em PRs apenas de documentação (fora desse escopo), `execute` é
pulado e `execute-status` conclui como aprovado (dispensado), evitando PRs
travados.

Nota sobre o ruleset ativo (`16590873`): a inclusão do novo check agregador
`execute-status` no ruleset `16590873` junto a `validate` é aplicada pelo
mantenedor na Onda 3 do épico #81, mantendo `validate` ativo durante as Ondas 1
e 2 para não bloquear os PRs intermediários.

## Mantenedor único vs múltiplos mantenedores

O GitHub não permite que o autor de um PR aprove o próprio pull request.

- **Repositório com mantenedor único**: configure `Required approvals` como `0`
  (`required_approving_review_count: 0`) **sem** adicionar o administrador em
  `bypass_actors`. Assim o fluxo de merge não fica travado, mas PR obrigatório,
  status checks obrigatórios (`validate` e `execute-status`), resolução de conversas, bloqueio de force push e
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
