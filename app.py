from flask import Flask, render_template, request, redirect, url_for, session, flash, jsonify
from flask_bcrypt import Bcrypt
from database import get_connection, criar_tabelas
import os

app = Flask(__name__)
app.secret_key = 'troque_essa_chave_antes_de_publicar'
bcrypt = Bcrypt(app)

criar_tabelas()


# ── HELPERS ──────────────────────────────────────────
def get_barbearia_id():
    conn = get_connection()
    row = conn.execute(
        "SELECT id FROM barbearias WHERE conta_id = ?", (session['conta_id'],)
    ).fetchone()
    conn.close()
    return row['id'] if row else None


def requer_barbearia(f):
    from functools import wraps
    @wraps(f)
    def wrapper(*args, **kwargs):
        if 'conta_id' not in session or session.get('tipo') != 'barbearia':
            return jsonify({'erro': 'não autorizado'}), 401
        return f(*args, **kwargs)
    return wrapper


def get_cliente_id():
    conn = get_connection()
    row = conn.execute(
        "SELECT id FROM clientes WHERE conta_id = ?", (session['conta_id'],)
    ).fetchone()
    conn.close()
    return row['id'] if row else None


def requer_cliente(f):
    from functools import wraps
    @wraps(f)
    def wrapper(*args, **kwargs):
        if 'conta_id' not in session or session.get('tipo') != 'cliente':
            return jsonify({'erro': 'não autorizado'}), 401
        return f(*args, **kwargs)
    return wrapper


# ── PÁGINA INICIAL ───────────────────────────────────
@app.route('/')
def index():
    if 'conta_id' not in session:
        return redirect(url_for('login'))
    if session['tipo'] == 'barbearia':
        return redirect(url_for('dashboard_barbearia'))
    return redirect(url_for('dashboard_cliente'))


# ── CADASTRO ─────────────────────────────────────────
@app.route('/cadastro', methods=['GET', 'POST'])
def cadastro():
    if request.method == 'POST':
        email     = request.form.get('email', '').strip().lower()
        senha     = request.form.get('senha', '')
        confirmar = request.form.get('confirmar', '')
        tipo      = request.form.get('tipo', '')
        nome      = request.form.get('nome', '').strip()

        if not email or not senha or not tipo or not nome:
            flash('Preencha todos os campos.', 'erro')
            return render_template('cadastro.html')
        if tipo not in ('cliente', 'barbearia'):
            flash('Tipo de conta inválido.', 'erro')
            return render_template('cadastro.html')
        if senha != confirmar:
            flash('As senhas não coincidem.', 'erro')
            return render_template('cadastro.html')
        if len(senha) < 6:
            flash('A senha deve ter pelo menos 6 caracteres.', 'erro')
            return render_template('cadastro.html')

        senha_hash = bcrypt.generate_password_hash(senha).decode('utf-8')
        conn = get_connection()
        try:
            cursor = conn.cursor()
            existente = cursor.execute(
                "SELECT id FROM contas WHERE email = ?", (email,)
            ).fetchone()
            if existente:
                flash('Este e-mail já está cadastrado.', 'erro')
                return render_template('cadastro.html')

            cursor.execute(
                "INSERT INTO contas (email, senha_hash, tipo) VALUES (?, ?, ?)",
                (email, senha_hash, tipo)
            )
            conta_id = cursor.lastrowid

            if tipo == 'cliente':
                telefone = request.form.get('telefone', '').strip()
                cursor.execute(
                    "INSERT INTO clientes (conta_id, nome, telefone) VALUES (?, ?, ?)",
                    (conta_id, nome, telefone)
                )
            else:
                cnpj     = request.form.get('cnpj', '').strip()
                endereco = request.form.get('endereco', '').strip()
                telefone = request.form.get('telefone', '').strip()
                cursor.execute(
                    "INSERT INTO barbearias (conta_id, nome, cnpj, endereco, telefone) VALUES (?, ?, ?, ?, ?)",
                    (conta_id, nome, cnpj, endereco, telefone)
                )

            conn.commit()
            flash('Conta criada com sucesso! Faça o login.', 'sucesso')
            return redirect(url_for('login'))
        except Exception as e:
            conn.rollback()
            flash(f'Erro ao criar conta: {str(e)}', 'erro')
            return render_template('cadastro.html')
        finally:
            conn.close()

    return render_template('cadastro.html')


# ── LOGIN ─────────────────────────────────────────────
@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email = request.form.get('email', '').strip().lower()
        senha = request.form.get('senha', '')

        if not email or not senha:
            flash('Preencha e-mail e senha.', 'erro')
            return render_template('login.html')

        conn = get_connection()
        try:
            conta = conn.execute(
                "SELECT * FROM contas WHERE email = ?", (email,)
            ).fetchone()

            if not conta or not bcrypt.check_password_hash(conta['senha_hash'], senha):
                flash('E-mail ou senha incorretos.', 'erro')
                return render_template('login.html')

            session['conta_id'] = conta['id']
            session['tipo']     = conta['tipo']
            session['email']    = conta['email']

            if conta['tipo'] == 'cliente':
                perfil = conn.execute(
                    "SELECT nome FROM clientes WHERE conta_id = ?", (conta['id'],)
                ).fetchone()
            else:
                perfil = conn.execute(
                    "SELECT nome FROM barbearias WHERE conta_id = ?", (conta['id'],)
                ).fetchone()

            session['nome'] = perfil['nome'] if perfil else email
            return redirect(url_for('index'))
        finally:
            conn.close()

    return render_template('login.html')


# ── LOGOUT ───────────────────────────────────────────
@app.route('/logout')
def logout():
    session.clear()
    flash('Você saiu da conta.', 'sucesso')
    return redirect(url_for('login'))


# ── DASHBOARDS ───────────────────────────────────────
@app.route('/dashboard/cliente')
def dashboard_cliente():
    if 'conta_id' not in session or session['tipo'] != 'cliente':
        return redirect(url_for('login'))
    return render_template('dashboard_cliente.html')


