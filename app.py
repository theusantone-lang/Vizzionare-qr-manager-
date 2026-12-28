from flask import Flask, request, redirect, render_template_string, session, url_for, flash
from werkzeug.security import generate_password_hash, check_password_hash
import sqlite3, os, secrets, csv, io
from functools import wraps

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "change-this-secret-key-before-deploy")
DB = os.environ.get("DATABASE_PATH", "vizzionare.db")
ADMIN_USER = os.environ.get("ADMIN_USER", "admin")
ADMIN_PASSWORD = os.environ.get("ADMIN_PASSWORD", "change-me-now")

def db():
    conn=sqlite3.connect(DB)
    conn.row_factory=sqlite3.Row
    return conn

def init_db():
    with db() as c:
        c.execute("""CREATE TABLE IF NOT EXISTS users(
            id INTEGER PRIMARY KEY AUTOINCREMENT, username TEXT UNIQUE,
            password_hash TEXT, role TEXT DEFAULT 'client', active INTEGER DEFAULT 1)""")
        c.execute("""CREATE TABLE IF NOT EXISTS qr(
            id INTEGER PRIMARY KEY AUTOINCREMENT, code TEXT UNIQUE,
            title TEXT, destination TEXT, user_id INTEGER,
            active INTEGER DEFAULT 1, scans INTEGER DEFAULT 0)""")
        if not c.execute("SELECT id FROM users WHERE username=?", (ADMIN_USER,)).fetchone():
            c.execute("INSERT INTO users(username,password_hash,role) VALUES(?,?,?)",
                      (ADMIN_USER,generate_password_hash(ADMIN_PASSWORD),'admin'))

init_db()
def login_required(f):
    @wraps(f)
    def wrapper(*a,**kw):
        if not session.get('uid'): return redirect(url_for('login'))
        return f(*a,**kw)
    return wrapper
def admin_required(f):
    @wraps(f)
    def wrapper(*a,**kw):
        if session.get('role')!='admin': return "Acesso restrito",403
        return f(*a,**kw)
    return wrapper

STYLE="""<meta name='viewport' content='width=device-width, initial-scale=1'><style>
body{font:16px Arial;background:#101418;color:#f4f6f8;margin:0}main{max-width:950px;margin:30px auto;padding:20px}
.card{background:#1b2229;padding:20px;border-radius:14px;margin:14px 0}
input,button,select{padding:11px;margin:6px 4px;border-radius:7px;border:1px solid #39434d}
input,select{background:#111820;color:white}button{background:#43c66b;color:#07120a;font-weight:bold;cursor:pointer}
a{color:#64db89}table{width:100%;border-collapse:collapse}td,th{padding:10px;border-bottom:1px solid #39434d;text-align:left}
.small{color:#b6c2cc;font-size:13px}.danger{color:#ff9a9a}nav a{margin-right:14px}
</style>"""
def page(body):
    return render_template_string(STYLE+"<main><h1>Vizzionare <span style='color:#43c66b'>QR Manager</span></h1><nav><a href='/'>Painel</a> <a href='/logout'>Sair</a></nav>"+body+"</main>")

@app.route('/login',methods=['GET','POST'])
def login():
    if request.method=='POST':
        u=request.form['username']; p=request.form['password']
        with db() as c: user=c.execute("SELECT * FROM users WHERE username=? AND active=1",(u,)).fetchone()
        if user and check_password_hash(user['password_hash'],p):
            session.update(uid=user['id'],username=user['username'],role=user['role'])
            return redirect('/')
        flash('Usuário ou senha inválidos.')
    return page("""<div class=card><h2>Entrar</h2>{% with messages=get_flashed_messages() %}{% for m in messages %}<p class=danger>{{m}}</p>{% endfor %}{% endwith %}
    <form method=post><input name=username placeholder='Usuário' required><input name=password type=password placeholder='Senha' required><button>Entrar</button></form></div>""")

@app.route('/logout')
def logout():
    session.clear(); return redirect('/login')

