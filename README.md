# CNPJ Mirror

Mirror automático dos dados públicos de CNPJ da Receita Federal do Brasil, distribuídos como GitHub Releases.

## Fontes

| Fonte | URL |
|-------|-----|
| **Receita Federal (oficial)** | https://arquivos.receitafederal.gov.br/public.php/dav/files/YggdBLfdninEJX9/ |
| **Casa dos Dados (espelho)** | https://dados-abertos-rf-cnpj.casadosdados.com.br/arquivos/ |

Os downloads usam a fonte mais rápida e fazem fallback automático para a segunda.

## Releases

Cada mês tem um release dedicado no formato `YYYY-MM`, contendo todos os 37 arquivos ZIP.
O release permanece em **draft** durante o processo de espelho e é publicado quando todos os arquivos são verificados com sucesso.

## Arquivos por release

| Tipo | Arquivos |
|------|----------|
| Empresas | `Empresas0.zip` … `Empresas9.zip` (10 arquivos) |
| Estabelecimentos | `Estabelecimentos0.zip` … `Estabelecimentos9.zip` (10 arquivos) |
| Sócios | `Socios0.zip` … `Socios9.zip` (10 arquivos) |
| Simples Nacional | `Simples.zip` |
| Tabelas | `Cnaes.zip`, `Motivos.zip`, `Municipios.zip`, `Naturezas.zip`, `Paises.zip`, `Qualificacoes.zip` |

> **Nota**: arquivos maiores que 2 GB são divididos em partes `.part-aa`, `.part-ab`, etc. e um arquivo `.sha256` acompanha cada part para validação. Use `cat Arquivo.zip.part-* > Arquivo.zip` para reconstruir.

## Verificação de integridade

Cada release inclui um arquivo `checksums.md5` com o MD5 de todos os arquivos, gerado a partir dos ETags do WebDAV da Receita Federal.

## Automação

O workflow `mirror.yml` executa diariamente às 06:00 UTC:
1. Detecta qual mês está disponível nas fontes
2. Cria ou retoma um release draft para aquele mês
3. Baixa cada arquivo em paralelo (um job por arquivo) com retry automático
4. Valida o checksum MD5 contra o ETag da Receita Federal
5. Publica o release quando todos os arquivos são verificados

## Execução manual

Vá em **Actions → Mirror CNPJ** e clique em **Run workflow**, informando o mês desejado (`YYYY-MM`).

