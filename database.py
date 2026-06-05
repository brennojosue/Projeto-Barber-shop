import sqlite3
import os

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH  = os.path.join(BASE_DIR, 'barbearia.db')


def get_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def criar_tabelas():
    conn   = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS contas (
            id         INTEGER PRIMARY KEY AUTOINCREMENT,
            email      TEXT    NOT NULL UNIQUE,
            senha_hash TEXT    NOT NULL,
            tipo       TEXT    NOT NULL CHECK(tipo IN ('cliente','barbearia')),
            criado_em  TEXT    NOT NULL DEFAULT (datetime('now','localtime'))
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS clientes (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            conta_id    INTEGER NOT NULL UNIQUE,
            nome        TEXT    NOT NULL,
            telefone    TEXT,
            foto_perfil TEXT,
            FOREIGN KEY (conta_id) REFERENCES contas(id) ON DELETE CASCADE
        )
    """)

    # abertura / fechamento / intervalo_min são usados para gerar slots
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS barbearias (
            id            INTEGER PRIMARY KEY AUTOINCREMENT,
            conta_id      INTEGER NOT NULL UNIQUE,
            nome          TEXT    NOT NULL,
            cnpj          TEXT,
            endereco      TEXT,
            telefone      TEXT,
            foto_logo     TEXT,
            abertura      TEXT    NOT NULL DEFAULT '08:00',
            fechamento    TEXT    NOT NULL DEFAULT '20:00',
            intervalo_min INTEGER NOT NULL DEFAULT 30,
            FOREIGN KEY (conta_id) REFERENCES contas(id) ON DELETE CASCADE
        )
    """)

    # Migração segura: adiciona colunas se o banco já existia sem elas
    for col, default in [('abertura','08:00'), ('fechamento','20:00'), ('intervalo_min','30')]:
        try:
            cursor.execute(f"ALTER TABLE barbearias ADD COLUMN {col} TEXT NOT NULL DEFAULT '{default}'")
        except Exception:
            pass  # coluna já existe

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS barbeiros (
            id           INTEGER PRIMARY KEY AUTOINCREMENT,
            barbearia_id INTEGER NOT NULL,
            nome         TEXT    NOT NULL,
            foto         TEXT,
            ativo        INTEGER NOT NULL DEFAULT 1 CHECK(ativo IN (0,1)),
            FOREIGN KEY (barbearia_id) REFERENCES barbearias(id) ON DELETE CASCADE
        )
    """)

    # Serviços: cada barbearia cadastra os seus com nome, duração e preço
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS servicos (
            id           INTEGER PRIMARY KEY AUTOINCREMENT,
            barbearia_id INTEGER NOT NULL,
            nome         TEXT    NOT NULL,
            duracao_min  INTEGER NOT NULL DEFAULT 30,
            preco        REAL    NOT NULL,
            FOREIGN KEY (barbearia_id) REFERENCES barbearias(id) ON DELETE CASCADE
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS agendamentos (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            cliente_id  INTEGER NOT NULL,
            barbeiro_id INTEGER NOT NULL,
            servico_id  INTEGER NOT NULL,
            data_hora   TEXT    NOT NULL,
            status      TEXT    NOT NULL DEFAULT 'pendente'
                        CHECK(status IN ('pendente','confirmado','concluido','cancelado')),
            criado_em   TEXT    NOT NULL DEFAULT (datetime('now','localtime')),
            FOREIGN KEY (cliente_id)  REFERENCES clientes(id)  ON DELETE CASCADE,
            FOREIGN KEY (barbeiro_id) REFERENCES barbeiros(id) ON DELETE CASCADE,
            FOREIGN KEY (servico_id)  REFERENCES servicos(id)  ON DELETE CASCADE
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS historico_cortes (
            id             INTEGER PRIMARY KEY AUTOINCREMENT,
            agendamento_id INTEGER NOT NULL UNIQUE,
            tipo_corte     TEXT,
            observacoes    TEXT,
            foto_resultado TEXT,
            FOREIGN KEY (agendamento_id) REFERENCES agendamentos(id) ON DELETE CASCADE
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS produtos (
            id           INTEGER PRIMARY KEY AUTOINCREMENT,
            barbearia_id INTEGER NOT NULL,
            nome         TEXT    NOT NULL,
            preco        REAL    NOT NULL,
            estoque      INTEGER NOT NULL DEFAULT 0,
            FOREIGN KEY (barbearia_id) REFERENCES barbearias(id) ON DELETE CASCADE
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS vendas (
            id           INTEGER PRIMARY KEY AUTOINCREMENT,
            barbearia_id INTEGER NOT NULL,
            cliente_id   INTEGER,
            data         TEXT    NOT NULL DEFAULT (datetime('now','localtime')),
            total        REAL    NOT NULL DEFAULT 0,
            FOREIGN KEY (barbearia_id) REFERENCES barbearias(id) ON DELETE CASCADE,
            FOREIGN KEY (cliente_id)   REFERENCES clientes(id)   ON DELETE SET NULL
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS itens_venda (
            id             INTEGER PRIMARY KEY AUTOINCREMENT,
            venda_id       INTEGER NOT NULL,
            produto_id     INTEGER NOT NULL,
            quantidade     INTEGER NOT NULL DEFAULT 1,
            preco_unitario REAL    NOT NULL,
            FOREIGN KEY (venda_id)   REFERENCES vendas(id)   ON DELETE CASCADE,
            FOREIGN KEY (produto_id) REFERENCES produtos(id) ON DELETE CASCADE
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS mensagens (
            id              INTEGER PRIMARY KEY AUTOINCREMENT,
            barbearia_id    INTEGER NOT NULL,
            cliente_id      INTEGER,
            texto           TEXT    NOT NULL,
            tipo_remetente  TEXT    NOT NULL CHECK(tipo_remetente IN ('cliente','barbearia')),
            enviado_em      TEXT    NOT NULL DEFAULT (datetime('now','localtime')),
            lida            INTEGER NOT NULL DEFAULT 0,
            FOREIGN KEY (barbearia_id) REFERENCES barbearias(id) ON DELETE CASCADE,
            FOREIGN KEY (cliente_id)   REFERENCES clientes(id)   ON DELETE SET NULL
        )
    """)

    cursor.execute("""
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

    conn.commit()
    conn.close()
    print(f"Banco inicializado: {DB_PATH}")


if __name__ == '__main__':
    criar_tabelas()