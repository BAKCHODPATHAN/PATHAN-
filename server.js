/**
 * RK RAJA XWD — Voice Loop, Messenger FCA & Optional Browser Call Server
 * Complete Unified Build (Zero-SQLite Safe + Non-Blocking /start + Socket.IO + Call Bridge)
 */

const express = require('express');
const http = require('http');
const path = require('path');
const { exec } = require('child_process');
const { Server } = require('socket.io');
const multer = require('multer');
const fs = require('fs-extra');
const player = require('play-sound')({ player: 'ffplay' });
const { generateAudio } = require('./tts');

let fcaLogin = null;
try {
    fcaLogin = require('@dongdev/fca-unofficial').login;
} catch (_) {
    fcaLogin = null;
}

let puppeteer = null;
try {
    puppeteer = require('puppeteer');
} catch (_) {
    puppeteer = null;
}

// ============================================================================
// 1. CONFIGURATION
// ============================================================================

const CONFIG = {
    defaultPort: 25410,
    host: '0.0.0.0',
    jsonLimit: '25mb',
    maxUploadBytes: 25 * 1024 * 1024,
    defaultDelayMs: 500,
    minDelayMs: 50,
    maxDelayMs: 60000,
    maxSendRetries: 2,
    retryBackoffMs: 600,
    maxLogHistory: 250,
    audioVolumeFilter: 'volume=2.2',
    socketPingTimeoutMs: 60000,
    socketPingIntervalMs: 25000,
    browserNavTimeoutMs: 20000,
    browserLaunchTimeoutMs: 16000,
    characters: ['male', 'female'],
    cookieDomains: ['.messenger.com', '.facebook.com'],
    chromeCandidates: [
        process.env.CHROME_PATH,
        process.env.PUPPETEER_EXECUTABLE_PATH,
        '/usr/bin/google-chrome',
        '/usr/bin/chromium',
        '/usr/bin/chromium-browser',
        '/snap/bin/chromium'
    ].filter(Boolean)
};

// ============================================================================
// 2. EXPRESS & SOCKET.IO SETUP
// ============================================================================

const app = express();
const server = http.createServer(app);
const io = new Server(server, {
    pingTimeout: CONFIG.socketPingTimeoutMs,
    pingInterval: CONFIG.socketPingIntervalMs,
    allowEIO3: true,
    cors: {
        origin: '*',
        methods: ['GET', 'POST', 'OPTIONS']
    },
    transports: ['polling', 'websocket']
});

app.use((req, res, next) => {
    res.setHeader('Access-Control-Allow-Origin', '*');
    res.setHeader('Access-Control-Allow-Methods', 'GET, POST, OPTIONS');
    res.setHeader('Access-Control-Allow-Headers', 'Content-Type, Authorization');
    if (req.method === 'OPTIONS') {
        return res.status(200).end();
    }
    next();
});

app.use(express.json({ limit: CONFIG.jsonLimit }));
app.use(express.urlencoded({ extended: true, limit: CONFIG.jsonLimit }));
app.use(express.static(path.join(__dirname, 'public')));

const upload = multer({
    storage: multer.memoryStorage(),
    limits: { fileSize: CONFIG.maxUploadBytes }
});

// ============================================================================
// 3. RUNTIME STATE & LOG BUFFER
// ============================================================================

let fcaApi = null;
let savedAppState = null;
let isPlaying = false;
let stopFlag = false;
let activeLoopRound = 0;
let browserInstance = null;
let activeBrowserPage = null;
let logHistory = [];

let botState = {
    loggedIn: false,
    uid: null,
    fcaReady: false,
    running: false,
    mode: 'voice-loop',
    targetUID: null,
    callStatus: 'IDLE',
    detectedLang: 'AUTO',
    lastError: null,
    totalLines: 0,
    currentLine: 0,
    loopRound: 0,
    sentCount: 0,
    errorCount: 0,
    startedAt: null,
    lastActivityAt: null
};

function nowIso() {
    return new Date().toISOString();
}

function recordHistory(level, message) {
    logHistory.push({
        ts: nowIso(),
        level,
        message
    });
    if (logHistory.length > CONFIG.maxLogHistory) {
        logHistory = logHistory.slice(logHistory.length - CONFIG.maxLogHistory);
    }
}

function updateState(patch = {}) {
    botState = {
        ...botState,
        ...patch,
        lastActivityAt: nowIso()
    };
    try {
        io.emit('state', botState);
    } catch (_) {}
}

function emitLog(message, level = 'info') {
    const text = String(message ?? '');
    recordHistory(level, text);

    if (level === 'error') {
        updateState({
            lastError: text,
            errorCount: (botState.errorCount || 0) + 1
        });
    } else {
        updateState({});
    }

    console.log(`[${nowIso()}] [${level.toUpperCase()}] ${text}`);
    try {
        io.emit('log', text);
    } catch (_) {}
}

// ============================================================================
// 4. TEXT, LANGUAGE & INPUT PARSERS
// ============================================================================

