# Publicação no Streamlit Community Cloud

1. Confirme que `app.py` está na raiz e que `requirements.txt` declara todas as dependências.
2. Crie o banco PostgreSQL no Neon e mantenha a aplicação no mesmo projeto de dados.
3. Aplique as migrações antes da publicação:

   ```powershell
   alembic upgrade head
   ```

4. Em Streamlit Community Cloud, selecione o repositório, a branch e `app.py`.
5. Em **App settings → Secrets**, configure pelo menos:

   ```toml
   DATABASE_URL = "postgresql+psycopg://..."
   APP_TIMEZONE = "America/Sao_Paulo"
   SESSION_SECRET = "chave-persistente-aleatoria"
   APP_BASE_URL = "https://sua-aplicacao.streamlit.app"
   ```

6. Adicione as variáveis SMTP somente se recuperação por e-mail e relatórios forem usados.
7. Reinicie o app após alterar Secrets. Não faça commit de `.streamlit/secrets.toml`.
8. Execute os testes em ambiente isolado antes de publicar:

   ```powershell
   pytest
   ```

## Pool do banco

Valores padrão seguros: pool de 2 conexões, 1 extra, timeout de 30 segundos, reciclagem de 1800 segundos e timeout de conexão de 10 segundos.

Os valores podem ser substituídos pelos Secrets:

```toml
DATABASE_POOL_SIZE = 2
DATABASE_MAX_OVERFLOW = 1
DATABASE_POOL_TIMEOUT = 30
DATABASE_POOL_RECYCLE = 1800
DATABASE_CONNECT_TIMEOUT = 10
```

Não altere manualmente uma URL Neon direta para uma URL `-pooler` sem confirmar o tipo de conexão da conta. Uma indisponibilidade temporária deve apresentar mensagem ao usuário sem apagar dados.

## Migração e localização

Antes de habilitar geolocalização em produção:

1. Aplique `alembic upgrade head`.
2. Entre como administrador e cadastre pelo menos uma área ativa.
3. Confirme latitude, longitude e raio no mapa Leaflet/OpenStreetMap ou pelo navegador.
4. Teste em HTTPS a partir de um dispositivo físico dentro da área.
5. Verifique também permissões recusadas, baixa precisão e dispositivos fora da área.

O navegador precisa de HTTPS para usar `navigator.geolocation`. Localhost também é permitido no desenvolvimento.