@app.route('/dashboard/barbearia')
def dashboard_barbearia():
    if 'conta_id' not in session or session['tipo'] != 'barbearia':
        return redirect(url_for('login'))
    return render_template('dashboard_barbearia.html')


# ════════════════════════════════════════════════════
#  API — BARBEARIA
# ════════════════════════════════════════════════════

@app.route('/api/barbearia', methods=['GET'])
@requer_barbearia
def api_barbearia_get():
    conn = get_connection()
    b = conn.execute(
        "SELECT * FROM barbearias WHERE conta_id = ?", (session['conta_id'],)
    ).fetchone()
    conn.close()
    return jsonify(dict(b) if b else {})


@app.route('/api/barbearia', methods=['PUT'])
@requer_barbearia
def api_barbearia_put():
    d = request.json
    conn = get_connection()
    conn.execute("""
        UPDATE barbearias SET nome=?, cnpj=?, endereco=?, telefone=?,
        abertura=?, fechamento=?, intervalo_min=?
        WHERE conta_id=?
    """, (
        d.get('nome'), d.get('cnpj'), d.get('endereco'), d.get('telefone'),
        d.get('abertura','08:00'), d.get('fechamento','20:00'),
        int(d.get('intervalo_min', 60)),
        session['conta_id']
    ))
    conn.commit()
    conn.close()
    return jsonify({'ok': True})


# ════════════════════════════════════════════════════
#  API — BARBEARIAS PÚBLICAS PARA CLIENTES
# ════════════════════════════════════════════════════

@app.route('/api/barbearias', methods=['GET'])
@requer_cliente
def api_barbearias_list():
    conn = get_connection()
    rows = conn.execute(
        "SELECT id, nome, cnpj, endereco, telefone FROM barbearias ORDER BY nome"
    ).fetchall()
    conn.close()
    return jsonify([dict(r) for r in rows])


@app.route('/api/barbearias/<int:bid>/servicos', methods=['GET'])
@requer_cliente
def api_barbearia_servicos(bid):
    conn = get_connection()
    rows = conn.execute(
        "SELECT * FROM servicos WHERE barbearia_id=? ORDER BY nome", (bid,)
    ).fetchall()
    conn.close()
    return jsonify([dict(r) for r in rows])


@app.route('/api/barbearias/<int:bid>/barbeiros', methods=['GET'])
@requer_cliente
def api_barbearia_barbeiros(bid):
    conn = get_connection()
    rows = conn.execute(
        "SELECT * FROM barbeiros WHERE barbearia_id=? ORDER BY nome", (bid,)
    ).fetchall()
    conn.close()
    return jsonify([dict(r) for r in rows])


@app.route('/api/barbearias/<int:bid>/horarios_disponiveis')
@requer_cliente
def api_barbearia_horarios_disponiveis(bid):
    barbeiro_id = request.args.get('barbeiro_id', type=int)
    data = request.args.get('data')
    duracao_total = request.args.get('duracao', 0, type=int)  # duração total do carrinho
    if not barbeiro_id or not data:
        return jsonify({'erro': 'barbeiro_id e data sao obrigatorios'}), 400

    conn = get_connection()
    barb = conn.execute(
        "SELECT id FROM barbeiros WHERE id=? AND barbearia_id=?", (barbeiro_id, bid)
    ).fetchone()
    if not barb:
        conn.close()
        return jsonify({'erro': 'barbeiro invalido'}), 400

    barbearia = conn.execute(
        "SELECT abertura, fechamento, intervalo_min FROM barbearias WHERE id=?", (bid,)
    ).fetchone()

    # Verificar horário específico do dia da semana
    from datetime import datetime, timedelta
    data_obj = datetime.strptime(data, "%Y-%m-%d")
    dia_semana = data_obj.weekday()  # 0=seg .. 6=dom

    horario_dia = conn.execute(
        "SELECT abertura, fechamento, fechado FROM horarios_semana WHERE barbearia_id=? AND dia_semana=?",
        (bid, dia_semana)
    ).fetchone() if tabela_existe(conn, 'horarios_semana') else None

    if horario_dia and horario_dia['fechado']:
        conn.close()
        return jsonify([])  # Barbearia fechada nesse dia

    abertura   = (horario_dia['abertura']   if horario_dia and horario_dia['abertura']   else None) or \
                 (barbearia['abertura']      if barbearia else '08:00') or '08:00'
    fechamento = (horario_dia['fechamento'] if horario_dia and horario_dia['fechamento'] else None) or \
                 (barbearia['fechamento']   if barbearia else '20:00') or '20:00'
    intervalo  = 15  # Sempre 15 minutos para máxima granularidade

    # Buscar agendamentos do dia com duração
    agendamentos = conn.execute("""
        SELECT ag.data_hora, sv.duracao_min
        FROM agendamentos ag
        LEFT JOIN servicos sv ON ag.servico_id = sv.id
        WHERE ag.barbeiro_id=? AND date(ag.data_hora)=? AND ag.status NOT IN ('cancelado')
    """, (barbeiro_id, data)).fetchall()

    # Montar lista de intervalos ocupados como (inicio, fim) para comparação correta
    intervalos_ocupados = []
    for ag in agendamentos:
        try:
            dh = ag['data_hora'][:16]
            inicio_ag = datetime.strptime(dh, "%Y-%m-%d %H:%M")
            dur = int(ag['duracao_min']) if ag['duracao_min'] else 30
            fim_ag = inicio_ag + timedelta(minutes=dur)
            intervalos_ocupados.append((inicio_ag, fim_ag))
        except Exception as e:
            print(f"Erro processando ag: {e}")
    conn.close()

    def slot_conflita(inicio_slot, duracao_slot):
        """Retorna True se o slot [inicio_slot, inicio_slot+duracao_slot) conflita com qualquer agendamento."""
        fim_slot = inicio_slot + timedelta(minutes=max(duracao_slot, 15))
        for (ini_ag, fim_ag) in intervalos_ocupados:
            # Sobreposição: início do slot < fim do ag E fim do slot > início do ag
            if inicio_slot < fim_ag and fim_slot > ini_ag:
                return True
        return False

    slots = []
    try:
        hini = datetime.strptime(f"{data} {abertura}", "%Y-%m-%d %H:%M")
        hfim = datetime.strptime(f"{data} {fechamento}", "%Y-%m-%d %H:%M")
    except Exception as e:
        return jsonify({'erro': 'erro ao processar horarios'}), 500

    dur_slot = duracao_total if duracao_total > 0 else 15

    cur = hini
    while cur < hfim:
        # Só exibe o slot se o bloco inteiro couber no horário de funcionamento
        # e não conflitar com nenhum agendamento existente
        if cur + timedelta(minutes=dur_slot) <= hfim and not slot_conflita(cur, dur_slot):
            slots.append(cur.strftime("%H:%M"))
        cur += timedelta(minutes=15)

    return jsonify(slots)