function sleep(ms) {
    const targetMs = Math.max(0, Number(ms) || 0);
    return new Promise((resolve) => {
        if (stopFlag || targetMs === 0) {
            return resolve();
        }
        const step = 100;
        let elapsed = 0;
        const timer = setInterval(() => {
            if (stopFlag || elapsed >= targetMs) {
                clearInterval(timer);
                resolve();
            } else {
                elapsed += step;
            }
        }, step);
    });
}

function detectTextLanguage(text) {
    const sample = String(text || '');
    const hindiMatches = sample.match(/[\u0900-\u097F]/g) || [];
    const englishMatches = sample.match(/[A-Za-z]/g) || [];
    if (hindiMatches.length > 0 && hindiMatches.length >= englishMatches.length * 0.5) {
        return 'hi';
    }
    return 'en';
}

function pickVoiceCharacter(preferredGender) {
    const normalized = String(preferredGender || 'random').trim().toLowerCase();
    if (normalized === 'male' || normalized === 'female') {
        return normalized;
    }
    return CONFIG.characters[Math.floor(Math.random() * CONFIG.characters.length)];
}

function sanitizeUid(rawUid) {
    return String(rawUid || '').trim();
}

function parseLinesFromRequest(req) {
    const body = req.body || {};
    let sourceText = '';

    if (req.file && req.file.buffer) {
        sourceText = req.file.buffer.toString('utf8');
    } else if (typeof body.rawText === 'string' && body.rawText.trim() !== '') {
        sourceText = body.rawText;
    } else if (typeof body.text === 'string' && body.text.trim() !== '') {
        sourceText = body.text;
    } else if (Array.isArray(body.lines) && body.lines.length > 0) {
        sourceText = body.lines.join('\n');
    } else {
        sourceText = 'Hello\nTesting voice automation loop';
    }

    return sourceText
        .split(/\r?\n/)
        .map((line) => line.trim())
        .filter((line) => line !== '');
}

function parseAppStateInput(rawInput) {
    if (Array.isArray(rawInput)) {
        return rawInput;
    }
    if (typeof rawInput === 'string') {
        const trimmed = rawInput.trim();
        if (!trimmed) {
            throw new Error('AppState इनपुट खाली है');
        }
        return JSON.parse(trimmed);
    }
    throw new Error('AppState JSON Array या JSON स्ट्रिंग होना चाहिए');
}

function extractUidFromAppState(cookiesArray) {
    if (!Array.isArray(cookiesArray)) return 'ActiveSession';
    const match = cookiesArray.find(
        (cookie) => cookie && (cookie.key === 'c_user' || cookie.name === 'c_user') && cookie.value
    );
    return match ? String(match.value) : 'ActiveSession';
}

// ============================================================================
// 5. RESOURCE CLEANUP & AUDIO PLAYBACK
// ============================================================================

function killFfplayProcesses() {
    if (process.platform === 'win32') {
        exec('taskkill /F /IM ffplay.exe', () => {});
    } else {
        exec('pkill -f ffplay', () => {});
    }
}

async function closeBrowserSafely() {
    activeBrowserPage = null;
    if (browserInstance) {
        try {
            await browserInstance.close();
        } catch (_) {}
        browserInstance = null;
    }
}

async function cleanupAllResources() {
    killFfplayProcesses();
    await closeBrowserSafely();
}

async function playLocalAudioFile(audioPath) {
    return new Promise((resolve) => {
        if (stopFlag || !audioPath) {
            return resolve();
        }
        player.play(
            audioPath,
            {
                ffplay: ['-nodisp', '-autoexit', '-af', CONFIG.audioVolumeFilter]
            },
            () => resolve()
        );
    });
}

// ============================================================================
// 6. FACEBOOK MESSENGER (FCA) SESSION & VOICE SENDER
// ============================================================================

function initFcaSessionAsync(appStateArr) {
    if (!fcaLogin || !Array.isArray(appStateArr) || appStateArr.length === 0) {
        updateState({ fcaReady: false });
        emitLog('⚠️ FCA लॉगिन उपलब्ध नहीं है—लोकल ऑडियो मोड सक्रिय रहेगा।', 'warn');
        return;
    }

    try {
        fcaLogin({ appState: appStateArr }, (err, client) => {
            if (!err && client && typeof client.sendMessage === 'function') {
                fcaApi = client;
                updateState({ fcaReady: true });
                emitLog('✅ Messenger FCA सेशन तैयार हो गया।');
            } else {
                fcaApi = null;
                updateState({ fcaReady: false });
                const reason = err ? (err.message || JSON.stringify(err)) : 'Unknown FCA error';
                emitLog(`⚠️ FCA सेशन चेतावनी: ${reason}`, 'warn');
            }
        });
    } catch (err) {
        fcaApi = null;
        updateState({ fcaReady: false });
        emitLog(`⚠️ FCA इनिशियलाइज़ेशन एरर: ${err.message}`, 'warn');
    }
}

