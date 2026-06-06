// BeexxAI - Frontend Logic (Stable & Multi-device)
const chatContainer = document.getElementById('chat-container');
const chatInput = document.getElementById('chat-input');
const sendBtn = document.getElementById('send-btn');
const displayEmail = document.getElementById('display-email');
const displayRole = document.getElementById('display-role');
const fileInput = document.getElementById('file-input');
const filePreview = document.getElementById('file-preview');

marked.setOptions({ breaks: true, gfm: true });

let currentSessionId = "default";

// --- AUTH ---
async function checkAuth() {
    try {
        const res = await fetch('/auth/me');
        if (!res.ok) {
            window.location.href = '/login';
            return;
        }
        const user = await res.json();
        displayEmail.innerText = user.email;
        displayRole.innerText = user.role.toUpperCase();
        
        loadHistory();
    } catch (e) {
        window.location.href = '/login';
    }
}

async function logout() {
    await fetch('/auth/logout', { method: 'POST' });
    window.location.href = '/login';
}

// --- UI HELPERS ---
async function loadHistory() {
    try {
        const historyList = document.querySelector('.history-list');
        if (!historyList) return;
        
        const res = await fetch('/ai/history');
        const data = await res.json();
        
        historyList.innerHTML = '';
        
        if (!data.sessions || data.sessions.length === 0) {
            historyList.innerHTML = '<div class="history-item">No records found</div>';
            return;
        }

        data.sessions.forEach(session => {
            const item = document.createElement('div');
            item.className = 'history-item';
            const date = new Date(session.last_activity).toLocaleString();
            item.innerHTML = `<i class="fas fa-history"></i> Session: ${date}`;
            item.onclick = () => loadSession(session.session_id);
            historyList.appendChild(item);
        });
    } catch (e) {
        console.error("Error loading history:", e);
    }
}

async function loadSession(sessionId) {
    currentSessionId = sessionId;
    chatContainer.innerHTML = '<div class="message bot"><div class="avatar">B</div><div class="msg-content glass-panel"><p><i class="fas fa-spinner fa-spin"></i> Restoring link state...</p></div></div>';
    
    try {
        const res = await fetch(`/ai/history/${sessionId}`);
        const data = await res.json();
        
        chatContainer.innerHTML = '';
        data.messages.forEach(msg => {
            const role = msg.type === 'human' ? 'user' : 'bot';
            addMessage(msg.data.content, role);
        });
        
        if (window.innerWidth <= 992) toggleSidebar();
    } catch (e) {
        console.error("Error loading session:", e);
    }
}

function addMessage(text, role, isStreaming = false) {
    const messageDiv = document.createElement('div');
    messageDiv.className = `message ${role}`;
    
    const avatar = document.createElement('div');
    avatar.className = 'avatar';
    avatar.innerText = role === 'user' ? 'U' : 'B';
    
    const content = document.createElement('div');
    content.className = `msg-content ${role === 'bot' ? 'glass-panel' : ''}`;
    
    if (isStreaming) {
        content.id = 'streaming-content';
    }
    
    content.innerHTML = marked.parse(text);
    
    messageDiv.appendChild(avatar);
    messageDiv.appendChild(content);
    chatContainer.appendChild(messageDiv);
    chatContainer.scrollTop = chatContainer.scrollHeight;
    
    return content;
}

// --- STREAMING LOGIC ---
async function sendMessage() {
    const text = chatInput.value.trim();
    if (!text || sendBtn.disabled) return;

    chatInput.value = '';
    chatInput.style.height = 'auto';
    sendBtn.disabled = true;
    addMessage(text, 'user');

    let fullResponse = "";
    const responseContainer = addMessage("Analyzing...", 'bot', true);

    try {
        const response = await fetch('/ai/stream', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ message: text })
        });

        if (!response.ok) throw new Error(`Status ${response.status}`);

        const reader = response.body.getReader();
        const decoder = new TextDecoder();
        responseContainer.innerHTML = "";

        while (true) {
            const { value, done } = await reader.read();
            if (done) break;

            const chunk = decoder.decode(value);
            const lines = chunk.split('\n');

            for (const line of lines) {
                if (line.startsWith('data: ')) {
                    try {
                        const data = JSON.parse(line.slice(6));
                        if (data.token) {
                            fullResponse += data.token;
                            responseContainer.innerHTML = marked.parse(fullResponse);
                            chatContainer.scrollTop = chatContainer.scrollHeight;
                        } else if (data.error) {
                            responseContainer.innerHTML = `<span style="color: var(--accent)">Error: ${data.error}</span>`;
                        }
                    } catch (e) {}
                }
            }
        }
    } catch (e) {
        responseContainer.innerHTML = `<span style="color: var(--accent)">Transmission Interrupted: ${e.message}</span>`;
    } finally {
        sendBtn.disabled = false;
        responseContainer.id = '';
        loadHistory(); // Refresh history after message
    }
}

// --- EVENTS ---
sendBtn.onclick = sendMessage;

chatInput.oninput = () => {
    chatInput.style.height = 'auto';
    chatInput.style.height = (chatInput.scrollHeight) + 'px';
};

chatInput.onkeydown = (e) => {
    if (e.key === 'Enter' && !e.shiftKey) {
        e.preventDefault();
        sendMessage();
    }
};

async function uploadFile() {
    if (fileInput.files.length === 0) return;
    const file = fileInput.files[0];
    const formData = new FormData();
    formData.append('file', file);

    filePreview.innerHTML = `<i class="fas fa-spinner fa-spin"></i> Indexing ${file.name}...`;
    filePreview.style.display = 'block';
    
    try {
        const res = await fetch('/ai/upload', { method: 'POST', body: formData });
        const data = await res.json(); // Call json() once
        
        if (res.ok) {
            filePreview.innerHTML = `<i class="fas fa-check"></i> ${data.message}`;
            setTimeout(() => { 
                filePreview.style.display = 'none';
                fileInput.value = '';
            }, 3000);
        } else {
            throw new Error(data.detail || "Upload failed");
        }
    } catch (e) {
        filePreview.innerHTML = `<i class="fas fa-times"></i> ${e.message}`;
    }
}

fileInput.onchange = uploadFile;

// Initial Load
checkAuth();