def tabela_existe(conn, nome):
    r = conn.execute("SELECT name FROM sqlite_master WHERE type='table' AND name=?", (nome,)).fetchone()
    return r is not None


@app.route('/api/clientes/agendamentos', methods=['GET'])
@requer_cliente
def api_clientes_agendamentos_list():
    cliente_id = get_cliente_id()
    if not cliente_id:
        return jsonify({'erro': 'cliente nao encontrado'}), 404
    conn = get_connection()
    rows = conn.execute("""
        SELECT ag.id, ag.data_hora, ag.status,
               ba.nome AS barbeiro_nome, sv.nome AS servico_nome,
               sv.preco AS valor, br.nome AS barbearia_nome
        FROM agendamentos ag
        JOIN barbeiros ba ON ba.id=ag.barbeiro_id
        JOIN servicos sv ON sv.id=ag.servico_id
        JOIN barbearias br ON br.id=ba.barbearia_id
        WHERE ag.cliente_id=?
        ORDER BY ag.data_hora DESC
    """, (cliente_id,)).fetchall()
    conn.close()
    return jsonify([dict(r) for r in rows])


@app.route('/api/clientes/agendamentos', methods=['POST'])
@requer_cliente
def api_clientes_agendamentos_create():
    d = request.json
    # Suporte a carrinho: lista de itens ou item único
    itens = d.get('itens')  # [{servico_id, barbeiro_id, data_hora, barbearia_id}]
    if not itens:
        # compatibilidade com fluxo antigo (item único)
        if not all([d.get('barbearia_id'), d.get('barbeiro_id'), d.get('servico_id'), d.get('data_hora')]):
            return jsonify({'erro': 'campos obrigatorios ausentes'}), 400
        itens = [{'barbearia_id': d['barbearia_id'], 'barbeiro_id': d['barbeiro_id'],
                  'servico_id': d['servico_id'], 'data_hora': d['data_hora']}]

    cliente_id = get_cliente_id()
    if not cliente_id:
        return jsonify({'erro': 'cliente nao encontrado'}), 404

    from datetime import datetime, timedelta
    conn = get_connection()
    criados = []
    try:
        for item in itens:
            bid = item['barbearia_id']
            barb = conn.execute(
                "SELECT id FROM barbeiros WHERE id=? AND barbearia_id=?", (item['barbeiro_id'], bid)
            ).fetchone()
            serv = conn.execute(
                "SELECT id, preco, duracao_min FROM servicos WHERE id=? AND barbearia_id=?", (item['servico_id'], bid)
            ).fetchone()
            if not barb or not serv:
                conn.close()
                return jsonify({'erro': f'barbeiro ou servico invalido: {item}'}), 400

            duracao = serv['duracao_min'] or 30
            inicio_novo = datetime.strptime(item['data_hora'][:16], "%Y-%m-%d %H:%M")
            fim_novo = inicio_novo + timedelta(minutes=duracao)

            conflitos = conn.execute("""
                SELECT ag.id, ag.data_hora, sv.duracao_min
                FROM agendamentos ag
                LEFT JOIN servicos sv ON ag.servico_id = sv.id
                WHERE ag.barbeiro_id=? AND ag.status NOT IN ('cancelado')
                AND date(ag.data_hora)=?
            """, (item['barbeiro_id'], inicio_novo.date())).fetchall()

            for ag in conflitos:
                ini_ag = datetime.strptime(ag['data_hora'][:16], "%Y-%m-%d %H:%M")
                fim_ag = ini_ag + timedelta(minutes=(ag['duracao_min'] or 30))
                if inicio_novo < fim_ag and fim_novo > ini_ag:
                    conn.close()
                    return jsonify({'erro': f'Horário {item["data_hora"]} conflita com outro agendamento'}), 409

            cur = conn.execute(
                "INSERT INTO agendamentos (cliente_id, barbeiro_id, servico_id, data_hora, status) VALUES (?,?,?,?,'pendente')",
                (cliente_id, item['barbeiro_id'], item['servico_id'], item['data_hora'])
            )
            criados.append(cur.lastrowid)

        conn.commit()
        conn.close()
        return jsonify({'ok': True, 'ids': criados}), 201
    except Exception as e:
        conn.close()
        return jsonify({'erro': str(e)}), 500


# ════════════════════════════════════════════════════
#  API — SERVIÇOS  (cada barbearia cadastra os seus)
# ════════════════════════════════════════════════════

@app.route('/api/servicos', methods=['GET'])
@requer_barbearia
def api_servicos_list():
    bid = get_barbearia_id()
    conn = get_connection()
    rows = conn.execute(
        "SELECT * FROM servicos WHERE barbearia_id=? ORDER BY nome", (bid,)
    ).fetchall()
    conn.close()
    return jsonify([dict(r) for r in rows])


