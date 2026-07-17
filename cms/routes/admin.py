"""
Admin panel API routes — login + single-page admin dashboard.
"""
from collections import defaultdict
from typing import Optional
import time

from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse

from pydantic import BaseModel

from ..database import verify_admin
from ..auth import _generate_token, _verify_token, require_admin
from ..config import SECRET_KEY as _CONFIG_SECRET_KEY

router = APIRouter(tags=["admin"])

# Rate limiting
_login_attempts = defaultdict(list)
MAX_LOGIN_ATTEMPTS = 5
LOGIN_WINDOW_SECONDS = 300  # 5 minutes


class LoginRequest(BaseModel):
    username: str
    password: str


def _check_rate_limit(username: str) -> bool:
    """Check if login attempts exceed limit"""
    now = time.time()
    attempts = _login_attempts[username]
    # Clear old attempts
    _login_attempts[username] = [t for t in attempts if now - t < LOGIN_WINDOW_SECONDS]
    return len(_login_attempts[username]) < MAX_LOGIN_ATTEMPTS


def _record_login_attempt(username: str):
    """Record a login attempt"""
    _login_attempts[username].append(time.time())


@router.post("/api/admin/login")
def admin_login(body: LoginRequest):
    if not _check_rate_limit(body.username):
        return {"success": False, "data": None, "message": "登录尝试过多，请5分钟后再试"}

    if verify_admin(body.username, body.password):
        token = _generate_token(body.username)
        _login_attempts[body.username] = []  # Clear on success
        response = {"success": True, "data": {"token": token}, "message": "ok"}
        return response
    else:
        _record_login_attempt(body.username)
        return {"success": False, "data": None, "message": "用户名或密码错误"}


@router.get("/admin", response_class=HTMLResponse)
def admin_panel(request: Request):
    token = request.cookies.get("admin_token", "")
    username = _verify_token(token)
    if not username:
        return admin_login_page()
    return HTMLResponse(ADMIN_HTML)


@router.get("/admin/login.html", response_class=HTMLResponse)
def admin_login_page():
    """登录页面（加载时隐藏dashboard，显示登录框）"""
    login_html = ADMIN_HTML.replace(
        'if (TOKEN) document.getElementById(\'loginBox\').style.display = \'none\';',
        '// show login by default',
    ).replace(
        'else document.getElementById(\'dashboard\').style.display = \'none\';',
        'document.getElementById(\'dashboard\').style.display = \'none\';',
    )
    return HTMLResponse(login_html)


