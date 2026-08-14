<script lang="ts">
	import { onMount, onDestroy } from 'svelte';
	import { ollamaStatusStore } from '$lib/stores/ollamaStore';
	import { settingsStore, API_BASE } from '$lib/stores/appState';
	import { X, Bot, Send, ChevronDown, CheckCircle2, AlertTriangle, RefreshCw, Square, Clock, Copy, Check } from 'lucide-svelte';

	interface Props {
		taskId: string;
		lawId: string;
		targetArticle: string;
		articleText?: string;
		taskTitle?: string;
		mode?: 'abrogation' | 'relations';
		onclose: () => void;
		onverified?: () => void;
	}
	let { taskId, lawId, targetArticle, articleText = '', taskTitle = '', mode, onclose, onverified }: Props = $props();

	let copiedText = $state(false);
	let copiedPrompt = $state(false);
	function copyResponseToClipboard(text: string) {
		navigator.clipboard.writeText(text);
		copiedText = true;
		setTimeout(() => (copiedText = false), 2000);
	}
	function copyPromptToClipboard(text: string) {
		navigator.clipboard.writeText(text);
		copiedPrompt = true;
		setTimeout(() => (copiedPrompt = false), 2000);
	}

	// State
	let selectedModel = $state(
		$settingsStore?.default_ollama_model || $ollamaStatusStore?.models?.[0] || 'llama3.1:latest'
	);
	let loading = $state(false);
	let response = $state<{
		model: string;
		verification?: any;
		references?: any[];
		relations?: any[];
		abrogation_info?: any;
		raw_response?: string;
	} | null>(null);
	let error = $state('');
	let sent = $state(false);

	const models = $derived($ollamaStatusStore?.models || []);

	// Auto-detect effective mode if not passed
	let effectiveMode = $derived(
		mode || (articleText.toUpperCase().includes('ABROGAT') ? 'abrogation' : 'relations')
	);

	// Prompt 1: Abrogation Verification
	const abrogationSystemPrompt = `Sei un sistema esperto di analisi giuridica ed estrazione strutturata delle abrogazioni normative per Civitas.

Il tuo compito e' analizzare il testo di un articolo normativo e la sua nota di vigenza per determinare se l'articolo e' stato abrogato e da quale legge speciale.

CAMPI OBBLIGATORI DA ESTRARRE:
- is_abrogated: boolean (true se l'articolo e' abrogato/soppresso, false altrimenti)
- repealing_law_title: string o null (titolo ufficiale pulito ed esatto della legge abrogante, es. "Legge 31 maggio 1995, n. 218")
- repealing_law_urn: string o null (URN NIR ufficiale se reperibile, altrimenti null o "non disponibile")
- repealing_source_article: string o null (SOLO l'articolo/comma specifico della legge abrogante se ESPRESSAMENTE menzionato nel testo, es. "Art. 73". SE L'ARTICOLO DELL'ATTO ABROGANTE NON E' CITATO O E' SOLO PRESUNTO/IPOTIZZATO, DEVI TASSATIVAMENTE RESTITUIRE null! NON SCRIVERE MAI "(ipotesi)", "(presunto)" O ALTRI COMMENTI A PAROLE!)
- abrogation_type: string ("ESPRESSA", "TACITA", "PARZIALE", "IMPLICITA" o "NESSUNA")
- confidence: float (0.0 - 1.0)
- explanation: string (spiegazione sintetica, chiara ed oggettiva dei fatti e delle note di vigenza)

REGOLE TASSATIVE DI FORMATTAZIONE:
1. Rispondi ESCLUSIVAMENTE con UN SOLO OGGETTO JSON valido.
2. NON INCLUDERE ALCUN TESTO PRIMA O DOPO IL JSON (assolutamente NIENTE "Ecco il risultato...", NIENTE "Nota:...").
3. Se un dato non e' presente o non e' certo (like repealing_source_article), imposta il valore a null. Non aggiungere mai testo ipotetico!`;

	// Prompt 2: Relations & Reference Extraction (Official Prompt v1 from YAML)
	const relationsSystemPrompt = `Sei un componente di estrazione strutturata di un sistema di rappresentazione della normativa italiana.

Il tuo compito e' identificare ESCLUSIVAMENTE le relazioni esplicitamente espresse nel testo fornito tra la disposizione corrente e altre disposizioni, atti normativi o classi di norme.

TASSONOMIA:
- REFERENCE (GENERIC, DEFINITION, PROCEDURAL, CRITERIA)
- APPLICATION (DIRECT, COMPATIBLE, RESIDUAL, ADAPTED)
- PRECEDENCE (EXCEPTION, DEROGATION, WITHOUT_PREJUDICE, EXCLUSION, EXPRESS_PRIORITY)
- CONDITION (CASES, REQUIREMENTS, LIMIT, SUBJECT_TO)
- AMENDMENT (ABROGATION, REPLACEMENT, MODIFICATION, INSERTION, DELETION, EXTENSION, SUSPENSION, AUTHENTIC_INTERPRETATION, RESTORATION)
- DOCUMENTARY (EDITORIAL_NOTE, PUBLICATION_NOTICE)

REGOLE TASSATIVE PER AVVERTENZE E NOTE EDITORIALI:
1. I riferimenti normativi contenuti all'interno di AVVERTENZE, NOTE REDAZIONALI o avvisi di pubblicazione (es. "AVVERTENZA: Il testo delle note qui pubblicato e' stato redatto ai sensi dell'art. 10, comma 3... D.P.R. 1092/1985") NON SONO rinvii normativi della disposizione legislativa.
2. Per qualsiasi citazione proveniente da un'avvertenza o nota editoriale, DEVI TASSATIVAMENTE impostare:
   - "family": "DOCUMENTARY"
   - "type": "EDITORIAL_NOTE" (oppure "PUBLICATION_NOTICE")
   - "qualifiers": {"is_normative": false, "domain": "DOCUMENTARY"}
   - "explanation": "Nota o avvertenza editoriale di pubblicazione (priva di effetti normativi sulla disposizione)."
3. MAI classificare le avvertenze o note di pubblicazione come "REFERENCE" o "GENERIC"!

REGOLE TASSATIVE DI TARGET RESOLUTION:
1. Ogni qual volta nel testo compare la menzione o citazione di un articolo specifico (es. "art. 3", "articolo 5", "secondo comma dell'art. 3"), DEVI ESTRARRE OBBLIGATORIAMENTE il riferimento normativo numerico.
2. Il campo target.provision.article DEVE CONTENERE TASSATIVAMENTE il numero dell'articolo identificato (es. "Art. 3", "Art. 5"). SE L'ARTICOLO NON E' CITATO O NON E' NOTO, IMPOSTALO A null. MAI SCRIVERE "(ipotesi)", "(presunto)" O ALTRI COMMENTI A PAROLE!
3. Rispondi ESCLUSIVAMENTE con UN SOLO OGGETTO JSON valido avente la chiave "relations": [...]. NON INCLUDERE ALCUN TESTO PRIMA O DOPO IL JSON!`;

	let systemPromptPreview = $derived(
		effectiveMode === 'abrogation' ? abrogationSystemPrompt : relationsSystemPrompt
	);

	const userPromptPreview = $derived(
		`Testo Disposizione Normativa:\n"${articleText || ''}"\n\nArticolo in esame: ${targetArticle}\nTitolo dell'Atto: ${taskTitle}`
	);



	let abortController: AbortController | null = null;
	let elapsedSeconds = $state(0);
	let responseTimeSeconds = $state<number | null>(null);
	let timerInterval: any = null;
	let timeoutId: any = null;
	let pollingInterval: any = null;

	const TIMEOUT_SECONDS = 180;

	function stopTimers() {
		if (timerInterval) {
			clearInterval(timerInterval);
			timerInterval = null;
		}
		if (timeoutId) {
			clearTimeout(timeoutId);
			timeoutId = null;
		}
		if (pollingInterval) {
			clearInterval(pollingInterval);
			pollingInterval = null;
		}
	}

	function cancelRequest() {
		stopTimers();
		if (abortController) {
			abortController.abort();
			abortController = null;
		}
		loading = false;
		sent = false;
		error = 'Richiesta annullata dall\'utente.';
	}

	async function checkJobStatus() {
		try {
			const res = await fetch(`${API_BASE}/task-article-llm-status?task_id=${encodeURIComponent(taskId)}&target_article=${encodeURIComponent(targetArticle)}`);
			if (!res.ok) return;
			const data = await res.json();

			if (data.status === 'IN_PROGRESS') {
				loading = true;
				sent = true;
				if (data.model) selectedModel = data.model;
				if (data.elapsed !== undefined && data.elapsed > elapsedSeconds) {
					elapsedSeconds = Math.floor(data.elapsed);
				}
				if (elapsedSeconds >= TIMEOUT_SECONDS) {
					stopTimers();
					loading = false;
					error = `⏱️ TIMEOUT OLLAMA (${TIMEOUT_SECONDS}s): Il modello "${selectedModel}" non ha risposto entro ${TIMEOUT_SECONDS} secondi. L'elaborazione è stata arrestata per evitare blocchi.`;
					return;
				}
				if (!pollingInterval) {
					pollingInterval = setInterval(checkJobStatus, 1500);
				}
			} else if (data.status === 'COMPLETED') {
				stopTimers();
				loading = false;
				sent = true;
				response = data;
				onverified?.();
			} else if (data.status === 'ERROR') {
				stopTimers();
				loading = false;
				sent = true;
				error = data.error || 'Errore durante l\'elaborazione in background con Ollama.';
			}
		} catch (e) {
			// Fail quietly
		}
	}

	onMount(() => {
		checkJobStatus();
	});

	onDestroy(() => {
		stopTimers();
	});

	async function sendVerification() {
		if (!selectedModel) return;
		if (abortController) {
			abortController.abort();
		}
		stopTimers();

		abortController = new AbortController();
		elapsedSeconds = 0;
		responseTimeSeconds = null;
		loading = true;
		error = '';
		sent = true;

		// Start live timer
		const startTime = Date.now();
		timerInterval = setInterval(() => {
			elapsedSeconds = Math.floor((Date.now() - startTime) / 1000);
		}, 1000);

		// Start automatic 90-second timeout
		timeoutId = setTimeout(() => {
			if (loading) {
				stopTimers();
				loading = false;
				error = `⏱️ TIMEOUT OLLAMA (${TIMEOUT_SECONDS}s): Il modello "${selectedModel}" non ha risposto entro ${TIMEOUT_SECONDS} secondi. La richiesta è stata interrotta per evitare blocchi. Puoi riprovare con un modello più veloce (es. llama3.2:1b).`;
			}
		}, TIMEOUT_SECONDS * 1000);

		try {
			const endpoint = effectiveMode === 'abrogation'
				? `${API_BASE}/verify-abrogation-llm`
				: `${API_BASE}/extract-normative-relations-llm`;

			const payload = effectiveMode === 'abrogation'
				? {
						task_id: taskId,
						law_id: lawId,
						target_article: targetArticle,
						model: selectedModel
				  }
				: {
						task_id: taskId,
						target_article: targetArticle,
						text_to_analyze: articleText,
						model: selectedModel
				  };

			const res = await fetch(endpoint, {
				method: 'POST',
				headers: { 'Content-Type': 'application/json' },
				body: JSON.stringify(payload),
				signal: abortController.signal
			});

			const resText = await res.text();
			let data: any = {};
			try {
				data = JSON.parse(resText);
			} catch (e) {
				data = { detail: `Risposta backend non valida (HTTP ${res.status}): ${resText.substring(0, 150)}` };
			}

			if (res.ok && (data.status === 'job_started' || data.status === 'in_progress')) {
				// Job started in background on backend! Start polling immediately
				pollingInterval = setInterval(checkJobStatus, 1500);
			} else if (res.ok && data.status === 'success') {
				stopTimers();
				loading = false;
				responseTimeSeconds = Number(((Date.now() - startTime) / 1000).toFixed(1));
				response = data;
				onverified?.();
			} else {
				stopTimers();
				loading = false;
				error = data.detail || data.message || 'Errore durante l\'elaborazione con Ollama.';
			}
		} catch (err: any) {
			if (err.name === 'AbortError') {
				if (!error) {
					error = 'Invio annullato dall\'utente.';
				}
			} else {
				error = `Impossibile raggiungere il backend: ${err.message}`;
			}
			stopTimers();
			loading = false;
		}
	}

	function getConfidenceColor(confidence: string) {
		if (confidence === 'HIGH') return 'text-emerald-800 bg-emerald-50 border-emerald-300';
		if (confidence === 'MEDIUM') return 'text-amber-900 bg-amber-50 border-amber-300';
		return 'text-rose-900 bg-rose-50 border-rose-300';
	}