@app.route('/')
@login_required
def home():
    with db() as c:
        if session['role']=='admin':
            users=c.execute("SELECT * FROM users WHERE role='client' ORDER BY username").fetchall()
            codes=c.execute("SELECT qr.*,users.username FROM qr LEFT JOIN users ON qr.user_id=users.id ORDER BY qr.id DESC").fetchall()
        else:
            users=[]; codes=c.execute("SELECT * FROM qr WHERE user_id=? ORDER BY id DESC",(session['uid'],)).fetchall()
    body="""<div class=card><h2>Olá, {{session.username}}</h2><p>QR dinâmico: o código impresso aponta para esta plataforma e você pode trocar o destino depois.</p></div>
    {% if session.role=='admin' %}<div class=card><h2>Criar cliente</h2><form method=post action=/user><input name=username placeholder='Login do cliente' required><input name=password placeholder='Senha inicial' required><button>Cadastrar</button></form></div>
    <div class=card><h2>Criar QR para cliente</h2><form method=post action=/qr><input name=title placeholder='Nome/identificação da placa' required><input name=destination type=url placeholder='Link de avaliação Google' required><select name=user_id><option value=''>Sem cliente</option>{% for u in users %}<option value={{u.id}}>{{u.username}}</option>{% endfor %}</select><button>Criar QR</button></form>
    <h3>Importar lote CSV</h3><p class=small>CSV com colunas: title,destination,username. Username deve existir; use vazio para não atribuir.</p><form method=post action=/batch enctype=multipart/form-data><input type=file name=file accept=.csv required><button>Importar CSV</button></form></div>{% endif %}
    <div class=card><h2>QR Codes</h2><table><tr><th>Nome</th><th>Destino</th><th>Cliente</th><th>Leituras</th><th>QR</th><th>Ação</th></tr>{% for q in codes %}<tr><td>{{q.title}}</td><td><a href={{q.destination}} target=_blank>abrir destino</a></td><td>{{q.username if session.role=='admin' else session.username}}</td><td>{{q.scans}}</td><td><a href='/go/{{q.code}}'>Link/QR</a></td><td><a href='/edit/{{q.id}}'>Editar</a></td></tr>{% endfor %}</table></div>"""
    return page(body)

@app.route('/user',methods=['POST'])
@login_required
@admin_required
def create_user():
    try:
        with db() as c: c.execute("INSERT INTO users(username,password_hash,role) VALUES(?,?,?)",
            (request.form['username'],generate_password_hash(request.form['password']),'client'))
        flash('Cliente criado.')
    except sqlite3.IntegrityError: flash('Esse login já existe.')
    return redirect('/')

@app.route('/qr',methods=['POST'])
@login_required
@admin_required
def create_qr():
    dest=request.form['destination'].strip()
    if not dest.startswith(('http://','https://')): flash('Destino precisa ser URL http/https.'); return redirect('/')
    code=secrets.token_urlsafe(7)
    with db() as c: c.execute("INSERT INTO qr(code,title,destination,user_id) VALUES(?,?,?,?)",
        (code,request.form['title'],dest,request.form.get('user_id') or None))
    flash('QR criado. Link: '+request.host_url+'go/'+code)
    return redirect('/')

@app.route('/batch',methods=['POST'])
@login_required
@admin_required
def batch():
    f=request.files.get('file')
    if not f: flash('Envie um CSV.'); return redirect('/')
    try:
        rows=csv.DictReader(io.StringIO(f.stream.read().decode('utf-8-sig')))
        with db() as c:
            users={r['username']:r['id'] for r in c.execute("SELECT id,username FROM users")}
            count=0
            for row in rows:
                title=row.get('title','QR') or 'QR'
                dest=(row.get('destination') or '').strip()
                uname=(row.get('username') or '').strip()
                if dest.startswith(('http://','https://')):
                    code=secrets.token_urlsafe(7)
                    c.execute("INSERT INTO qr(code,title,destination,user_id) VALUES(?,?,?,?)",
                        (code,title,dest,users.get(uname)))
                    count+=1
        flash(f'{count} QR(s) criados.')
    except Exception as e: flash('Erro no CSV: '+str(e))
    return redirect('/')

@app.route('/edit/<int:q_id>',methods=['GET','POST'])
@login_required
def edit(q_id):
    with db() as c:
        q=c.execute("SELECT * FROM qr WHERE id=?",(q_id,)).fetchone()
        if not q or (session['role']!='admin' and q['user_id']!=session['uid']): return 'Não encontrado',404
        if request.method=='POST':
            dest=request.form['destination'].strip()
            if dest.startswith(('http://','https://')):
                c.execute("UPDATE qr SET title=?,destination=? WHERE id=?",(request.form['title'],dest,q_id))
                flash('QR atualizado. O código impresso continua o mesmo.')
                return redirect('/')
        q=c.execute("SELECT * FROM qr WHERE id=?",(q_id,)).fetchone()
    return page("""<div class=card><h2>Editar QR</h2><form method=post><input name=title value="{{q.title}}" required><input name=destination type=url value="{{q.destination}}" required><button>Salvar</button></form><p>Link fixo: <a href='/go/{{q.code}}'>{{request.host_url}}go/{{q.code}}</a></p></div>""")

@app.route('/go/<code>')
def go(code):
    with db() as c:
        q=c.execute("SELECT * FROM qr WHERE code=? AND active=1",(code,)).fetchone()
        if not q: return 'QR inválido ou desativado',404
        c.execute("UPDATE qr SET scans=scans+1 WHERE id=?",(q['id'],))
    return redirect(q['destination'])

if __name__=='__main__':
    app.run(debug=True)