ADMIN_HTML = r"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>AI SubHunter 授权管理</title>
<style>
* { margin: 0; padding: 0; box-sizing: border-box; }
body {
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
    background: #1a1a2e; color: #e0e0e0; min-height: 100vh;
}
.container { max-width: 1200px; margin: 0 auto; padding: 24px; }
/* Header */
.header {
    display: flex; align-items: center; justify-content: space-between;
    padding: 16px 0; border-bottom: 1px solid #2a2a4a; margin-bottom: 24px;
}
.header h1 { font-size: 22px; font-weight: 600; color: #64b5f6; }
.header span { color: #888; font-size: 13px; }
/* Login */
.login-box {
    max-width: 360px; margin: 120px auto; background: #16213e;
    border-radius: 12px; padding: 32px; border: 1px solid #2a2a4a;
}
.login-box h2 { margin-bottom: 20px; font-size: 18px; text-align: center; }
.login-box input {
    width: 100%; padding: 10px 14px; margin-bottom: 12px;
    background: #1a1a2e; border: 1px solid #2a2a4a; border-radius: 6px;
    color: #e0e0e0; font-size: 14px; outline: none;
}
.login-box input:focus { border-color: #64b5f6; }
.login-box button {
    width: 100%; padding: 10px; background: #64b5f6; color: #1a1a2e;
    border: none; border-radius: 6px; font-size: 14px; font-weight: 600;
    cursor: pointer; margin-top: 4px;
}
.login-box button:hover { background: #90caf9; }
.login-error { color: #ef5350; font-size: 13px; text-align: center; margin-top: 8px; display: none; }
/* App */
.app { display: none; }
/* Controls */
.controls {
    display: flex; gap: 12px; flex-wrap: wrap; align-items: center;
    margin-bottom: 20px; background: #16213e; padding: 16px;
    border-radius: 10px; border: 1px solid #2a2a4a;
}
.controls label { font-size: 13px; color: #aaa; }
.controls input, .controls select {
    padding: 8px 12px; background: #1a1a2e; border: 1px solid #2a2a4a;
    border-radius: 6px; color: #e0e0e0; font-size: 13px; outline: none;
}
.controls input:focus, .controls select:focus { border-color: #64b5f6; }
.controls button {
    padding: 8px 18px; background: #64b5f6; color: #1a1a2e;
    border: none; border-radius: 6px; font-size: 13px; font-weight: 600;
    cursor: pointer;
}
.controls button:hover { background: #90caf9; }
.controls button.danger { background: #ef5350; }
.controls button.danger:hover { background: #e57373; }
.controls .form-group { display: flex; align-items: center; gap: 6px; }
/* Table */
table { width: 100%; border-collapse: collapse; background: #16213e; border-radius: 10px; overflow: hidden; border: 1px solid #2a2a4a; }
th { background: #0f3460; padding: 12px 14px; text-align: left; font-size: 12px; text-transform: uppercase; letter-spacing: .5px; color: #64b5f6; font-weight: 600; }
td { padding: 10px 14px; border-top: 1px solid #2a2a4a; font-size: 13px; }
tr:hover td { background: #1a1a3a; }
.status-badge {
    display: inline-block; padding: 2px 10px; border-radius: 10px;
    font-size: 11px; font-weight: 600;
}
.status-active { background: #1b5e20; color: #a5d6a7; }
.status-used { background: #1a237e; color: #9fa8da; }
.status-revoked { background: #b71c1c; color: #ef9a9a; }
.key-cell { font-family: "SFMono-Regular", Consolas, monospace; font-size: 13px; letter-spacing: .5px; color: #e0e0e0; }
.empty-msg { text-align: center; padding: 40px; color: #666; font-size: 14px; }
.toast {
    position: fixed; bottom: 24px; right: 24px; padding: 12px 24px;
    border-radius: 8px; color: #fff; font-size: 13px; z-index: 999;
    opacity: 0; transition: opacity .3s; pointer-events: none;
}
.toast.show { opacity: 1; }
.toast.success { background: #2e7d32; }
.toast.error { background: #c62828; }
/* Stat tiles */
.stats {
    display: grid; grid-template-columns: repeat(auto-fit, minmax(140px, 1fr));
    gap: 12px; margin-bottom: 20px;
}
.stat-card {
    background: #16213e; border: 1px solid #2a2a4a; border-radius: 8px; padding: 16px; text-align: center;
}
.stat-card .num { font-size: 28px; font-weight: 700; color: #64b5f6; }
.stat-card .lbl { font-size: 12px; color: #888; margin-top: 4px; }
</style>
</head>
<body>
<div class="container" id="app">
    <!-- Login -->
    <div class="login-box" id="loginBox">
        <h2>管理员登录</h2>
        <input type="text" id="loginUser" placeholder="用户名" autocomplete="off">
        <input type="password" id="loginPass" placeholder="密码">
        <button onclick="doLogin()">登录</button>
        <div class="login-error" id="loginError"></div>
    </div>

    <!-- Dashboard -->
    <div class="app" id="dashboard">
        <div class="header">
            <h1>AI SubHunter 授权管理</h1>
            <span><span id="statusAll"></span></span>
        </div>

        <div class="stats" id="stats"></div>

        <!-- Generate / Filter controls -->
        <div class="controls">
            <div class="form-group">
                <label>生成数量</label>
                <input type="number" id="genCount" value="1" min="1" max="100" style="width:64px;">
            </div>
            <div class="form-group">
                <label>备注</label>
                <input type="text" id="genNotes" placeholder="备注" style="width:140px;">
            </div>
            <div class="form-group">
                <label>有效期(天)</label>
                <input type="number" id="genExpires" placeholder="留空=永久" min="1" style="width:100px;">
            </div>
            <button onclick="generateKeys()">生成密钥</button>

            <div style="flex:1;"></div>

            <div class="form-group">
                <label>筛选</label>
                <select id="filterStatus" onchange="loadLicenses()">
                    <option value="all">全部</option>
                    <option value="active">未激活</option>
                    <option value="used">已激活</option>
                    <option value="revoked">已吊销</option>
                </select>
            </div>
            <button onclick="loadLicenses()">刷新</button>
        </div>

        <!-- Table -->
        <table>
            <thead>
                <tr>
                    <th>授权码</th>
                    <th>状态</th>
                    <th>绑定机器</th>
                    <th>激活时间</th>
                    <th>过期时间</th>
                    <th>备注</th>
                    <th>创建时间</th>
                    <th>操作</th>
                </tr>
            </thead>
            <tbody id="licenseTable"></tbody>
        </table>
    </div>
</div>

<div class="toast" id="toast"></div>

<script>
// ---------- Token ----------
let TOKEN = new URLSearchParams(window.location.search).get('token');

// On load, if token present show dashboard immediately
if (TOKEN) document.getElementById('loginBox').style.display = 'none';
else document.getElementById('dashboard').style.display = 'none';

async function api(method, path, body) {
    const opts = {
        method,
        headers: {'Content-Type': 'application/json'},
    };
    if (body) opts.body = JSON.stringify(body);
    const res = await fetch(path, opts);
    return res.json();
}

function toast(msg, type='success') {
    const el = document.getElementById('toast');
    el.textContent = msg;
    el.className = 'toast ' + type + ' show';
    setTimeout(() => el.classList.remove('show'), 2500);
}

// ---------- Login ----------
async function doLogin() {
    const username = document.getElementById('loginUser').value;
    const password = document.getElementById('loginPass').value;
    const errEl = document.getElementById('loginError');
    errEl.style.display = 'none';
    const res = await api('POST', '/api/admin/login', {username, password});
    if (res.success) {
        TOKEN = res.data.token;
        document.getElementById('loginBox').style.display = 'none';
        document.getElementById('dashboard').style.display = 'block';
        loadLicenses();
    } else {
        errEl.textContent = res.message;
        errEl.style.display = 'block';
    }
}

// ---------- Load ----------
async function loadLicenses() {
    const status = document.getElementById('filterStatus').value;
    const res = await api('GET', '/api/licenses/list?status=' + status);
    if (!res.success) return;
    const lic = res.data.licenses;
    renderStats(lic);
    renderTable(lic);
}

function renderStats(licenses) {
    const all = ['active','used','revoked'];
    const counts = {};
    all.forEach(s => counts[s] = 0);
    licenses.forEach(l => { if (counts[l.status] !== undefined) counts[l.status]++; });
    const total = licenses.length;
    document.getElementById('statusAll').textContent = '共 ' + total + ' 条';

    const html = `
        <div class="stat-card"><div class="num">${counts.active}</div><div class="lbl">未激活</div></div>
        <div class="stat-card"><div class="num">${counts.used}</div><div class="lbl">已激活</div></div>
        <div class="stat-card"><div class="num">${counts.revoked}</div><div class="lbl">已吊销</div></div>
        <div class="stat-card"><div class="num">${total}</div><div class="lbl">总计</div></div>
    `;
    document.getElementById('stats').innerHTML = html;
}

function renderTable(licenses) {
    const tbody = document.getElementById('licenseTable');
    if (!licenses.length) {
        tbody.innerHTML = '<tr><td colspan="8" class="empty-msg">暂无数据</td></tr>';
        return;
    }
    tbody.innerHTML = licenses.map(l => {
        const statusClass = 'status-' + l.status;
        const statusLabel = {active:'未激活', used:'已激活', revoked:'已吊销'}[l.status] || l.status;
        return `<tr>
            <td class="key-cell">${esc(l.license_key)}</td>
            <td><span class="status-badge ${statusClass}">${statusLabel}</span></td>
            <td style="font-size:12px;color:#aaa;max-width:160px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;">${esc(l.activated_machine || '-')}</td>
            <td>${esc(l.activated_at || '-')}</td>
            <td>${esc(l.expires_at || '永久')}</td>
            <td>${esc(l.notes || '-')}</td>
            <td>${esc(l.created_at || '-')}</td>
            <td>${l.status === 'active' ? `<button class="danger" style="padding:4px 12px;font-size:12px;" data-key="${esc(l.license_key)}" onclick="revokeKey(this.dataset.key)">吊销</button>` : '-'}</td>
        </tr>`;
    }).join('');
}

function esc(s) {
    const d = document.createElement('div');
    d.textContent = s;
    return d.innerHTML;
}

// ---------- Generate ----------
async function generateKeys() {
    const count = parseInt(document.getElementById('genCount').value) || 1;
    const notes = document.getElementById('genNotes').value;
    const expiresStr = document.getElementById('genExpires').value;
    const expires_in_days = expiresStr ? parseInt(expiresStr) : null;

    const res = await api('POST', '/api/licenses/generate', {
        count, notes, expires_in_days
    });
    if (res.success) {
        toast('成功生成 ' + res.data.licenses.length + ' 个密钥');
        loadLicenses();
    } else {
        toast(res.message, 'error');
    }
}

// ---------- Revoke ----------
async function revokeKey(key) {
    if (!confirm('确定要吊销密钥 ' + key + ' 吗？')) return;
    const res = await api('POST', '/api/licenses/revoke', {license_key: key});
    if (res.success) {
        toast('密钥已吊销');
        loadLicenses();
    } else {
        toast(res.message, 'error');
    }
}

</script>
</body>
</html>
"""
