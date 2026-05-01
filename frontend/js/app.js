
        // ── Config ──────────────────────────────────────────────────────────────────
        const API = 'http://localhost:8000';

        // ── State ────────────────────────────────────────────────────────────────────
        const state = {
            imageFile: null,
            imageUrl: null,
            naturalW: 0,
            naturalH: 0,
            ocrMarkdown: '',
            totalBlocks: 0,
            totalNodes: 0,
            activeNodeIndex: -1,
            allBboxBlocks: [],          // flat list from all source nodes
            nodesBboxBlocks: [],        // per-node bbox blocks [ [...], [...] ]
            isIngested: false,
            debugBboxes: false,
        };

        // ── Tab switching ────────────────────────────────────────────────────────────
        function switchTab(tab) {
            const isOcr = tab === 'ocr';
            document.getElementById('tab-ocr').classList.toggle('active', isOcr);
            document.getElementById('tab-paste').classList.toggle('active', !isOcr);
            document.getElementById('upload-btn').style.display = isOcr ? '' : 'none';

            // Show / hide panes
            const dropZoneEl = document.getElementById('drop-zone');
            const viewerWrapEl = document.getElementById('viewer-wrap');
            const pastePaneEl = document.getElementById('paste-pane');

            if (isOcr) {
                // Restore whichever OCR state was active
                pastePaneEl.classList.remove('visible');
                if (state.isIngested && state.imageUrl) {
                    viewerWrapEl.style.display = 'flex';
                    dropZoneEl.style.display = 'none';
                } else {
                    dropZoneEl.style.display = 'flex';
                    viewerWrapEl.style.display = 'none';
                }
            } else {
                dropZoneEl.style.display = 'none';
                viewerWrapEl.style.display = 'none';
                pastePaneEl.classList.add('visible');
            }
        }

        // ── View-mode switcher (Scan / Digital) ──────────────────────────────────────
        let _digitalRO = null; // ResizeObserver for the digital page

        function switchView(mode) {
            const isDigital = mode === 'digital';
            document.getElementById('vbtn-scan').classList.toggle('active', !isDigital);
            document.getElementById('vbtn-digital').classList.toggle('active', isDigital);

            const canvasWrap = document.getElementById('canvas-wrap');
            const digitalView = document.getElementById('digital-view');

            if (isDigital) {
                canvasWrap.style.display = 'none';
                digitalView.classList.add('show');
                // Render/re-render if we have blocks
                if (state.ocrBlocks && state.ocrBlocks.length) {
                    _doRenderDigital();
                }
            } else {
                digitalView.classList.remove('show');
                canvasWrap.style.display = '';
            }
        }

        function renderDigitalView(blocks, imgW, imgH) {
            // Store for later re-renders (resize)
            state.ocrBlocks = blocks;
            state.naturalW = imgW;
            state.naturalH = imgH;

            // Show digital-empty placeholder until user clicks Digital tab
            // But auto-switch if they're already on Digital tab
            const vBtnDigital = document.getElementById('vbtn-digital');
            if (vBtnDigital && vBtnDigital.classList.contains('active')) {
                _doRenderDigital();
            }
        }

        function _doRenderDigital() {
            const blocks = state.ocrBlocks || [];
            const imgW = state.naturalW;
            const imgH = state.naturalH;
            if (!imgW || !imgH || !blocks.length) return;

            const emptyEl = document.getElementById('digital-empty');
            const page = document.getElementById('digital-page');
            if (emptyEl) emptyEl.style.display = 'none';

            // Size the page to fill the scroll container at natural aspect ratio
            const container = document.getElementById('digital-view');
            const availW = container.clientWidth - 40;   // 20px padding each side
            const scale = availW / imgW;
            const pageW = availW;
            const pageH = Math.round(imgH * scale);

            page.style.width = pageW + 'px';
            page.style.height = pageH + 'px';
            page.innerHTML = '';                             // clear previous render

            // Inject Noto Sans for Unicode/Indic support
            if (!document.getElementById('noto-font-link')) {
                const link = document.createElement('link');
                link.id = 'noto-font-link';
                link.rel = 'stylesheet';
                link.href = 'https://fonts.googleapis.com/css2?family=Noto+Sans:wght@400;700&family=Noto+Sans+Malayalam:wght@400;700&display=swap';
                document.head.appendChild(link);
            }

            // Offscreen canvas for precise text measurement
            const measureCtx = document.createElement('canvas').getContext('2d');

            blocks.forEach(block => {
                const { x, y, width, height } = block.bbox;
                const conf = block.confidence ?? 1;

                const el = document.createElement('div');
                el.className = 'd-block';

                // Pixel position on the scaled page
                const px = x * scale;
                const py = y * scale;
                const pw = width * scale;
                const ph = height * scale;

                el.style.left = px + 'px';
                el.style.top = py + 'px';
                el.style.width = pw + 'px';
                el.style.height = ph + 'px';
                el.style.overflow = 'hidden';

                // Font size: 78% of bbox pixel height so descenders fit
                const fontSize = Math.max(6, Math.round(ph * 0.78));
                el.style.fontSize = fontSize + 'px';
                el.style.lineHeight = '1';

                // ── Horizontal fit: measure text width, then scaleX to fill bbox ──
                measureCtx.font = `${block.block_type === 'heading' ? 'bold ' : ''}${fontSize}px Noto Sans, system-ui, sans-serif`;
                const textW = measureCtx.measureText(block.text).width;
                if (textW > 0 && pw > 0) {
                    const fitRatio = Math.min(pw / textW, 2.5); // cap at 2.5× stretch
                    if (Math.abs(fitRatio - 1) > 0.05) {        // only apply if notable
                        el.style.transformOrigin = 'left top';
                        el.style.transform = `scaleX(${fitRatio.toFixed(4)})`;
                        // Compensate: actual visual width = pw, so no overflow
                        el.style.width = (pw / fitRatio) + 'px';
                    }
                }

                // Confidence colouring
                if (conf < 0.35) {
                    el.classList.add('very-low-conf');
                } else if (conf < 0.65) {
                    el.classList.add('low-conf');
                }
                if (block.block_type === 'heading') el.classList.add('heading');

                el.textContent = block.text;
                el.title = `#${blocks.indexOf(block)} | type: ${block.block_type} | conf: ${(conf * 100).toFixed(1)}%`;

                page.appendChild(el);
            });

            // Re-render on resize so positions stay accurate
            if (_digitalRO) _digitalRO.disconnect();
            _digitalRO = new ResizeObserver(() => {
                if (document.getElementById('vbtn-digital').classList.contains('active')) {
                    _doRenderDigital();
                }
            });
            _digitalRO.observe(container);
        }

        // ── Paste text ingest ─────────────────────────────────────────────────────────
        async function submitPaste() {
            const text = document.getElementById('paste-textarea').value.trim();
            const label = document.getElementById('paste-source').value.trim() || 'manual-paste';

            if (!text) { toast('Please paste some text first.', 'error'); return; }

            const btn = document.getElementById('paste-ingest-btn');
            btn.disabled = true;
            btn.innerHTML = '<div class="spinner"></div> Ingesting…';

            try {
                const resp = await fetch(`${API}/ingest/markdown`, {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({ markdown: text, source_label: label }),
                });
                if (!resp.ok) {
                    const err = await resp.json().catch(() => ({}));
                    throw new Error(err.detail || `HTTP ${resp.status}`);
                }
                const data = await resp.json();
                state.isIngested = true;

                // Enable query
                queryInput.disabled = false;
                sendBtn.disabled = false;

                toast(`✓ Ingested "${label}" — ${data.nodes_total} nodes (${data.nodes_leaf} leaf)`, 'success');
                document.getElementById('welcome-card') && (document.getElementById('welcome-card').style.display = 'none');

                // Add a small ingested card to query body
                const card = document.createElement('div');
                card.className = 'answer-card';
                card.style.cssText = 'border-color:rgba(139,92,246,0.4);background:var(--purple-dim)';
                card.innerHTML = `
      <div class="answer-header" style="background:rgba(139,92,246,0.08)">
        <span>📝</span>
        <span style="font-size:12px;font-weight:600;color:var(--purple)">Text Ingested</span>
        <span class="model-tag">${data.nodes_leaf} leaf nodes → Pinecone</span>
      </div>
      <div class="answer-text" style="font-size:12px;color:var(--text-2)">
        <strong style="color:var(--purple)">${escapeHtml(label)}</strong> indexed successfully.<br/>
        ${data.nodes_total} nodes total · ${data.nodes_leaf} embedded to Pinecone.<br/>
        You can now query it using the input below.
      </div>`;
                queryBody.appendChild(card);
                queryBody.scrollTop = queryBody.scrollHeight;
                queryInput.focus();

            } catch (err) {
                toast(err.message, 'error');
            } finally {
                btn.disabled = false;
                btn.innerHTML = '⬆ Ingest Text';
            }
        }

        // ── Dom refs ─────────────────────────────────────────────────────────────────
        const dropZone = document.getElementById('drop-zone');
        const fileInput = document.getElementById('file-input');
        const ingestOverlay = document.getElementById('ingest-overlay');
        const viewerWrap = document.getElementById('viewer-wrap');
        const docImage = document.getElementById('doc-image');
        const bboxCanvas = document.getElementById('bbox-canvas');
        const ctx = bboxCanvas.getContext('2d');
        const queryInput = document.getElementById('query-input');
        const sendBtn = document.getElementById('send-btn');
        const queryBody = document.getElementById('query-body');
        const progressBar = document.getElementById('progress-bar');

        // ── Health check ─────────────────────────────────────────────────────────────
        async function checkHealth() {
            const pill = document.getElementById('status-pill');
            const txt = document.getElementById('status-text');
            try {
                const r = await fetch(`${API}/health`, { signal: AbortSignal.timeout(4000) });
                if (r.ok) {
                    pill.className = 'status-pill online';
                    txt.textContent = 'Backend online';
                } else {
                    throw new Error();
                }
            } catch {
                pill.className = 'status-pill error';
                txt.textContent = 'Backend offline';
            }
        }
        checkHealth();
        setInterval(checkHealth, 30000);

        // ── Drag & drop ───────────────────────────────────────────────────────────────
        dropZone.addEventListener('dragover', e => { e.preventDefault(); dropZone.classList.add('dragging'); });
        dropZone.addEventListener('dragleave', () => dropZone.classList.remove('dragging'));
        dropZone.addEventListener('drop', e => {
            e.preventDefault();
            dropZone.classList.remove('dragging');
            const file = e.dataTransfer.files[0];
            if (file) handleFile(file);
        });

        fileInput.addEventListener('change', e => {
            if (e.target.files[0]) handleFile(e.target.files[0]);
        });

        // ── Progress Engine ───────────────────────────────────────────────────────────
        const STAGES = [
            { id: 'stage-0', pct: [0, 8], dur: 3 },   // upload
            { id: 'stage-1', pct: [8, 18], dur: 35 },   // model load (slow 1st time)
            { id: 'stage-2', pct: [18, 45], dur: 6 },   // bbox detection
            { id: 'stage-3', pct: [45, 75], dur: 10 },   // text recognition
            { id: 'stage-4', pct: [75, 85], dur: 2 },   // node hierarchy
            { id: 'stage-5', pct: [85, 98], dur: 4 },   // embed + upsert
        ];

        const FUN_FACTS = [
            'Surya OCR uses a SegFormer encoder — the same family powering Google Street View text detection.',
            'Your index uses llama-text-embed-v2: a 4096-dim model truncated via Matryoshka embeddings to 1024-dim.',
            'LlamaIndex Parent-Child chunking lets the retriever fetch small precise nodes but return their full parent sections.',
            'Malayalam is one of the oldest Dravidian languages, with script dating back to the 13th century.',
            'MMR (Maximal Marginal Relevance) reranking ensures diverse source nodes — not just the most similar ones.',
            'Pinecone uses HNSW (Hierarchical Navigable Small World) graphs for sub-millisecond ANN search.',
            'Auto-Merging Retriever promotes leaf nodes to parents when ≥50% of siblings are also retrieved.',
            'The BART decoder in Surya is a sequence-to-sequence model, the same architecture used in early LLM translation.',
            'Archival Malayalam documents often use grantha script ligatures not found in modern Unicode ranges.',
            'Bounding box metadata stored with each node enables exact pixel-level source tracing back to the scan.',
        ];

        const progEngine = {
            _rafId: null, _timerInt: null, _factInt: null,
            _startTime: 0, _curPct: 0, _curStage: 0,
            _stageStartTime: 0, _stageDoneTimes: [],
            _factIdx: 0,

            _circumference: 326.7,

            start() {
                this._startTime = Date.now();
                this._curPct = 0;
                this._curStage = 0;
                this._stageStartTime = Date.now();
                this._stageDoneTimes = [];
                this._factIdx = 0;

                // Reset all stages to pending
                STAGES.forEach(s => {
                    const el = document.getElementById(s.id);
                    el.className = 'stage-item pending';
                    document.getElementById(s.id + '-t').textContent = '';
                });
                this._setRing(0);
                document.getElementById('prog-pct').textContent = '0%';
                document.getElementById('timer-elapsed').textContent = '0s';
                document.getElementById('timer-remaining').textContent = '~' + this._totalEst() + 's';
                this._activateStage(0);
                this._showFact(0);

                // Timers
                this._timerInt = setInterval(() => this._tickTimer(), 1000);
                this._factInt = setInterval(() => this._nextFact(), 5000);
                this._animFrame();
            },

            _totalEst() {
                return STAGES.reduce((s, x) => s + x.dur, 0);
            },

            _animFrame() {
                const stage = STAGES[this._curStage];
                if (!stage) return;
                const elapsed = (Date.now() - this._stageStartTime) / 1000;
                const [lo, hi] = stage.pct;
                // Ease: fast at start, slows near the end of the stage
                const t = Math.min(elapsed / stage.dur, 0.95);  // never reach 100% until server confirms
                const eased = t / (t + (1 - t) * 2);            // ease-out
                const target = lo + (hi - lo) * eased;
                if (target > this._curPct) {
                    this._curPct = target;
                    this._setRing(this._curPct);
                    document.getElementById('prog-pct').textContent = Math.round(this._curPct) + '%';
                }
                this._rafId = requestAnimationFrame(() => this._animFrame());
            },

            advanceStage() {
                const now = Date.now();
                const elapsed = ((now - this._stageStartTime) / 1000).toFixed(1);
                // Mark current done
                const el = document.getElementById(STAGES[this._curStage].id);
                el.className = 'stage-item done';
                el.querySelector('.stage-icon').textContent = '✓';
                document.getElementById(STAGES[this._curStage].id + '-t').textContent = elapsed + 's';
                // Next
                this._curStage++;
                if (this._curStage < STAGES.length) {
                    this._stageStartTime = now;
                    this._activateStage(this._curStage);
                }
            },

            complete() {
                cancelAnimationFrame(this._rafId);
                clearInterval(this._timerInt);
                clearInterval(this._factInt);
                // Mark all remaining as done
                for (let i = this._curStage; i < STAGES.length; i++) {
                    const el = document.getElementById(STAGES[i].id);
                    el.className = 'stage-item done';
                    el.querySelector('.stage-icon').textContent = '✓';
                }
                // Animate ring to 100%
                this._curPct = 100;
                this._setRing(100);
                document.getElementById('prog-pct').textContent = '100%';
                document.getElementById('timer-remaining').textContent = 'done ✓';
                document.getElementById('fun-fact-text').textContent = '✅ All done! Document indexed and ready to query.';
            },

            reset() {
                cancelAnimationFrame(this._rafId);
                clearInterval(this._timerInt);
                clearInterval(this._factInt);
                this._curPct = 0;
            },

            _setRing(pct) {
                const offset = this._circumference * (1 - pct / 100);
                document.getElementById('prog-ring-fill').style.strokeDashoffset = offset;
            },

            _activateStage(i) {
                const el = document.getElementById(STAGES[i].id);
                el.className = 'stage-item active';
                el.querySelector('.stage-icon').textContent = '⟳';
                el.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
            },

            _tickTimer() {
                const elapsed = Math.round((Date.now() - this._startTime) / 1000);
                document.getElementById('timer-elapsed').textContent = elapsed + 's';
                const totalEst = this._totalEst();
                const rem = Math.max(0, totalEst - elapsed);
                document.getElementById('timer-remaining').textContent = rem > 0 ? '~' + rem + 's' : 'finishing…';
            },

            _nextFact() {
                const el = document.getElementById('fun-fact-text');
                el.classList.add('fade');
                setTimeout(() => {
                    this._factIdx = (this._factIdx + 1) % FUN_FACTS.length;
                    el.textContent = FUN_FACTS[this._factIdx];
                    el.classList.remove('fade');
                }, 400);
            },

            _showFact(i) {
                document.getElementById('fun-fact-text').textContent = FUN_FACTS[i % FUN_FACTS.length];
            },

            // ── Public methods called by SSE event handler ──────────────────────

            /** Mark a stage done by its 0-based index (independent of _curStage). */
            markStageDone(i) {
                if (i >= STAGES.length) return;
                const now = Date.now();
                const el = document.getElementById(STAGES[i].id);
                if (el.classList.contains('done')) return;  // already done
                const elapsed = ((now - this._stageStartTime) / 1000).toFixed(1);
                el.className = 'stage-item done';
                el.querySelector('.stage-icon').textContent = '✓';
                document.getElementById(STAGES[i].id + '-t').textContent = elapsed + 's';
                // Advance internal cursor if needed so _animFrame stays in sync
                if (i >= this._curStage) {
                    this._curStage = i + 1;
                    this._stageStartTime = now;
                }
                // Advance ring to at least the end-pct of this stage
                const targetPct = STAGES[i].pct[1];
                if (this._curPct < targetPct) {
                    this._curPct = targetPct;
                    this._setRing(targetPct);
                    document.getElementById('prog-pct').textContent = Math.round(targetPct) + '%';
                }
            },

            /** Activate a stage row (gold glow, spinning icon) by 0-based index. */
            activateStageById(i) {
                if (i >= STAGES.length) return;
                const el = document.getElementById(STAGES[i].id);
                if (el.classList.contains('done')) return;
                el.className = 'stage-item active';
                el.querySelector('.stage-icon').textContent = '⟳';
                el.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
                this._curStage = i;
                this._stageStartTime = Date.now();
            },

            /** Override the fun-fact text with a real label from the server. */
            setFact(text) {
                const el = document.getElementById('fun-fact-text');
                el.classList.add('fade');
                setTimeout(() => {
                    el.textContent = text;
                    el.classList.remove('fade');
                }, 350);
            },
        };

        // ── File handling ─────────────────────────────────────────────────────────────
        async function handleFile(file) {
            const allowed = ['image/png', 'image/jpeg', 'image/webp', 'image/tiff'];
            if (!allowed.includes(file.type)) {
                toast('Unsupported file type. Use PNG, JPG, WEBP, or TIFF.', 'error');
                return;
            }

            state.imageFile = file;
            state.imageUrl = URL.createObjectURL(file);

            // Show rich progress overlay
            dropZone.style.display = 'none';
            ingestOverlay.classList.add('show');
            progEngine.start();

            try {
                // ── Step 1: POST file → get job_id immediately ─────────────────────
                const formData = new FormData();
                formData.append('file', file);
                const resp = await fetch(`${API}/ingest/file`, { method: 'POST', body: formData });
                if (!resp.ok) {
                    const err = await resp.json().catch(() => ({}));
                    throw new Error(err.detail || `HTTP ${resp.status}`);
                }
                const { job_id } = await resp.json();
                // Mark upload done (stage 0)
                progEngine.markStageDone(0);

                // ── Step 2: Stream real progress via SSE ───────────────────────────
                await new Promise((resolve, reject) => {
                    const es = new EventSource(`${API}/progress/${job_id}`);

                    // Map backend stage names → checklist index
                    const STAGE_MAP = {
                        'loading_models': 1,
                        'models_ready': 1,   // mark 1 done, activate 2
                        'ocr_running': 2,
                        'ocr_complete': 3,   // mark 2+3 done, activate 4
                        'building': 4,
                        'embedding': 5,
                    };

                    es.onmessage = (e) => {
                        let event;
                        try { event = JSON.parse(e.data); } catch { return; }

                        if (event.type === 'stage') {

                            if (event.stage === 'queued') {
                                progEngine.setFact('⏳ ' + event.label);
                            } else if (event.stage === 'loading_models') {
                                progEngine.activateStageById(1);
                                progEngine.setFact(event.label);
                            } else if (event.stage === 'models_ready') {
                                progEngine.markStageDone(1);
                                progEngine.activateStageById(2);
                            } else if (event.stage === 'ocr_running') {
                                progEngine.setFact(event.label);
                            } else if (event.stage === 'ocr_complete') {
                                progEngine.markStageDone(2);
                                progEngine.markStageDone(3);
                                progEngine.activateStageById(4);
                                progEngine.setFact(`${event.label} ✓`);
                            } else if (event.stage === 'building') {
                                progEngine.markStageDone(4);
                                progEngine.activateStageById(5);
                                progEngine.setFact(event.label);
                            } else if (event.stage === 'embedding') {
                                progEngine.setFact(event.label);
                            }

                        } else if (event.type === 'complete') {
                            es.close();
                            resolve(event);
                        } else if (event.type === 'error') {
                            es.close();
                            reject(new Error(event.message));
                        }
                    };

                    es.onerror = () => {
                        es.close();
                        reject(new Error('SSE connection lost'));
                    };
                }).then(async (data) => {
                    progEngine.complete();
                    await new Promise(r => setTimeout(r, 800)); // let user see 100%

                    state.totalBlocks = (data.blocks || []).length;
                    state.totalNodes = data.nodes_total;
                    state.isIngested = true;

                    // Show image + stats
                    await showImage(file, data);
                    ingestOverlay.classList.remove('show');
                    viewerWrap.style.display = 'flex';

                    document.getElementById('clear-doc-btn').style.display = '';
                    document.getElementById('zoom-fit-btn').style.display = '';
                    document.getElementById('ocr-drawer').style.display = '';

                    // Populate OCR drawer from the event data (no extra /ocr call)
                    if (data.markdown) {
                        state.ocrMarkdown = data.markdown;
                        document.getElementById('ocr-text').textContent = data.markdown;
                    }
                    if (data.blocks && data.blocks.length) {
                        state.ocrBlocks = data.blocks;
                        // Natural dimensions come from the now-loaded <img> element
                        const imgEl = document.getElementById('doc-image');
                        const nw = imgEl.naturalWidth || state.naturalW;
                        const nh = imgEl.naturalHeight || state.naturalH;
                        renderDigitalView(data.blocks, nw, nh);
                    }
                    const bCount = document.getElementById('stat-blocks');
                    if (bCount) bCount.textContent = `${state.totalBlocks} blocks`;

                    // Enable query
                    queryInput.disabled = false;
                    sendBtn.disabled = false;
                    queryInput.focus();

                    toast(`✓ Ingested ${data.nodes_total} nodes (${data.nodes_leaf} leaf) into Pinecone`, 'success');
                });

            } catch (err) {
                progEngine.reset();
                ingestOverlay.classList.remove('show');
                dropZone.style.display = 'flex';
                toast(err.message, 'error');
                console.error(err);
            }
        }

        async function fetchOcrMarkdown(file) {
            // No longer needed — OCR data now comes from the SSE complete event
            // Kept as a fallback for the /ocr-only tab
        }

        // ── Image viewer ──────────────────────────────────────────────────────────────
        function showImage(file, ingestData) {
            return new Promise((resolve) => {
                docImage.src = state.imageUrl;
                document.getElementById('doc-filename').textContent = file.name;
                document.getElementById('stat-nodes').textContent = `${ingestData.nodes_total} nodes`;
                document.getElementById('stat-pages').textContent = `${ingestData.documents ?? 1} page(s)`;

                docImage.onload = () => {
                    state.naturalW = docImage.naturalWidth;
                    state.naturalH = docImage.naturalHeight;
                    syncCanvas();
                    // Auto-draw all OCR blocks in debug mode if blocks available
                    if (state.ocrBlocks && state.ocrBlocks.length) {
                        drawAllBlocks();
                    }
                    resolve();
                };
            });
        }

        function syncCanvas() {
            const rect = docImage.getBoundingClientRect();
            const stage = document.getElementById('image-stage');
            const stageRect = stage.getBoundingClientRect();
            bboxCanvas.width = docImage.offsetWidth;
            bboxCanvas.height = docImage.offsetHeight;
            bboxCanvas.style.width = docImage.offsetWidth + 'px';
            bboxCanvas.style.height = docImage.offsetHeight + 'px';
        }

        function fitZoom() {
            document.getElementById('canvas-wrap').scrollTop = 0;
            document.getElementById('canvas-wrap').scrollLeft = 0;
        }

        // ── Debug: draw all OCR blocks ──────────────────────────────────────────────
        let _debugVisible = true;  // on by default so user immediately sees blocks

        function toggleDebugBboxes() {
            _debugVisible = !_debugVisible;
            const btn = document.getElementById('vbtn-debug');
            btn.classList.toggle('active', _debugVisible);
            if (_debugVisible) {
                drawAllBlocks();
            } else {
                clearBboxes();
            }
        }

        function drawAllBlocks() {
            if (!state.ocrBlocks || !state.ocrBlocks.length) return;
            syncCanvas();
            ctx.clearRect(0, 0, bboxCanvas.width, bboxCanvas.height);

            const scaleX = docImage.offsetWidth / state.naturalW;
            const scaleY = docImage.offsetHeight / state.naturalH;

            // Color map by block_type
            const COLORS = {
                heading: { fill: 'rgba(245,158,11,0.18)', stroke: '#f59e0b', label: '#b45309' },
                line: { fill: 'rgba(139,92,246,0.12)', stroke: '#8b5cf6', label: '#6d28d9' },
                default: { fill: 'rgba(99,102,241,0.12)', stroke: '#6366f1', label: '#4338ca' },
            };

            state.ocrBlocks.forEach((block, i) => {
                const b = block.bbox;
                if (!b) return;

                const x = b.x * scaleX;
                const y = b.y * scaleY;
                const w = b.width * scaleX;
                const h = b.height * scaleY;

                const type = block.block_type || 'line';
                const conf = block.confidence ?? 1;
                const color = COLORS[type] || COLORS.default;

                // Confidence-tint: low conf gets a red wash
                const isLowConf = conf < 0.5;
                const fillColor = isLowConf ? 'rgba(239,68,68,0.15)' : color.fill;
                const strokeColor = isLowConf ? '#ef4444' : color.stroke;
                const labelColor = isLowConf ? '#b91c1c' : color.label;

                // Fill rectangle
                ctx.fillStyle = fillColor;
                ctx.fillRect(x, y, w, h);

                // Stroke rectangle
                ctx.strokeStyle = strokeColor;
                ctx.lineWidth = type === 'heading' ? 2 : 1;
                ctx.strokeRect(x, y, w, h);

                // ── Top-left: block index + type label ──────────────────────
                const labelText = `#${i} ${type}`;
                const fontSize = Math.max(8, Math.min(11, h * 0.55));
                ctx.font = `bold ${fontSize}px JetBrains Mono, monospace`;
                const labelW = ctx.measureText(labelText).width + 4;

                // Label background pill
                ctx.fillStyle = strokeColor;
                ctx.beginPath();
                ctx.roundRect(x, y, labelW, fontSize + 4, 2);
                ctx.fill();

                // Label text
                ctx.fillStyle = '#fff';
                ctx.fillText(labelText, x + 2, y + fontSize + 1);

                // ── Top-right: confidence % ──────────────────────────────────
                const confText = `${Math.round(conf * 100)}%`;
                ctx.font = `${fontSize}px JetBrains Mono, monospace`;
                const confW = ctx.measureText(confText).width + 4;

                ctx.fillStyle = isLowConf ? '#ef4444' : 'rgba(0,0,0,0.55)';
                ctx.beginPath();
                ctx.roundRect(x + w - confW, y, confW, fontSize + 4, 2);
                ctx.fill();

                ctx.fillStyle = '#fff';
                ctx.fillText(confText, x + w - confW + 2, y + fontSize + 1);
            });
        }

        function drawBboxes(bboxBlocks, highlight = false) {
            syncCanvas();
            ctx.clearRect(0, 0, bboxCanvas.width, bboxCanvas.height);

            if (!bboxBlocks || bboxBlocks.length === 0) return;

            const scaleX = docImage.offsetWidth / state.naturalW;
            const scaleY = docImage.offsetHeight / state.naturalH;

            bboxBlocks.forEach((block, i) => {
                const b = block.bbox;
                if (!b) return;

                const x = b.x * scaleX;
                const y = b.y * scaleY;
                const w = b.width * scaleX;
                const h = b.height * scaleY;

                // Highlighted node blocks = gold; regular = purple
                ctx.fillStyle = highlight ? 'rgba(245,158,11,0.25)' : 'rgba(139,92,246,0.15)';
                ctx.strokeStyle = highlight ? '#f59e0b' : '#8b5cf6';
                ctx.lineWidth = highlight ? 2 : 1;
                ctx.fillRect(x, y, w, h);
                ctx.strokeRect(x, y, w, h);

                if (block.confidence > 0) {
                    const conf = Math.round(block.confidence * 100);
                    ctx.font = '9px JetBrains Mono, monospace';
                    ctx.fillStyle = highlight ? 'rgba(245,158,11,0.9)' : 'rgba(139,92,246,0.85)';
                    ctx.fillText(`${conf}%`, x + 3, y + 10);
                }
            });
        }

        function clearBboxes() {
            ctx.clearRect(0, 0, bboxCanvas.width, bboxCanvas.height);
        }

        // ── Source node bbox highlight ────────────────────────────────────────────────
        function highlightNode(idx) {
            state.activeNodeIndex = idx;

            document.querySelectorAll('.source-node').forEach((el, i) => {
                el.classList.toggle('active', i === idx);
            });

            const blocks = state.nodesBboxBlocks[idx] || [];
            if (blocks.length > 0) {
                drawBboxes(blocks, true);
                // Scroll image to first bbox
                if (state.naturalH > 0 && blocks[0].bbox) {
                    const scaleY = docImage.offsetHeight / state.naturalH;
                    const targetY = (blocks[0].bbox.y * scaleY) - 60;
                    document.getElementById('canvas-wrap').scrollTo({ top: Math.max(0, targetY), behavior: 'smooth' });
                }
            } else {
                clearBboxes();
                toast('No bounding boxes available for this source node', 'info');
            }
        }

        // ── OCR drawer ────────────────────────────────────────────────────────────────
        function toggleOcrDrawer() {
            const toggle = document.getElementById('ocr-toggle');
            const content = document.getElementById('ocr-content');
            toggle.classList.toggle('open');
            content.classList.toggle('open');
        }

        // ── Query submission ──────────────────────────────────────────────────────────
        function setQuery(el) {
            queryInput.value = el.textContent;
            queryInput.disabled = false;
            sendBtn.disabled = false;
            queryInput.focus();
        }

        queryInput.addEventListener('keydown', e => {
            if (e.key === 'Enter' && !e.shiftKey) {
                e.preventDefault();
                submitQuery();
            }
        });

        // Auto-resize textarea
        queryInput.addEventListener('input', () => {
            queryInput.style.height = 'auto';
            queryInput.style.height = Math.min(queryInput.scrollHeight, 120) + 'px';
        });

        async function submitQuery() {
            const q = queryInput.value.trim();
            if (!q) return;

            sendBtn.disabled = true;
            sendBtn.innerHTML = '<div class="spinner"></div>';
            progressBar.style.width = '30%';

            // Add query label
            const ql = document.createElement('div');
            ql.className = 'query-label';
            ql.innerHTML = `❝ ${escapeHtml(q)} ❞`;
            queryBody.appendChild(ql);
            queryBody.scrollTop = queryBody.scrollHeight;

            queryInput.value = '';
            queryInput.style.height = 'auto';

            // Hide welcome card
            const wc = document.getElementById('welcome-card');
            if (wc) wc.style.display = 'none';

            try {
                progressBar.style.width = '60%';
                const resp = await fetch(`${API}/query`, {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({ question: q, top_k: 12, mmr_threshold: 0.7 }),
                });

                progressBar.style.width = '90%';

                if (!resp.ok) {
                    const err = await resp.json().catch(() => ({}));
                    throw new Error(err.detail || `HTTP ${resp.status}`);
                }

                const data = await resp.json();
                renderAnswer(data);

            } catch (err) {
                const errCard = document.createElement('div');
                errCard.className = 'answer-card';
                errCard.innerHTML = `<div class="answer-text" style="color:var(--red)">⚠ ${escapeHtml(err.message)}</div>`;
                queryBody.appendChild(errCard);
                toast(err.message, 'error');
            } finally {
                progressBar.style.width = '0%';
                sendBtn.disabled = !state.isIngested;
                sendBtn.innerHTML = '▶';
                queryBody.scrollTop = queryBody.scrollHeight;
            }
        }

        function renderAnswer(data) {
            // Store bboxes per node
            state.nodesBboxBlocks = data.source_nodes.map(n => n.grounding || []);

            // Answer card
            const card = document.createElement('div');
            card.className = 'answer-card';
            card.innerHTML = `
    <div class="answer-header">
      <span style="font-size:16px">🤖</span>
      <span style="font-size:12px;font-weight:600;color:var(--gold)">Answer</span>
      <span class="model-tag">${escapeHtml(data.model)}</span>
    </div>
    <div class="answer-text">${escapeHtml(data.answer)}</div>
  `;
            queryBody.appendChild(card);

            // Source nodes
            if (data.source_nodes && data.source_nodes.length > 0) {
                const sourcesWrap = document.createElement('div');
                sourcesWrap.className = 'sources-wrap';
                sourcesWrap.innerHTML = `<div class="sources-title">📎 Source Nodes (${data.source_nodes.length})</div>`;

                data.source_nodes.forEach((node, idx) => {
                    const score = (node.score * 100).toFixed(1);
                    const page = node.page >= 0 ? `pg.${node.page + 1}` : '—';
                    const fname = node.source ? node.source.split(/[/\\]/).pop() : 'unknown';
                    const bbCount = (node.grounding || []).length;

                    const el = document.createElement('div');
                    el.className = 'source-node';
                    el.setAttribute('data-idx', idx);
                    el.innerHTML = `
        <div class="source-meta">
          <span class="source-score">${score}%</span>
          <span class="source-page">${page}</span>
          ${bbCount > 0 ? `<span class="source-bbox-count">📍 ${bbCount} region${bbCount > 1 ? 's' : ''}</span>` : ''}
          <span class="source-file">${escapeHtml(fname)}</span>
        </div>
        <div class="source-text">${escapeHtml(node.text)}</div>
      `;
                    el.addEventListener('click', () => highlightNode(idx));
                    sourcesWrap.appendChild(el);
                });

                queryBody.appendChild(sourcesWrap);

                // Auto-highlight the top node if it has bboxes
                if (state.nodesBboxBlocks[0] && state.nodesBboxBlocks[0].length > 0) {
                    setTimeout(() => highlightNode(0), 200);
                }
            }

            queryBody.scrollTop = queryBody.scrollHeight;
        }

        // ── Document reset ────────────────────────────────────────────────────────────
        function clearDocument() {
            state.imageFile = null;
            state.imageUrl = null;
            state.isIngested = false;
            docImage.src = '';
            clearBboxes();

            viewerWrap.style.display = 'none';
            document.getElementById('ocr-drawer').style.display = 'none';
            document.getElementById('clear-doc-btn').style.display = 'none';
            document.getElementById('zoom-fit-btn').style.display = 'none';
            dropZone.style.display = 'flex';

            queryInput.disabled = true;
            sendBtn.disabled = true;
            fileInput.value = '';
            toast('Document cleared', 'info');
        }

        function clearResults() {
            queryBody.innerHTML = '';
            const wc = document.createElement('div');
            wc.className = 'welcome-card';
            wc.id = 'welcome-card';
            wc.innerHTML = `
    <h3>StructuRAG Ready</h3>
    <p>Upload a Malayalam archival document to begin. The OCR pipeline will digitise it and index it for semantic retrieval. Bounding boxes will highlight the source regions in the scan.</p>
    <div class="hint-chips">
      <div class="hint-chip" onclick="setQuery(this)">Who was granted the land?</div>
      <div class="hint-chip" onclick="setQuery(this)">What is the survey number?</div>
      <div class="hint-chip" onclick="setQuery(this)">List all parties mentioned</div>
      <div class="hint-chip" onclick="setQuery(this)">What is the date of this document?</div>
    </div>
  `;
            queryBody.appendChild(wc);
            clearBboxes();
            state.activeNodeIndex = -1;
        }

        // ── Utilities ─────────────────────────────────────────────────────────────────
        function escapeHtml(str) {
            return String(str)
                .replace(/&/g, '&amp;')
                .replace(/</g, '&lt;')
                .replace(/>/g, '&gt;')
                .replace(/"/g, '&quot;');
        }

        function toast(msg, type = 'info') {
            const t = document.createElement('div');
            t.className = `toast toast-${type}`;
            t.textContent = msg;
            document.getElementById('toast-container').appendChild(t);
            setTimeout(() => t.remove(), 4000);
        }

        // Sync canvas on window resize
        window.addEventListener('resize', () => {
            if (state.imageUrl) {
                syncCanvas();
                if (state.activeNodeIndex >= 0) {
                    drawBboxes(state.nodesBboxBlocks[state.activeNodeIndex], true);
                }
            }
        });
    
