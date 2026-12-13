const modal = document.querySelector('#authModal');
const content = document.querySelector('#authContent');
const navActions = document.querySelector('#navActions');

function getUsers() { return JSON.parse(localStorage.getItem('legalLensUsers') || '[]'); }
function saveUsers(users) { localStorage.setItem('legalLensUsers', JSON.stringify(users)); }
function currentUser() { return JSON.parse(localStorage.getItem('legalLensSession') || 'null'); }
function setSession(user) { localStorage.setItem('legalLensSession', JSON.stringify({ name: user.name, email: user.email })); }
function escapeHtml(value) { const node = document.createElement('div'); node.textContent = value; return node.innerHTML; }

function renderNav() {
  const user = currentUser();
  document.body.classList.toggle('authenticated', Boolean(user));
  navActions.innerHTML = user
    ? `<button class="text-btn" id="profileButton">Hi, ${escapeHtml(user.name.split(' ')[0])}</button><button class="button small" id="signOut">Sign out</button>`
    : `<button class="text-btn" data-auth="signin">Log in</button><button class="button small" data-auth="signup">Get started <b>→</b></button>`;
  document.querySelector('#signOut')?.addEventListener('click', () => { localStorage.removeItem('legalLensSession'); renderNav(); startGate(); });
  document.querySelector('#profileButton')?.addEventListener('click', openProfile);
  navActions.querySelectorAll('[data-auth]').forEach(button => button.addEventListener('click', () => openAuth(button.dataset.auth)));
}

function openAuth(mode) { modal.classList.remove('gate'); modal.classList.add('open'); modal.setAttribute('aria-hidden', 'false'); renderAuth(mode); }
function startGate() { modal.classList.add('gate', 'open'); modal.setAttribute('aria-hidden', 'false'); renderAuth('signin'); }
function closeAuth() { if (!currentUser()) return; modal.classList.remove('open', 'gate'); modal.setAttribute('aria-hidden', 'true'); }

function renderAuth(mode, note = '') {
  if (currentUser()) {
    const user = currentUser();
    content.innerHTML = `<div class="dashboard"><div class="welcome-icon">✦</div><h2>You're all set.</h2><p>Welcome back, ${escapeHtml(user.name)}. Your legal journey is private and ready when you are.</p><button class="button" id="goHome">Explore LegalLens <b>→</b></button></div>`;
    document.querySelector('#goHome').onclick = closeAuth; return;
  }
  const signup = mode === 'signup';
  content.innerHTML = `<h2>${signup ? 'Start with clarity.' : 'Welcome back.'}</h2><p class="sub">${signup ? 'Create your free LegalLens account in a moment.' : 'Sign in to continue your legal journey.'}</p>${note ? `<div class="message">${note}</div>` : ''}<form id="authForm"><label>Email address<input required type="email" name="email" autocomplete="email" placeholder="you@example.com"></label>${signup ? '<label>Full name<input required name="name" autocomplete="name" placeholder="Your name"></label>' : ''}<label>Password<input required minlength="6" type="password" name="password" autocomplete="current-password" placeholder="At least 6 characters"></label><button class="button" type="submit">${signup ? 'Create free account' : 'Sign in'} <b>→</b></button></form><p class="switch">${signup ? 'Already have an account?' : 'New to LegalLens?'} <button id="switchAuth">${signup ? 'Log in' : 'Create an account'}</button></p>`;
  document.querySelector('#switchAuth').onclick = () => renderAuth(signup ? 'signin' : 'signup');
  document.querySelector('#authForm').onsubmit = event => {
    event.preventDefault(); const data = Object.fromEntries(new FormData(event.target)); let users = getUsers();
    if (signup) { if (users.some(user => user.email.toLowerCase() === data.email.toLowerCase())) return renderAuth('signin', 'An account already exists for this email. Please sign in.'); const user = { name: data.name.trim(), email: data.email.trim(), password: data.password, createdAt: new Date().toISOString(), documents: [] }; users.push(user); saveUsers(users); setSession(user); renderNav(); closeAuth(); }
    else { const user = users.find(item => item.email.toLowerCase() === data.email.toLowerCase() && item.password === data.password); if (!user) return renderAuth('signin', 'That email or password does not match an account.'); setSession(user); renderNav(); closeAuth(); }
  };
}

document.querySelectorAll('[data-auth]').forEach(button => button.addEventListener('click', () => openAuth(button.dataset.auth)));
document.querySelector('#closeModal').addEventListener('click', closeAuth);
modal.addEventListener('click', event => { if (event.target === modal) closeAuth(); });
document.addEventListener('keydown', event => { if (event.key === 'Escape') closeAuth(); });
function openProfile() {
  const user = currentUser();
  if (!user) return openAuth('signin');
  const record = getUsers().find(item => item.email === user.email) || user;
  const initial = escapeHtml(record.name.slice(0, 1).toUpperCase());
  const joined = record.createdAt ? new Date(record.createdAt).toLocaleDateString('en-IN', { month: 'long', year: 'numeric' }) : 'Today';
  document.querySelector('#profileContent').innerHTML = `<div class="profile-head"><div><div class="section-tag">ACCOUNT & PRIVACY</div><h1>My legal space.</h1><p>Your profile and documents are visible only to you.</p></div></div><div class="profile-grid"><aside class="profile-card"><div class="profile-avatar">${initial}</div><h2>${escapeHtml(record.name)}</h2><p>${escapeHtml(record.email)}</p><div class="profile-meta"><b>MEMBER SINCE</b>${joined}<br><b>ACCOUNT STATUS</b>Active & protected</div><button class="text-btn" id="profileSignOut">Sign out of account</button></aside><section class="history-card"><h2>Document history</h2><p>Documents you upload and analyse will appear here.</p><div class="empty-history"><span>⌁</span><h3>No documents yet.</h3><p>Your private document history will start here once the Upload & Validation module is released.</p></div><div class="protected-note">● PROTECTED AREA — Sign-in required</div></section></div>`;
  document.querySelector('#profilePage').classList.add('open'); document.querySelector('#profilePage').setAttribute('aria-hidden', 'false');
  document.querySelector('#profileSignOut').onclick = () => { localStorage.removeItem('legalLensSession'); closeProfile(); renderNav(); startGate(); };
}
function closeProfile() { document.querySelector('#profilePage').classList.remove('open'); document.querySelector('#profilePage').setAttribute('aria-hidden', 'true'); }
document.querySelector('#closeProfile').addEventListener('click', closeProfile);
renderNav();
if (!currentUser()) startGate();
