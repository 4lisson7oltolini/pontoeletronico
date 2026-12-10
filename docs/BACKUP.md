# Backup e restauração

O Neon possui recursos próprios de persistência, mas não substitui uma cópia independente criptografada. Nenhum destino externo gratuito é configurado automaticamente por este projeto.

## Requisitos

Instale `pg_dump`, `pg_restore` e GnuPG no computador ou servidor autorizado. Configure:

```text
DATABASE_URL=URL PostgreSQL
BACKUP_ENCRYPTION_KEY=chave forte gerada fora do repositório
```

## Criar backup

```powershell
python scripts/backup_database.py --output-dir C:\backups-ponto-facil --retention-days 30
```

O comando:

1. gera um dump PostgreSQL no formato custom;
2. valida o conteúdo com `pg_restore --list`;
3. criptografa o arquivo com GPG AES256;
4. remove somente arquivos `ponto-facil-*.dump.gpg` anteriores ao prazo de retenção.

A senha do banco é enviada apenas por variável de ambiente ao `pg_dump`, não aparece na linha de comando nem no arquivo de código. A chave GPG nunca deve ser enviada ao GitHub.

## Armazenar

Copie os arquivos criptografados para armazenamento externo seguro e privado, fora do repositório público. Use pelo menos um provedor diferente do Neon e configure acesso por MFA. Não use GitHub Actions artifacts para dados reais sem criptografia forte e política aprovada.

## Validar restauração

O teste deve ser feito em banco PostgreSQL separado e descartável:

```powershell
gpg --decrypt --output backup.dump backup.dump.gpg
createdb ponto_facil_restore
pg_restore --clean --if-exists --no-owner --dbname ponto_facil_restore backup.dump
```

Depois:

1. execute `SELECT COUNT(*) FROM usuarios;` e `SELECT COUNT(*) FROM registros_ponto;`;
2. aplique `alembic upgrade head`;
3. valide amostras não sensíveis de contas e marcações;
4. faça login com uma conta de teste;
5. registre o resultado e a data da validação.

Não execute restauração ou `--clean` no banco de produção sem uma janela autorizada e confirmação de retenção.

## Limitação

GitHub Actions não possui destino seguro gratuito configurado neste projeto. O script pode ser agendado localmente ou em serviço externo privado, mas não se considera backup automático até existir armazenamento externo com credenciais próprias e restauração testada.
