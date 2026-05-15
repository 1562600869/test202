let accounts = [];
let transactions = [];
let budgets = [];
let goals = [];
let snapshots = [];

document.addEventListener('DOMContentLoaded', () => {
    initTabs();
    loadAllData();
    initForms();
    setDefaultDates();
});

function initTabs() {
    const tabBtns = document.querySelectorAll('.tab-btn');
    const tabContents = document.querySelectorAll('.tab-content');
    
    tabBtns.forEach(btn => {
        btn.addEventListener('click', () => {
            const tabId = btn.dataset.tab;
            
            tabBtns.forEach(b => b.classList.remove('active'));
            tabContents.forEach(c => c.classList.remove('active'));
            
            btn.classList.add('active');
            document.getElementById(tabId).classList.add('active');
            
            if (tabId === 'net-worth') {
                drawNetWorthChart();
            }
        });
    });
}

function setDefaultDates() {
    const today = new Date().toISOString().split('T')[0];
    const month = today.substring(0, 7);
    
    document.getElementById('trans-date').value = today;
    document.getElementById('budget-month').value = month;
    
    const nextYear = new Date();
    nextYear.setFullYear(nextYear.getFullYear() + 1);
    document.getElementById('goal-deadline').value = nextYear.toISOString().split('T')[0];
}

async function loadAllData() {
    await Promise.all([
        loadAccounts(),
        loadTransactions(),
        loadBudgets(),
        loadGoals(),
        loadSnapshots(),
        loadDashboard()
    ]);
}

async function fetchAPI(url, method = 'GET', data = null) {
    const options = {
        method,
        headers: {
            'Content-Type': 'application/json'
        }
    };
    
    if (data) {
        options.body = JSON.stringify(data);
    }
    
    const response = await fetch(url, options);
    return await response.json();
}

async function loadAccounts() {
    accounts = await fetchAPI('/api/accounts');
    renderAccounts();
    updateAccountSelects();
}

async function loadTransactions() {
    transactions = await fetchAPI('/api/transactions');
    renderTransactions();
}

async function loadBudgets() {
    budgets = await fetchAPI('/api/budgets');
    renderBudgets();
}

async function loadGoals() {
    goals = await fetchAPI('/api/goals');
    renderGoals();
}

async function loadSnapshots() {
    snapshots = await fetchAPI('/api/net-worth');
    renderSnapshots();
}

async function loadDashboard() {
    const data = await fetchAPI('/api/dashboard');
    
    document.getElementById('total-assets').textContent = formatCurrency(data.total_assets);
    document.getElementById('total-liabilities').textContent = formatCurrency(data.total_liabilities);
    document.getElementById('net-worth').textContent = formatCurrency(data.net_worth);
    document.getElementById('month-income').textContent = formatCurrency(data.month_income);
    document.getElementById('month-expense').textContent = formatCurrency(data.month_expense);
    document.getElementById('month-savings').textContent = formatCurrency(data.month_savings);
}

function formatCurrency(cents) {
    const yuan = cents / 100;
    return '¥' + yuan.toFixed(2);
}

function renderAccounts() {
    const container = document.getElementById('accounts-list');
    const typeNames = {
        cash: '现金',
        bank: '银行卡',
        credit: '信用卡',
        investment: '投资账户'
    };
    
    container.innerHTML = accounts.map(acc => `
        <div class="account-card ${acc.type}">
            <button class="btn btn-danger delete-btn" onclick="deleteAccount(${acc.id})">×</button>
            <h4>${acc.name}</h4>
            <p class="balance">${formatCurrency(acc.balance)}</p>
            <p class="type">${typeNames[acc.type] || acc.type}</p>
        </div>
    `).join('');
}

function updateAccountSelects() {
    const options = accounts.map(acc => `<option value="${acc.id}">${acc.name}</option>`).join('');
    
    document.getElementById('trans-account').innerHTML = options;
    document.getElementById('transfer-from').innerHTML = options;
    document.getElementById('transfer-to').innerHTML = options;
}