@app.route('/api/servicos', methods=['POST'])
@requer_barbearia
def api_servicos_create():
    d = request.json
    if not d.get('nome') or d.get('preco') is None:
        return jsonify({'erro': 'nome e preco sao obrigatorios'}), 400
    bid = get_barbearia_id()
    conn = get_connection()
    cur = conn.execute(
        "INSERT INTO servicos (barbearia_id, nome, duracao_min, preco) VALUES (?,?,?,?)",
        (bid, d['nome'].strip(), int(d.get('duracao_min', 30)), float(d['preco']))
    )
    conn.commit()
    novo = conn.execute("SELECT * FROM servicos WHERE id=?", (cur.lastrowid,)).fetchone()
    conn.close()
    return jsonify(dict(novo)), 201


@app.route('/api/servicos/<int:sid>', methods=['PUT'])
@requer_barbearia
def api_servicos_update(sid):
    d = request.json
    bid = get_barbearia_id()
    conn = get_connection()
    conn.execute("""
        UPDATE servicos SET nome=?, duracao_min=?, preco=?
        WHERE id=? AND barbearia_id=?
    """, (d['nome'].strip(), int(d.get('duracao_min',30)), float(d['preco']), sid, bid))
    conn.commit()
    conn.close()
    return jsonify({'ok': True})


@app.route('/api/servicos/<int:sid>', methods=['DELETE'])
@requer_barbearia
def api_servicos_delete(sid):
    bid = get_barbearia_id()
    conn = get_connection()
    conn.execute("DELETE FROM servicos WHERE id=? AND barbearia_id=?", (sid, bid))
    conn.commit()
    conn.close()
    return jsonify({'ok': True})


# ════════════════════════════════════════════════════
#  API — BARBEIROS
# ════════════════════════════════════════════════════

@app.route('/api/barbeiros', methods=['GET'])
@requer_barbearia
def api_barbeiros_list():
    bid = get_barbearia_id()
    conn = get_connection()
    rows = conn.execute(
        "SELECT * FROM barbeiros WHERE barbearia_id=? ORDER BY nome", (bid,)
    ).fetchall()
    conn.close()
    return jsonify([dict(r) for r in rows])


@app.route('/api/barbeiros', methods=['POST'])
@requer_barbearia
def api_barbeiros_create():
    d = request.json
    if not d.get('nome'):
        return jsonify({'erro': 'nome obrigatorio'}), 400
    bid = get_barbearia_id()
    conn = get_connection()
    cur = conn.execute(
        "INSERT INTO barbeiros (barbearia_id, nome, foto, ativo) VALUES (?,?,?,1)",
        (bid, d['nome'].strip(), d.get('especialidade',''))
    )
    conn.commit()
    novo = conn.execute("SELECT * FROM barbeiros WHERE id=?", (cur.lastrowid,)).fetchone()
    conn.close()
    return jsonify(dict(novo)), 201


@app.route('/api/barbeiros/<int:bid>', methods=['PUT'])
@requer_barbearia
def api_barbeiros_update(bid):
    d = request.json
    barbearia_id = get_barbearia_id()
    conn = get_connection()
    conn.execute("""
        UPDATE barbeiros SET nome=?, foto=?, ativo=?
        WHERE id=? AND barbearia_id=?
    """, (d['nome'].strip(), d.get('especialidade',''), int(d.get('ativo',1)), bid, barbearia_id))
    conn.commit()
    conn.close()
    return jsonify({'ok': True})


@app.route('/api/barbeiros/<int:bid>', methods=['DELETE'])
@requer_barbearia
def api_barbeiros_delete(bid):
    barbearia_id = get_barbearia_id()
    conn = get_connection()
    conn.execute("DELETE FROM barbeiros WHERE id=? AND barbearia_id=?", (bid, barbearia_id))
    conn.commit()
    conn.close()
    return jsonify({'ok': True})


# ════════════════════════════════════════════════════
#  API — CLIENTES
# ════════════════════════════════════════════════════

@app.route('/api/clientes', methods=['GET'])
@requer_barbearia
def api_clientes_list():
    bid = get_barbearia_id()
    conn = get_connection()
    rows = conn.execute("""
        SELECT DISTINCT cl.id, cl.nome, cl.telefone
        FROM clientes cl
        JOIN agendamentos ag ON ag.cliente_id = cl.id
        JOIN barbeiros ba ON ba.id = ag.barbeiro_id
        WHERE ba.barbearia_id = ?
        ORDER BY cl.nome
    """, (bid,)).fetchall()
    conn.close()
    return jsonify([dict(r) for r in rows])


@app.route('/api/clientes/todos', methods=['GET'])
@requer_barbearia
def api_clientes_todos():
    """Todos os clientes cadastrados no sistema — usado no módulo de mensagens."""
    conn = get_connection()
    rows = conn.execute(
        "SELECT id, nome, telefone FROM clientes ORDER BY nome"
    ).fetchall()
    conn.close()
    return jsonify([dict(r) for r in rows])


# ════════════════════════════════════════════════════
#  API — AGENDAMENTOS
# ════════════════════════════════════════════════════

@app.route('/api/agendamentos', methods=['GET'])
@requer_barbearia
def api_agendamentos_list():
    bid      = get_barbearia_id()
    data_ini = request.args.get('data_ini')
    data_fim = request.args.get('data_fim')
    conn     = get_connection()

    query = """
        SELECT ag.id, ag.data_hora, ag.status,
               cl.nome  AS cliente_nome,
               ba.nome  AS barbeiro_nome,
               sv.nome  AS servico_nome,
               sv.preco AS valor,
               sv.duracao_min,
               ag.barbeiro_id, ag.cliente_id, ag.servico_id
        FROM agendamentos ag
        JOIN clientes  cl ON cl.id = ag.cliente_id
        JOIN barbeiros ba ON ba.id = ag.barbeiro_id
        JOIN servicos  sv ON sv.id = ag.servico_id
        WHERE ba.barbearia_id = ?
    """
    params = [bid]
    if data_ini:
        query += " AND date(ag.data_hora) >= ?"
        params.append(data_ini)
    if data_fim:
        query += " AND date(ag.data_hora) <= ?"
        params.append(data_fim)
    query += " ORDER BY ag.data_hora"

    rows = conn.execute(query, params).fetchall()
    conn.close()
    return jsonify([dict(r) for r in rows])