</script>

<!-- Modal Overlay -->
<div class="fixed inset-0 z-[60] flex items-end sm:items-center justify-center p-4 bg-black/50 backdrop-blur-xs animate-in fade-in">
	<div class="bg-white rounded-2xl w-full max-w-2xl max-h-[90vh] flex flex-col border border-[#E7DFD5] shadow-2xl overflow-hidden">

		<!-- Header (Civitas Palette) -->
		<div class="px-5 py-4 border-b border-[#E7DFD5] bg-[#FAF6F0] flex items-center justify-between gap-3 shrink-0">
			<div class="flex items-center gap-2.5">
				<div class="p-2 rounded-xl bg-[#F5EBE6] border border-[#E7DFD5] text-[#7A2222]">
					<Bot class="w-4 h-4" />
				</div>
				<div>
					<h3 class="text-sm font-bold font-display text-[#7A2222]">
						{effectiveMode === 'relations' ? '🤖 Estrazione Rinvii & Relazioni Normative (Prompt v1)' : 'Verifica Abrogazione con Ollama'}
					</h3>
					<p class="text-[11px] text-[#78716C] font-mono">{targetArticle} — {taskTitle}</p>
				</div>
			</div>
			<button
				onclick={onclose}
				class="p-1.5 rounded-xl text-[#78716C] hover:text-[#1C1917] hover:bg-[#E7DFD5]/60 transition-all"
			>
				<X class="w-4 h-4" />
			</button>
		</div>

		<!-- Chat Body -->
		<div class="flex-1 overflow-y-auto p-5 space-y-4 min-h-0 select-text cursor-text">



			<!-- User Bubble: Prompt Preview (Civitas Terracotta Brand Color) -->
			{#if !sent || loading || response || error}
				<div class="flex justify-end select-text">
					<div class="max-w-[85%] space-y-1">
						<div class="flex items-center justify-between gap-2 pr-1">
							<p class="text-[10px] text-[#78716C] font-semibold">Tu (messaggio inviato)</p>
							<button
								onclick={() => copyPromptToClipboard(`${systemPromptPreview}\n\n${userPromptPreview}`)}
								class="px-2 py-0.5 text-[10px] font-bold text-[#7A2222] bg-white border border-[#E7DFD5] rounded-md hover:bg-[#F5EBE6] transition-colors inline-flex items-center gap-1 cursor-pointer shadow-2xs"
								title="Copia l'intero testo del prompt inviato negli appunti"
							>
								{#if copiedPrompt}
									<Check class="w-3 h-3 text-emerald-600" />
									<span class="text-emerald-700">Copiato!</span>
								{:else}
									<Copy class="w-3 h-3 text-[#7A2222]" />
									<span>Copia Prompt</span>
								{/if}
							</button>
						</div>
						<div class="bg-[#7A2222] text-white rounded-2xl rounded-tr-xs px-4 py-3 text-xs leading-relaxed shadow-xs space-y-2 select-text cursor-text selection:bg-amber-300 selection:text-black" style="user-select: text !important; -webkit-user-select: text !important;">
							<div class="bg-[#631B1B]/80 rounded-xl p-2.5 border border-amber-200/20 text-[11px] select-text cursor-text" style="user-select: text !important; -webkit-user-select: text !important;">
								<p class="font-bold text-amber-200 text-[10px] uppercase tracking-wide mb-1 select-text">Istruzione di Sistema (Prompt Ufficiale YAML):</p>
								<pre class="text-[#FAF6F0] font-sans text-[11px] leading-relaxed whitespace-pre-wrap max-h-48 overflow-y-auto pr-1 select-text cursor-text selection:bg-amber-300 selection:text-black" style="user-select: text !important; -webkit-user-select: text !important;">{systemPromptPreview}</pre>
							</div>

							<div class="select-text cursor-text" style="user-select: text !important; -webkit-user-select: text !important;">
								<p class="font-bold text-[#F5EBE6] text-[10px] uppercase tracking-wide mb-1 select-text">Prompt Normativo:</p>
								<pre class="whitespace-pre-wrap font-sans text-[11px] leading-relaxed text-[#FAF6F0] select-text cursor-text selection:bg-amber-300 selection:text-black" style="user-select: text !important; -webkit-user-select: text !important;">{userPromptPreview}</pre>
							</div>
						</div>
					</div>
				</div>
			{/if}

			<!-- Loading indicator with Live Timer & Cancel Button -->
			{#if loading && !response}
				<div class="flex justify-start">
					<div class="max-w-[85%] space-y-1">
						<div class="flex items-center justify-between gap-2 pr-1">
							<p class="text-[10px] text-[#78716C] font-semibold pl-1">{selectedModel}</p>
							<span class="text-[10px] font-mono font-bold {elapsedSeconds >= 90 ? 'text-amber-800 bg-amber-100 border-amber-300' : 'text-[#7A2222] bg-[#F5EBE6] border-[#E7DFD5]'} px-2 py-0.5 rounded border inline-flex items-center gap-1">
								<Clock class="w-3 h-3 animate-pulse" />
								{elapsedSeconds}s / max {TIMEOUT_SECONDS}s
							</span>
						</div>

						{#if elapsedSeconds >= 90}
							<div class="bg-amber-50 border border-amber-300 rounded-xl px-3 py-2 text-[11px] text-amber-900 flex items-center gap-2 animate-in fade-in">
								<AlertTriangle class="w-4 h-4 text-amber-600 shrink-0" />
								<span>⚠️ L'elaborazione sta impiegando più di 90s. Il modello potrebbe essere occupato o su hardware carico. L'attesa prosegue fino a {TIMEOUT_SECONDS}s...</span>
							</div>
						{/if}

						<div class="bg-[#FAF6F0] border border-[#E7DFD5] rounded-2xl rounded-tl-xs px-4 py-3 flex items-center justify-between gap-3 text-xs text-[#78716C]">
							<div class="flex items-center gap-2">
								<RefreshCw class="w-3.5 h-3.5 animate-spin text-[#7A2222] shrink-0" />
								<span class="italic text-[#57534E]">Il modello sta analizzando il testo normativo... ({elapsedSeconds}s)</span>
							</div>
							<button
								onclick={cancelRequest}
								class="px-2.5 py-1 text-[11px] font-bold rounded-lg bg-rose-100 text-rose-900 border border-rose-300 hover:bg-rose-200 transition-colors inline-flex items-center gap-1 shrink-0 cursor-pointer shadow-2xs active:scale-95"
							>
								<Square class="w-3 h-3 text-rose-700 fill-rose-700" /> Annulla
							</button>
						</div>
					</div>
				</div>
			{/if}

			<!-- Error Bubble -->
			{#if error}
				<div class="flex justify-start select-text">
					<div class="max-w-[85%] select-text">
						<p class="text-[10px] text-[#78716C] font-semibold pl-1 mb-1">Ollama</p>
						<div class="bg-rose-50 border border-rose-200 rounded-2xl rounded-tl-xs px-4 py-3 space-y-1 select-text cursor-text">
							<div class="flex items-center gap-1.5 text-xs font-bold text-rose-800">
								<AlertTriangle class="w-3.5 h-3.5 text-rose-600 shrink-0" />
								Stato Richiesta / Avviso Backend
							</div>
							<p class="text-xs text-rose-700 font-mono leading-relaxed select-text cursor-text">{error}</p>
						</div>
					</div>
				</div>
			{/if}

			<!-- Response Bubble -->
			{#if response}
				{@const rels = response.relations || response.references || []}
				{@const v = response.verification}
				{@const confidence = v?.confidence || 'MEDIUM'}
				<div class="flex justify-start select-text">
					<div class="max-w-[90%] space-y-1 select-text">
						<div class="flex items-center justify-between gap-2 pr-1">
							<p class="text-[10px] text-[#78716C] font-semibold pl-1">{response.model}</p>
							<div class="flex items-center gap-1.5">
								<button
									onclick={() => copyResponseToClipboard(JSON.stringify(response?.relations || response?.references || response?.raw_response || v, null, 2))}
									class="px-2 py-0.5 text-[10px] font-bold text-[#7A2222] bg-white border border-[#E7DFD5] rounded-md hover:bg-[#F5EBE6] transition-colors inline-flex items-center gap-1 cursor-pointer shadow-2xs"
									title="Copia l'intero testo/JSON della risposta negli appunti"
								>
									{#if copiedText}
										<Check class="w-3 h-3 text-emerald-600" />
										<span class="text-emerald-700">Copiato!</span>
									{:else}
										<Copy class="w-3 h-3 text-[#7A2222]" />
										<span>Copia Risposta</span>
									{/if}
								</button>
								{#if responseTimeSeconds !== null}
									<span class="text-[10px] font-mono text-[#78716C] bg-white px-2 py-0.5 rounded border border-[#E7DFD5] inline-flex items-center gap-1">
										<Clock class="w-3 h-3 text-emerald-600" /> Risposto in {responseTimeSeconds}s
									</span>
								{/if}
							</div>
						</div>
						<div class="bg-[#FAF6F0] border border-[#E7DFD5] rounded-2xl rounded-tl-xs px-4 py-3 space-y-3 shadow-xs select-text cursor-text">

							<!-- Confidence / Summary Badge -->
							<div class="flex items-center gap-2 flex-wrap">
								<span class="text-[10px] font-bold uppercase tracking-wide text-[#78716C]">Esito Elaborazione LLM:</span>
								<span class="px-2 py-0.5 text-[10px] font-bold rounded-md border {getConfidenceColor(confidence)}">
									{rels.length > 0 ? `✓ Estratte ${rels.length} Relazioni Normative` : confidence}
								</span>
								{#if v?.is_repealed !== undefined}
									<span class="px-2 py-0.5 text-[10px] font-bold rounded-md border {v.is_repealed ? 'bg-rose-100 text-rose-900 border-rose-300' : 'bg-emerald-100 text-emerald-900 border-emerald-300'}">
										{v.is_repealed ? '✓ Confermato Abrogato' : '✗ Non Confermato Abrogato'}
									</span>
								{/if}
							</div>

							<!-- Display Relations if in RELATIONS mode -->
							{#if rels.length > 0}
								<div class="space-y-2">
									<p class="text-[10px] font-bold uppercase tracking-wide text-[#7A2222]">
										Relazioni Normative Estratte:
									</p>
									{#each rels as r}
										<div class="bg-white rounded-xl border border-[#E7DFD5] p-3 space-y-1.5 text-xs">
											<div class="flex items-center justify-between gap-2 flex-wrap">
												<span class="font-bold text-[#7A2222] font-mono">
													{r.source_article || targetArticle} → {r.target?.provision?.article || r.target_article || r.target?.raw_text || 'Rinvio'}
												</span>
												<span class="px-2 py-0.5 text-[10px] font-bold rounded bg-purple-100 text-purple-900 border border-purple-300">
													{r.family || 'REFERENCE'} / {r.type || 'GENERIC'}
												</span>
											</div>
											{#if r.source_evidence}
												<p class="text-[11px] text-[#57534E] font-serif italic bg-[#FAF6F0] p-2 rounded-lg border border-[#E7DFD5]">
													"{r.source_evidence}"
												</p>
											{/if}
											{#if r.explanation}
												<p class="text-[11px] text-[#78716C]">{r.explanation}</p>
											{/if}
										</div>
									{/each}
								</div>
							{:else if effectiveMode === 'relations'}
								<div class="p-3 bg-amber-50 rounded-xl border border-amber-200 text-xs text-amber-900 italic">
									Nessun rinvio formale esplicito rilevato dal modello per questa disposizione.
								</div>
							{/if}

							<!-- Abrogation Sync & Enrichment Notice Box -->
							{#if response?.abrogation_info?.detected || (rels || []).some(r => r.family === 'AMENDMENT' || (r.type || '').includes('ABROGATION'))}
								{@const info = response?.abrogation_info}
								<div class="p-3.5 rounded-xl bg-purple-50 border border-purple-300 text-purple-950 space-y-1 text-xs shadow-2xs">
									<div class="flex items-center gap-2 font-bold text-purple-900">
										<CheckCircle2 class="w-4 h-4 text-purple-700 shrink-0" />
										<span>Smistamento Abrogazione nella Tab 'Leggi Abroganti'</span>
									</div>
									<p class="text-[11px] text-purple-900 leading-relaxed font-serif">
										{info?.message || `⚡ L'articolo ${targetArticle} è stato contrassegnato come ABROGATO e trasferito nella scheda Leggi Abroganti.`}
									</p>
								</div>
							{/if}

							<!-- Explanation for Abrogation mode -->
							{#if v?.explanation}
								<div>
									<p class="text-[10px] font-semibold text-[#7A2222] mb-1 uppercase tracking-wide">Spiegazione Giuridica:</p>
									<p class="text-xs text-[#57534E] leading-relaxed font-serif">{v.explanation}</p>
								</div>
							{/if}

							<!-- Repealing Law -->
							{#if v?.repealing_law || v?.source_act}
								<div class="bg-white rounded-xl border border-[#E7DFD5] px-3 py-2">
									<p class="text-[10px] font-semibold text-[#7A2222] mb-0.5 uppercase tracking-wide">Atto Abrogante Identificato:</p>
									<p class="text-xs font-mono text-[#1C1917] font-bold">{v.repealing_law || v.source_act}</p>
								</div>
							{/if}

							<!-- Raw response collapsible -->
							<details class="mt-1">
								<summary class="text-[10px] text-[#78716C] cursor-pointer hover:text-[#7A2222] font-semibold">Risposta grezza JSON</summary>
								<pre class="mt-2 bg-[#1C1917] text-emerald-400 rounded-xl p-3 text-[10px] font-mono overflow-x-auto whitespace-pre-wrap max-h-40 overflow-y-auto">{JSON.stringify(response.relations || response.references || response.raw_response || v, null, 2)}</pre>
							</details>

							<!-- Success note -->
							<div class="flex items-center gap-1.5 text-[10px] text-emerald-800 font-semibold pt-1 border-t border-[#E7DFD5]">
								<CheckCircle2 class="w-3 h-3 text-emerald-600 shrink-0" />
								Estrazione salvata nel task. Puoi chiudere questa finestra.
							</div>
						</div>
					</div>
				</div>
			{/if}

		</div>

		<!-- Footer: Action & Model Selection (Civitas Brand Palette) -->
		<div class="px-5 py-3.5 border-t border-[#E7DFD5] bg-[#FAF6F0] shrink-0">
			<div class="flex items-center justify-between gap-3 flex-wrap">

				<!-- Left side: Model Selector dropdown -->
				<div class="flex items-center gap-2 shrink-0">
					<label class="text-xs font-bold text-[#1C1917] flex items-center gap-1.5 whitespace-nowrap" for="ollama-model-select-footer">
						<Bot class="w-3.5 h-3.5 text-[#7A2222]" /> Modello:
					</label>
					{#if models.length === 0}
						<span class="text-xs text-rose-700 font-medium">Nessun modello installato</span>
					{:else}
						<div class="relative min-w-[150px]">
							<select
								id="ollama-model-select-footer"
								bind:value={selectedModel}
								disabled={loading}
								class="w-full appearance-none bg-white border border-[#E7DFD5] rounded-xl px-3 py-1.5 text-xs text-[#1C1917] font-mono font-bold focus:outline-none focus:border-[#7A2222] focus:ring-1 focus:ring-[#7A2222]/30 pr-8 disabled:bg-gray-100 cursor-pointer shadow-2xs"
							>
								{#each models as m}
									<option value={m}>{m}</option>
								{/each}
							</select>
							<ChevronDown class="w-3.5 h-3.5 text-[#78716C] absolute right-2.5 top-1/2 -translate-y-1/2 pointer-events-none" />
						</div>
					{/if}
				</div>

				<!-- Right side: Action Buttons -->
				<div class="flex items-center gap-2 shrink-0">
					{#if loading && !response}
						<button
							onclick={cancelRequest}
							class="px-3.5 py-1.5 text-xs font-bold text-rose-900 bg-rose-100 border border-rose-300 rounded-xl hover:bg-rose-200 transition-all inline-flex items-center gap-1.5 cursor-pointer shadow-2xs active:scale-95"
						>
							<Square class="w-3.5 h-3.5 text-rose-700 fill-rose-700" />
							Annulla Invio
						</button>
					{/if}
					<button
						onclick={onclose}
						class="px-3 py-1.5 text-xs font-semibold text-[#57534E] bg-white border border-[#E7DFD5] rounded-xl hover:bg-[#F5EBE6] transition-all cursor-pointer"
					>
						Chiudi
					</button>
					<button
						onclick={sendVerification}
						disabled={!selectedModel || (loading && !response) || models.length === 0}
						class="inline-flex items-center gap-1.5 px-4 py-1.5 text-xs font-bold rounded-xl transition-all
							{(!selectedModel || (loading && !response) || models.length === 0)
								? 'bg-[#E7DFD5] text-[#78716C] cursor-not-allowed'
								: 'bg-[#7A2222] hover:bg-[#631B1B] text-white shadow-2xs active:scale-95 cursor-pointer'}"
					>
						{#if loading && !response}
							<RefreshCw class="w-3.5 h-3.5 animate-spin" />
							Analisi in corso...
						{:else if response}
							<RefreshCw class="w-3.5 h-3.5" />
							Rinvia Messaggio
						{:else if error}
							<RefreshCw class="w-3.5 h-3.5" />
							Riprova / Rinvia
						{:else}
							<Send class="w-3.5 h-3.5" />
							Invia Messaggio
						{/if}
					</button>
				</div>
			</div>
		</div>

	</div>
</div>