function renderTransactions() {
    const container = document.getElementById('transactions-list');
    const sorted = [...transactions].sort((a, b) => new Date(b.date) - new Date(a.date));
    
    container.innerHTML = sorted.map(t => {
        const account = accounts.find(a => a.id === t.account_id);
        return `
            <div class="transaction-item ${t.type}">
                <div class="info">
                    <div class="category">
                        ${t.category}
                        ${t.recurring ? '<span class="recurring-badge">周期性</span>' : ''}
                    </div>
                    <div class="description">${t.description || ''}</div>
                    <div class="meta">${t.date} · ${account ? account.name : '未知账户'}</div>
                </div>
                <div class="amount">${t.type === 'income' ? '+' : '-'}${formatCurrency(t.amount)}</div>
                <button class="btn btn-danger" onclick="deleteTransaction(${t.id})">×</button>
            </div>
        `;
    }).join('');
}

function renderBudgets() {
    const container = document.getElementById('budgets-list');
    const currentMonth = new Date().toISOString().substring(0, 7);
    
    container.innerHTML = budgets.map(b => {
        const spent = transactions
            .filter(t => t.type === 'expense' && t.category === b.category && t.date.startsWith(b.month))
            .reduce((sum, t) => sum + t.amount, 0);
        
        const percentage = Math.min((spent / b.amount) * 100, 100);
        let barClass = '';
        if (percentage > 100) barClass = 'danger';
        else if (percentage > 80) barClass = 'warning';
        
        return `
            <div class="budget-item">
                <div style="display: flex; justify-content: space-between; align-items: center;">
                    <h4>${b.category} · ${b.month}</h4>
                    <button class="btn btn-danger" onclick="deleteBudget(${b.id})" style="padding: 5px 10px;">×</button>
                </div>
                <div class="budget-progress">
                    <div class="budget-progress-bar ${barClass}" style="width: ${percentage}%"></div>
                </div>
                <div class="budget-stats">
                    <span>已用: ${formatCurrency(spent)}</span>
                    <span>预算: ${formatCurrency(b.amount)}</span>
                    <span>执行率: ${percentage.toFixed(1)}%</span>
                </div>
            </div>
        `;
    }).join('');
}

function renderGoals() {
    const container = document.getElementById('goals-list');
    
    container.innerHTML = goals.map(g => {
        const percentage = Math.min((g.current_amount / g.target_amount) * 100, 100);
        const remaining = g.target_amount - g.current_amount;
        const today = new Date();
        const deadline = new Date(g.deadline);
        const monthsRemaining = Math.max(0, (deadline - today) / (1000 * 60 * 60 * 24 * 30));
        const monthlyNeeded = monthsRemaining > 0 ? remaining / monthsRemaining : remaining;
        
        return `
            <div class="goal-item">
                <div style="display: flex; justify-content: space-between; align-items: center;">
                    <h4>${g.name}</h4>
                    <button class="btn btn-danger" onclick="deleteGoal(${g.id})" style="padding: 5px 10px;">×</button>
                </div>
                <div class="goal-progress">
                    <div class="goal-progress-bar" style="width: ${percentage}%"></div>
                </div>
                <div class="goal-stats">
                    <span>已存: ${formatCurrency(g.current_amount)}</span>
                    <span>目标: ${formatCurrency(g.target_amount)}</span>
                    <span>进度: ${percentage.toFixed(1)}%</span>
                </div>
                <div class="goal-monthly">
                    截止日期: ${g.deadline} · 每月需存: ${formatCurrency(monthlyNeeded)}
                </div>
            </div>
        `;
    }).join('');
}

function renderSnapshots() {
    const container = document.getElementById('snapshots-list');
    const sorted = [...snapshots].sort((a, b) => new Date(b.date) - new Date(a.date));
    
    container.innerHTML = sorted.map(s => `
        <div class="snapshot-item">
            <span class="date">${s.date}</span>
            <div class="values">
                <span>资产: ${formatCurrency(s.total_assets)}</span>
                <span>负债: ${formatCurrency(s.total_liabilities)}</span>
                <span><strong>净资产: ${formatCurrency(s.net_worth)}</strong></span>
            </div>
        </div>
    `).join('');
}