@app.route('/api/agendamentos', methods=['POST'])
@requer_barbearia
def api_agendamentos_create():
    d = request.json
    if not all([d.get('cliente_id'), d.get('barbeiro_id'), d.get('servico_id'), d.get('data_hora')]):
        return jsonify({'erro': 'campos obrigatorios ausentes'}), 400

    bid = get_barbearia_id()
    conn = get_connection()

    barb = conn.execute(
        "SELECT id FROM barbeiros WHERE id=? AND barbearia_id=?", (d['barbeiro_id'], bid)
    ).fetchone()
    if not barb:
        conn.close()
        return jsonify({'erro': 'barbeiro invalido'}), 400

    serv = conn.execute(
        "SELECT duracao_min FROM servicos WHERE id=? AND barbearia_id=?", (d['servico_id'], bid)
    ).fetchone()

    # Verificar conflitos considerando duração do serviço
    from datetime import datetime, timedelta
    duracao = (serv['duracao_min'] if serv else None) or 60
    inicio_novo = datetime.strptime(d['data_hora'][:16], "%Y-%m-%d %H:%M")
    fim_novo = inicio_novo + timedelta(minutes=duracao)
    
    agendamentos_conflitantes = conn.execute(
        """SELECT ag.id, ag.data_hora, sv.duracao_min 
           FROM agendamentos ag
           LEFT JOIN servicos sv ON ag.servico_id = sv.id
           WHERE ag.barbeiro_id=? AND ag.status NOT IN ('cancelado')
           AND date(ag.data_hora) = ?""",
        (d['barbeiro_id'], inicio_novo.date())
    ).fetchall()
    
    for ag in agendamentos_conflitantes:
        inicio_ag = datetime.strptime(ag['data_hora'][:16], "%Y-%m-%d %H:%M")
        duracao_ag = ag['duracao_min'] or 60
        fim_ag = inicio_ag + timedelta(minutes=duracao_ag)
        
        # Verificar se há sobreposição
        if inicio_novo < fim_ag and fim_novo > inicio_ag:
            conn.close()
            return jsonify({'erro': 'horario conflita com outro agendamento para este barbeiro'}), 409

    cur = conn.execute("""
        INSERT INTO agendamentos (cliente_id, barbeiro_id, servico_id, data_hora, status)
        VALUES (?,?,?,?,'pendente')
    """, (d['cliente_id'], d['barbeiro_id'], d['servico_id'], d['data_hora']))
    conn.commit()

    novo = conn.execute("""
        SELECT ag.id, ag.data_hora, ag.status,
               cl.nome AS cliente_nome, ba.nome AS barbeiro_nome,
               sv.nome AS servico_nome, sv.preco AS valor
        FROM agendamentos ag
        JOIN clientes cl ON cl.id=ag.cliente_id
        JOIN barbeiros ba ON ba.id=ag.barbeiro_id
        JOIN servicos sv ON sv.id=ag.servico_id
        WHERE ag.id=?
    """, (cur.lastrowid,)).fetchone()
    conn.close()
    return jsonify(dict(novo)), 201


@app.route('/api/agendamentos/<int:aid>', methods=['PUT'])
@requer_barbearia
def api_agendamentos_update(aid):
    d   = request.json
    bid = get_barbearia_id()
    conn = get_connection()
    ag = conn.execute("""
        SELECT ag.id FROM agendamentos ag
        JOIN barbeiros ba ON ba.id=ag.barbeiro_id
        WHERE ag.id=? AND ba.barbearia_id=?
    """, (aid, bid)).fetchone()
    if not ag:
        conn.close()
        return jsonify({'erro': 'nao encontrado'}), 404
    campos = []
    valores = []
    if 'status' in d:
        campos.append('status=?')
        valores.append(d['status'])
    if 'data_hora' in d:
        campos.append('data_hora=?')
        valores.append(d['data_hora'])
    if 'barbeiro_id' in d and d['barbeiro_id']:
        campos.append('barbeiro_id=?')
        valores.append(int(d['barbeiro_id']))
    if 'servico_id' in d and d['servico_id']:
        campos.append('servico_id=?')
        valores.append(int(d['servico_id']))
    if 'cliente_id' in d and d['cliente_id']:
        campos.append('cliente_id=?')
        valores.append(int(d['cliente_id']))
    if campos:
        valores.append(aid)
        conn.execute(f"UPDATE agendamentos SET {', '.join(campos)} WHERE id=?", valores)
        conn.commit()
    conn.close()
    return jsonify({'ok': True})


@app.route('/api/agendamentos/<int:aid>', methods=['DELETE'])
@requer_barbearia
def api_agendamentos_delete(aid):
    bid = get_barbearia_id()
    conn = get_connection()
    ag = conn.execute("""
        SELECT ag.id FROM agendamentos ag
        JOIN barbeiros ba ON ba.id=ag.barbeiro_id
        WHERE ag.id=? AND ba.barbearia_id=?
    """, (aid, bid)).fetchone()
    if not ag:
        conn.close()
        return jsonify({'erro': 'nao encontrado'}), 404
    conn.execute("DELETE FROM agendamentos WHERE id=?", (aid,))
    conn.commit()
    conn.close()
    return jsonify({'ok': True})




# ════════════════════════════════════════════════════
#  API — PRODUTOS
# ════════════════════════════════════════════════════

@app.route('/api/produtos', methods=['GET'])
@requer_barbearia
def api_produtos_list():
    bid = get_barbearia_id()
    conn = get_connection()
    rows = conn.execute(
        "SELECT * FROM produtos WHERE barbearia_id=? ORDER BY nome", (bid,)
    ).fetchall()
    conn.close()
    return jsonify([dict(r) for r in rows])


