Espelho dos dados públicos de CNPJ da Receita Federal, referência {{MONTH}}.

Fonte principal: Receita Federal. Segunda fonte: Casa dos Dados. Antes da publicação, cada arquivo foi baixado de uma fonte e comparado byte a byte (SHA-256) com o da outra.

## Verificar

```
gh release download {{MONTH}} --repo {{REPO}}
sha256sum -c --ignore-missing checksums.sha256
```

## Arquivos divididos

O GitHub limita cada arquivo de release a 2 GiB. Arquivos maiores (hoje, `Estabelecimentos0.zip`) são divididos em partes `.part-aa`, `.part-ab` e assim por diante. O `checksums.sha256` tem o hash de cada parte e o do arquivo inteiro. Para remontar e conferir:

```
cat Estabelecimentos0.zip.part-* > Estabelecimentos0.zip
sha256sum -c --ignore-missing checksums.sha256
```