function drawNetWorthChart() {
    const canvas = document.getElementById('net-worth-chart');
    const ctx = canvas.getContext('2d');
    
    const rect = canvas.parentElement.getBoundingClientRect();
    canvas.width = rect.width;
    canvas.height = rect.height;
    
    const padding = 50;
    const width = canvas.width - padding * 2;
    const height = canvas.height - padding * 2;
    
    ctx.clearRect(0, 0, canvas.width, canvas.height);
    
    if (snapshots.length < 2) {
        ctx.fillStyle = '#999';
        ctx.font = '16px Arial';
        ctx.textAlign = 'center';
        ctx.fillText('至少需要2个快照数据才能显示图表', canvas.width / 2, canvas.height / 2);
        return;
    }
    
    const sorted = [...snapshots].sort((a, b) => new Date(a.date) - new Date(b.date));
    
    const values = sorted.map(s => s.net_worth);
    const minVal = Math.min(...values) * 0.9;
    const maxVal = Math.max(...values) * 1.1;
    const range = maxVal - minVal;
    
    ctx.strokeStyle = '#ddd';
    ctx.lineWidth = 1;
    for (let i = 0; i <= 5; i++) {
        const y = padding + (height / 5) * i;
        ctx.beginPath();
        ctx.moveTo(padding, y);
        ctx.lineTo(padding + width, y);
        ctx.stroke();
        
        const val = maxVal - (range / 5) * i;
        ctx.fillStyle = '#666';
        ctx.font = '12px Arial';
        ctx.textAlign = 'right';
        ctx.fillText((val / 100).toFixed(0) + ' 元', padding - 10, y + 4);
    }
    
    const gradient = ctx.createLinearGradient(0, 0, width, 0);
    gradient.addColorStop(0, '#667eea');
    gradient.addColorStop(1, '#764ba2');
    
    ctx.strokeStyle = gradient;
    ctx.lineWidth = 3;
    ctx.beginPath();
    
    sorted.forEach((s, i) => {
        const x = padding + (width / (sorted.length - 1)) * i;
        const y = padding + height - ((s.net_worth - minVal) / range) * height;
        
        if (i === 0) {
            ctx.moveTo(x, y);
        } else {
            ctx.lineTo(x, y);
        }
    });
    ctx.stroke();
    
    ctx.fillStyle = '#667eea';
    sorted.forEach((s, i) => {
        const x = padding + (width / (sorted.length - 1)) * i;
        const y = padding + height - ((s.net_worth - minVal) / range) * height;
        
        ctx.beginPath();
        ctx.arc(x, y, 6, 0, Math.PI * 2);
        ctx.fill();
        
        ctx.fillStyle = '#666';
        ctx.font = '12px Arial';
        ctx.textAlign = 'center';
        ctx.fillText(s.date, x, canvas.height - 20);
        ctx.fillStyle = '#667eea';
    });
}