@app.route('/api/produtos', methods=['POST'])
@requer_barbearia
def api_produtos_create():
    d = request.json
    if not d.get('nome') or d.get('preco') is None:
        return jsonify({'erro': 'nome e preco obrigatorios'}), 400
    bid = get_barbearia_id()
    conn = get_connection()
    cur = conn.execute(
        "INSERT INTO produtos (barbearia_id, nome, preco, estoque) VALUES (?,?,?,?)",
        (bid, d['nome'].strip(), float(d['preco']), int(d.get('estoque', 0)))
    )
    conn.commit()
    novo = conn.execute("SELECT * FROM produtos WHERE id=?", (cur.lastrowid,)).fetchone()
    conn.close()
    return jsonify(dict(novo)), 201


@app.route('/api/produtos/<int:pid>', methods=['PUT'])
@requer_barbearia
def api_produtos_update(pid):
    d   = request.json
    bid = get_barbearia_id()
    conn = get_connection()
    conn.execute("""
        UPDATE produtos SET nome=?, preco=?, estoque=?
        WHERE id=? AND barbearia_id=?
    """, (d['nome'].strip(), float(d['preco']), int(d.get('estoque',0)), pid, bid))
    conn.commit()
    conn.close()
    return jsonify({'ok': True})


@app.route('/api/produtos/<int:pid>', methods=['DELETE'])
@requer_barbearia
def api_produtos_delete(pid):
    bid = get_barbearia_id()
    conn = get_connection()
    conn.execute("DELETE FROM produtos WHERE id=? AND barbearia_id=?", (pid, bid))
    conn.commit()
    conn.close()
    return jsonify({'ok': True})


# ════════════════════════════════════════════════════
#  API — VENDAS
# ════════════════════════════════════════════════════

@app.route('/api/vendas', methods=['GET'])
@requer_barbearia
def api_vendas_list():
    bid = get_barbearia_id()
    conn = get_connection()
    rows = conn.execute("""
        SELECT v.id, v.data, v.total,
               cl.nome AS cliente_nome,
               iv.quantidade, iv.preco_unitario,
               p.nome AS produto_nome
        FROM vendas v
        LEFT JOIN clientes cl ON cl.id = v.cliente_id
        JOIN itens_venda iv ON iv.venda_id = v.id
        JOIN produtos p ON p.id = iv.produto_id
        WHERE v.barbearia_id=?
        ORDER BY v.data DESC LIMIT 50
    """, (bid,)).fetchall()
    conn.close()
    return jsonify([dict(r) for r in rows])


@app.route('/api/vendas', methods=['POST'])
@requer_barbearia
def api_vendas_create():
    d = request.json
    if not d.get('produto_id') or not d.get('quantidade'):
        return jsonify({'erro': 'produto_id e quantidade obrigatorios'}), 400
    bid = get_barbearia_id()
    conn = get_connection()
    prod = conn.execute(
        "SELECT * FROM produtos WHERE id=? AND barbearia_id=?", (d['produto_id'], bid)
    ).fetchone()
    if not prod:
        conn.close()
        return jsonify({'erro': 'produto nao encontrado'}), 404
    qtd = int(d['quantidade'])
    if prod['estoque'] < qtd:
        conn.close()
        return jsonify({'erro': 'estoque insuficiente'}), 400

    total = prod['preco'] * qtd
    from datetime import datetime
    agora = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    cur = conn.execute(
        "INSERT INTO vendas (barbearia_id, cliente_id, data, total) VALUES (?,?,?,?)",
        (bid, d.get('cliente_id'), agora, total)
    )
    conn.execute(
        "INSERT INTO itens_venda (venda_id, produto_id, quantidade, preco_unitario) VALUES (?,?,?,?)",
        (cur.lastrowid, d['produto_id'], qtd, prod['preco'])
    )
    conn.execute("UPDATE produtos SET estoque = estoque - ? WHERE id=?", (qtd, d['produto_id']))
    conn.commit()
    conn.close()
    return jsonify({'ok': True, 'total': total}), 201


# ════════════════════════════════════════════════════
#  API — DASHBOARD & FINANCEIRO
# ════════════════════════════════════════════════════

@app.route('/api/dashboard')
@requer_barbearia
def api_dashboard():
    from datetime import datetime
    bid  = get_barbearia_id()
    hoje = datetime.now().strftime("%Y-%m-%d")
    conn = get_connection()

    ags_hoje = conn.execute("""
        SELECT ag.id, ag.data_hora, ag.status,
               cl.nome AS cliente_nome, ba.nome AS barbeiro_nome,
               sv.nome AS servico_nome, sv.preco AS valor
        FROM agendamentos ag
        JOIN clientes cl ON cl.id=ag.cliente_id
        JOIN barbeiros ba ON ba.id=ag.barbeiro_id
        JOIN servicos sv ON sv.id=ag.servico_id
        WHERE ba.barbearia_id=? AND date(ag.data_hora)=?
        ORDER BY ag.data_hora
    """, (bid, hoje)).fetchall()

    concluidos = [a for a in ags_hoje if a['status'] == 'concluido']
    agendados  = [a for a in ags_hoje if a['status'] in ('pendente','confirmado')]
    faturamento_hoje = sum(a['valor'] for a in concluidos)

    total_clientes = conn.execute("""
        SELECT COUNT(DISTINCT ag.cliente_id)
        FROM agendamentos ag
        JOIN barbeiros ba ON ba.id=ag.barbeiro_id
        WHERE ba.barbearia_id=?
    """, (bid,)).fetchone()[0]

    proximo = agendados[0] if agendados else None
    conn.close()

    return jsonify({
        'faturamento_hoje':        faturamento_hoje,
        'atendimentos_concluidos': len(concluidos),
        'agendados_hoje':          len(agendados),
        'total_clientes':          total_clientes,
        'proximo':                 dict(proximo) if proximo else None,
        'agendamentos_hoje':       [dict(a) for a in ags_hoje],
    })


