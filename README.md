# CNPJ Mirror

Espelho dos dados públicos de CNPJ da Receita Federal, publicado como GitHub Releases (um release por mês, com tag `YYYY-MM`).

## Fontes

| Fonte | URL |
|-------|-----|
| Receita Federal (oficial) | https://arquivos.receitafederal.gov.br/public.php/dav/files/YggdBLfdninEJX9/ |
| Casa dos Dados (espelho) | https://dados-abertos-rf-cnpj.casadosdados.com.br/arquivos/ |

O download usa a fonte mais rápida e cai para a outra se falhar. A outra fonte também serve para conferir a cópia (veja abaixo).

## Conteúdo de cada release

| Tipo | Arquivos |
|------|----------|
| Empresas | `Empresas0.zip` a `Empresas9.zip` |
| Estabelecimentos | `Estabelecimentos0.zip` a `Estabelecimentos9.zip` |
| Sócios | `Socios0.zip` a `Socios9.zip` |
| Simples Nacional | `Simples.zip` |
| Tabelas de domínio | `Cnaes.zip`, `Motivos.zip`, `Municipios.zip`, `Naturezas.zip`, `Paises.zip`, `Qualificacoes.zip` |
| Checksums | `checksums.sha256` |

O GitHub limita cada arquivo de release a 2 GiB. Arquivos maiores (hoje, `Estabelecimentos0.zip`, com 2,19 GiB) são divididos em partes `.part-aa`, `.part-ab`, e assim por diante.

## Formato dos dados

Cada `.zip` contém um único CSV (por exemplo, `Cnaes.zip` traz `F.K03200$Z.D61212.CNAECSV`). Os arquivos são texto com campos separados por `;` e entre aspas, **sem linha de cabeçalho**, em **ISO-8859-1 (latin1)**, não UTF-8:

```
"0111301";"Cultivo de arroz"
```

O significado e a ordem das colunas de cada tabela estão no dicionário de dados da Receita Federal:

- [Layout dos arquivos (PDF)](https://www.gov.br/receitafederal/dados/cnpj-metadados.pdf)
- [Página oficial dos dados públicos do CNPJ](https://www.gov.br/receitafederal/pt-br/assuntos/orientacao-tributaria/cadastros/consultas/dados-publicos-cnpj)

Uma empresa aparece em `Empresas`, seus estabelecimentos em `Estabelecimentos` e seus sócios em `Socios`, ligados pelo CNPJ básico (os 8 primeiros dígitos). Os números no nome (`Empresas0` a `Empresas9`) dividem o volume em partes que não são faixas de CNPJ: em `Socios0`, `Socios8` e `Socios9` os CNPJs básicos vão de cerca de 00000000 a 98000000. Para achar um CNPJ, leia todas as partes.

## Como baixar

Um mês inteiro, com a [CLI do GitHub](https://cli.github.com/):

```
gh release download 2026-12 --repo neves/cnpj-mirror
```

Só alguns arquivos (o `--pattern` pode ser repetido):

```
gh release download 2026-12 --repo neves/cnpj-mirror \
  --pattern 'Empresas*.zip' --pattern checksums.sha256
```

Sem a CLI, cada arquivo tem uma URL direta:

```
https://github.com/neves/cnpj-mirror/releases/download/2026-12/Empresas0.zip
```

Para listar os meses disponíveis: `gh release list --repo neves/cnpj-mirror`.

Se o release tiver arquivos divididos, remonte antes de usar:

```
cat Estabelecimentos0.zip.part-* > Estabelecimentos0.zip
```

## Verificação de integridade

`checksums.sha256` contém o SHA-256 de cada arquivo. Para arquivos divididos, tem uma linha para cada parte e outra para o arquivo inteiro:

```
sha256sum -c --ignore-missing checksums.sha256
```

A Receita Federal não publica checksums. A garantia de cópia exata vem da comparação entre as duas fontes: o workflow baixa cada arquivo de uma fonte, calcula o SHA-256, lê o mesmo arquivo da outra fonte em streaming e só publica se os hashes forem iguais. Um mês só é espelhado quando as duas fontes já o têm.

## Automação

O workflow [`mirror.yml`](.github/workflows/mirror.yml) roda todos os dias às 06:00 UTC, e também sob demanda (Actions, Mirror CNPJ, Run workflow, com o mês `YYYY-MM` opcional).

1. `detect`: descobre o mês mais recente com os 37 arquivos completos, lista nome e tamanho de cada um e mede qual fonte é mais rápida.
2. `create-release`: cria o release em rascunho (draft), ou reutiliza o existente.
3. `upload-file`: um job por arquivo, em paralelo. Baixa, confere o tamanho, confere o SHA-256 contra a outra fonte, divide se passar de 2 GiB, envia ao release e grava o hash. Até 3 tentativas por arquivo.
4. `finalize`: confere que todos os arquivos estão no release, monta o `checksums.sha256` e publica o release.

O release fica em rascunho até o mês inteiro estar espelhado. Se o workflow for interrompido, a próxima execução pula os arquivos já enviados.

## Volume e retenção

Um mês ocupa cerca de 7,9 GB (7,4 GiB), ou seja, uns 95 GB por ano. O GitHub limita cada arquivo de release a 2 GiB e cada release a 1000 arquivos, mas não limita o tamanho total nem a banda ([documentação](https://docs.github.com/en/repositories/releasing-projects-on-github/about-releases)).

Nada é apagado automaticamente: todos os meses espelhados ficam disponíveis. Meses anteriores a 2026-12 não foram espelhados; para incluir um, rode o workflow manualmente informando o mês.

## Aviso

Este é um projeto independente, sem vínculo com a Receita Federal nem com a Casa dos Dados. Os dados são públicos e publicados pela Receita Federal; este repositório só os copia. A fonte de referência continua sendo a da Receita, e uma cópia aqui não substitui uma consulta oficial. Não há garantia de disponibilidade nem de atualização no prazo.

Os arquivos de sócios têm nomes de pessoas físicas (com CPF parcialmente mascarado). Quem usa os dados é responsável por cumprir a LGPD.
