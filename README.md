# CNPJ Mirror

> Prefere Parquet? A versão Parquet deste espelho está em [neves/cnpj-parquet](https://github.com/neves/cnpj-parquet).

[![CI](https://github.com/neves/cnpj-mirror/actions/workflows/ci.yml/badge.svg)](https://github.com/neves/cnpj-mirror/actions/workflows/ci.yml)
[![Mirror CNPJ](https://github.com/neves/cnpj-mirror/actions/workflows/mirror.yml/badge.svg)](https://github.com/neves/cnpj-mirror/actions/workflows/mirror.yml)

Espelho dos dados públicos de CNPJ da Receita Federal, publicado como GitHub Releases (um release por mês, com tag `YYYY-MM`).

## Meses espelhados

<!-- months:start -->
| Mês | Publicado em | Arquivos | Tamanho | Release |
|-----|--------------|----------|---------|---------|
| 2026-12 | 2027-01-01 | 37 | 7,92 GB | [2026-12](https://github.com/neves/cnpj-mirror/releases/tag/2026-12) |
<!-- months:end -->

A tabela é atualizada pelo workflow depois de cada publicação.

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

## Schema dos CSVs

Os CSVs não têm cabeçalho: a ordem das colunas é a do [layout oficial da Receita Federal](https://www.gov.br/receitafederal/dados/cnpj-metadados.pdf). Conferi essa ordem e o número de colunas contra os dados de 2026-12. Os nomes da coluna "Nome sugerido" são uma sugestão deste projeto, não vêm da Receita.

O que vale para todas as tabelas:

- Campos vazios aparecem como `""`. Datas são `AAAAMMDD`. Em `Simples`, as colunas de exclusão do Simples e de opção e exclusão do MEI usam `00000000` quando não há data.
- Valores decimais usam vírgula e não têm separador de milhar (`120000000000,00`).
- Códigos têm zeros à esquerda (`"0001"`, `"08"`), então devem ser lidos como texto.
- Os formatos abaixo foram observados nas primeiras 500.000 linhas de `Empresas1`, `Estabelecimentos1`, `Socios1` e `Simples`, e nas tabelas de domínio inteiras. Um valor que não apareceu na amostra pode existir nos demais arquivos.

### Empresas (`Empresas0` a `Empresas9`, 7 colunas)

| # | Campo (layout da Receita) | Nome sugerido | Formato observado |
|---|---------------------------|---------------|-------------------|
| 1 | CNPJ básico (8 primeiros dígitos) | `cnpj_basico` | 8 dígitos |
| 2 | Razão social / nome empresarial | `razao_social` | texto, até 150 caracteres |
| 3 | Natureza jurídica | `natureza_juridica` | 4 dígitos, código de `Naturezas` |
| 4 | Qualificação do responsável | `qualificacao_responsavel` | 2 dígitos, código de `Qualificacoes` |
| 5 | Capital social | `capital_social` | decimal com vírgula, ex. `"0,00"` |
| 6 | Porte da empresa | `porte` | `00` não informado, `01` micro empresa, `03` empresa de pequeno porte, `05` demais (`00` não apareceu na amostra) |
| 7 | Ente federativo responsável | `ente_federativo` | só para natureza jurídica 1xxx; vazio nas demais. Ex.: `"UNIÃO"`, `"MATO GROSSO"`, `"SÃO PAULO - SP"` |

### Estabelecimentos (`Estabelecimentos0` a `Estabelecimentos9`, 30 colunas)

O CNPJ completo é `cnpj_basico` + `cnpj_ordem` + `cnpj_dv` (8 + 4 + 2 dígitos).

| # | Campo (layout da Receita) | Nome sugerido | Formato observado |
|---|---------------------------|---------------|-------------------|
| 1 | CNPJ básico | `cnpj_basico` | 8 dígitos |
| 2 | CNPJ ordem (9º ao 12º dígito) | `cnpj_ordem` | 4 dígitos |
| 3 | CNPJ DV (dois últimos dígitos) | `cnpj_dv` | 2 dígitos |
| 4 | Identificador matriz/filial | `matriz_filial` | `1` matriz, `2` filial |
| 5 | Nome fantasia | `nome_fantasia` | texto; vazio em cerca de metade das linhas |
| 6 | Situação cadastral | `situacao_cadastral` | `01` nula, `02` ativa, `03` suspensa, `04` inapta, `08` baixada |
| 7 | Data da situação cadastral | `data_situacao_cadastral` | `AAAAMMDD` |
| 8 | Motivo da situação cadastral | `motivo_situacao_cadastral` | 2 dígitos, código de `Motivos` |
| 9 | Nome da cidade no exterior | `cidade_exterior` | texto; quase sempre vazio |
| 10 | País | `pais` | 3 dígitos, código de `Paises`; vazio para o Brasil |
| 11 | Data de início da atividade | `data_inicio_atividade` | `AAAAMMDD` |
| 12 | CNAE fiscal principal | `cnae_principal` | 7 dígitos, código de `Cnaes` |
| 13 | CNAE fiscal secundária | `cnaes_secundarios` | vários códigos de 7 dígitos separados por vírgula dentro do mesmo campo, ou vazio |
| 14 | Tipo de logradouro | `tipo_logradouro` | texto, ex. `"RUA"`, `"AVENIDA"`; pode ser vazio |
| 15 | Logradouro | `logradouro` | texto |
| 16 | Número | `numero` | texto livre; sem número vem como `"S/N"` (também `"SN"`, `"S N"`) |
| 17 | Complemento | `complemento` | texto, frequentemente vazio |
| 18 | Bairro | `bairro` | texto |
| 19 | CEP | `cep` | 8 dígitos; em alguns registros tem 7 (zero à esquerda perdido) ou é vazio |
| 20 | UF | `uf` | sigla de 2 letras (28 valores distintos na amostra) |
| 21 | Município | `municipio` | 4 dígitos, código de `Municipios` |
| 22 | DDD 1 | `ddd_1` | texto livre, normalmente 2 dígitos (na amostra, de 2 a 4 caracteres) |
| 23 | Telefone 1 | `telefone_1` | texto livre, normalmente 7 ou 8 dígitos |
| 24 | DDD 2 | `ddd_2` | idem |
| 25 | Telefone 2 | `telefone_2` | idem |
| 26 | DDD do fax | `ddd_fax` | idem |
| 27 | Fax | `fax` | idem |
| 28 | Correio eletrônico | `email` | texto livre; há valores inválidos, como `"-"` e sequências de zeros |
| 29 | Situação especial | `situacao_especial` | texto, ex. `"FALIDO"`, `"RECUPERACAO JUDICIAL"`, `"EM LIQUIDACAO"`; quase sempre vazio |
| 30 | Data da situação especial | `data_situacao_especial` | `AAAAMMDD`; vazio quando não há situação especial |

Os campos de telefone, DDD e e-mail são digitados livremente e não foram normalizados pela Receita.

### Simples (`Simples`, 7 colunas)

| # | Campo (layout da Receita) | Nome sugerido | Formato observado |
|---|---------------------------|---------------|-------------------|
| 1 | CNPJ básico | `cnpj_basico` | 8 dígitos |
| 2 | Opção pelo Simples | `opcao_simples` | `S` sim, `N` não (o layout prevê vazio para outros casos, que não apareceu na amostra) |
| 3 | Data de opção pelo Simples | `data_opcao_simples` | `AAAAMMDD` |
| 4 | Data de exclusão do Simples | `data_exclusao_simples` | `AAAAMMDD`, `00000000` se não houver |
| 5 | Opção pelo MEI | `opcao_mei` | `S` sim, `N` não |
| 6 | Data de opção pelo MEI | `data_opcao_mei` | `AAAAMMDD`, `00000000` se não houver |
| 7 | Data de exclusão do MEI | `data_exclusao_mei` | `AAAAMMDD`, `00000000` se não houver |

### Sócios (`Socios0` a `Socios9`, 11 colunas)

| # | Campo (layout da Receita) | Nome sugerido | Formato observado |
|---|---------------------------|---------------|-------------------|
| 1 | CNPJ básico | `cnpj_basico` | 8 dígitos |
| 2 | Identificador de sócio | `identificador_socio` | `1` pessoa jurídica, `2` pessoa física, `3` estrangeiro |
| 3 | Nome do sócio (PF) ou razão social (PJ) | `nome_socio` | texto |
| 4 | CNPJ/CPF do sócio | `documento_socio` | PF: CPF mascarado, `***999999**` (só os 6 dígitos do meio). PJ: 8 dígitos. Estrangeiro: vazio |
| 5 | Qualificação do sócio | `qualificacao_socio` | 2 dígitos, código de `Qualificacoes` |
| 6 | Data de entrada na sociedade | `data_entrada` | `AAAAMMDD` |
| 7 | País | `pais` | 3 dígitos, código de `Paises`; só para sócio estrangeiro |
| 8 | Representante legal (CPF) | `cpf_representante` | CPF mascarado; `***000000**` quando não há representante |
| 9 | Nome do representante | `nome_representante` | texto; vazio quando não há representante |
| 10 | Qualificação do representante legal | `qualificacao_representante` | 2 dígitos, código de `Qualificacoes`; `00` quando não há |
| 11 | Faixa etária | `faixa_etaria` | `1` 0 a 12 anos, `2` 13 a 20, `3` 21 a 30, `4` 31 a 40, `5` 41 a 50, `6` 51 a 60, `7` 61 a 70, `8` 71 a 80, `9` mais de 80, `0` não se aplica |

O CPF é mascarado pela Receita (oculta os três primeiros dígitos e os dois verificadores), conforme o art. 129 da Lei 13.473/2017.

### Tabelas de domínio (2 colunas cada)

Todas têm `codigo;descricao`. O código liga a tabela ao campo que a usa.

| Arquivo | Código | Descrição | Usado em |
|---------|--------|-----------|----------|
| `Cnaes` | 7 dígitos | atividade econômica | Estabelecimentos 12 e 13 |
| `Motivos` | 2 dígitos | motivo da situação cadastral | Estabelecimentos 8 |
| `Municipios` | 4 dígitos | município | Estabelecimentos 21 |
| `Naturezas` | 4 dígitos | natureza jurídica | Empresas 3 |
| `Paises` | 3 dígitos | país | Estabelecimentos 10, Sócios 7 |
| `Qualificacoes` | 2 dígitos | qualificação de sócio ou responsável | Empresas 4, Sócios 5 e 10 |

`Motivos.zip` existe nos arquivos da Receita, mas o PDF do layout não o descreve. As duas colunas acima foram conferidas nos dados.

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

A Receita Federal não publica checksums. A garantia de cópia exata vem da comparação entre as duas fontes: o workflow baixa cada arquivo de uma fonte, calcula o SHA-256 e compara com o mesmo arquivo lido da outra fonte (os arquivos grandes, em faixas), e só publica se forem idênticos. Um mês só é espelhado quando as duas fontes já o têm.

Além disso, o `checksums.sha256` de cada mês tem um atestado assinado (Sigstore, via GitHub) de que foi publicado pelo workflow deste repositório. Para conferir um arquivo baixado:

```
gh attestation verify Empresas0.zip --repo neves/cnpj-mirror
```

Releases publicados são imutáveis: não é possível trocar arquivos nem mover a tag depois. Mais detalhes em [SECURITY.md](SECURITY.md). Os releases anteriores à ativação do atestado (2026-12) podem ser atestados manualmente pelo workflow `Attest release checksums`.

## Automação

O workflow [`mirror.yml`](.github/workflows/mirror.yml) roda todos os dias às 06:00 UTC, e também sob demanda (Actions, Mirror CNPJ, Run workflow). Só uma execução roda por vez; as demais esperam na fila. A Receita Federal precisa estar no ar: é dela que vêm a lista de arquivos com os tamanhos exatos e uma das duas leituras da conferência.

1. `detect` ([`detect-month.py`](scripts/detect-month.py)): escolhe o mês mais recente cuja pasta na Receita esteja sem alteração há 6 horas (enquanto a Receita ainda envia arquivos, a pasta muda) e que tenha pelo menos tantos arquivos quanto o mês anterior; se o conjunto de arquivos mudar, avisa. Repete consultas que falham ou que não voltam como XML válido. Lista nome e tamanho exato de cada arquivo, acha a pasta do mês na Casa dos Dados e mede qual fonte é mais rápida baixando 10 MiB de um arquivo grande em cada uma. Se o mês já está publicado e completo, a execução termina aqui. Se a Casa dos Dados ainda não tem o mês, espera.
2. `create-release`: cria o release em rascunho (draft), ou reutiliza o existente.
3. `upload-file` ([`mirror-file.sh`](scripts/mirror-file.sh)): um job por arquivo, em paralelo. Baixa da fonte mais rápida (retomando se a conexão cair, com fallback para a outra, abortando transferências paradas), confere o tamanho e calcula o SHA-256. Depois compara com a outra fonte: arquivos menores de 256 MiB em um só stream, os maiores em faixas de 128 MiB, 8 por vez, porque a Receita entrega só ~0,7 MB/s por conexão aos runners do GitHub e o total cresce com o número de conexões (medido: 8 conexões, 5,7 MB/s; 16, 12 MB/s). Uma única faixa diferente reprova o arquivo. No maior arquivo (`Estabelecimentos0.zip`, 2,35 GB) isso leva cerca de 7 minutos, contra ~40 com um stream só. Arquivos acima de 2 GiB são cortados, hasheados e enviados uma parte por vez. Até 3 tentativas por arquivo.
4. `finalize`: confere que todos os arquivos estão no release, junta os hashes no `checksums.sha256` (mantendo os de arquivos já verificados em execuções anteriores) e publica. O release só deixa de ser rascunho aqui, e só recebe o selo "Latest" se for o mês mais recente.
5. `attest` e `update-months`: atestam o `checksums.sha256` e atualizam a tabela de meses deste README.
6. `retry`: se `upload-file` ou `finalize` falhar, dispara uma nova execução após 5 minutos, no máximo 2 vezes; os arquivos já enviados são pulados. Se ainda falhar, abre (ou comenta em) uma issue "Mirror of YYYY-MM failed".

Se a Receita alterar arquivos de um mês já publicado, o workflow abre uma issue (uma vez) com os nomes, mas não sobrescreve o release.

Um mês completo leva cerca de 10 minutos, o tempo do maior arquivo.

Parâmetros da execução manual:

| Parâmetro | Efeito |
|-----------|--------|
| `month` | Mês `YYYY-MM` a espelhar. Vazio escolhe o mais recente. |
| `allow_unverified` | Publica mesmo que a segunda fonte ainda não tenha o mês (sem conferência cruzada). Não recomendado. |
| `retry_attempt` | Contador interno das novas tentativas. Deixe em 0. |

## Desenvolvimento

O workflow [`ci.yml`](.github/workflows/ci.yml) roda a cada push e pull request: `actionlint` (que também aplica `shellcheck` nos blocos `run`), `shellcheck` nos scripts e todos os testes. Os testes de `scripts/mirror-file.sh` e `scripts/open-issue.sh` rodam contra servidores HTTP locais e um `gh` falso (`tests/fakebin/gh`).

```
python3 -m unittest discover -s tests   # Python
bash tests/test_mirror_file.sh          # shell
bash tests/test_open_issue.sh
```

Workflows manuais, somente leitura, para investigar sem alterar releases:

- [`dry-run-file.yml`](.github/workflows/dry-run-file.yml) (Dry-run one file): roda o `mirror-file.sh` em um arquivo real de um mês, com um `gh` falso, e mostra tempos e hashes.
- [`profile-schema.yml`](.github/workflows/profile-schema.yml) (Profile CSV schema): baixa uma tabela de cada tipo de um release e mostra, por coluna, o formato e a distribuição dos valores. Foi a base da seção "Schema dos CSVs" e serve para rechecar o schema em meses futuros.

## Volume e retenção

Um mês ocupa cerca de 7,9 GB (7,4 GiB), ou seja, uns 95 GB por ano. O GitHub limita cada arquivo de release a 2 GiB e cada release a 1000 arquivos, mas não limita o tamanho total nem a banda ([documentação](https://docs.github.com/en/repositories/releasing-projects-on-github/about-releases)).

Nada é apagado automaticamente: todos os meses espelhados ficam disponíveis. Meses anteriores a 2026-12 não foram espelhados; para incluir um, rode o workflow manualmente informando o mês.

## Aviso

Este é um projeto independente, sem vínculo com a Receita Federal nem com a Casa dos Dados. Os dados são públicos e publicados pela Receita Federal; este repositório só os copia. A fonte de referência continua sendo a da Receita, e uma cópia aqui não substitui uma consulta oficial. Não há garantia de disponibilidade nem de atualização no prazo.

Os arquivos de sócios têm nomes de pessoas físicas (com CPF parcialmente mascarado). Quem usa os dados é responsável por cumprir a LGPD.

## Licença

O código deste repositório é licenciado sob a [MIT](LICENSE). Os dados são públicos e pertencem à Receita Federal.