@app.route('/api/financeiro')
@requer_barbearia
def api_financeiro():
    from datetime import datetime, timedelta
    bid    = get_barbearia_id()
    dias   = request.args.get('dias', 30, type=int)
    hoje   = datetime.now().date()
    inicio = (hoje - timedelta(days=dias)).strftime("%Y-%m-%d")
    conn   = get_connection()

    ags = conn.execute("""
        SELECT ag.data_hora, sv.preco AS valor,
               ba.nome AS barbeiro_nome, sv.nome AS servico_nome
        FROM agendamentos ag
        JOIN barbeiros ba ON ba.id=ag.barbeiro_id
        JOIN servicos sv ON sv.id=ag.servico_id
        WHERE ba.barbearia_id=? AND ag.status='concluido'
        AND date(ag.data_hora) >= ?
        ORDER BY ag.data_hora
    """, (bid, inicio)).fetchall()

    vendas = conn.execute("""
        SELECT data, total FROM vendas
        WHERE barbearia_id=? AND date(data) >= ?
    """, (bid, inicio)).fetchall()
    conn.close()

    total_cortes = sum(a['valor'] for a in ags)
    total_prod   = sum(v['total'] for v in vendas)
    ticket_medio = (total_cortes / len(ags)) if ags else 0

    n_dias  = min(dias, 14)
    fat_dia = {}
    for i in range(n_dias):
        d = (hoje - timedelta(days=n_dias-1-i)).strftime("%Y-%m-%d")
        fat_dia[d] = 0
    for a in ags:
        d = a['data_hora'][:10]
        if d in fat_dia:
            fat_dia[d] += a['valor']

    por_barbeiro = {}
    for a in ags:
        por_barbeiro[a['barbeiro_nome']] = por_barbeiro.get(a['barbeiro_nome'], 0) + a['valor']

    por_servico = {}
    for a in ags:
        n = a['servico_nome']
        if n not in por_servico:
            por_servico[n] = {'qtd': 0, 'total': 0}
        por_servico[n]['qtd']   += 1
        por_servico[n]['total'] += a['valor']

    return jsonify({
        'total_cortes':   total_cortes,
        'total_produtos': total_prod,
        'total_geral':    total_cortes + total_prod,
        'qtd_cortes':     len(ags),
        'ticket_medio':   ticket_medio,
        'fat_diario':     [{'data': d, 'valor': v} for d, v in fat_dia.items()],
        'por_barbeiro':   [{'nome': k, 'valor': v} for k, v in por_barbeiro.items()],
        'por_servico':    [{'nome': k, **v} for k, v in por_servico.items()],
    })


# ════════════════════════════════════════════════════
#  API — MENSAGENS (canal cliente ↔ barbearia)
# ════════════════════════════════════════════════════

@app.route('/api/mensagens/<int:bid>', methods=['GET'])
def api_mensagens_list(bid):
    if 'conta_id' not in session:
        return jsonify({'erro': 'nao autorizado'}), 401
    conn = get_connection()

    tipo = session.get('tipo')
    if tipo == 'cliente':
        # Cliente só vê as mensagens da sua própria conversa
        cl = conn.execute("SELECT id FROM clientes WHERE conta_id=?", (session['conta_id'],)).fetchone()
        cliente_id = cl['id'] if cl else None
        rows = conn.execute("""
            SELECT m.id, m.texto, m.enviado_em, m.tipo_remetente,
                   m.lida, m.barbearia_id, m.cliente_id
            FROM mensagens m
            WHERE m.barbearia_id=? AND m.cliente_id=?
            ORDER BY m.enviado_em ASC LIMIT 200
        """, (bid, cliente_id)).fetchall()
    else:
        # Barbearia vê todas as mensagens (filtra por cliente no front)
        rows = conn.execute("""
            SELECT m.id, m.texto, m.enviado_em, m.tipo_remetente,
                   m.lida, m.barbearia_id, m.cliente_id
            FROM mensagens m
            WHERE m.barbearia_id=?
            ORDER BY m.enviado_em ASC LIMIT 200
        """, (bid,)).fetchall()

    conn.close()
    return jsonify([dict(r) for r in rows])


@app.route('/api/mensagens/<int:bid>', methods=['POST'])
def api_mensagens_create(bid):
    if 'conta_id' not in session:
        return jsonify({'erro': 'nao autorizado'}), 401
    d = request.json
    texto = (d.get('texto') or '').strip()
    if not texto:
        return jsonify({'erro': 'texto vazio'}), 400

    tipo = session.get('tipo')
    conn = get_connection()

    cliente_id = None
    if tipo == 'cliente':
        cl = conn.execute("SELECT id FROM clientes WHERE conta_id=?", (session['conta_id'],)).fetchone()
        cliente_id = cl['id'] if cl else None
    elif tipo == 'barbearia':
        cliente_id = d.get('cliente_id')  # front passa o id do cliente destinatário

    from datetime import datetime
    conn.execute("""
        INSERT INTO mensagens (barbearia_id, cliente_id, texto, tipo_remetente, enviado_em, lida)
        VALUES (?,?,?,?,?,0)
    """, (bid, cliente_id, texto, tipo, datetime.now().strftime("%Y-%m-%d %H:%M:%S")))
    conn.commit()
    conn.close()
    return jsonify({'ok': True}), 201


@app.route('/api/mensagens/<int:bid>/marcar_lida', methods=['POST'])
def api_mensagens_marcar_lida(bid):
    if 'conta_id' not in session:
        return jsonify({'erro': 'nao autorizado'}), 401
    tipo = session.get('tipo')
    # Marca como lida as mensagens do outro lado
    outro = 'barbearia' if tipo == 'cliente' else 'cliente'
    conn = get_connection()
    conn.execute("UPDATE mensagens SET lida=1 WHERE barbearia_id=? AND tipo_remetente=?", (bid, outro))
    conn.commit()
    conn.close()
    return jsonify({'ok': True})


# ════════════════════════════════════════════════════
#  API — HORÁRIOS POR DIA DA SEMANA
# ════════════════════════════════════════════════════

