#!/usr/bin/env python3
import json
import sqlite3
import datetime
from http.server import HTTPServer, SimpleHTTPRequestHandler

DB_FILE = 'finance.db'

def get_db_connection():
    conn = sqlite3.connect(DB_FILE)
    conn.row_factory = sqlite3.Row
    return conn

def dict_from_row(row):
    return {key: row[key] for key in row.keys()}

def init_db():
    conn = get_db_connection()
    c = conn.cursor()
    
    c.execute('''
        CREATE TABLE IF NOT EXISTS accounts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            type TEXT NOT NULL,
            balance INTEGER NOT NULL DEFAULT 0,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    
    c.execute('''
        CREATE TABLE IF NOT EXISTS transactions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            type TEXT NOT NULL,
            amount INTEGER NOT NULL,
            category TEXT NOT NULL,
            account_id INTEGER NOT NULL,
            date TEXT NOT NULL,
            description TEXT,
            recurring INTEGER DEFAULT 0,
            period TEXT,
            is_transfer INTEGER DEFAULT 0,
            generated_for_month TEXT,
            source_rule_id INTEGER,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (account_id) REFERENCES accounts (id)
        )
    ''')
    
    c.execute('''
        CREATE UNIQUE INDEX IF NOT EXISTS idx_transactions_period 
        ON transactions (generated_for_month, source_rule_id)
    ''')
    
    c.execute('''
        CREATE TABLE IF NOT EXISTS budgets (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            category TEXT NOT NULL,
            month TEXT NOT NULL,
            amount INTEGER NOT NULL,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    
    c.execute('''
        CREATE TABLE IF NOT EXISTS goals (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            target_amount INTEGER NOT NULL,
            current_amount INTEGER NOT NULL DEFAULT 0,
            deadline TEXT NOT NULL,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    
    c.execute('''
        CREATE TABLE IF NOT EXISTS net_worth_snapshots (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            date TEXT NOT NULL UNIQUE,
            net_worth INTEGER NOT NULL,
            total_assets INTEGER NOT NULL,
            total_liabilities INTEGER NOT NULL,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    
    conn.commit()
    conn.close()

def get_accounts():
    conn = get_db_connection()
    c = conn.cursor()
    c.execute('SELECT * FROM accounts ORDER BY id')
    rows = c.fetchall()
    conn.close()
    return [dict_from_row(r) for r in rows]

def get_account_by_id(account_id):
    conn = get_db_connection()
    c = conn.cursor()
    c.execute('SELECT * FROM accounts WHERE id = ?', (account_id,))
    row = c.fetchone()
    conn.close()
    return dict_from_row(row) if row else None

def add_account(name, account_type, balance=0):
    conn = get_db_connection()
    c = conn.cursor()
    c.execute('INSERT INTO accounts (name, type, balance) VALUES (?, ?, ?)',
              (name, account_type, balance))
    conn.commit()
    account_id = c.lastrowid
    conn.close()
    return account_id

def delete_account(account_id):
    conn = get_db_connection()
    c = conn.cursor()
    c.execute('DELETE FROM accounts WHERE id = ?', (account_id,))
    conn.commit()
    success = c.rowcount > 0
    conn.close()
    return success

def get_transactions():
    conn = get_db_connection()
    c = conn.cursor()
    c.execute('SELECT * FROM transactions ORDER BY date DESC, id DESC')
    rows = c.fetchall()
    conn.close()
    return [dict_from_row(r) for r in rows]

def add_transaction(trans_type, amount, category, account_id, date,
                    description='', recurring=False, period=None, is_transfer=False,
                    generated_for_month=None, source_rule_id=None):
    conn = get_db_connection()
    c = conn.cursor()
    c.execute('''
        INSERT INTO transactions 
        (type, amount, category, account_id, date, description, 
         recurring, period, is_transfer, generated_for_month, source_rule_id)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    ''', (trans_type, amount, category, account_id, date, description,
          1 if recurring else 0, period, 1 if is_transfer else 0,
          generated_for_month, source_rule_id))
    conn.commit()
    trans_id = c.lastrowid
    conn.close()
    return trans_id

def delete_transaction(trans_id):
    conn = get_db_connection()
    c = conn.cursor()
    c.execute('DELETE FROM transactions WHERE id = ?', (trans_id,))
    conn.commit()
    success = c.rowcount > 0
    conn.close()
    return success

def transfer(from_account_id, to_account_id, amount):
    conn = get_db_connection()
    try:
        conn.execute('BEGIN')
        c = conn.cursor()
        
        c.execute('SELECT balance FROM accounts WHERE id = ?', (from_account_id,))
        from_balance = c.fetchone()
        if not from_balance:
            raise Exception('转出账户不存在')
        
        c.execute('SELECT balance FROM accounts WHERE id = ?', (to_account_id,))
        to_balance = c.fetchone()
        if not to_balance:
            raise Exception('转入账户不存在')
        
        if from_balance[0] < amount:
            raise Exception('余额不足')
        
        c.execute('UPDATE accounts SET balance = balance - ? WHERE id = ?',
                  (amount, from_account_id))
        
        c.execute('UPDATE accounts SET balance = balance + ? WHERE id = ?',
                  (amount, to_account_id))
        
        today = datetime.date.today().strftime('%Y-%m-%d')
        c.execute('''
            INSERT INTO transactions 
            (type, amount, category, account_id, date, description, is_transfer)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        ''', ('expense', amount, '转账', from_account_id, today, '转账支出', 1))
        
        c.execute('''
            INSERT INTO transactions 
            (type, amount, category, account_id, date, description, is_transfer)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        ''', ('income', amount, '转账', to_account_id, today, '转账收入', 1))
        
        conn.execute('COMMIT')
        conn.close()
        return True
        
    except Exception as e:
        conn.execute('ROLLBACK')
        conn.close()
        raise e

def get_budgets():
    conn = get_db_connection()
    c = conn.cursor()
    c.execute('SELECT * FROM budgets ORDER BY month DESC, id')
    rows = c.fetchall()
    conn.close()
    return [dict_from_row(r) for r in rows]

def add_budget(category, month, amount):
    conn = get_db_connection()
    c = conn.cursor()
    c.execute('INSERT INTO budgets (category, month, amount) VALUES (?, ?, ?)',
              (category, month, amount))
    conn.commit()
    budget_id = c.lastrowid
    conn.close()
    return budget_id

def delete_budget(budget_id):
    conn = get_db_connection()
    c = conn.cursor()
    c.execute('DELETE FROM budgets WHERE id = ?', (budget_id,))
    conn.commit()
    success = c.rowcount > 0
    conn.close()
    return success

def get_goals():
    conn = get_db_connection()
    c = conn.cursor()
    c.execute('SELECT * FROM goals ORDER BY deadline')
    rows = c.fetchall()
    conn.close()
    return [dict_from_row(r) for r in rows]

def add_goal(name, target_amount, current_amount, deadline):
    conn = get_db_connection()
    c = conn.cursor()
    c.execute('''INSERT INTO goals (name, target_amount, current_amount, deadline) 
                 VALUES (?, ?, ?, ?)''',
              (name, target_amount, current_amount, deadline))
    conn.commit()
    goal_id = c.lastrowid
    conn.close()
    return goal_id

def delete_goal(goal_id):
    conn = get_db_connection()
    c = conn.cursor()
    c.execute('DELETE FROM goals WHERE id = ?', (goal_id,))
    conn.commit()
    success = c.rowcount > 0
    conn.close()
    return success

def get_snapshots():
    conn = get_db_connection()
    c = conn.cursor()
    c.execute('SELECT * FROM net_worth_snapshots ORDER BY date DESC')
    rows = c.fetchall()
    conn.close()
    return [dict_from_row(r) for r in rows]

def take_snapshot():
    conn = get_db_connection()
    c = conn.cursor()
    
    c.execute('SELECT SUM(balance) FROM accounts WHERE type != "credit"')
    assets_result = c.fetchone()
    total_assets = assets_result[0] if assets_result and assets_result[0] else 0
    
    c.execute('SELECT SUM(ABS(balance)) FROM accounts WHERE type = "credit"')
    liabilities_result = c.fetchone()
    total_liabilities = liabilities_result[0] if liabilities_result and liabilities_result[0] else 0
    
    net_worth = total_assets - total_liabilities
    today = datetime.date.today().strftime('%Y-%m-%d')
    
    try:
        c.execute('''
            INSERT OR IGNORE INTO net_worth_snapshots 
            (date, net_worth, total_assets, total_liabilities)
            VALUES (?, ?, ?, ?)
        ''', (today, net_worth, total_assets, total_liabilities))
        conn.commit()
        success = c.rowcount > 0
    except sqlite3.IntegrityError:
        success = False
    
    conn.close()
    return success

def generate_recurring_transactions():
    today = datetime.date.today()
    if today.day != 1:
        return 0
    
    next_month = today.replace(day=28) + datetime.timedelta(days=4)
    next_month = next_month.replace(day=1)
    period_month = next_month.strftime('%Y-%m')
    next_month_str = next_month.strftime('%Y-%m-%d')
    
    conn = get_db_connection()
    c = conn.cursor()
    c.execute('''
        SELECT id, type, amount, category, account_id, period
        FROM transactions 
        WHERE recurring = 1 AND generated_for_month IS NULL
    ''')
    rules = c.fetchall()
    
    count = 0
    for rule in rules:
        rule_id, trans_type, amount, category, account_id, period = rule
        try:
            c.execute('''
                INSERT OR IGNORE INTO transactions 
                (type, amount, category, account_id, date, recurring, period, 
                 generated_for_month, source_rule_id, description)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ''', (trans_type, amount, category, account_id, next_month_str, 1, period,
                  period_month, rule_id, f'周期性自动生成 - {category}'))
            
            if c.rowcount > 0:
                count += 1
        except sqlite3.IntegrityError:
            continue
    
    conn.commit()
    conn.close()
    return count

def get_dashboard_data():
    conn = get_db_connection()
    c = conn.cursor()
    
    c.execute('SELECT SUM(balance) FROM accounts WHERE type != "credit"')
    assets_result = c.fetchone()
    total_assets = assets_result[0] if assets_result and assets_result[0] else 0
    
    c.execute('SELECT SUM(ABS(balance)) FROM accounts WHERE type = "credit"')
    liabilities_result = c.fetchone()
    total_liabilities = liabilities_result[0] if liabilities_result and liabilities_result[0] else 0
    
    today = datetime.date.today()
    month_start = today.replace(day=1).strftime('%Y-%m-%d')
    
    c.execute('''
        SELECT SUM(amount) FROM transactions 
        WHERE type = "income" AND date >= ? AND is_transfer = 0
    ''', (month_start,))
    income_result = c.fetchone()
    month_income = income_result[0] if income_result and income_result[0] else 0
    
    c.execute('''
        SELECT SUM(amount) FROM transactions 
        WHERE type = "expense" AND date >= ? AND is_transfer = 0
    ''', (month_start,))
    expense_result = c.fetchone()
    month_expense = expense_result[0] if expense_result and expense_result[0] else 0
    
    conn.close()
    return {
        'total_assets': total_assets,
        'total_liabilities': total_liabilities,
        'net_worth': total_assets - total_liabilities,
        'month_income': month_income,
        'month_expense': month_expense,
        'month_savings': month_income - month_expense
    }

def calculate_tax(annual_income):
    basic_deduction = 60000
    taxable_income = max(0, annual_income - basic_deduction)
    
    tax_brackets = [
        (36000, 0.03, 0),
        (144000, 0.10, 2520),
        (300000, 0.20, 16920),
        (420000, 0.25, 31920),
        (660000, 0.30, 52920),
        (960000, 0.35, 85920),
        (float('inf'), 0.45, 181920)
    ]
    
    tax = 0
    for bracket in tax_brackets:
        if taxable_income <= bracket[0]:
            tax = taxable_income * bracket[1] - bracket[2]
            break
    
    return max(0, tax)

class FinanceHandler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory='.', **kwargs)

    def send_json_response(self, data, status=200):
        self.send_response(status)
        self.send_header('Content-Type', 'application/json; charset=utf-8')
        self.send_header('Access-Control-Allow-Origin', '*')
        self.send_header('Access-Control-Allow-Methods', 'GET, POST, PUT, DELETE, OPTIONS')
        self.send_header('Access-Control-Allow-Headers', 'Content-Type')
        self.end_headers()
        self.wfile.write(json.dumps(data, ensure_ascii=False).encode('utf-8'))

    def do_OPTIONS(self):
        self.send_response(200)
        self.send_header('Access-Control-Allow-Origin', '*')
        self.send_header('Access-Control-Allow-Methods', 'GET, POST, PUT, DELETE, OPTIONS')
        self.send_header('Access-Control-Allow-Headers', 'Content-Type')
        self.end_headers()

    def do_GET(self):
        path = self.path.split('?')[0]
        
        if path == '/':
            self.path = '/index.html'
            return super().do_GET()
        elif path.startswith('/api/'):
            self.handle_api_get(path)
        else:
            return super().do_GET()

    def handle_api_get(self, path):
        if path == '/api/accounts':
            self.send_json_response(get_accounts())
        elif path == '/api/transactions':
            self.send_json_response(get_transactions())
        elif path == '/api/budgets':
            self.send_json_response(get_budgets())
        elif path == '/api/goals':
            self.send_json_response(get_goals())
        elif path == '/api/net-worth':
            self.send_json_response(get_snapshots())
        elif path == '/api/dashboard':
            self.send_json_response(get_dashboard_data())
        elif path.startswith('/api/tax/'):
            income_cents = int(path.split('/')[-1])
            income_yuan = income_cents / 100
            tax_yuan = calculate_tax(income_yuan)
            tax_cents = int(round(tax_yuan * 100))
            self.send_json_response({
                'tax': tax_cents,
                'net_income': income_cents - tax_cents
            })
        else:
            self.send_json_response({'error': 'Not found'}, 404)

    def do_POST(self):
        if self.path.startswith('/api/'):
            self.handle_api_post()
        else:
            self.send_json_response({'error': 'Not found'}, 404)

    def handle_api_post(self):
        content_length = self.headers['Content-Length']
        if content_length:
            post_data = self.rfile.read(int(content_length))
            data = json.loads(post_data.decode('utf-8')) if post_data else {}
        else:
            data = {}
        
        path = self.path
        
        if path == '/api/accounts':
            account_id = add_account(
                data['name'],
                data['type'],
                data.get('balance', 0)
            )
            account = get_account_by_id(account_id)
            self.send_json_response(account)
        
        elif path == '/api/transactions':
            trans_id = add_transaction(
                data['type'],
                data['amount'],
                data['category'],
                data['account_id'],
                data['date'],
                data.get('description', ''),
                data.get('recurring', False),
                data.get('period')
            )
            conn = get_db_connection()
            c = conn.cursor()
            if data['type'] == 'income':
                c.execute('UPDATE accounts SET balance = balance + ? WHERE id = ?',
                          (data['amount'], data['account_id']))
            elif data['type'] == 'expense':
                c.execute('UPDATE accounts SET balance = balance - ? WHERE id = ?',
                          (data['amount'], data['account_id']))
            conn.commit()
            conn.close()
            
            transactions = get_transactions()
            new_trans = next((t for t in transactions if t['id'] == trans_id), None)
            self.send_json_response(new_trans if new_trans else {'id': trans_id})
        
        elif path == '/api/budgets':
            budget_id = add_budget(
                data['category'],
                data['month'],
                data['amount']
            )
            self.send_json_response({'id': budget_id, **data})
        
        elif path == '/api/goals':
            goal_id = add_goal(
                data['name'],
                data['target_amount'],
                data.get('current_amount', 0),
                data['deadline']
            )
            self.send_json_response({'id': goal_id, **data})
        
        elif path == '/api/transfer':
            try:
                transfer(
                    data['from_account_id'],
                    data['to_account_id'],
                    data['amount']
                )
                self.send_json_response({'success': True})
            except Exception as e:
                self.send_json_response({'error': str(e)}, 400)
        
        elif path == '/api/generate-recurring':
            count = generate_recurring_transactions()
            self.send_json_response({'generated': count})
        
        elif path == '/api/take-snapshot':
            success = take_snapshot()
            self.send_json_response({'success': success})
        
        else:
            self.send_json_response({'error': 'Not found'}, 404)

    def do_DELETE(self):
        if self.path.startswith('/api/'):
            self.handle_api_delete()
        else:
            self.send_json_response({'error': 'Not found'}, 404)

    def handle_api_delete(self):
        path_parts = self.path.split('/')
        resource = path_parts[2]
        resource_id = int(path_parts[3])
        
        success = False
        if resource == 'accounts':
            success = delete_account(resource_id)
        elif resource == 'transactions':
            success = delete_transaction(resource_id)
        elif resource == 'budgets':
            success = delete_budget(resource_id)
        elif resource == 'goals':
            success = delete_goal(resource_id)
        else:
            self.send_json_response({'error': 'Not found'}, 404)
            return
        
        self.send_json_response({'success': success})

def run(server_class=HTTPServer, handler_class=FinanceHandler, port=8081):
    server_address = ('', port)
    httpd = server_class(server_address, handler_class)
    print(f'Starting server on port {port}...')
    print(f'Visit http://localhost:{port}')
    httpd.serve_forever()

if __name__ == '__main__':
    init_db()
    take_snapshot()
    run()
