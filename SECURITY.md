# Segurança

## Reportar um problema

Use o [reporte privado de vulnerabilidades](https://github.com/neves/cnpj-mirror/security/advisories/new) do GitHub. Não abra uma issue pública para falhas de segurança.

Interessa, por exemplo: um arquivo publicado que não corresponde ao original da Receita, um workflow que permita alterar releases sem passar pela conferência, ou vazamento de credenciais.

## Como conferir um arquivo baixado

1. **Integridade contra o original.** Cada arquivo foi comparado byte a byte (SHA-256) com a segunda fonte antes de publicar. Os hashes estão em `checksums.sha256` no release: `sha256sum -c --ignore-missing checksums.sha256`.
2. **Origem do arquivo.** O `checksums.sha256` de cada mês tem um atestado assinado (Sigstore, via GitHub) dizendo que os hashes foram publicados pelo workflow deste repositório: `gh attestation verify ARQUIVO --repo neves/cnpj-mirror`.
3. **Releases imutáveis.** Depois de publicado, um release não pode ter arquivos alterados nem a tag movida.

## Salvaguardas do repositório

- O `GITHUB_TOKEN` dos workflows é somente leitura por padrão; cada job pede só a permissão de escrita de que precisa.
- As actions são fixadas por hash de commit e atualizadas pelo Dependabot.
- Secret scanning com push protection, alertas do Dependabot e proteção contra force push e exclusão de `main` estão ativos.
