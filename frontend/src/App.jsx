import { useEffect, useRef, useState } from 'react';
import axios from 'axios';
import {
  ArrowUpRight,
  Bot,
  Check,
  ChevronRight,
  CircleAlert,
  FileCheck2,
  FileText,
  FolderOpen,
  Layers3,
  LoaderCircle,
  LogOut,
  Menu,
  MessageSquareText,
  Paperclip,
  Plus,
  Send,
  ShieldCheck,
  Sparkles,
  Upload,
  UserRound,
  X,
} from 'lucide-react';

const ACTIVE_HOST = typeof window !== 'undefined' && window.location.hostname
  ? window.location.hostname
  : '127.0.0.1';
const API_BASE_URL = (import.meta.env.VITE_RAG_API_URL || `http://${ACTIVE_HOST}:8000`).replace(/\/+$/, '');
const AUTH_BASE_URL = (import.meta.env.VITE_AUTH_API_URL || `http://${ACTIVE_HOST}:8082/api`).replace(/\/+$/, '');
const API_HOST_LABEL = API_BASE_URL.replace(/^https?:\/\//, '').replace(/\/+$/, '');
const SESSION_STORAGE_KEY = 'adaptive-rag-session';

const readStoredSession = () => {
  try {
    const raw = sessionStorage.getItem(SESSION_STORAGE_KEY);
    if (!raw) return null;
    const parsed = JSON.parse(raw);
    return parsed?.jwt && parsed?.username && parsed?.sessionId ? parsed : null;
  } catch {
    return null;
  }
};

const persistSession = (session) => {
  try {
    sessionStorage.setItem(SESSION_STORAGE_KEY, JSON.stringify(session));
  } catch {
    // Storage may be unavailable in private browsing; auth still works in memory.
  }
};

const describeError = (error, fallback) => {
  const detail = error.response?.data?.detail;
  if (typeof detail === 'string') return detail;
  if (detail) return JSON.stringify(detail);
  return error.response ? `Request failed (${error.response.status})` : fallback;
};

const formatFileSize = (bytes) => {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
};

function AuthScreen({
  sessionId,
  mode,
  setMode,
  username,
  setUsername,
  password,
  setPassword,
  isBusy,
  errorMsg,
  notice,
  initSession,
  handleAuth,
}) {
  return (
    <div className="auth-shell">
      <aside className="auth-aside">
        <div className="brand-lockup">
          <span className="brand-mark"><Layers3 size={21} strokeWidth={2.2} /></span>
          <span>adaptive<span className="brand-lockup-light">rag</span></span>
        </div>
        <div className="auth-aside-copy">
          <span className="eyebrow eyebrow-light">YOUR KNOWLEDGE, IN CONTEXT</span>
          <h1>Ask better<br />questions.</h1>
          <p>A focused space for exploring your documents and getting useful answers.</p>
        </div>
        <div className="flow-illustration" aria-label="Document retrieval and answer workflow">
          <div className="flow-node"><FileText size={17} /><span>Sources</span><span className="flow-node-note">your documents</span></div>
          <div className="flow-connector"><span /></div>
          <div className="flow-node flow-node-active"><Sparkles size={17} /><span>Context</span><span className="flow-node-note">relevant passages</span></div>
          <div className="flow-connector"><span /></div>
          <div className="flow-node"><MessageSquareText size={17} /><span>Answer</span><span className="flow-node-note">grounded response</span></div>
        </div>
        <div className="auth-aside-footer"><ShieldCheck size={15} /> Private workspace session</div>
      </aside>

      <main className="auth-main">
        <div className="auth-mobile-brand brand-lockup">
          <span className="brand-mark"><Layers3 size={21} strokeWidth={2.2} /></span>
          <span>adaptive<span className="brand-lockup-light">rag</span></span>
        </div>
        <div className="auth-form-wrap">
          {!sessionId ? (
            <>
              <span className="eyebrow">WELCOME</span>
              <h2>Start your session</h2>
              <p className="auth-description">Connect to your workspace to continue.</p>
              {errorMsg && <div className="form-alert" role="alert"><CircleAlert size={17} />{errorMsg}</div>}
              <button className="primary-button auth-submit" onClick={initSession} disabled={isBusy}>
                {isBusy ? <LoaderCircle className="spin" size={18} /> : <ArrowUpRight size={18} />}
                {isBusy ? 'Connecting...' : 'Connect workspace'}
              </button>
            </>
          ) : (
            <>
              <span className="eyebrow">WORKSPACE ACCESS</span>
              <h2>{mode === 'Login' ? 'Welcome back' : 'Create your account'}</h2>
              <p className="auth-description">Sign in to pick up where your research begins.</p>
              <div className="auth-tabs" role="tablist" aria-label="Account action">
                {['Login', 'Create Account'].map((option) => (
                  <button
                    className={mode === option ? 'auth-tab active' : 'auth-tab'}
                    key={option}
                    onClick={() => setMode(option)}
                    role="tab"
                    aria-selected={mode === option}
                    type="button"
                  >{option === 'Login' ? 'Sign in' : 'Create account'}</button>
                ))}
              </div>
              {errorMsg && <div className="form-alert" role="alert"><CircleAlert size={17} />{errorMsg}</div>}
              {notice && <div className="form-notice" role="status"><Check size={17} />{notice}</div>}
              <form className="auth-form" onSubmit={handleAuth}>
                <label className="field-label" htmlFor="username">Username</label>
                <div className="input-wrap"><UserRound size={17} /><input id="username" autoComplete="username" value={username} onChange={(event) => setUsername(event.target.value)} required /></div>
                <label className="field-label" htmlFor="password">Password</label>
                <div className="input-wrap"><ShieldCheck size={17} /><input id="password" type="password" autoComplete={mode === 'Login' ? 'current-password' : 'new-password'} value={password} onChange={(event) => setPassword(event.target.value)} required /></div>
                <button className="primary-button auth-submit" type="submit" disabled={isBusy}>
                  {isBusy ? <LoaderCircle className="spin" size={18} /> : <ArrowUpRight size={18} />}
                  {isBusy ? 'Please wait...' : mode === 'Login' ? 'Sign in' : 'Create account'}
                </button>
              </form>
              <p className="auth-footnote"><ShieldCheck size={14} /> Your credentials are sent securely to the auth service.</p>
            </>
          )}
        </div>
        <div className="auth-main-footer">Adaptive RAG <span>·</span> Knowledge workspace</div>
      </main>
    </div>
  );
}

function App() {
  const [storedSession] = useState(readStoredSession);
  const [selectedProvider, setSelectedProvider] = useState(
    localStorage.getItem('adaptive-rag-provider') || 'gemini'
  );
  const [selectedModel, setSelectedModel] = useState(
    localStorage.getItem('adaptive-rag-model') || 'gemini-3.5-flash-lite'
  );
  const [providerCatalog, setProviderCatalog] = useState([]);
  const [isLoadingProviders, setIsLoadingProviders] = useState(true);
  const [isRestoring, setIsRestoring] = useState(Boolean(storedSession?.sessionId));
  const [username, setUsername] = useState(storedSession?.username || '');
  const [password, setPassword] = useState('');
  const [isLoggedIn, setIsLoggedIn] = useState(Boolean(storedSession));
  const [sessionId, setSessionId] = useState(storedSession?.sessionId || '');
  const [apiToken, setApiToken] = useState('');
  const [jwt, setJwt] = useState(storedSession?.jwt || '');
  const [chatHistory, setChatHistory] = useState([]);
  const [input, setInput] = useState('');
  const [mode, setMode] = useState('Login');
  const [authBusy, setAuthBusy] = useState(false);
  const [errorMsg, setErrorMsg] = useState('');
  const [notice, setNotice] = useState('');
  const [activeView, setActiveView] = useState('chat');
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [isSending, setIsSending] = useState(false);
  const [isUploading, setIsUploading] = useState(false);
  const [uploadProgress, setUploadProgress] = useState(0);
  const [uploadError, setUploadError] = useState('');
  const [uploadNotice, setUploadNotice] = useState('');
  const [selectedFile, setSelectedFile] = useState(null);
  const [description, setDescription] = useState('');
  const [documents, setDocuments] = useState([]);
  const fileInputRef = useRef(null);
  const composerRef = useRef(null);
  const conversationRef = useRef(null);
  const requestAbortRef = useRef(null);
  const uploadAbortRef = useRef(null);
  const sendingRef = useRef(false);
  const uploadingRef = useRef(false);

  useEffect(() => {
    let cancelled = false;
    const loadProviders = async () => {
      try {
        const response = await axios.get(`${API_BASE_URL}/rag/providers`);
        if (cancelled) return;
        const providers = response.data?.providers || [];
        setProviderCatalog(providers);
        const active = providers.find((item) => item.id === selectedProvider);
        if (active && !active.models.includes(selectedModel)) {
          const firstModel = active.models[0];
          if (firstModel) {
            setSelectedModel(firstModel);
            localStorage.setItem('adaptive-rag-model', firstModel);
          }
        }
      } catch (error) {
        console.warn('Could not load provider catalog:', error);
      } finally {
        if (!cancelled) setIsLoadingProviders(false);
      }
    };
    loadProviders();
    return () => { cancelled = true; };
  }, []);

  useEffect(() => {
    if (!storedSession?.sessionId) return;

    const restoreHistory = async () => {
      setIsRestoring(true);
      try {
        const response = await axios.get(
          `${API_BASE_URL}/rag/history/${encodeURIComponent(storedSession.sessionId)}`,
          {
            headers: jwt ? { Authorization: `Bearer ${jwt}` } : {},
          },
        );
        setChatHistory(response.data?.messages || []);
      } catch (error) {
        console.warn('Could not restore chat history:', error);
      } finally {
        setIsRestoring(false);
      }
    };

    restoreHistory();
  }, [storedSession, jwt]);

  useEffect(() => {
    const conversation = conversationRef.current;
    if (conversation) conversation.scrollTop = conversation.scrollHeight;
  }, [chatHistory, isSending, activeView]);

  const initSession = async () => {
    setAuthBusy(true);
    setErrorMsg('');
    try {
      const response = await axios.post(`${AUTH_BASE_URL}/init`);
      if (response.data?.api_token) setApiToken(response.data.api_token);
      else setErrorMsg('The authentication service returned an invalid session.');
    } catch (error) {
      setErrorMsg(describeError(error, `Could not reach authentication service at ${AUTH_BASE_URL}.`));
    } finally {
      setAuthBusy(false);
    }
  };

  const handleAuth = async (event) => {
    event.preventDefault();
    setAuthBusy(true);
    setErrorMsg('');
    setNotice('');
    try {
      if (mode === 'Create Account') {
        await axios.post(`${AUTH_BASE_URL}/create_user`, { username, password }, {
          headers: { 'X-API-TOKEN': apiToken },
        });
        setNotice('Account created. Sign in to open your workspace.');
        setMode('Login');
      } else {
        const response = await axios.post(`${AUTH_BASE_URL}/login`, { username, password }, {
          headers: { 'X-API-TOKEN': apiToken },
        });
        if (!response.data?.jwt) throw new Error('Authentication service did not return a token.');
        const userSessionId = `user:${username.trim()}`;
        const authJwt = response.data.jwt;
        setJwt(authJwt);
        setSessionId(userSessionId);
        setIsLoggedIn(true);
        persistSession({ jwt: authJwt, username: username.trim(), sessionId: userSessionId });
      }
    } catch (error) {
      setErrorMsg(describeError(error, 'Authentication failed. Check your connection and try again.'));
    } finally {
      setAuthBusy(false);
    }
  };

  const sendMessage = async () => {
    const currentInput = input.trim();
    if (!currentInput || sendingRef.current) return;

    const controller = new AbortController();
    requestAbortRef.current = controller;
    sendingRef.current = true;
    setChatHistory((history) => [...history, { role: 'user', content: currentInput }]);
    setInput('');
    setIsSending(true);
    try {
      const headers = jwt ? { Authorization: `Bearer ${jwt}` } : {};
      const response = await axios.post(`${API_BASE_URL}/rag/query`, {
        query: currentInput,
        session_id: sessionId,
        provider: selectedProvider,
        model: selectedModel,
      }, { headers, signal: controller.signal });
      const content = response.data.result?.content ?? response.data.result;
      const assistantContent = typeof content === 'string' ? content : JSON.stringify(content ?? 'No response content');
      setChatHistory((history) => [...history, { role: 'assistant', content: assistantContent }]);
    } catch (error) {
      if (axios.isCancel(error)) return;
      console.error('RAG request failed', error);
      const message = error.response
        ? `Request failed (${error.response.status}): ${describeError(error, 'The RAG service could not complete this request.')}`
        : `Could not reach the RAG backend at ${API_BASE_URL}. Check the API URL and backend listener.`;
      setChatHistory((history) => [...history, { role: 'assistant', content: message, isError: true }]);
    } finally {
      if (requestAbortRef.current === controller) {
        requestAbortRef.current = null;
        sendingRef.current = false;
        setIsSending(false);
      }
    }
  };

  const chooseFile = (file) => {
    if (!file) return;
    const extension = file.name.split('.').pop()?.toLowerCase();
    if (!['pdf', 'txt'].includes(extension)) {
      setUploadError('Choose a PDF or TXT file.');
      return;
    }
    setUploadError('');
    setUploadNotice('');
    setSelectedFile(file);
    if (!description.trim()) setDescription(file.name.replace(/\.[^.]+$/, ''));
  };

  const uploadDocument = async (event) => {
    event.preventDefault();
    if (!selectedFile || uploadingRef.current) return;

    const controller = new AbortController();
    uploadAbortRef.current = controller;
    const docDescription = description.trim() || selectedFile.name;
    uploadingRef.current = true;
    setIsUploading(true);
    setUploadProgress(0);
    setUploadError('');
    setUploadNotice('');
    const formData = new FormData();
    formData.append('file', selectedFile);
    // Send the description as a form field instead of a header so Unicode text works.
    formData.append('description', docDescription);
    try {
      const headers = jwt ? { Authorization: `Bearer ${jwt}` } : {};
      const response = await axios.post(`${API_BASE_URL}/rag/documents/upload`, formData, {
        headers,
        timeout: 120000,
        signal: controller.signal,
        onUploadProgress: (progressEvent) => {
          if (progressEvent.total) setUploadProgress(Math.round((progressEvent.loaded / progressEvent.total) * 100));
        },
      });
      if (response.data?.status !== true) throw new Error('The backend did not confirm the document was indexed.');
      setDocuments((current) => [{
        id: `${selectedFile.name}-${Date.now()}`,
        name: selectedFile.name,
        size: selectedFile.size,
        description: docDescription,
      }, ...current]);
      setUploadNotice(`${selectedFile.name} is ready to use in chat.`);
      setSelectedFile(null);
      setDescription('');
      if (fileInputRef.current) fileInputRef.current.value = '';
    } catch (error) {
      if (axios.isCancel(error)) return;
      const detail = error.response ? describeError(error, 'The document could not be indexed.') : error.message;
      setUploadError(detail);
    } finally {
      if (uploadAbortRef.current === controller) {
        uploadAbortRef.current = null;
        uploadingRef.current = false;
        setIsUploading(false);
      }
    }
  };

  const logout = () => {
    requestAbortRef.current?.abort();
    uploadAbortRef.current?.abort();
    requestAbortRef.current = null;
    uploadAbortRef.current = null;
    sendingRef.current = false;
    uploadingRef.current = false;
    try {
      sessionStorage.removeItem(SESSION_STORAGE_KEY);
    } catch {
      // Ignore storage errors.
    }
    setIsLoggedIn(false);
    setSessionId('');
    setApiToken('');
    setJwt('');
    setUsername('');
    setPassword('');
    setChatHistory([]);
    setDocuments([]);
    setActiveView('chat');
  };

  if (!isLoggedIn) {
    return (
      <AuthScreen
        sessionId={apiToken}
        mode={mode}
        setMode={(nextMode) => { setMode(nextMode); setErrorMsg(''); setNotice(''); }}
        username={username}
        setUsername={setUsername}
        password={password}
        setPassword={setPassword}
        isBusy={authBusy}
        errorMsg={errorMsg}
        notice={notice}
        initSession={initSession}
        handleAuth={handleAuth}
      />
    );
  }

  const handleDrop = (event) => {
    event.preventDefault();
    chooseFile(event.dataTransfer.files?.[0]);
  };

  const visibleProviders = providerCatalog.length
    ? providerCatalog
    : [
        { id: 'gemini', models: [] },
        { id: 'freellmapi', models: [] },
        { id: 'openrouter', models: [] },
      ];
  const visibleModels =
    visibleProviders.find((item) => item.id === selectedProvider)?.models || [];

  return (
    <div className={`app-shell${sidebarOpen ? ' sidebar-open' : ''}`}>
      <button className="mobile-scrim" aria-label="Close navigation" onClick={() => setSidebarOpen(false)} />
      <aside className="sidebar">
        <div className="sidebar-brand">
          <span className="brand-mark"><Layers3 size={20} strokeWidth={2.2} /></span>
          <span>adaptive<span className="brand-lockup-light">rag</span></span>
          <button className="icon-button sidebar-close" aria-label="Close navigation" onClick={() => setSidebarOpen(false)}><X size={19} /></button>
        </div>
        <div className="workspace-switcher">
          <span className="workspace-avatar">A</span>
          <span className="workspace-switcher-copy"><strong>Personal workspace</strong><small>Local environment</small></span>
          <ChevronRight className="workspace-chevron" size={15} />
        </div>
        <span className="sidebar-label">WORKSPACE</span>
        <nav className="side-nav" aria-label="Workspace navigation">
          <button className={activeView === 'chat' ? 'nav-item active' : 'nav-item'} onClick={() => { setActiveView('chat'); setSidebarOpen(false); }}>
            <MessageSquareText size={18} /><span>Chat</span>{activeView === 'chat' && <span className="nav-active-dot" />}
          </button>
          <button className={activeView === 'documents' ? 'nav-item active' : 'nav-item'} onClick={() => { setActiveView('documents'); setSidebarOpen(false); }}>
            <FolderOpen size={18} /><span>Documents</span><span className="nav-count">{documents.length}</span>
          </button>
        </nav>
        <div className="sidebar-bottom">
          <div className="sidebar-status"><span className="status-indicator" /><span>Workspace ready</span><span className="status-port">:{API_BASE_URL.split(':').pop()}</span></div>
          <div className="sidebar-user">
            <span className="user-avatar">{username.slice(0, 1).toUpperCase()}</span>
            <span className="sidebar-user-copy"><strong>{username}</strong><small>Signed in</small></span>
            <button className="icon-button logout-button" aria-label="Log out" title="Log out" onClick={logout}><LogOut size={17} /></button>
          </div>
        </div>
      </aside>

      <div className="workspace-frame">
        <header className="topbar">
          <button className="icon-button mobile-menu" aria-label="Open navigation" onClick={() => setSidebarOpen(true)}><Menu size={20} /></button>
          <div className="breadcrumbs"><span>Workspace</span><ChevronRight size={14} /><strong>{activeView === 'chat' ? 'Chat' : 'Documents'}</strong></div>
          <div className="topbar-actions">
            <span className={`connection-pill${isRestoring || isLoadingProviders ? ' is-loading' : ''}`}>
              {isRestoring || isLoadingProviders
                ? <><LoaderCircle className="spin" size={13} /> Loading workspace...</>
                : <><span className="status-indicator" /> RAG API</>}
            </span>
            <select
              className="provider-select"
              aria-label="LLM provider"
              value={selectedProvider}
              onChange={(event) => {
                const provider = event.target.value;
                setSelectedProvider(provider);
                localStorage.setItem('adaptive-rag-provider', provider);
                const nextProvider = providerCatalog.find((item) => item.id === provider);
                const defaultModel = nextProvider?.models?.[0]
                  || (provider === 'gemini'
                    ? 'gemini-3.5-flash-lite'
                    : provider === 'openrouter'
                      ? 'nvidia/nemotron-3-ultra-550b-a55b:free'
                      : 'nemotron-3.5-lightning');
                setSelectedModel(defaultModel);
                localStorage.setItem('adaptive-rag-model', defaultModel);
              }}
            >
              {visibleProviders.map((item) => (
                <option key={item.id} value={item.id}>{item.id}</option>
              ))}
            </select>
            <select
              className="provider-select"
              aria-label="LLM model"
              value={selectedModel}
              onChange={(event) => {
                setSelectedModel(event.target.value);
                localStorage.setItem('adaptive-rag-model', event.target.value);
              }}
            >
              {(visibleModels.length ? visibleModels : [selectedModel]).map((model) => (
                <option key={model} value={model}>{model}</option>
              ))}
            </select>
            <button className="topbar-upload" onClick={() => setActiveView('documents')}><Upload size={16} /><span>Add documents</span></button>
            <button className="icon-button topbar-logout" aria-label="Log out" title="Log out" onClick={logout}><LogOut size={18} /></button>
          </div>
        </header>

        <div className="workspace-grid">
          <main className="main-panel">
            {activeView === 'chat' ? (
              <section className="chat-view">
                <div className="view-heading chat-heading">
                  <div>
                    <span className="eyebrow">ADAPTIVE RETRIEVAL</span>
                    <h1>Ask your knowledge base<span className="heading-period">.</span></h1>
                    <p>Get answers grounded in the documents you add to this workspace.</p>
                  </div>
                  <div className="mode-badge"><Sparkles size={15} /> Context-aware</div>
                </div>

                <div ref={conversationRef} className={`conversation${chatHistory.length ? ' has-messages' : ''}`} aria-live="polite">
                  {isRestoring ? (
                    <div className="restore-loader" role="status" aria-live="polite">
                      <div className="restore-loader-icon"><LoaderCircle className="spin" size={22} /></div>
                      <strong>Loading your conversation...</strong>
                      <span>Fetching your saved session and models from the RAG backend.</span>
                    </div>
                  ) : chatHistory.length === 0 ? (
                    <div className="empty-conversation">
                      <div className="empty-mark"><span className="empty-mark-back"><FileText size={23} /></span><span className="empty-mark-front"><Sparkles size={20} /></span></div>
                      <h2>Your next good question starts here.</h2>
                      <p>Ask about an uploaded document or explore a topic with adaptive search.</p>
                      <div className="suggestion-list">
                        {['Summarize my uploaded documents', 'What are the key takeaways?', 'Compare the main ideas'].map((suggestion) => (
                          <button key={suggestion} className="suggestion-chip" onClick={() => { setInput(suggestion); composerRef.current?.focus(); }}>{suggestion}<ArrowUpRight size={14} /></button>
                        ))}
                      </div>
                    </div>
                  ) : (
                    <div className="message-list">
                      {chatHistory.map((message, index) => (
                        <article key={`${index}-${message.role}`} className={`message-row ${message.role === 'user' ? 'user-row' : 'assistant-row'}`}>
                          {message.role === 'assistant' && <span className="assistant-avatar"><Bot size={17} /></span>}
                          <div className={`message-content${message.isError ? ' message-error' : ''}`}>
                            <span className="message-author">{message.role === 'user' ? 'You' : message.isError ? 'Request issue' : 'Adaptive RAG'}</span>
                            <p>{message.content}</p>
                          </div>
                          {message.role === 'user' && <span className="user-avatar message-avatar">{username.slice(0, 1).toUpperCase()}</span>}
                        </article>
                      ))}
                      {isSending && <div className="message-row assistant-row"><span className="assistant-avatar"><Bot size={17} /></span><div className="thinking-state"><span /><span /><span /> Searching your context</div></div>}
                    </div>
                  )}
                </div>

                <div className="composer-wrap">
                  <div className="composer">
                    <textarea
                      ref={composerRef}
                      aria-label="Ask a question"
                      placeholder="Ask a question..."
                      value={input}
                      disabled={isRestoring}
                      rows={2}
                      onChange={(event) => setInput(event.target.value)}
                      onKeyDown={(event) => { if (event.key === 'Enter' && !event.shiftKey) { event.preventDefault(); sendMessage(); } }}
                    />
                    <div className="composer-footer">
                      <button className="composer-attach" onClick={() => setActiveView('documents')}><Paperclip size={16} /><span>Add a source</span></button>
                      <div className="composer-submit-wrap"><span>Enter to send · Shift + Enter for a new line</span><button className="send-button" aria-label="Send message" disabled={!input.trim() || isSending || isRestoring || isLoadingProviders} onClick={sendMessage}>{isSending ? <LoaderCircle className="spin" size={18} /> : <Send size={17} />}</button></div>
                    </div>
                  </div>
                  <p className="composer-disclaimer">Responses can be imperfect. Verify important details in your sources.</p>
                </div>
              </section>
            ) : (
              <section className="documents-view">
                <div className="view-heading documents-heading">
                  <div><span className="eyebrow">KNOWLEDGE BASE</span><h1>Your documents<span className="heading-period">.</span></h1><p>Add PDF or TXT files to make them available as context in chat.</p></div>
                  <span className="document-count"><FileText size={16} /> {documents.length} {documents.length === 1 ? 'file' : 'files'}</span>
                </div>

                <form className="upload-form" onSubmit={uploadDocument}>
                  <div className={`drop-zone${selectedFile ? ' file-selected' : ''}`} onDragOver={(event) => event.preventDefault()} onDrop={handleDrop}>
                    <input ref={fileInputRef} className="file-input-hidden" type="file" accept=".pdf,.txt,application/pdf,text/plain" onChange={(event) => chooseFile(event.target.files?.[0])} />
                    {selectedFile ? (
                      <div className="selected-file"><span className="file-icon"><FileText size={21} /></span><span className="selected-file-copy"><strong>{selectedFile.name}</strong><small>{formatFileSize(selectedFile.size)} · Ready to upload</small></span><button type="button" className="icon-button remove-file" aria-label="Remove selected file" onClick={() => { setSelectedFile(null); if (fileInputRef.current) fileInputRef.current.value = ''; }}><X size={18} /></button></div>
                    ) : (
                      <button type="button" className="drop-zone-prompt" onClick={() => fileInputRef.current?.click()}><span className="upload-icon"><Upload size={21} /></span><strong>Drop a file here, or <span>browse</span></strong><small>PDF or TXT · Your files are indexed for retrieval</small></button>
                    )}
                  </div>
                  <div className="upload-fields">
                    <label className="field-label" htmlFor="document-description">What is this document about?</label>
                    <input id="document-description" className="text-field" maxLength={500} placeholder="A short description helps retrieval" value={description} onChange={(event) => setDescription(event.target.value)} />
                    <div className="upload-actions"><span>Maximum supported formats: PDF, TXT</span><button className="primary-button upload-submit" type="submit" disabled={!selectedFile || isUploading}>{isUploading ? <><LoaderCircle className="spin" size={17} /> Indexing {uploadProgress}%</> : <><Upload size={17} /> Upload document</>}</button></div>
                  </div>
                  {isUploading && <div className="progress-track" aria-label={`Upload progress ${uploadProgress}%`}><span style={{ width: `${uploadProgress}%` }} /></div>}
                  {uploadError && <div className="upload-feedback feedback-error" role="alert"><CircleAlert size={17} />{uploadError}</div>}
                  {uploadNotice && <div className="upload-feedback feedback-success" role="status"><Check size={17} />{uploadNotice}</div>}
                </form>

                <div className="document-list-section">
                  <div className="section-title-row"><div><span className="eyebrow">COLLECTION</span><h2>Available sources</h2></div><span className="document-count">{documents.length} total</span></div>
                  {documents.length === 0 ? (
                    <div className="empty-documents"><FolderOpen size={22} /><span>No documents in this session yet.</span></div>
                  ) : (
                    <ul className="document-list">{documents.map((document) => <li className="document-row" key={document.id}><span className="file-icon"><FileCheck2 size={19} /></span><span className="document-copy"><strong>{document.name}</strong><small>{document.description} · {formatFileSize(document.size)}</small></span><span className="indexed-tag"><Check size={13} /> Indexed</span></li>)}</ul>
                  )}
                </div>
              </section>
            )}
          </main>

          <aside className="context-panel">
            <div className="context-panel-header"><span className="eyebrow">WORKSPACE</span><h2>Knowledge base</h2><p>Your uploaded sources, ready for retrieval.</p></div>
            <div className="context-stat"><span className="context-stat-icon"><FolderOpen size={18} /></span><span><strong>{documents.length}</strong><small>{documents.length === 1 ? 'document indexed' : 'documents indexed'}</small></span></div>
            {documents.length > 0 ? (
              <ul className="context-document-list">{documents.slice(0, 4).map((document) => <li key={document.id}><FileText size={15} /><span>{document.name}</span><Check size={14} /></li>)}</ul>
            ) : (
              <div className="context-empty"><span className="context-empty-icon"><FileText size={19} /></span><strong>No sources yet</strong><span>Upload a PDF or text file to ground your answers.</span></div>
            )}
            <button className="secondary-button context-upload" onClick={() => setActiveView('documents')}><Plus size={16} /> Add documents</button>
            <div className="context-divider" />
            <div className="context-note"><Sparkles size={16} /><p>Adaptive retrieval chooses the right path for each question.</p></div>
            <div className="context-panel-footer"><span className="status-indicator" /> API connected <span className="context-endpoint">{API_HOST_LABEL}</span></div>
          </aside>
        </div>
      </div>
    </div>
  );
}

export default App;