async function sendVoiceMessageToUid(audioPath, lineText, charName, langCode, targetUID) {
    if (!audioPath || !(await fs.pathExists(audioPath))) {
        throw new Error(`ऑडियो फ़ाइल नहीं मिली: ${audioPath}`);
    }

    const stat = await fs.stat(audioPath);
    if (!stat || stat.size === 0) {
        throw new Error('ऑडियो फ़ाइल का साइज़ 0 bytes है');
    }

    if (!fcaApi || typeof fcaApi.sendMessage !== 'function') {
        emitLog('⚠️ FCA सेशन अभी तैयार नहीं है—मैसेज स्किप करके ऑडियो चलाया जा रहा है।', 'warn');
        return false;
    }

    const bodyText = `🔊 [${langCode.toUpperCase()} | ${charName.toUpperCase()}] ${lineText}`;

    for (let attempt = 1; attempt <= CONFIG.maxSendRetries; attempt++) {
        try {
            await new Promise((resolve, reject) => {
                const stream = fs.createReadStream(audioPath);
                stream.path = audioPath;
                fcaApi.sendMessage(
                    { body: bodyText, attachment: stream },
                    String(targetUID),
                    (err, info) => {
                        if (err) {
                            const detail = typeof err === 'string' ? err : (err.message || JSON.stringify(err));
                            return reject(new Error(detail));
                        }
                        resolve(info);
                    }
                );
            });

            updateState({ sentCount: (botState.sentCount || 0) + 1 });
            emitLog(`✅ वॉयस मैसेज भेजा गया (प्रयास ${attempt}) -> UID ${targetUID}`);
            return true;
        } catch (err) {
            if (attempt < CONFIG.maxSendRetries) {
                emitLog(`⚠️ प्रयास ${attempt} विफल (${err.message})—दोबारा कोशिश...`, 'warn');
                await sleep(CONFIG.retryBackoffMs);
            } else {
                throw err;
            }
        }
    }

    return false;
}

// ============================================================================
// 7. OPTIONAL BROWSER CALL / JOIN BRIDGE (PUPPETEER)
// ============================================================================

function findSystemChromeExecutable() {
    for (const candidate of CONFIG.chromeCandidates) {
        if (fs.existsSync(candidate)) {
            return candidate;
        }
    }
    return null;
}

async function injectBrowserCookies(page, cookiesList) {
    if (!Array.isArray(cookiesList) || cookiesList.length === 0) {
        return false;
    }

    const formatted = [];
    for (const item of cookiesList) {
        const name = item && (item.key || item.name);
        const value = item && item.value !== undefined && item.value !== null ? String(item.value) : '';
        if (!name || !value) continue;

        for (const domain of CONFIG.cookieDomains) {
            formatted.push({
                name,
                value,
                domain,
                path: '/',
                secure: true,
                httpOnly: name === 'xs' || name === 'c_user' ? false : Boolean(item.httpOnly),
                sameSite: 'None'
            });
        }
    }

    if (formatted.length === 0) {
        return false;
    }

    await page.setCookie(...formatted);
    return true;
}

async function installWebAudioCallBridge(page) {
    try {
        await page.evaluateOnNewDocument(() => {
            window.__rkAudioCtx = null;
            window.__rkAudioDest = null;

            function ensureGraph() {
                if (!window.__rkAudioCtx) {
                    const AudioContextClass = window.AudioContext || window.webkitAudioContext;
                    if (AudioContextClass) {
                        window.__rkAudioCtx = new AudioContextClass();
                        window.__rkAudioDest = window.__rkAudioCtx.createMediaStreamDestination();
                    }
                }
                if (window.__rkAudioCtx && window.__rkAudioCtx.state === 'suspended') {
                    window.__rkAudioCtx.resume().catch(() => {});
                }
                return window.__rkAudioDest ? window.__rkAudioDest.stream : null;
            }

            const originalGetUserMedia =
                navigator.mediaDevices && typeof navigator.mediaDevices.getUserMedia === 'function'
                    ? navigator.mediaDevices.getUserMedia.bind(navigator.mediaDevices)
                    : null;

            if (navigator.mediaDevices) {
                navigator.mediaDevices.getUserMedia = async function (constraints) {
                    const stream = ensureGraph();
                    if (constraints && constraints.audio && stream && stream.getAudioTracks().length > 0) {
                        return stream;
                    }
                    if (originalGetUserMedia) {
                        return originalGetUserMedia(constraints);
                    }
                    throw new Error('Audio stream उपलब्ध नहीं है');
                };
            }

            window.__rkPlayMp3Base64 = async function (base64Mp3) {
                const stream = ensureGraph();
                if (!window.__rkAudioCtx || !window.__rkAudioDest || !stream) {
                    return false;
                }

                const binary = atob(base64Mp3);
                const bytes = new Uint8Array(binary.length);
                for (let i = 0; i < binary.length; i++) {
                    bytes[i] = binary.charCodeAt(i);
                }

                const decoded = await window.__rkAudioCtx.decodeAudioData(bytes.buffer.slice(0));
                const source = window.__rkAudioCtx.createBufferSource();
                source.buffer = decoded;

                const gain = window.__rkAudioCtx.createGain();
                gain.gain.value = 2.4;

                source.connect(gain);
                gain.connect(window.__rkAudioDest);
                gain.connect(window.__rkAudioCtx.destination);

                return new Promise((resolve) => {
                    source.onended = () => resolve(true);
                    source.start(0);