@app.route('/api/horarios_semana', methods=['GET'])
@requer_barbearia
def api_horarios_semana_get():
    bid = get_barbearia_id()
    conn = get_connection()
    if not tabela_existe(conn, 'horarios_semana'):
        conn.close()
        return jsonify([])
    rows = conn.execute(
        "SELECT * FROM horarios_semana WHERE barbearia_id=? ORDER BY dia_semana", (bid,)
    ).fetchall()
    conn.close()
    return jsonify([dict(r) for r in rows])


@app.route('/api/horarios_semana', methods=['PUT'])
@requer_barbearia
def api_horarios_semana_put():
    bid = get_barbearia_id()
    dias = request.json  # lista de {dia_semana, abertura, fechamento, fechado}
    conn = get_connection()
    conn.execute("""
        CREATE TABLE IF NOT EXISTS horarios_semana (
            id           INTEGER PRIMARY KEY AUTOINCREMENT,
            barbearia_id INTEGER NOT NULL,
            dia_semana   INTEGER NOT NULL CHECK(dia_semana BETWEEN 0 AND 6),
            abertura     TEXT    NOT NULL DEFAULT '08:00',
            fechamento   TEXT    NOT NULL DEFAULT '20:00',
            fechado      INTEGER NOT NULL DEFAULT 0,
            UNIQUE(barbearia_id, dia_semana),
            FOREIGN KEY (barbearia_id) REFERENCES barbearias(id) ON DELETE CASCADE
        )
    """)
    for d in dias:
        conn.execute("""
            INSERT INTO horarios_semana (barbearia_id, dia_semana, abertura, fechamento, fechado)
            VALUES (?,?,?,?,?)
            ON CONFLICT(barbearia_id, dia_semana)
            DO UPDATE SET abertura=excluded.abertura, fechamento=excluded.fechamento, fechado=excluded.fechado
        """, (bid, int(d['dia_semana']), d.get('abertura','08:00'), d.get('fechamento','20:00'), int(d.get('fechado',0))))
    conn.commit()
    conn.close()
    return jsonify({'ok': True})


@app.route('/api/barbearias/<int:bid>/horarios_semana', methods=['GET'])
@requer_cliente
def api_barbearia_horarios_semana_pub(bid):
    conn = get_connection()
    if not tabela_existe(conn, 'horarios_semana'):
        conn.close()
        return jsonify([])
    rows = conn.execute(
        "SELECT * FROM horarios_semana WHERE barbearia_id=? ORDER BY dia_semana", (bid,)
    ).fetchall()
    conn.close()
    return jsonify([dict(r) for r in rows])


# Também atualizar horarios_disponiveis da barbearia para 15 minutos
@app.route('/api/horarios_disponiveis')
@requer_barbearia
def api_horarios_disponiveis():
    barbeiro_id = request.args.get('barbeiro_id', type=int)
    data        = request.args.get('data')
    if not barbeiro_id or not data:
        return jsonify({'erro': 'barbeiro_id e data sao obrigatorios'}), 400

    bid = get_barbearia_id()
    conn = get_connection()

    barb = conn.execute(
        "SELECT id FROM barbeiros WHERE id=? AND barbearia_id=?", (barbeiro_id, bid)
    ).fetchone()
    if not barb:
        conn.close()
        return jsonify({'erro': 'barbeiro invalido'}), 400

    barbearia = conn.execute(
        "SELECT abertura, fechamento FROM barbearias WHERE id=?", (bid,)
    ).fetchone()

    from datetime import datetime, timedelta
    data_obj = datetime.strptime(data, "%Y-%m-%d")
    dia_semana = data_obj.weekday()

    horario_dia = conn.execute(
        "SELECT abertura, fechamento, fechado FROM horarios_semana WHERE barbearia_id=? AND dia_semana=?",
        (bid, dia_semana)
    ).fetchone() if tabela_existe(conn, 'horarios_semana') else None

    if horario_dia and horario_dia['fechado']:
        conn.close()
        return jsonify([])

    abertura   = (horario_dia['abertura']   if horario_dia and horario_dia['abertura']   else None) or \
                 (barbearia['abertura']      if barbearia else '08:00') or '08:00'
    fechamento = (horario_dia['fechamento'] if horario_dia and horario_dia['fechamento'] else None) or \
                 (barbearia['fechamento']   if barbearia else '20:00') or '20:00'

    agendamentos = conn.execute("""
        SELECT ag.data_hora, sv.duracao_min
        FROM agendamentos ag
        LEFT JOIN servicos sv ON ag.servico_id = sv.id
        WHERE ag.barbeiro_id=? AND date(ag.data_hora)=? AND ag.status NOT IN ('cancelado')
    """, (barbeiro_id, data)).fetchall()

    intervalos_ocupados = []
    for ag in agendamentos:
        try:
            dh = ag['data_hora'][:16]
            inicio_ag = datetime.strptime(dh, "%Y-%m-%d %H:%M")
            dur = int(ag['duracao_min']) if ag['duracao_min'] else 30
            fim_ag = inicio_ag + timedelta(minutes=dur)
            intervalos_ocupados.append((inicio_ag, fim_ag))
        except Exception:
            continue
    conn.close()

    def slot_conflita_barb(inicio_slot):
        fim_slot = inicio_slot + timedelta(minutes=15)
        for (ini_ag, fim_ag) in intervalos_ocupados:
            if inicio_slot < fim_ag and fim_slot > ini_ag:
                return True
        return False

    slots = []
    hini  = datetime.strptime(f"{data} {abertura}", "%Y-%m-%d %H:%M")
    hfim  = datetime.strptime(f"{data} {fechamento}", "%Y-%m-%d %H:%M")
    cur   = hini
    while cur < hfim:
        if not slot_conflita_barb(cur):
            slots.append(cur.strftime("%H:%M"))
        cur += timedelta(minutes=15)
    return jsonify(slots)


if __name__ == '__main__':
    app.run(debug=True)