function initForms() {
    document.getElementById('account-form').addEventListener('submit', async (e) => {
        e.preventDefault();
        
        const data = {
            name: document.getElementById('account-name').value,
            type: document.getElementById('account-type').value,
            balance: Math.round(parseFloat(document.getElementById('account-balance').value) * 100)
        };
        
        await fetchAPI('/api/accounts', 'POST', data);
        closeModal('account-modal');
        loadAllData();
        e.target.reset();
    });
    
    document.getElementById('transaction-form').addEventListener('submit', async (e) => {
        e.preventDefault();
        
        const data = {
            type: document.getElementById('trans-type').value,
            amount: Math.round(parseFloat(document.getElementById('trans-amount').value) * 100),
            category: document.getElementById('trans-category').value,
            account_id: parseInt(document.getElementById('trans-account').value),
            date: document.getElementById('trans-date').value,
            description: document.getElementById('trans-description').value,
            recurring: document.getElementById('trans-recurring').checked,
            period: document.getElementById('trans-period').value
        };
        
        await fetchAPI('/api/transactions', 'POST', data);
        closeModal('transaction-modal');
        loadAllData();
        e.target.reset();
        setDefaultDates();
    });
    
    document.getElementById('transfer-form').addEventListener('submit', async (e) => {
        e.preventDefault();
        
        const data = {
            from_account_id: parseInt(document.getElementById('transfer-from').value),
            to_account_id: parseInt(document.getElementById('transfer-to').value),
            amount: Math.round(parseFloat(document.getElementById('transfer-amount').value) * 100)
        };
        
        await fetchAPI('/api/transfer', 'POST', data);
        closeModal('transfer-modal');
        loadAllData();
        e.target.reset();
    });
    
    document.getElementById('budget-form').addEventListener('submit', async (e) => {
        e.preventDefault();
        
        const data = {
            category: document.getElementById('budget-category').value,
            month: document.getElementById('budget-month').value,
            amount: Math.round(parseFloat(document.getElementById('budget-amount').value) * 100)
        };
        
        await fetchAPI('/api/budgets', 'POST', data);
        closeModal('budget-modal');
        loadAllData();
        e.target.reset();
        setDefaultDates();
    });
    
    document.getElementById('goal-form').addEventListener('submit', async (e) => {
        e.preventDefault();
        
        const data = {
            name: document.getElementById('goal-name').value,
            target_amount: Math.round(parseFloat(document.getElementById('goal-target').value) * 100),
            current_amount: Math.round(parseFloat(document.getElementById('goal-current').value) * 100),
            deadline: document.getElementById('goal-deadline').value
        };
        
        await fetchAPI('/api/goals', 'POST', data);
        closeModal('goal-modal');
        loadAllData();
        e.target.reset();
        setDefaultDates();
    });
    
    document.getElementById('trans-recurring').addEventListener('change', (e) => {
        document.getElementById('recurring-period-group').style.display = e.target.checked ? 'block' : 'none';
    });
}

function showAccountModal() {
    document.getElementById('account-modal').style.display = 'block';
}

function showTransactionModal() {
    document.getElementById('transaction-modal').style.display = 'block';
}

function showTransferModal() {
    document.getElementById('transfer-modal').style.display = 'block';
}

function showBudgetModal() {
    document.getElementById('budget-modal').style.display = 'block';
}

function showGoalModal() {
    document.getElementById('goal-modal').style.display = 'block';
}

function closeModal(modalId) {
    document.getElementById(modalId).style.display = 'none';
}

async function deleteAccount(id) {
    if (confirm('确定要删除这个账户吗？')) {
        await fetchAPI(`/api/accounts/${id}`, 'DELETE');
        loadAllData();
    }
}

async function deleteTransaction(id) {
    if (confirm('确定要删除这条记录吗？')) {
        await fetchAPI(`/api/transactions/${id}`, 'DELETE');
        loadAllData();
    }
}

async function deleteBudget(id) {
    if (confirm('确定要删除这个预算吗？')) {
        await fetchAPI(`/api/budgets/${id}`, 'DELETE');
        loadAllData();
    }
}

async function deleteGoal(id) {
    if (confirm('确定要删除这个目标吗？')) {
        await fetchAPI(`/api/goals/${id}`, 'DELETE');
        loadAllData();
    }
}

async function takeSnapshot() {
    await fetchAPI('/api/take-snapshot', 'POST');
    loadAllData();
    drawNetWorthChart();
}

async function calculateTax() {
    const income = parseFloat(document.getElementById('annual-income').value);
    if (isNaN(income) || income <= 0) {
        alert('请输入有效的年收入');
        return;
    }
    
    const result = await fetchAPI(`/api/tax/${Math.round(income * 100)}`);
    
    document.getElementById('tax-result').innerHTML = `
        <p>年收入: <strong>${formatCurrency(result.net_income + result.tax)}</strong></p>
        <p>应缴个税: <strong style="color: #e74c3c;">${formatCurrency(result.tax)}</strong></p>
        <p>税后收入: <strong style="color: #27ae60;">${formatCurrency(result.net_income)}</strong></p>
    `;
}

window.onclick = (e) => {
    if (e.target.classList.contains('modal')) {
        e.target.style.display = 'none';
    }
};
