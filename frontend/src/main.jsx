import { useEffect, useState, useRef } from 'react';
import { createRoot } from 'react-dom/client';
import { auth, documents } from './api';
import './styles.css';

// --- Authentication Screen ---
function Auth({ onAuthenticated }) {
  const [mode, setMode] = useState('login');
  const [form, setForm] = useState({ name: '', email: '', password: '' });
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(false);

  async function submit(event) {
    event.preventDefault();
    setLoading(true);
    setError('');
    try {
      const result = mode === 'login'
        ? await auth.login({ email: form.email, password: form.password })
        : await auth.register(form);
      onAuthenticated(result.user);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  return (
    <main className="auth-page">
      <section className="auth-card">
        <div className="brand"><span>LL</span> LegalLens AI</div>
        <p className="eyebrow">INDIA-FIRST LEGAL INTELLIGENCE</p>
        <h1>{mode === 'login' ? 'Welcome back.' : 'Start with clarity.'}</h1>
        <p className="sub">
          {mode === 'login'
            ? 'Sign in to access your private legal workspace.'
            : 'Create your secure account to understand court paperwork without jargon.'}
        </p>
        {error && <div className="error-banner">{error}</div>}
        <form onSubmit={submit}>
          {mode === 'register' && (
            <label>
              Full name
              <input
                required
                minLength={2}
                placeholder="e.g. Sarvesh Avghade"
                value={form.name}
                onChange={e => setForm({ ...form, name: e.target.value })}
              />
            </label>
          )}
          <label>
            Email address
            <input
              required
              type="email"
              placeholder="you@example.com"
              value={form.email}
              onChange={e => setForm({ ...form, email: e.target.value })}
            />
          </label>
          <label>
            Password
            <input
              required
              type="password"
              minLength={8}
              placeholder="Minimum 8 characters"
              value={form.password}
              onChange={e => setForm({ ...form, password: e.target.value })}
            />
          </label>
          <button className="primary-btn" disabled={loading}>
            {loading ? 'Please wait…' : mode === 'login' ? 'Sign in →' : 'Create account →'}
          </button>
        </form>
        <p className="switch">
          {mode === 'login' ? 'New to LegalLens?' : 'Already have an account?'}
          <button
            type="button"
            className="link-btn"
            onClick={() => {
              setMode(mode === 'login' ? 'register' : 'login');
              setError('');
            }}
          >
            {mode === 'login' ? 'Create an account' : 'Log in'}
          </button>
        </p>
      </section>
    </main>
  );
}

// --- Landing Page ---
function Landing({ user, onLogout, onOpenDocuments }) {
  return (
    <main className="landing">
      <header className="landing-nav">
        <div className="brand"><span>LL</span> LegalLens AI</div>
        <nav>
          <a href="#how">How it works</a>
          <a href="#features">Pipeline & AI</a>
          <a href="#rights">Know your rights</a>
        </nav>
        <div className="nav-user">
          <button className="workspace-link" onClick={onOpenDocuments}>
            My Documents & Co-Pilot
          </button>
          <b>Hi, {user.name.split(' ')[0]}</b>
          <button className="ghost-btn" onClick={onLogout}>Sign out</button>
        </div>
      </header>

      <section className="landing-hero">
        <div>
          <p className="eyebrow"><i /> INDIA-FIRST LEGAL INTELLIGENCE</p>
          <h1>Clarity when<br />the law feels <em>complex.</em></h1>
          <p className="hero-copy">
            LegalLens turns dense Indian court judgments, notices, summons, and petitions into
            plain-language guidance, extracting deadlines, risk levels, and answering your questions with verifiable citations.
          </p>
          <div className="hero-actions">
            <button className="primary-btn" onClick={onOpenDocuments}>
              Upload Court Document <b>→</b>
            </button>
            <a href="#how" className="text-link">See how it works <span>▶</span></a>
          </div>
          <div className="trusted">
            <div className="faces"><i>S</i><i>M</i><i>S</i><i>S</i></div>
            <p>
              <b>Engineered for Indian Judicial Literacy</b><br />
              Secure, grounded in source documents, and jargon-free.
            </p>
          </div>
        </div>

        <div className="hero-brief">
          <div className="brief-orbit one" />
          <div className="brief-orbit two" />
          <article>
            <div className="brief-top">
              <span>LL</span> YOUR LEGAL BRIEF <b>•••</b>
            </div>
            <p className="brief-label">HIGH COURT JUDGMENT EXPLAINER</p>
            <h2>What does this ruling mean for me?</h2>
            <div className="brief-answer">
              <b>✓</b>
              <p>
                <strong>Bail granted with standard sureties.</strong><br />
                The High Court allowed Criminal Appeal No. 452. Required action: Furnish bond before the trial magistrate by next hearing.
              </p>
            </div>
            <div className="risk-tag low">Low Risk · Bail Allowed</div>
            <small>Grounded RAG · Document Reference Verified</small>
          </article>
        </div>
      </section>

      <section className="brand-strip">
        <span>BUILT FOR CITIZENS & LEGAL LEARNERS</span>
        <b>COURT NOTICES</b>
        <b>SUMMONS</b>
        <b>JUDGMENTS</b>
        <b>BAIL ORDERS</b>
        <b>WRIT PETITIONS</b>
      </section>

      <section className="belief" id="how">
        <p className="eyebrow">01 — OUR BELIEF</p>
        <h2>You shouldn't need a<br /><em>law degree</em> to understand<br />your rights.</h2>
        <div>
          <p>
            Indian judicial opinions are notoriously lengthy and technical. LegalLens uses an 8-stage
            hybrid pipeline (PyMuPDF, Tesseract OCR, NLP entity recognition, ChromaDB vector retrieval, and LLMs)
            to demystify court filings while guarding against AI hallucinations.
          </p>
          <button className="text-action" onClick={onOpenDocuments}>
            Open my document space →
          </button>
        </div>
      </section>

      <section className="feature-section" id="features">
        <p className="eyebrow">02 — THE 8-STAGE ARCHITECTURE</p>
        <div className="feature-heading">
          <h2>Your legal co-pilot,<br /><em>grounded in facts.</em></h2>
          <p>From instant file validation to conversational Q&A with clause citations.</p>
        </div>
        <div className="feature-cards">
          <article>
            <span>01</span>
            <div className="feature-icon">🛡️</div>
            <h3>File & Court Validation</h3>
            <p>Strict PDF/DOCX magic bytes verification and rule-based court classifier to reject non-legal documents.</p>
          </article>
          <article>
            <span>02</span>
            <div className="feature-icon">🔍</div>
            <h3>Metadata & NER</h3>
            <p>Automatically isolates court names, case numbers, petitioner/respondent names, presiding judges, and acts.</p>
          </article>
          <article>
            <span>03</span>
            <div className="feature-icon">⚠️</div>
            <h3>Risk & Deadline Scoring</h3>
            <p>Detects non-bailable warrants, urgent 7-day timelines, and ex-parte risks with color-coded visual indicators.</p>
          </article>
          <article>
            <span>04</span>
            <div className="feature-icon">💬</div>
            <h3>Contextual RAG Chat</h3>
            <p>Semantic vector search powered by ChromaDB enables grounded, conversational Q&A citing exact source chunks.</p>
          </article>
        </div>
      </section>

      <section className="rights" id="rights">
        <div>
          <p className="eyebrow">03 — MADE FOR REAL LIFE</p>
          <h2>Real legal questions.<br /><em>Actionable answers.</em></h2>
          <p>Whether it involves cheque dishonour (Sec 138 NI Act), property dispute, employment notice, or criminal bail.</p>
          <button className="primary-btn" onClick={onOpenDocuments}>
            Analyze a Document Now <b>→</b>
          </button>
        </div>
        <div className="topics">
          <a>Cheque Bounce & NI Act <span>→</span></a>
          <a>Anticipatory & Regular Bail <span>→</span></a>
          <a>Consumer Protection <span>→</span></a>
          <a>Property & Civil Suits <span>→</span></a>
          <a>Writ Petitions & High Courts <span>→</span></a>
        </div>
      </section>

      <footer className="landing-footer">
        <div className="brand"><span>LL</span> LegalLens AI</div>
        <p>Assistive legal intelligence for Indian court documents.</p>
        <small>© 2026 LegalLens AI. Built with care for BE Project 2026-27.</small>
      </footer>
    </main>
  );
}

// --- Interactive Document Detail & RAG Chat Modal ---
function DocumentViewer({ documentId, onClose, onRefreshList }) {
  const [doc, setDoc] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [activeTab, setActiveTab] = useState('summary'); // 'summary', 'clauses', 'actions'
  
  // Chat state
  const [messages, setMessages] = useState([]);
  const [question, setQuestion] = useState('');
  const [asking, setAsking] = useState(false);
  const chatBottomRef = useRef(null);

  useEffect(() => {
    async function load() {
      try {
        setLoading(true);
        const [docData, chatData] = await Promise.all([
          documents.get(documentId),
          documents.getChatHistory(documentId),
        ]);
        setDoc(docData);
        setMessages(chatData || []);
      } catch (err) {
        setError(err.message);
      } finally {
        setLoading(false);
      }
    }
    load();
  }, [documentId]);

  useEffect(() => {
    chatBottomRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages, asking]);

  async function handleAsk(qText) {
    const prompt = qText || question;
    if (!prompt.trim() || asking) return;
    
    const userMsg = { id: Date.now(), query_text: prompt, answer: null, created_at: new Date().toISOString() };
    setMessages(prev => [...prev, userMsg]);
    setQuestion('');
    setAsking(true);

    try {
      const response = await documents.askQuestion(documentId, prompt);
      setMessages(prev => prev.map(m => m.id === userMsg.id ? {
        ...m,
        answer: response.answer,
        sources: response.sources,
        engine: response.engine,
      } : m));
    } catch (err) {
      setMessages(prev => prev.map(m => m.id === userMsg.id ? { ...m, answer: `Error: ${err.message}` } : m));
    } finally {
      setAsking(false);
    }
  }

  function downloadJson() {
    if (!doc) return;
    const exportData = {
      title: "LegalLens AI - Executive Legal Brief",
      generated_at: new Date().toISOString(),
      model: "KanoonGPT-v1 (Indian Case Law Model)",
      classification: {
        document_type: doc.document_type,
        confidence: doc.classification_confidence,
        low_confidence: doc.low_confidence,
      },
      case_metadata: {
        court: doc.court_name,
        case_number: doc.case_number,
        cnr_number: doc.cnr_number,
        disposition: doc.disposition,
        parties: doc.parties,
        advocates: doc.advocates,
        judge: doc.judge_details,
        dates: doc.dates,
        statutory_provisions: doc.statutory_provisions,
      },
      legal_risk_evaluation: {
        risk_level: doc.risk_level,
        risk_score: doc.risk_score,
        risk_factors: doc.risk_factors,
      },
      deadlines: doc.identified_deadlines,
      required_actions: doc.required_actions,
      executive_summary: doc.summary,
      clause_breakdown: doc.clause_breakdown,
    };
    const blob = new Blob([JSON.stringify(exportData, null, 2)], { type: 'application/json' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `${doc.filename.replace(/\.[^/.]+$/, '')}_LegalLens_Brief.json`;
    a.click();
    URL.revokeObjectURL(url);
  }

  function printBrief() {
    window.print();
  }

  async function handleDelete() {
    if (!window.confirm(`Are you sure you want to delete '${doc.filename}'? This cannot be undone.`)) return;
    try {
      await documents.delete(documentId);
      onRefreshList();
      onClose();
    } catch (err) {
      alert(`Could not delete document: ${err.message}`);
    }
  }

  if (loading) {
    return (
      <div className="modal-overlay">
        <div className="viewer-card loading-state">
          <div className="spinner" />
          <h3>Loading KanoonGPT AI analysis…</h3>
          <p>Analyzing case law precedents, legal entities, risk factors, and vector chunks.</p>
        </div>
      </div>
    );
  }

  if (error || !doc) {
    return (
      <div className="modal-overlay">
        <div className="viewer-card">
          <div className="error-banner">{error || 'Document could not be loaded.'}</div>
          <button className="primary-btn" onClick={onClose}>Close</button>
        </div>
      </div>
    );
  }

  const riskClass = doc.risk_level?.toLowerCase() || 'low';
  const confidencePct = Math.round((doc.classification_confidence || 0.9) * 100);

  return (
    <div className="modal-overlay" onClick={onClose}>
      <div className="viewer-card" onClick={e => e.stopPropagation()}>
        {/* Modal Top Header */}
        <header className="viewer-header">
          <div>
            <div className="badge-row">
              <span className="doc-type-badge">{doc.document_type || 'Court Document'}</span>
              <span className="ai-model-badge">
                KanoonGPT AI · {confidencePct}% Match
              </span>
              {doc.low_confidence && (
                <span className="warning-badge" title="Model confidence is under 60% — verify document type">
                  ⚠️ Verify Category
                </span>
              )}
              {doc.disposition && (
                <span className="disposition-tag">{doc.disposition}</span>
              )}
              <span className={`risk-badge ${riskClass}`}>
                Risk: {doc.risk_level} ({doc.risk_score || 20}/100)
              </span>
              <span className="date-badge">Filed/Recorded: {new Date(doc.created_at).toLocaleDateString('en-IN')}</span>
            </div>
            <h2>{doc.filename}</h2>
            <p className="case-subtitle">
              {doc.court_name ? <strong>{doc.court_name}</strong> : 'Court name not specified'}
              {doc.case_number ? ` · Case No: ${doc.case_number}` : ''}
              {doc.cnr_number ? ` · CNR: ${doc.cnr_number}` : ''}
            </p>
          </div>
          <div className="header-actions">
            <button className="ghost-btn export-btn" onClick={downloadJson} title="Download structured brief as JSON">
              📥 Export JSON
            </button>
            <button className="ghost-btn export-btn" onClick={printBrief} title="Print / Save as PDF">
              🖨️ Print / PDF
            </button>
            <button className="danger-btn" onClick={handleDelete} title="Delete document">Delete</button>
            <button className="close-btn" onClick={onClose} aria-label="Close">✕</button>
          </div>
        </header>

        {/* Risk & Important Actions Alert Banner */}
        <div className={`risk-banner ${riskClass}`}>
          <div className="risk-banner-header">
            <strong>⚠️ Legal Risk & Urgency Analysis: {doc.risk_level} Risk</strong>
            <span>Importance Score: {doc.risk_score || 20} / 100</span>
          </div>
          {doc.risk_factors?.length > 0 && (
            <ul className="risk-factors-list">
              {doc.risk_factors.map((rf, idx) => (
                <li key={idx}>{rf}</li>
              ))}
            </ul>
          )}
          {doc.identified_deadlines?.length > 0 && (
            <div className="deadlines-box">
              <b>Identified Deadlines / Court Dates:</b>
              <div className="deadline-chips">
                {doc.identified_deadlines.map((dl, idx) => (
                  <span className={`deadline-chip ${dl.urgency?.toLowerCase() || 'medium'}`} key={idx}>
                    📅 {dl.date} — {dl.context}
                  </span>
                ))}
              </div>
            </div>
          )}
        </div>

        {/* Metadata Grid (KanoonGPT Schema) */}
        <div className="metadata-grid">
          <div className="meta-box">
            <label>Parties Involved</label>
            {doc.parties?.length ? (
              <p>
                <strong>{doc.parties[0]}</strong> <span className="vs">vs</span> <strong>{doc.parties[1] || 'Opposing Party'}</strong>
              </p>
            ) : (
              <p className="dim">Parties not explicitly stated in preamble.</p>
            )}
          </div>
          <div className="meta-box">
            <label>Presiding Judge / Coram</label>
            <p>{doc.judge_details || 'Not indicated in header'}</p>
          </div>
          <div className="meta-box">
            <label>Appearing Advocates / Counsel</label>
            {doc.advocates && (doc.advocates.petitioner || doc.advocates.respondent) ? (
              <p className="adv-text">
                {doc.advocates.petitioner && <span><b>Petitioner:</b> {doc.advocates.petitioner} </span>}
                {doc.advocates.respondent && <span><b>Respondent:</b> {doc.advocates.respondent}</span>}
              </p>
            ) : (
              <p className="dim">Counsel not identified in cause title.</p>
            )}
          </div>
          <div className="meta-box">
            <label>Statutory Acts & Sections Cited</label>
            <div className="provisions-list">
              {doc.statutory_provisions?.length ? (
                doc.statutory_provisions.map((sec, idx) => (
                  <span className="provision-tag" key={idx}>{sec}</span>
                ))
              ) : (
                <span className="dim">No specific sections cited</span>
              )}
            </div>
          </div>
          {doc.cnr_number && (
            <div className="meta-box">
              <label>eCourts CNR Number</label>
              <p className="cnr-code">{doc.cnr_number}</p>
            </div>
          )}
          {doc.disposition && (
            <div className="meta-box">
              <label>Case Disposition / Outcome</label>
              <p><strong>{doc.disposition}</strong></p>
            </div>
          )}
        </div>

        {/* Main Content Layout: Left Tabs (Summary / Clauses / Actions) + Right Chat Panel */}
        <div className="viewer-split">
          {/* Left Column: Document Analysis */}
          <div className="viewer-left">
            <div className="tab-nav">
              <button
                className={activeTab === 'summary' ? 'active' : ''}
                onClick={() => setActiveTab('summary')}
              >
                Executive Summary
              </button>
              <button
                className={activeTab === 'clauses' ? 'active' : ''}
                onClick={() => setActiveTab('clauses')}
              >
                Clause Breakdown ({doc.clause_breakdown?.length || 0})
              </button>
              <button
                className={activeTab === 'actions' ? 'active' : ''}
                onClick={() => setActiveTab('actions')}
              >
                Required Actions ({doc.required_actions?.length || 0})
              </button>
            </div>

            <div className="tab-content">
              {activeTab === 'summary' && (
                <section className="summary-tab">
                  <h3>Plain-Language Brief</h3>
                  <div className="summary-text">
                    {doc.summary || 'Summary could not be generated.'}
                  </div>
                  <div className="disclaimer-note">
                    ℹ️ <strong>Assistive Note:</strong> This summary is generated for legal literacy and does not constitute formal legal counsel.
                  </div>
                </section>
              )}

              {activeTab === 'clauses' && (
                <section className="clauses-tab">
                  <h3>Segmented Clauses & Structural Breakdown</h3>
                  <div className="clauses-accordion">
                    {doc.clause_breakdown?.length ? (
                      doc.clause_breakdown.map((clause, idx) => (
                        <details className="clause-item" key={idx} open={idx === 0}>
                          <summary>
                            <strong>{clause.title || `Clause ${idx + 1}`}</strong>
                            <small>{clause.explanation}</small>
                          </summary>
                          <div className="clause-body">
                            <p>{clause.text}</p>
                          </div>
                        </details>
                      ))
                    ) : (
                      <p className="dim">No clause segmentation available.</p>
                    )}
                  </div>
                </section>
              )}

              {activeTab === 'actions' && (
                <section className="actions-tab">
                  <h3>Checklist of Required User Actions</h3>
                  <p className="sub-text">Recommended immediate steps based on this court document:</p>
                  <ul className="action-checklist">
                    {doc.required_actions?.length ? (
                      doc.required_actions.map((act, idx) => (
                        <li key={idx}>
                          <input type="checkbox" id={`act-${idx}`} />
                          <label htmlFor={`act-${idx}`}>{act}</label>
                        </li>
                      ))
                    ) : (
                      <li className="dim">No immediate actions detected.</li>
                    )}
                  </ul>
                </section>
              )}
            </div>
          </div>

          {/* Right Column: Interactive RAG Chatbot */}
          <div className="viewer-right">
            <div className="chat-container">
              <div className="chat-header">
                <div>
                  <h4>💬 Interactive Legal Co-Pilot</h4>
                  <small>Grounded strictly in this document using ChromaDB RAG &amp; Gemini AI</small>
                </div>
              </div>

              {/* Quick suggestion pills */}
              <div className="chat-pills">
                <button type="button" onClick={() => handleAsk("What did the court order or decide?")}>
                  Court Order?
                </button>
                <button type="button" onClick={() => handleAsk("What are my deadlines and court dates?")}>
                  Deadlines?
                </button>
                <button type="button" onClick={() => handleAsk("Do I have to appear in court?")}>
                  Appearance required?
                </button>
                <button type="button" onClick={() => handleAsk("What are the main allegations or facts?")}>
                  Key Facts?
                </button>
              </div>

              {/* Message History */}
              <div className="chat-messages">
                {messages.length === 0 ? (
                  <div className="chat-empty">
                    <span className="chat-icon">✦</span>
                    <p>
                      <strong>Ask anything about this document.</strong><br />
                      Questions are answered strictly with citations from the text.
                    </p>
                  </div>
                ) : (
                  messages.map((m, idx) => (
                    <div key={idx} className="chat-exchange">
                      <div className="msg user-msg">
                        <p>{m.query_text}</p>
                      </div>
                      <div className="msg bot-msg">
                        {m.answer ? (
                          <>
                            <div className="msg-content">{m.answer}</div>
                            {m.engine && (
                              <div className="engine-info">
                                <span>⚡ {m.engine}</span>
                              </div>
                            )}
                            {m.sources?.length > 0 && (
                              <div className="citation-tray">
                                <b>Sources Cited:</b>
                                {m.sources.map((src, sIdx) => (
                                  <span className="citation-pill" key={sIdx} title={src.text}>
                                    Chunk #{src.chunk_index !== undefined ? src.chunk_index + 1 : sIdx + 1}
                                  </span>
                                ))}
                              </div>
                            )}
                          </>
                        ) : (
                          <div className="typing-indicator">Analyzing document chunks…</div>
                        )}
                      </div>
                    </div>
                  ))
                )}
                {asking && (
                  <div className="msg bot-msg">
                    <div className="typing-indicator">
                      Searching ChromaDB vector chunks &amp; generating answer…
                    </div>
                  </div>
                )}
                <div ref={chatBottomRef} />
              </div>

              {/* Chat Input */}
              <form
                className="chat-input-form"
                onSubmit={e => {
                  e.preventDefault();
                  handleAsk();
                }}
              >
                <input
                  type="text"
                  placeholder="Ask a question in plain English…"
                  value={question}
                  onChange={e => setQuestion(e.target.value)}
                  disabled={asking}
                />
                <button type="submit" disabled={asking || !question.trim()} className="primary-btn">
                  Ask →
                </button>
              </form>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}

// --- Protected Dashboard ("My Legal Space") ---
function Dashboard({ user, onLogout, onHome }) {
  const [history, setHistory] = useState([]);
  const [uploading, setUploading] = useState(false);
  const [uploadStage, setUploadStage] = useState('');
  const [error, setError] = useState('');
  const [selectedDocId, setSelectedDocId] = useState(null);
  const [isDragOver, setIsDragOver] = useState(false);

  async function refresh() {
    try {
      const list = await documents.list();
      setHistory(list);
    } catch (err) {
      setError(err.message);
    }
  }

  useEffect(() => {
    refresh();
  }, []);

  async function handleFileUpload(file) {
    if (!file) return;
    setUploading(true);
    setError('');
    setUploadStage('Stage 1/4: Checking file integrity and court document classification…');

    try {
      setUploadStage('Stage 2/4: Extracting text, clauses, and legal NER entities…');
      // Upload triggers full pipeline on backend
      const uploadedDoc = await documents.upload(file);
      setUploadStage('Stage 3/4: Embedding into ChromaDB vector database…');
      setUploadStage('Done!');
      setHistory(prev => [uploadedDoc, ...prev]);
      // Open the document viewer immediately so user gets insights right away
      setSelectedDocId(uploadedDoc.id);
    } catch (err) {
      setError(err.message);
    } finally {
      setUploading(false);
      setUploadStage('');
    }
  }

  function onFileChange(event) {
    const file = event.target.files?.[0];
    if (file) handleFileUpload(file);
    event.target.value = '';
  }

  function handleDrop(event) {
    event.preventDefault();
    setIsDragOver(false);
    const file = event.dataTransfer.files?.[0];
    if (file) handleFileUpload(file);
  }

  return (
    <main className="dashboard">
      <header className="dashboard-nav">
        <button className="back-home-btn" onClick={onHome}>← Home</button>
        <div className="brand"><span>LL</span> LegalLens AI</div>
        <div className="nav-profile">
          <b>Hi, {user.name.split(' ')[0]}</b>
          <button className="ghost-btn" onClick={onLogout}>Sign out</button>
        </div>
      </header>

      <section className="dashboard-hero">
        <p className="eyebrow">YOUR PRIVATE LEGAL WORKSPACE</p>
        <h1>Understand the <em>next right step.</em></h1>
        <p>
          Upload court notices, summons, judgments, bail orders, or petitions (PDF or DOCX up to 50 MB).
          Our pipeline automatically extracts key entities, evaluates risk, and activates an interactive Q&A assistant.
        </p>

        {/* Drag and Drop Upload Area */}
        <div
          className={`upload-zone ${isDragOver ? 'drag-over' : ''} ${uploading ? 'uploading' : ''}`}
          onDragOver={e => { e.preventDefault(); setIsDragOver(true); }}
          onDragLeave={() => setIsDragOver(false)}
          onDrop={handleDrop}
        >
          <div className="upload-icon">📄</div>
          {uploading ? (
            <div className="upload-progress">
              <div className="spinner" />
              <h3>Processing Court Document</h3>
              <p>{uploadStage}</p>
            </div>
          ) : (
            <>
              <h3>Drag and drop your court document here</h3>
              <p>Supports native/scanned PDF and DOCX files up to 50 MB</p>
              <label className="upload-file-btn">
                Browse Files
                <input
                  type="file"
                  accept="application/pdf,.docx"
                  onChange={onFileChange}
                  disabled={uploading}
                />
              </label>
            </>
          )}
        </div>
        {error && <div className="error-banner">{error}</div>}
      </section>

      {/* Document History Grid */}
      <section className="history-section">
        <div className="history-head">
          <div>
            <h2>My Document History ({history.length})</h2>
            <p>Click any document to inspect clause breakdowns, deadlines, and ask questions.</p>
          </div>
        </div>

        {history.length === 0 ? (
          <div className="empty-box">
            <span className="empty-icon">📂</span>
            <h3>No documents uploaded yet</h3>
            <p>Upload a court notice, summons, or judgment above to generate your first AI explainer.</p>
          </div>
        ) : (
          <div className="doc-cards-grid">
            {history.map(item => {
              const riskClass = item.risk_level?.toLowerCase() || 'low';
              return (
                <article
                  key={item.id}
                  className="doc-card"
                  onClick={() => setSelectedDocId(item.id)}
                >
                  <div className="card-top-row">
                    <span className="doc-type-tag">{item.document_type || 'Court Document'}</span>
                    <span className="ai-conf-tag">
                      KanoonGPT: {Math.round((item.classification_confidence || 0.9) * 100)}%
                    </span>
                    <span className={`risk-tag ${riskClass}`}>
                      Risk: {item.risk_level || 'Low'}
                    </span>
                  </div>
                  <h3>{item.filename}</h3>
                  <p className="card-court">{item.court_name || 'Court record'}</p>
                  <div className="card-meta-pills">
                    {item.case_number && <small className="case-no-tag">{item.case_number}</small>}
                    {item.cnr_number && <small className="cnr-pill-small">CNR: {item.cnr_number}</small>}
                    {item.disposition && <small className="disp-pill-small">{item.disposition}</small>}
                  </div>
                  {item.summary && (
                    <p className="card-summary">{item.summary.slice(0, 160)}…</p>
                  )}
                  <div className="card-footer">
                    <span>{new Date(item.created_at).toLocaleDateString('en-IN')}</span>
                    <span className="action-cue">Open Explainer & Chat →</span>
                  </div>
                </article>
              );
            })}
          </div>
        )}
      </section>

      {/* Detail Viewer Modal */}
      {selectedDocId && (
        <DocumentViewer
          documentId={selectedDocId}
          onClose={() => setSelectedDocId(null)}
          onRefreshList={refresh}
        />
      )}
    </main>
  );
}

// --- App Root Component ---
function App() {
  const [user, setUser] = useState(null);
  const [view, setView] = useState('home');
  const [checking, setChecking] = useState(true);

  useEffect(() => {
    auth
      .me()
      .then(setUser)
      .catch(() => auth.logout())
      .finally(() => setChecking(false));
  }, []);

  if (checking) {
    return (
      <main className="loading-screen">
        <div className="spinner" />
        <p>Connecting to LegalLens AI…</p>
      </main>
    );
  }

  if (!user) {
    return <Auth onAuthenticated={account => { setUser(account); setView('home'); }} />;
  }

  return view === 'documents' ? (
    <Dashboard
      user={user}
      onHome={() => setView('home')}
      onLogout={() => {
        auth.logout();
        setUser(null);
      }}
    />
  ) : (
    <Landing
      user={user}
      onOpenDocuments={() => setView('documents')}
      onLogout={() => {
        auth.logout();
        setUser(null);
      }}
    />
  );
}

createRoot(document.getElementById('root')).render(<App />);
