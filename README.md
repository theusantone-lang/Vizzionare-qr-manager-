# Vizzionare QR Manager — protótipo inicial

Sistema Flask com:
- Login administrador e login de clientes
- Cadastro manual de clientes
- Criação de QR dinâmico por cliente
- Importação em lote CSV
- Edição do destino mantendo o link/QR impresso
- Contador simples de acessos
- Clientes veem apenas os próprios QR Codes

## Rodar localmente
1. Instale Python 3.10+.
2. No terminal, entre na pasta e execute:
   `python -m venv .venv`
   `source .venv/bin/activate` (Windows: `.venv\Scripts\activate`)
   `pip install -r requirements.txt`
3. Configure credenciais fortes:
   `ADMIN_USER=admin ADMIN_PASSWORD='senha-forte' SECRET_KEY='chave-aleatoria' python app.py`
4. Abra http://127.0.0.1:5000

## CSV para lote
Cabeçalho:
`title,destination,username`
Exemplo:
`Barbearia A,https://g.page/r/SEU-LINK/review,cliente_a`
Cadastre os usuários antes de importar. Destinos devem ser URLs http/https.

## Antes de publicar na internet
Este é um MVP/protótipo, não um serviço pronto para produção. Configure HTTPS, segredo forte, backup, proteção contra abuso, recuperação de senha, rate limits, logs, política de privacidade e servidor WSGI (ex. gunicorn). Use banco persistente e não exponha credenciais padrão. Revise segurança e LGPD. O NFC deve gravar o link `/go/CODIGO` do seu domínio, não o link final do Google.
