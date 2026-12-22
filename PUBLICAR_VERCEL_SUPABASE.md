# Publicação — Vercel + Supabase

## O que esta versão entrega
- Aplicação FastAPI compatível com execução serverless na Vercel.
- Supabase PostgreSQL para perfis e histórico persistente.
- Login por e-mail/senha usando Supabase Auth.
- Perfil `user` vê somente os próprios cálculos; `admin` pode consultar todos.
- Cálculo com `Decimal`, histórico, detalhes e exportação CSV.
- Consulta SMAR APD manual. A automação não é executada na Vercel nesta versão.
- Calculadora do Cidadão aberta em nova aba; resultado é informado e conferido pelo operador.

## 1. Criar o projeto Supabase
1. Acesse https://supabase.com e crie um projeto. Guarde a senha do banco em local seguro.
2. Abra **SQL Editor → New query**.
3. Copie todo o conteúdo de `supabase/schema.sql`, execute e confirme que as tabelas `profiles` e `calculations` foram criadas.
4. Em **Project Settings → API** (ou **Connect**, conforme a interface), copie a Project URL e a chave pública `anon`/`publishable`. **Não use a `service_role`/secret key na Vercel.**
5. Em **Authentication → Providers → Email**, mantenha e-mail/senha habilitado. Desative inscrições públicas (sign-ups) se a ferramenta for restrita aos servidores; crie/invite as contas individualmente pelo painel Auth.
6. Em **Authentication → URL Configuration**, inclua o domínio Vercel do projeto em Site URL e Redirect URLs, se solicitado pelo fluxo de convite.

## 2. Criar o primeiro administrador
1. No Supabase, abra **Authentication → Users → Add user** e crie o usuário com o e-mail institucional.
2. Confirme que o perfil foi criado automaticamente na tabela `profiles`.
3. No **SQL Editor**, execute (substitua o e-mail):

```sql
update public.profiles
set role = 'admin', display_name = 'Administrador', active = true
where email = 'admin@exemplo.gov.br';
```

4. Para cada colega, crie/invite o usuário em Authentication → Users. O trigger cria perfil com papel `user`. Ajuste `display_name` em `profiles`, se necessário. Para bloquear acesso, defina `active = false` em `profiles` e também desabilite o usuário em Auth.

## 3. Publicar na Vercel
1. Descompacte este ZIP e envie a pasta do projeto para um repositório **GitHub privado**. Não envie `.env`, senhas ou chaves.
2. Acesse https://vercel.com, escolha **Add New → Project** e importe o repositório.
3. Em **Root Directory**, selecione a pasta que contém diretamente `pyproject.toml`, `requirements.txt`, `vercel.json` e a pasta `app/`. Se você enviou o conteúdo do projeto diretamente para a raiz do repositório, use `./`. Se manteve a pasta `conversor_valor_venal_web` dentro do repositório, selecione `conversor_valor_venal_web`. A Vercel deve detectar **FastAPI/Python** pelas dependências declaradas tanto em `pyproject.toml` quanto em `requirements.txt`. Não sobrescreva os arquivos de configuração nem informe Build Command/Output Directory personalizados.
4. Em **Settings → Environment Variables**, cadastre: `APP_NAME`, `SECRET_KEY`, `SUPABASE_URL`, `SUPABASE_ANON_KEY`, `SESSION_HTTPS_ONLY=true`, `SESSION_MAX_AGE=3600`.
5. Gere `SECRET_KEY` localmente com Python: `python -c "import secrets; print(secrets.token_urlsafe(48))"`. Cole o resultado na Vercel.
6. Marque as variáveis para Production (e Preview somente se for usar ambiente de teste). Clique **Deploy**.
7. Abra o endereço `*.vercel.app`, entre com o e-mail e a senha criados no Supabase e faça um cálculo de teste.

## 4. Testes obrigatórios antes de uso
- Um usuário comum não consegue ver o histórico de outro usuário.
- O administrador consegue consultar todos os registros.
- Um cálculo é persistido mesmo após novo deploy.
- Exportação CSV abre corretamente no Excel.
- Login, logout, expiração de sessão e bloqueio de usuário funcionam.
- Conferir cálculos de teste com valores conhecidos e validar a regra monetária com a área responsável.

## Limitações e segurança
- Sessão expira após 1 hora; o usuário precisa entrar novamente.
- Esta versão não tem tela interna para cadastrar usuários: criação, convite e bloqueio são feitos no painel Supabase.
- O aplicativo não consulta o SMAR automaticamente. Não armazene senha do SMAR no sistema. Uma futura automação depende de autorização formal, método de integração permitido e análise da TI.
- O resultado do IPC-SP (FIPE) é preenchido manualmente após conferência na Calculadora do Cidadão. A integração automática com o site do BCB não está ativada.
- Não coloque dados pessoais desnecessários nas observações. Defina política de retenção, backup, responsáveis e procedimento de incidente com a TI.
- A chave `anon`/publishable é destinada ao cliente, mas a segurança dos dados depende das políticas RLS do SQL. Nunca publique a `service_role`/secret key.
- A Vercel Hobby é voltada a uso pessoal/não comercial segundo seus termos. Antes de usar para atividade institucional da Prefeitura, confirme por escrito a elegibilidade com a Vercel e obtenha aprovação da TI/encarregado de dados. Se não for permitido, use plano/infraestrutura institucional autorizada.
- A Vercel tem execução serverless e limites de duração/uso. Esta versão não executa navegador Playwright, tarefas persistentes ou scraping.

## Correção de dependências (versão 1.0.1)
- As dependências agora estão declaradas em `pyproject.toml` e `requirements.txt`, para a Vercel reconhecer e instalar FastAPI antes de importar `app/main.py`.
- O runtime Python está fixado em 3.12 por `.python-version`.
- A entrada local correta é `uvicorn app.main:app --reload`.

## Estrutura principal
- `app/main.py`: entrada ASGI FastAPI identificada pelo `pyproject.toml`.
- `vercel.json` e `pyproject.toml`: configuração da função Python e entrypoint FastAPI.
- `app/`: aplicação, regras, telas e CSS/JS.
- `supabase/schema.sql`: tabelas, trigger e políticas RLS.
- `requirements.txt`: dependências Python.

## Desenvolvimento local (opcional)
```bash
python -m venv .venv
# Windows: .venv\Scripts\activate
# Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
# Defina as variáveis do .env no terminal ou em um arquivo .env local (não faça commit).
uvicorn api.index:app --reload
```
