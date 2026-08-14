<script lang="ts">
	import Badge from '$lib/components/ui/Badge.svelte';
	import Button from '$lib/components/ui/Button.svelte';
	import { AlertTriangle, Link2, Eye, RefreshCw, Play, ShieldAlert, FileText, ChevronRight, Scale, LayoutGrid, List, Sparkles, CheckCircle2, BookOpen, Landmark, Target, Trash2, Plus } from 'lucide-svelte';
	import { settingsStore, API_BASE } from '$lib/stores/appState';
	import { ollamaStatusStore } from '$lib/stores/ollamaStore';

	interface Props {
		taskId: string;
		taskResult?: any;
		articles?: any[];
		normativeReferences?: any[];
		normativeRelations?: any[];
		ollamaActive: boolean;
		onrefresh: () => void;
		ondoublecheckllm?: (taskId: string, lawId: string, targetArticle: string, e?: Event) => void;
	}

	let { taskId, taskResult, articles = [], normativeReferences = [], normativeRelations = [], ollamaActive, onrefresh, ondoublecheckllm }: Props = $props();

	let candidateArticlesCount = $derived(
		(articles || []).filter((a: any) => a.candidate_score && a.candidate_score >= 0.5).length || articles.length
	);

	let bulkJobInfo = $derived(taskResult?.active_llm_jobs?.bulk);
	let isBulkJobRunning = $derived(bulkJobInfo?.status === 'IN_PROGRESS');
	let isBulkJobStopped = $derived(bulkJobInfo?.status === 'STOPPED');

	import { onMount } from 'svelte';

	let now = $state(Date.now());
	onMount(() => {
		const timer = setInterval(() => {
			now = Date.now();
		}, 1000);
		return () => clearInterval(timer);
	});

	let lastUpdatedTimeMs = $derived((() => {
		if (bulkJobInfo?.last_updated_at) {
			return typeof bulkJobInfo.last_updated_at === 'number'
				? bulkJobInfo.last_updated_at * 1000
				: new Date(bulkJobInfo.last_updated_at).getTime();
		}
		if (taskResult?.updated_at) {
			return new Date(taskResult.updated_at).getTime();
		}
		return now;
	})());

	let isBulkJobStale = $derived(
		bulkJobInfo?.status === 'STALE' ||
		(isBulkJobRunning && (now - lastUpdatedTimeMs > 60000))
	);

	async function stopLlmJobs() {
		try {
			await fetch(`${API_BASE}/stop-llm-jobs`, {
				method: 'POST',
				headers: { 'Content-Type': 'application/json' },
				body: JSON.stringify({ task_id: taskId })
			});
			if (onrefresh) onrefresh();
		} catch (e) {
			console.error(e);
		}
	}

	let selectedModel = $state(
		$settingsStore?.default_ollama_model ||
		$ollamaStatusStore?.models?.find((m: string) => m.includes($settingsStore?.default_ollama_model || 'llama3.1')) ||
		$ollamaStatusStore?.models?.[0] ||
		'llama3.1:latest'
	);

	$effect(() => {
		const pref = $settingsStore?.default_ollama_model;
		const avail = $ollamaStatusStore?.models || [];
		if (pref && avail.includes(pref) && selectedModel !== pref) {
			selectedModel = pref;
		} else if (!selectedModel && avail.length > 0) {
			selectedModel = (pref && avail.find((m: string) => m.includes(pref))) || avail[0];
		}
	});
	let loading = $state(false);
	let error = $state('');
	let successMsg = $state('');

	// Per-article view mode state: 'grid' (default) or 'detailed'
	let articleViewModes = $state<Record<string, 'grid' | 'detailed'>>({});

	const models = $derived($ollamaStatusStore?.models || []);

	let analyzedArticlesLlm = $derived(
		new Set([
			...(taskResult?.llm_analyzed_articles || []),
			...(normativeRelations || [])
				.filter((r: any) => r.identification_method === 'OLLAMA_LLM_EXTRACTED' || r.identification_method === 'OLLAMA_LLM_AUTO' || (r.identification_label && r.identification_label.toLowerCase().includes('ollama')))
				.map((r: any) => r.source_article),
			...(articles || [])
				.filter((a: any) => a.identification_method === 'OLLAMA_LLM_VERIFIED' || a.status === 'REPEALED' || a.is_repealed || (a.llm_verification && Object.keys(a.llm_verification).length > 0))
				.map((a: any) => a.article)
		])
	);

	let existingSourceArticles = $derived(
		new Set([
			...(normativeRelations || []).map((r: any) => r.source_article),
			...(normativeReferences || []).map((r: any) => r.source_article)
		])
	);

	// Candidate relations identified by heuristic regex algorithm
	let candidateRelations = $derived(
		(articles || [])
			.filter(
				(a: any) =>
					a.candidate_score &&
					a.candidate_score >= 0.50 &&
					!existingSourceArticles.has(a.article)
			)
			.flatMap((a: any) => {
				const isLlmAnalyzed = analyzedArticlesLlm.has(a.article);
				const snippets: string[] =
					a.matched_snippets && a.matched_snippets.length > 0
						? a.matched_snippets
						: [
								a.matched_keywords && a.matched_keywords.length > 0
									? `Parole chiave: ${a.matched_keywords.join(', ')}`
									: 'Dicitura o nota di rinvio normativo nel testo'
							];

				return snippets.map((snip: string, idx: number) => ({
					source_article: a.article,
					family: 'REFERENCE',
					type: isLlmAnalyzed ? 'NO_RELATIONS_FOUND' : 'HEURISTIC_CANDIDATE',
					object_kind: isLlmAnalyzed ? 'EMPTY_AI_RESULT' : 'CANDIDATE',
					is_unconfirmed_by_llm: isLlmAnalyzed,
					source_evidence: snip,
					target: {
						raw_text: isLlmAnalyzed
							? `Rinvio regex non confermato da AI Engine`
							: (snippets.length > 1
								? `Rinvio normativo #${idx + 1} (in attesa di estrazione formale AI)`
								: 'Rinvio normativo rilevato (in attesa di estrazione formale AI)'),
						provision: { article: null }
					},
					identification_method: isLlmAnalyzed ? 'OLLAMA_LLM_EMPTY' : 'REGEX_HEURISTIC',
					identification_label: isLlmAnalyzed
						? 'Scansione Regex (Non confermato da AI)'
						: 'Scansione Testuale Automatica',
					confidence_score: Math.round((a.candidate_score || 0.75) * 100),
					explanation: isLlmAnalyzed
						? `La scansione testuale automatica (regex) ha individuato il frammento "${snip}", ma l'elaborazione AI Engine non ha confermato rinvii formali per questo articolo. Puoi rianalizzarlo selezionando un altro modello in alto.`
						: undefined
				}));
			})
	);

	// Synthetic relations for REPEALED articles to ensure they remain visible in gray with a clear notice
	let syntheticRepealedRelations = $derived(
		(articles || [])
			.filter(
				(a: any) =>
					a.status === 'REPEALED' ||
					a.is_repealed ||
					(a.llm_verification && a.llm_verification.is_abrogated)
			)
			.map((a: any) => {
				const repealer =
					a.repealed_by ||
					a.repealing_law ||
					a.llm_verification?.repealing_law_title ||
					'Legge Abrogante';
				return {
					source_article: a.article || (a.numero ? `Art. ${a.numero}` : 'Articolo Abrogato'),
					family: 'AMENDMENT',
					type: 'ABROGATION',
					is_abrogated_transfer: true,
					transfer_note: `Disposizione ABROGATA da ${repealer}. Trasferita e registrata nella scheda Leggi Abroganti.`,
					target: {
						raw_text: repealer,
						provision: { article: a.repealing_article || null }
					},
					identification_method: a.identification_method || 'OLLAMA_LLM_VERIFIED',
					identification_label: a.identification_label || 'Verificato con Ollama'
				};
			})
	);

	// Combined list of relations, references, candidate heuristics and synthetic repealed entries
	let rawAllRelations = $derived([
		...(normativeRelations || []),
		...(normativeReferences || []).map((r: any) => ({
			object_kind: r.object_kind || 'REFERENCE',
			family: r.family || 'REFERENCE',
			type: r.reference_type || r.type || 'GENERIC',
			source_article: r.source_article,
			source_evidence: r.raw_text || r.source_evidence,
			target: {
				raw_text: r.target_act_title || r.target_article || r.target?.raw_text || 'Rinvio normativo',
				provision: { article: r.target_article }
			},
			identification_method: r.identification_method,
			identification_label: r.identification_label
		})),
		...syntheticRepealedRelations,
		...candidateRelations
	]);

	// Strictly deduplicate relations so equivalent ones (e.g. "Art. 5" vs "articolo 5 della legge...") are merged into a single entry
	let allRelations = $derived.by(() => {
		const result: any[] = [];
		const seenKeys = new Set<string>();

		for (const rel of rawAllRelations) {
			const src = String(rel.source_article || '').trim().toLowerCase();
			const fam = String(rel.family || 'REFERENCE').trim().toUpperCase();
			const targetArt = String(
				rel.target?.provision?.article || rel.target_article || rel.target?.raw_text || ''
			).trim().toLowerCase();

			// Extract target article number (e.g. "art. 5" or "articolo 5 della legge..." -> "5")
			const numMatch = targetArt.match(/\b\d+[\w\-]*\b/);
			const numKey = numMatch ? numMatch[0] : targetArt;

			const evKey = String(rel.source_evidence || rel.explanation || rel.target?.raw_text || '').trim().toLowerCase().slice(0, 40);
			const key = `${src}|${fam}|${numKey}|${evKey}`;
			if (!seenKeys.has(key)) {
				seenKeys.add(key);
				result.push(rel);
			} else {
				// If new entry has a cleaner target provision article (e.g. "Art. 5"), enrich existing entry
				const existing = result.find((r) => {
					const exSrc = String(r.source_article || '').trim().toLowerCase();
					const exFam = String(r.family || 'REFERENCE').trim().toUpperCase();
					const exTarget = String(r.target?.provision?.article || r.target_article || r.target?.raw_text || '').trim().toLowerCase();
					const exMatch = exTarget.match(/\b\d+[\w\-]*\b/);
					const exNum = exMatch ? exMatch[0] : exTarget;
					return exSrc === src && exFam === fam && exNum === numKey;
				});
				if (existing && !existing.target?.provision?.article && rel.target?.provision?.article) {
					existing.target = rel.target;
				}
			}
		}

		return result;
	});

	// Global category filter state
	let globalCategoryFilter = $state<string>('ALL');

	let countAll = $derived(allRelations.length);
	let countAbrogations = $derived(
		allRelations.filter(
			(r: any) =>
				r.is_abrogated_transfer ||
				r.family === 'AMENDMENT' ||
				r.type === 'ABROGATION' ||
				r.type === 'REPEAL' ||
				(r.explanation && r.explanation.toLowerCase().includes('abrogat')) ||
				(r.target?.raw_text && r.target.raw_text.toLowerCase().includes('abrogat'))
		).length
	);
	let countReferences = $derived(
		allRelations.filter(
			(r: any) =>
				(r.family === 'REFERENCE' || r.family === 'REFERENCES' || r.type === 'GENERIC' || r.type === 'HEURISTIC_CANDIDATE') &&
				r.type !== 'ABROGATION' &&
				!r.is_abrogated_transfer
		).length
	);
	let countPrecedence = $derived(
		allRelations.filter((r: any) => r.family === 'PRECEDENCE' || r.type === 'DEROGATION').length
	);
	let countApplication = $derived(
		allRelations.filter((r: any) => r.family === 'APPLICATION').length
	);

	let filteredAllRelations = $derived.by(() => {
		if (globalCategoryFilter === 'ALL') return allRelations;
		if (globalCategoryFilter === 'ABROGATIONS') {
			return allRelations.filter(
				(r: any) =>
					r.is_abrogated_transfer ||
					r.family === 'AMENDMENT' ||
					r.type === 'ABROGATION' ||
					r.type === 'REPEAL' ||
					(r.explanation && r.explanation.toLowerCase().includes('abrogat')) ||
					(r.target?.raw_text && r.target.raw_text.toLowerCase().includes('abrogat'))
			);
		}
		if (globalCategoryFilter === 'REFERENCES') {
			return allRelations.filter(
				(r: any) =>
					(r.family === 'REFERENCE' || r.family === 'REFERENCES' || r.type === 'GENERIC' || r.type === 'HEURISTIC_CANDIDATE') &&
					r.type !== 'ABROGATION' &&
					!r.is_abrogated_transfer
			);
		}
		if (globalCategoryFilter === 'PRECEDENCE') {
			return allRelations.filter((r: any) => r.family === 'PRECEDENCE' || r.type === 'DEROGATION');
		}
		if (globalCategoryFilter === 'APPLICATION') {
			return allRelations.filter((r: any) => r.family === 'APPLICATION');
		}
		return allRelations;
	});

	// Group filtered relations by source_article (e.g. "Art. 4", "Art. 3", etc.)
	let groupedRelations = $derived.by(() => {
		const groups: Record<string, typeof allRelations> = {};
		for (const rel of filteredAllRelations) {
			const artKey = rel.source_article || 'Disposizione Generica';
			if (!groups[artKey]) {
				groups[artKey] = [];
			}
			groups[artKey].push(rel);
		}
		return Object.entries(groups).map(([sourceArticle, relations]) => ({
			sourceArticle,
			relations
		}));
	});

	let extractionScope = $state<'regex_only' | 'all'>('regex_only');

	let regexRelationsCount = $derived(
		(allRelations || []).filter(
			(r: any) =>
				r.identification_method?.includes('REGEX') ||
				r.identification_method?.includes('HEURISTIC') ||
				r.identification_label?.toLowerCase().includes('regex') ||
				r.identification_label?.toLowerCase().includes('scansione')
		).length
	);

	let allCandidatesCount = $derived.by(() => {
		const sourceArts = new Set((allRelations || []).map((r: any) => r.source_article).filter(Boolean));
		const candArts = (articles || []).filter((a: any) => (a.candidate_score && a.candidate_score >= 0.5) || a.has_candidates || sourceArts.has(a.article));
		return candArts.length > 0 ? candArts.length : articles.length;
	});

	async function extractRelationsWithOllama() {
		if (!selectedModel) return;
		loading = true;
		error = '';
		successMsg = '';

		try {
			const res = await fetch(`${API_BASE}/extract-normative-relations-llm`, {
				method: 'POST',
				headers: { 'Content-Type': 'application/json' },
				body: JSON.stringify({
					task_id: taskId,
					model: selectedModel,
					only_regex: extractionScope === 'regex_only'
				})
			});

			const resText = await res.text();
			let data: any = {};
			try {
				data = JSON.parse(resText);
			} catch (e) {
				data = {};
			}

			if (res.ok) {
				const scopeLabel = extractionScope === 'regex_only' ? 'sui rinvii regex' : 'su tutti gli articoli';
				successMsg = `Estrazione avviata in background ${scopeLabel} con il modello ${selectedModel}!`;
				onrefresh();
			} else {
				error = data.detail || data.error || 'Errore durante l\'estrazione con Ollama.';
			}
		} catch (e: any) {
			error = e.message || 'Errore di connessione con la CLI backend.';
		} finally {
			loading = false;
		}
	}

	function getFamilyBadgeVariant(family?: string): 'red' | 'amber' | 'green' | 'purple' | 'stone' {
		switch (family?.toUpperCase()) {
			case 'REFERENCE':
				return 'purple';
			case 'APPLICATION':
				return 'purple';
			case 'PRECEDENCE':
				return 'red';
			case 'CONDITION':
				return 'amber';
			case 'AMENDMENT':
				return 'green';
			default:
				return 'stone';
		}
	}

	let isAnalyzingGroup = $derived((sourceArt: string) => {
		if (!sourceArt) return false;
		const curBulk = bulkJobInfo?.current_article;
		if (curBulk) {
			const s1 = String(sourceArt).toLowerCase().replace(/[^a-z0-9]/g, '');
			const s2 = String(curBulk).toLowerCase().replace(/[^a-z0-9]/g, '');
			if (s1 === s2 || s1.includes(s2) || s2.includes(s1)) return true;
		}
		if (taskResult?.active_llm_jobs?.[sourceArt]?.status === 'IN_PROGRESS') return true;
		return false;
	});

	async function deleteRelation(sourceArticle: string, targetRaw: string) {
		try {
			await fetch(`${API_BASE}/delete-normative-relation`, {
				method: 'POST',
				headers: { 'Content-Type': 'application/json' },
				body: JSON.stringify({
					task_id: taskId,
					source_article: sourceArticle,
					target_raw: targetRaw
				})
			});
			if (onrefresh) onrefresh();
		} catch (e) {
			console.error('Error deleting relation:', e);
		}
	}

	let showAddModal = $state(false);
	let addSourceArticle = $state('');
	let addTargetText = $state('');
	let addFamily = $state('REFERENCE');
	let addEvidence = $state('');

	function openAddModal(sourceArt: string = '') {
		addSourceArticle = sourceArt || (articles[0]?.article || 'Art. 1');
		addTargetText = '';
		addEvidence = '';
		showAddModal = true;
	}

	async function submitAddRelation() {
		if (!addSourceArticle || !addTargetText) return;
		try {
			await fetch(`${API_BASE}/add-normative-relation`, {
				method: 'POST',
				headers: { 'Content-Type': 'application/json' },
				body: JSON.stringify({
					task_id: taskId,
					source_article: addSourceArticle,
					target_text: addTargetText,
					family: addFamily,
					evidence: addEvidence
				})
			});
			showAddModal = false;
			addTargetText = '';
			addEvidence = '';
			if (onrefresh) onrefresh();
		} catch (e) {
			console.error('Error adding relation:', e);
		}
	}
</script>

<div class="space-y-4">
	<!-- Info Box + Ollama Launcher -->
	<div class="p-4 rounded-2xl bg-[#FAF6F0] border border-[#E7DFD5] space-y-3.5">
		<!-- Top Section: Title & Description -->
		<div>
			<div class="flex items-center gap-2 text-[#7A2222] font-bold text-xs font-display">
				<Link2 class="w-4 h-4 text-[#7A2222] shrink-0" />
				<span>Relazioni Normative & Grafo dei Rinvii (Tassonomia a 5 Famiglie)</span>
			</div>
			<p class="text-xs text-[#57534E] leading-relaxed font-serif mt-1">
				Rappresentazione formale dei rinvii: <strong>REFERENCE</strong> (rinvii), <strong>APPLICATION</strong> (applicazione), <strong>PRECEDENCE</strong> (deroghe/eccezioni), <strong>CONDITION</strong> (condizioni) ed <strong>AMENDMENT</strong> (modifiche).
			</p>
		</div>

		<!-- Bottom Section: Controls Bar (Uno sotto l'altro) -->
		{#if ollamaActive}
			<div class="pt-2 border-t border-[#E7DFD5] flex items-center gap-2 flex-wrap">
				<select
					bind:value={selectedModel}
					class="bg-white border border-[#E7DFD5] rounded-xl px-3 py-1.5 text-xs text-[#1C1917] font-mono font-bold focus:outline-none focus:border-[#7A2222] shadow-2xs cursor-pointer"
				>
					{#each models as m}
						<option value={m}>{m}</option>
					{/each}
				</select>

				<select
					bind:value={extractionScope}
					class="bg-white border border-[#E7DFD5] rounded-xl px-3 py-1.5 text-xs text-[#7A2222] font-bold focus:outline-none focus:border-[#7A2222] shadow-2xs cursor-pointer"
				>
					<option value="regex_only">⚡ Solo Rinvii Regex ({regexRelationsCount})</option>
					<option value="all">🔄 Tutti gli Articoli ({allCandidatesCount})</option>
				</select>

				<button
					type="button"
					onclick={extractRelationsWithOllama}
					disabled={loading || isBulkJobRunning || !selectedModel}
					class="px-4 py-1.5 bg-[#7A2222] text-white text-xs font-bold rounded-xl hover:bg-[#631B1B] disabled:opacity-50 transition-colors shadow-2xs inline-flex items-center gap-1.5 cursor-pointer active:scale-95"
				>
					{#if loading || isBulkJobRunning}
						<RefreshCw class="w-3.5 h-3.5 animate-spin text-amber-300" />
						Analisi in corso...
					{:else}
						<span class="text-xs">🤖</span>
						Categorizza con AI
					{/if}
				</button>

				<button
					type="button"
					onclick={() => openAddModal()}
					class="px-3.5 py-1.5 bg-emerald-700 hover:bg-emerald-800 text-white font-bold rounded-xl text-xs transition-colors shadow-2xs inline-flex items-center gap-1.5 cursor-pointer active:scale-95 shrink-0"
				>
					<Plus class="w-3.5 h-3.5" />
					Aggiungi Riferimento
				</button>
			</div>
		{/if}
	</div>

		<!-- Visual Progress Bar & Terminal Logs Streaming -->
		{#if isBulkJobRunning || isBulkJobStale || isBulkJobStopped}
			{@const currentIdx = bulkJobInfo?.current || 1}
			{@const totalCount = bulkJobInfo?.total || candidateArticlesCount || 1}
			{@const percentProgress = Math.min(100, Math.max(0, Math.round((currentIdx / totalCount) * 100)))}

			<div class="p-4 rounded-2xl bg-amber-50/70 border border-amber-200 space-y-3 shadow-2xs">
				<div class="flex items-center justify-between gap-3 text-xs font-bold">
					<div class="flex items-center gap-2 text-[#7A2222]">
						<span class="inline-block w-2.5 h-2.5 rounded-full bg-[#7A2222] {isBulkJobRunning ? 'animate-ping' : ''}"></span>
						<span>🤖 Analisi Rinvii con AI ({selectedModel})</span>
					</div>
					<div class="flex items-center gap-2 font-mono text-[#78716C]">
						<span>{currentIdx} / {totalCount} Articoli</span>
						<span class="px-2.5 py-0.5 rounded-lg bg-[#7A2222] text-white text-[11px] font-bold">{percentProgress}%</span>
					</div>
				</div>

				<!-- Barra di Avanzamento Dinamica (Percentuale Visiva) -->
				<div class="w-full bg-[#E7DFD5] rounded-full h-3 overflow-hidden p-0.5 border border-[#E7DFD5]">
					<div
						class="bg-gradient-to-r from-[#7A2222] to-amber-700 h-full rounded-full transition-all duration-500 shadow-2xs"
						style="width: {percentProgress}%"
					></div>
				</div>

				<!-- Terminal Log in Tempo Reale -->
				<div class="mt-2 bg-[#1C1917] rounded-xl p-3 border border-stone-800 text-[11px] font-mono text-emerald-400 leading-relaxed max-h-36 overflow-y-auto shadow-inner select-text">
					<div class="flex items-center justify-between text-[10px] text-stone-400 font-sans border-b border-stone-800 pb-1 mb-1.5 font-bold uppercase tracking-wider">
						<span>Terminal Log in Tempo Reale (AI Engine)</span>
						<span>In elaborazione: {bulkJobInfo?.current_article || 'Analisi'}</span>
					</div>
					<pre class="whitespace-pre-wrap font-mono text-[11px] text-emerald-400">{taskResult?.logs || `[${new Date().toLocaleTimeString()}] 🤖 AI Engine (${selectedModel}): Analisi rinvii in corso per ${bulkJobInfo?.current_article || 'Articolo'}...`}</pre>
				</div>
			</div>
		{/if}

		{#if isBulkJobStale}
			<div class="p-3.5 bg-amber-100 border border-amber-400 rounded-xl text-xs text-amber-950 flex items-center justify-between shadow-xs">
				<span class="flex items-center gap-2 font-medium">
					<AlertTriangle class="w-4 h-4 text-amber-800 shrink-0" />
					⚠️ Analisi con AI in stallo su <strong>{bulkJobInfo?.stale_article || bulkJobInfo?.current_article || 'Articolo'}</strong> (nessuna risposta da >180s / 3 min).
				</span>
				<div class="flex items-center gap-2 shrink-0">
					<button
						type="button"
						onclick={extractRelationsWithOllama}
						class="px-3.5 py-1.5 bg-amber-700 hover:bg-amber-800 text-white font-bold rounded-xl text-xs transition-all shadow-2xs cursor-pointer active:scale-95 inline-flex items-center gap-1.5"
					>
						<Play class="w-3.5 h-3.5" />
						▶️ Riprendi Analisi
					</button>
					<button
						type="button"
						onclick={stopLlmJobs}
						class="px-3.5 py-1.5 bg-rose-700 hover:bg-rose-800 text-white font-bold rounded-xl text-xs transition-all shadow-2xs cursor-pointer active:scale-95 inline-flex items-center gap-1.5"
					>
						⏹️ Ferma Job
					</button>
				</div>
			</div>
		{:else if loading || isBulkJobRunning}
			<div class="p-3.5 bg-amber-50 border border-amber-300 rounded-xl text-xs text-amber-950 flex items-center justify-between shadow-2xs">
				<span class="flex items-center gap-2 font-medium">
					<span class="inline-block w-2.5 h-2.5 rounded-full bg-amber-600 animate-ping shrink-0"></span>
					🤖 Analisi rinvii con AI in corso in background ({bulkJobInfo?.current || 1}/{bulkJobInfo?.total || candidateArticlesCount})...
				</span>
				<button
					type="button"
					onclick={stopLlmJobs}
					class="px-3.5 py-1.5 bg-rose-700 hover:bg-rose-800 text-white font-bold rounded-xl text-xs transition-all shadow-2xs cursor-pointer active:scale-95 shrink-0"
				>
					⏹️ Interrompi Analisi
				</button>
			</div>
		{:else if isBulkJobStopped}
			<div class="p-3.5 bg-rose-50 border border-rose-300 rounded-xl text-xs text-rose-950 flex items-center justify-between shadow-2xs">
				<span class="flex items-center gap-2 font-medium">
					<AlertTriangle class="w-4 h-4 text-rose-700 shrink-0" />
					⚠️ Analisi LLM interrotta dall'utente.
				</span>
				<button
					type="button"
					onclick={extractRelationsWithOllama}
					class="px-3.5 py-1.5 bg-amber-600 hover:bg-amber-700 text-white font-bold rounded-xl text-xs transition-all shadow-2xs cursor-pointer active:scale-95 shrink-0"
				>
					▶️ Riprendi Analisi
				</button>
			</div>
		{/if}

		{#if error}
			<div class="p-3 bg-rose-50 border border-rose-200 rounded-xl text-xs text-rose-800 flex items-center gap-2">
				<AlertTriangle class="w-4 h-4 text-rose-600 shrink-0" />
				<span>{error}</span>
			</div>
		{/if}

		{#if successMsg}
			<div class="p-3 bg-emerald-50 border border-emerald-200 rounded-xl text-xs text-emerald-800 flex items-center gap-2">
				<CheckCircle2 class="w-4 h-4 text-emerald-600 shrink-0" />
				<span>{successMsg}</span>
			</div>
		{/if}
	</div>

	<!-- Single Global Category Filter Bar for All Articles -->
	<div class="flex items-center gap-2 overflow-x-auto pb-2 border-b border-[#E7DFD5] text-xs font-semibold">
		<button
			onclick={() => (globalCategoryFilter = 'ALL')}
			class="px-3.5 py-1.5 rounded-xl border transition-all flex items-center gap-1.5 cursor-pointer
				{globalCategoryFilter === 'ALL' ? 'bg-[#7A2222] text-white border-[#7A2222] shadow-2xs' : 'bg-white text-[#57534E] border-[#E7DFD5] hover:bg-[#F5EBE6]'}"
		>
			<Scale class="w-3.5 h-3.5" /> TUTTI ({countAll})
		</button>

		<button
			onclick={() => (globalCategoryFilter = 'ABROGATIONS')}
			class="px-3.5 py-1.5 rounded-xl border transition-all flex items-center gap-1.5 cursor-pointer
				{globalCategoryFilter === 'ABROGATIONS' ? 'bg-rose-800 text-white border-rose-800 shadow-2xs' : 'bg-rose-50 text-rose-900 border-rose-200 hover:bg-rose-100'}"
		>
			<ShieldAlert class="w-3.5 h-3.5 text-rose-700" /> Abrogazioni & Modifiche ({countAbrogations})
		</button>

		<button
			onclick={() => (globalCategoryFilter = 'REFERENCES')}
			class="px-3.5 py-1.5 rounded-xl border transition-all flex items-center gap-1.5 cursor-pointer
				{globalCategoryFilter === 'REFERENCES' ? 'bg-sky-800 text-white border-sky-800 shadow-2xs' : 'bg-sky-50 text-sky-900 border-sky-200 hover:bg-sky-100'}"
		>
			<FileText class="w-3.5 h-3.5 text-sky-700" /> Rinvii & Citazioni ({countReferences})
		</button>

		<button
			onclick={() => (globalCategoryFilter = 'PRECEDENCE')}
			class="px-3.5 py-1.5 rounded-xl border transition-all flex items-center gap-1.5 cursor-pointer
				{globalCategoryFilter === 'PRECEDENCE' ? 'bg-amber-800 text-white border-amber-800 shadow-2xs' : 'bg-amber-50 text-amber-900 border-amber-200 hover:bg-amber-100'}"
		>
			<Landmark class="w-3.5 h-3.5 text-amber-700" /> Precedenze & Deroghe ({countPrecedence})
		</button>

		<button
			onclick={() => (globalCategoryFilter = 'APPLICATION')}
			class="px-3.5 py-1.5 rounded-xl border transition-all flex items-center gap-1.5 cursor-pointer
				{globalCategoryFilter === 'APPLICATION' ? 'bg-purple-800 text-white border-purple-800 shadow-2xs' : 'bg-purple-50 text-purple-900 border-purple-200 hover:bg-purple-100'}"
		>
			<BookOpen class="w-3.5 h-3.5 text-purple-700" /> Applicazioni ({countApplication})
		</button>
	</div>

	<!-- Relations List Grouped by Source Article -->
	{#if groupedRelations.length === 0}
		<div class="p-6 bg-[#FAF6F0] rounded-2xl border border-[#E7DFD5] text-center space-y-4">
			<div class="inline-flex items-center justify-center w-10 h-10 rounded-xl bg-amber-100 text-amber-900 border border-amber-300">
				<Sparkles class="w-5 h-5 text-amber-800" />
			</div>
			<div class="space-y-1">
				<h4 class="text-xs font-bold text-[#1C1917]">Estrazione Rinvii Normativi non ancora eseguita</h4>
				<p class="text-xs text-[#57534E] max-w-md mx-auto leading-relaxed">
					L'algoritmo euristico ha identificato le disposizioni con probabilità di rinvii.
					{#if ollamaActive}
						Fai clic sul pulsante in basso per eseguire l'estrazione automatica delle relazioni con il prompt ufficiale di Ollama.
					{:else}
						Configura un servizio Ollama attivo nelle impostazioni workspace per estrarre automaticamente il grafo dei rinvii.
					{/if}
				</p>
			</div>

			{#if ollamaActive && (articles || []).length > 0}
				<button
					onclick={extractRelationsWithOllama}
					disabled={loading || models.length === 0}
					class="px-4 py-2 bg-[#7A2222] text-white text-xs font-bold rounded-xl hover:bg-[#631B1B] shadow-2xs inline-flex items-center gap-2 cursor-pointer transition-all active:scale-95 disabled:opacity-50"
				>
					{#if loading}
						<RefreshCw class="w-3.5 h-3.5 animate-spin" />
						Estrazione in corso...
					{:else}
						<span class="text-sm">🤖</span>
						Categorizza con AI Ora
					{/if}
				</button>
			{/if}
		</div>
	{:else}
		<div class="space-y-6">
			{#each groupedRelations as group}
				{@const currentMode = articleViewModes[group.sourceArticle] || 'grid'}
				{@const isBeingAnalyzed = isAnalyzingGroup(group.sourceArticle)}

				<div class="p-5 rounded-2xl transition-all duration-500 relative overflow-hidden space-y-4
					{isBeingAnalyzed ? 'bg-gradient-to-br from-purple-50/90 via-white to-purple-50/60 border-2 border-purple-500 shadow-2xl ring-4 ring-purple-400/30' : 'bg-white border border-[#E7DFD5] shadow-xs'}"
				>
					<!-- Continuous Infinite Background Loading Bar / Shimmer -->
					{#if isBeingAnalyzed}
						<div class="absolute inset-x-0 top-0 h-1.5 bg-purple-100 overflow-hidden">
							<div class="h-full bg-gradient-to-r from-purple-500 via-pink-500 to-purple-600 animate-loading-slide"></div>
						</div>
					{/if}

					<!-- Highlighted Banner when AI Engine is currently analyzing this article -->
					{#if isBeingAnalyzed}
						<div class="p-3 rounded-xl bg-gradient-to-r from-purple-700 via-purple-600 to-indigo-700 text-white font-bold text-xs flex items-center justify-between shadow-md animate-pulse">
							<span class="flex items-center gap-2">
								<span class="inline-block w-2.5 h-2.5 rounded-full bg-emerald-400 animate-ping"></span>
								🤖 L'AI Engine sta analizzando questo articolo in particolare ({group.sourceArticle})...
							</span>
							<span class="text-[10px] font-mono bg-purple-900/60 px-2 py-0.5 rounded-md border border-purple-400/40">
								IN ELABORAZIONE AI
							</span>
						</div>
					{/if}

					<!-- Article Group Header with Per-Article View Switcher Icons -->
					<div class="flex items-center justify-between gap-3 flex-wrap pb-3 border-b border-[#E7DFD5]">
						<div class="flex items-center gap-2.5">
							<span class="px-3 py-1 text-xs font-mono font-bold rounded-lg bg-[#7A2222] text-white shadow-2xs">
								📌 {group.sourceArticle}
							</span>
							<span class="text-xs font-bold text-[#1C1917]">
								{group.relations.length} {group.relations.length === 1 ? 'Rinvio Normativo Rilevato' : 'Rinvii Normativi Rilevati'}
							</span>
						</div>

						<div class="flex items-center gap-2.5 shrink-0">
							<!-- Per-Article Icon View Switcher with Tooltips -->
							<div class="inline-flex p-1 bg-[#FAF6F0] rounded-xl border border-[#E7DFD5] shadow-2xs">
								<button
									onclick={() => articleViewModes[group.sourceArticle] = 'grid'}
									title="Visualizza Griglia Compatta Rinvii"
									class="p-1.5 rounded-lg transition-all cursor-pointer {currentMode === 'grid' ? 'bg-[#7A2222] text-white shadow-2xs' : 'text-[#78716C] hover:text-[#1C1917] hover:bg-[#F5EBE6]'}"
								>
									<LayoutGrid class="w-4 h-4" />
								</button>
								<button
									onclick={() => articleViewModes[group.sourceArticle] = 'detailed'}
									title="Visualizza Lista Dettagliata Rinvii"
									class="p-1.5 rounded-lg transition-all cursor-pointer {currentMode === 'detailed' ? 'bg-[#7A2222] text-white shadow-2xs' : 'text-[#78716C] hover:text-[#1C1917] hover:bg-[#F5EBE6]'}"
								>
									<List class="w-4 h-4" />
								</button>
							</div>

							{#if ollamaActive}
								<button
									onclick={(e) => ondoublecheckllm?.(taskId, group.sourceArticle, group.sourceArticle, e)}
									class="px-3 py-1.5 text-xs font-bold rounded-xl bg-purple-100 text-purple-950 border border-purple-300 hover:bg-purple-200 transition-colors inline-flex items-center gap-1.5 cursor-pointer shadow-2xs active:scale-95 shrink-0"
								>
									🤖 Analizza {group.sourceArticle} con AI
								</button>
							{/if}
						</div>
					</div>

					<!-- DEFAULT VISTA COMPATTA PER L'ARTICOLO (Se currentMode === 'grid') -->
					{#if currentMode === 'grid'}
						{@const filteredRelations = group.relations}

						<!-- Grid Tessere Card -->
						<div class="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-3 gap-3.5">
								{#each filteredRelations as rel}
									{@const targetLabel = rel.target?.provision?.article || rel.target?.raw_text || rel.target_article || 'Rinvio Generico'}
									{@const isLlm = rel.identification_method === 'OLLAMA_LLM_EXTRACTED' || rel.identification_method === 'OLLAMA_LLM_AUTO' || rel.identification_method === 'OLLAMA_LLM_VERIFIED'}
									{@const isAbrogationRel = rel.is_abrogated_transfer || rel.family === 'AMENDMENT' || rel.type === 'ABROGATION' || (rel.explanation && rel.explanation.toLowerCase().includes('abrogat'))}
									{@const isEmptyAiResult = rel.object_kind === 'EMPTY_AI_RESULT' || rel.type === 'NO_RELATIONS_FOUND' || rel.identification_method === 'OLLAMA_LLM_EMPTY' || rel.is_unconfirmed_by_llm}
									{@const fam = rel.family || 'REFERENCES'}

									<div
										role="button"
										tabindex="0"
										onclick={() => {
											articleViewModes[group.sourceArticle] = 'detailed';
										}}
										onkeydown={(e) => {
											if (e.key === 'Enter' || e.key === ' ') {
												articleViewModes[group.sourceArticle] = 'detailed';
											}
										}}
										title="Clicca per aprire la vista dettagliata del rinvio"
										class="text-left rounded-2xl border p-4 text-xs space-y-3 shadow-2xs transition-all flex flex-col justify-between group cursor-pointer hover:border-[#7A2222] hover:shadow-md active:scale-[0.99]
											{isEmptyAiResult ? 'bg-stone-100/90 border-stone-300 opacity-75 hover:opacity-100' : isAbrogationRel ? 'bg-rose-50/70 border-rose-300' : 'bg-white border-[#E7DFD5]'}"
									>
										<!-- Top Header Tessera -->
										<div class="flex items-start justify-between gap-2">
											<div class="flex items-center gap-2.5">
												<!-- Icona Famiglia / Abrogazione -->
												<div class="w-9 h-9 rounded-xl flex items-center justify-center shrink-0 border
													{isAbrogationRel ? 'bg-rose-100 text-rose-900 border-rose-300' :
													 fam === 'APPLICATION' ? 'bg-purple-50 text-purple-800 border-purple-200' :
													 fam === 'PRECEDENCE' ? 'bg-rose-50 text-rose-800 border-rose-200' :
													 fam === 'DOCUMENTARY' ? 'bg-slate-100 text-slate-800 border-slate-300' :
													 'bg-stone-100 text-stone-800 border-stone-200'}">
													{#if isAbrogationRel}
														<ShieldAlert class="w-5 h-5 text-rose-700" />
													{:else if fam === 'APPLICATION'}
														<BookOpen class="w-4 h-4" />
													{:else if fam === 'PRECEDENCE'}
														<Landmark class="w-4 h-4" />
													{:else if fam === 'DOCUMENTARY'}
														<FileText class="w-4 h-4 text-slate-700" />
													{:else}
														<FileText class="w-4 h-4" />
													{/if}
												</div>

												<!-- Title Info & Badge Famiglia / Abrogazione -->
												<div class="space-y-0.5">
													<div class="flex items-center gap-1.5">
														{#if isEmptyAiResult}
															<span class="px-2 py-0.5 text-[9px] font-bold uppercase rounded-md tracking-wider border bg-stone-200 text-stone-700 border-stone-300">
																⚠️ NESSUN RINVIO CONFERMATO DALL'AI
															</span>
														{:else if isAbrogationRel}
															<span class="px-2 py-0.5 text-[9px] font-bold uppercase rounded-md tracking-wider border bg-rose-100 text-rose-900 border-rose-300">
																⚡ ABROGAZIONE DISPOSIZIONE
															</span>
														{:else}
															<span class="px-2 py-0.5 text-[9px] font-bold uppercase rounded-md tracking-wider border flex items-center gap-1
																{fam === 'APPLICATION' ? 'bg-purple-100 text-purple-900 border-purple-200' :
																 fam === 'PRECEDENCE' ? 'bg-rose-100 text-rose-900 border-rose-200' :
																 fam === 'DOCUMENTARY' ? 'bg-slate-200 text-slate-900 border-slate-300' :
																 'bg-stone-100 text-stone-800 border-stone-200'}">
																<span>{fam === 'DOCUMENTARY' ? 'DOCUMENTARIO' : fam}</span>
																{#if rel.confidence_score || rel.confidence || rel.candidate_score}
																	{@const cVal = Math.round(((rel.confidence_score || rel.confidence || rel.candidate_score || 0.75) <= 1 ? (rel.confidence_score || rel.confidence || rel.candidate_score || 0.75) * 100 : (rel.confidence_score || rel.confidence || rel.candidate_score)))}
																	<span class="ml-0.5 font-mono font-extrabold text-[9px] px-1 py-0.2 rounded bg-black/10 text-stone-900">{cVal}%</span>
																{/if}
															</span>
														{/if}
													</div>
													<div class="font-bold text-[#1C1917] text-xs">
														{isLlm ? 'Estratto con AI' : rel.identification_label || 'Scansione Testuale Automatica'}
													</div>
													{#if isLlm && rel.llm_model}
														<div class="text-[10px] text-[#78716C] font-mono">
															({rel.llm_model})
														</div>
													{/if}
												</div>
											</div>

											<!-- Azioni: Elimina & Dettagli -->
											<div class="flex items-center gap-1 shrink-0">
												<button
													type="button"
													onclick={(e) => {
														e.stopPropagation();
														deleteRelation(group.sourceArticle, targetLabel);
													}}
													title="Elimina manualmente questo riferimento"
													class="p-1.5 rounded-lg text-stone-400 hover:text-rose-700 hover:bg-rose-100 transition-colors cursor-pointer"
												>
													<Trash2 class="w-4 h-4" />
												</button>

												<div class="w-7 h-7 rounded-full bg-[#FAF6F0] border border-[#E7DFD5] flex items-center justify-center shrink-0 text-[#78716C] {isAbrogationRel ? 'opacity-50' : 'group-hover:bg-[#7A2222] group-hover:text-white group-hover:border-[#7A2222]'} transition-colors">
													<ChevronRight class="w-4 h-4" />
												</div>
											</div>
										</div>

										<!-- Footer Tessera: Target Normativo o Legge Abrogante -->
										<div class="pt-2 border-t border-[#F5EBE6] flex items-center gap-1.5 font-mono font-bold {isAbrogationRel ? 'text-rose-900' : 'text-[#7A2222]'} text-xs truncate">
											<Target class="w-3.5 h-3.5 text-[#7A2222] shrink-0" />
											<span class="truncate" title={targetLabel}>{targetLabel}</span>
										</div>
									</div>
								{/each}
							</div>
					{/if}

					<!-- VISTA DETTAGLIATA PER L'ARTICOLO (Se currentMode === 'detailed') -->
					{#if currentMode === 'detailed'}
						<div class="space-y-3 pl-1 sm:pl-2 animate-in fade-in">
							{#each group.relations as rel}
								{@const isLlm = rel.identification_method === 'OLLAMA_LLM_EXTRACTED' || rel.identification_method === 'OLLAMA_LLM_AUTO' || (rel.identification_label && rel.identification_label.toLowerCase().includes('ollama'))}
								{@const isAbrogationRel = rel.is_abrogated_transfer || rel.family === 'AMENDMENT' || rel.type === 'ABROGATION' || (rel.explanation && rel.explanation.toLowerCase().includes('abrogat'))}

								<div class="p-3.5 rounded-xl border space-y-2 text-xs {isAbrogationRel ? 'bg-rose-50/50 border-rose-300' : 'bg-[#FAF6F0] border-[#E7DFD5]'}">
									<div class="flex items-center justify-between gap-2 flex-wrap">
										<div class="flex items-center gap-2 flex-wrap">
											<Badge variant={getFamilyBadgeVariant(rel.family)}>
												{rel.family || 'REFERENCE'} / {rel.type || 'GENERIC'}
												{#if rel.confidence_score || rel.confidence || rel.candidate_score}
													{@const cVal = Math.round(((rel.confidence_score || rel.confidence || rel.candidate_score || 0.75) <= 1 ? (rel.confidence_score || rel.confidence || rel.candidate_score || 0.75) * 100 : (rel.confidence_score || rel.confidence || rel.candidate_score)))}
 													<span class="ml-1 font-mono font-extrabold text-[10px] px-1 py-0.2 rounded bg-black/10">{cVal}%</span>
												{/if}
											</Badge>

											{#if rel.object_kind === 'EFFECT' || isAbrogationRel}
												<span class="px-2 py-0.5 text-[10px] font-bold rounded-md bg-rose-100 text-rose-900 border border-rose-300">
													⚡ NORMATIVE EFFECT / ABROGATION
												</span>
											{/if}
										</div>

										<!-- Metodo Badge -->
										<div class="flex items-center gap-1 text-[10px] font-mono">
											{#if isLlm}
												<span class="px-2 py-0.5 font-bold bg-purple-100 text-purple-900 border border-purple-300 rounded-md">
													🤖 {rel.identification_label || 'Estratto con AI'}
												</span>
											{:else if rel.identification_method === 'REGEX_HEURISTIC'}
												<span class="px-2 py-0.5 font-bold bg-amber-100 text-amber-950 border border-amber-300 rounded-md">
													⚡ {rel.identification_label}
												</span>
											{:else}
												<span class="px-2 py-0.5 font-bold bg-sky-100 text-sky-900 border border-sky-300 rounded-md">
													🔍 {rel.identification_label || 'Scansione Testuale Automatica'}
												</span>
											{/if}
										</div>
									</div>

									<!-- Abrogation Info Box -->
									{#if isAbrogationRel}
										<div class="p-2.5 rounded-lg bg-rose-100/70 border border-rose-300 text-rose-950 text-[11px] font-serif space-y-0.5">
											<strong class="text-rose-900 block font-sans">📌 Disposizione Abrogata:</strong>
											{rel.explanation || rel.source_evidence || `Relazione di abrogazione registrata per questo articolo.`}
										</div>
									{/if}

									<!-- Target Information -->
									<div class="flex items-center gap-2 font-bold text-[#1C1917] flex-wrap pt-0.5">
										<span class="text-[#78716C] font-normal">Target Normativo:</span>
										{#if rel.target?.provision?.article}
											<span class="px-2 py-0.5 font-mono text-xs font-bold rounded-md bg-[#7A2222] text-white shadow-2xs">
												🎯 {rel.target.provision.article}
											</span>
											{#if rel.target.raw_text && rel.target.raw_text !== rel.target.provision.article}
												<span class="text-[11px] text-[#78716C] font-normal">({rel.target.raw_text})</span>
											{/if}
										{:else}
											<span class="font-display text-[#7A2222] text-xs font-bold">
												{rel.target?.raw_text || rel.target_article || 'Rinvio Generico'}
											</span>
										{/if}
									</div>

									<!-- Explanation -->
									{#if rel.explanation}
										<div class="text-[11px] text-[#57534E] leading-relaxed">
											<strong class="text-[#78716C]">Spiegazione:</strong> {rel.explanation}
										</div>
									{/if}

									<!-- Evidence Quote -->
									{#if rel.source_evidence}
										<div class="bg-white rounded-lg p-2.5 border border-[#E7DFD5] text-[11px] text-[#57534E] font-serif italic">
											<span class="not-italic text-[10px] font-bold uppercase tracking-wide text-[#78716C] block mb-0.5">Evidenza Testuale Estratta:</span>
											"{rel.source_evidence}"
										</div>
									{/if}
								</div>
							{/each}
						</div>
					{/if}

				</div>
			{/each}
		</div>
	{/if}
</div>

<style>
	@keyframes loading-slide {
		0% {
			transform: translateX(-100%);
			width: 30%;
		}
		50% {
			width: 65%;
		}
		100% {
			transform: translateX(350%);
			width: 30%;
		}
	}
	:global(.animate-loading-slide) {
		animation: loading-slide 1.8s infinite ease-in-out;
	}
</style>

<!-- Modal for Manual Relation Addition -->
{#if showAddModal}
	<div class="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/50 backdrop-blur-xs">
		<div class="bg-white rounded-2xl max-w-md w-full p-5 border border-[#E7DFD5] shadow-2xl space-y-4 animate-in fade-in">
			<div class="flex items-center justify-between border-b border-[#E7DFD5] pb-2">
				<h3 class="text-sm font-bold text-[#7A2222] font-display flex items-center gap-1.5">
					<Plus class="w-4 h-4 text-emerald-700" /> Aggiungi Riferimento Normativo Manuale
				</h3>
				<button onclick={() => (showAddModal = false)} class="text-stone-400 hover:text-stone-700 font-bold p-1">✕</button>
			</div>

			<div class="space-y-3 text-xs">
				<div>
					<label class="font-bold text-[#1C1917] block mb-1">Articolo Sorgente:</label>
					<input
						type="text"
						bind:value={addSourceArticle}
						placeholder="es. Art. 15"
						class="w-full p-2 bg-[#FAF6F0] rounded-lg border border-[#E7DFD5] font-mono font-bold focus:outline-none focus:border-[#7A2222]"
					/>
				</div>

				<div>
					<label class="font-bold text-[#1C1917] block mb-1">Famiglia Relazione:</label>
					<select
						bind:value={addFamily}
						class="w-full p-2 bg-white rounded-lg border border-[#E7DFD5] font-bold focus:outline-none focus:border-[#7A2222]"
					>
						<option value="REFERENCE">REFERENCE (Rinvio / Citazione)</option>
						<option value="AMENDMENT">AMENDMENT (Abrogazione / Modifica)</option>
						<option value="APPLICATION">APPLICATION (Applicazione)</option>
						<option value="PRECEDENCE">PRECEDENCE (Deroga / Eccezione)</option>
						<option value="CONDITION">CONDITION (Condizione)</option>
					</select>
				</div>

				<div>
					<label class="font-bold text-[#1C1917] block mb-1">Atto / Articolo Destinazione:</label>
					<input
						type="text"
						bind:value={addTargetText}
						placeholder="es. Art. 3 del R.D. 262/1942"
						class="w-full p-2 bg-white rounded-lg border border-[#E7DFD5] focus:outline-none focus:border-[#7A2222]"
					/>
				</div>

				<div>
					<label class="font-bold text-[#1C1917] block mb-1">Citazione Testuale / Evidenza (Opzionale):</label>
					<textarea
						bind:value={addEvidence}
						placeholder="Estratto del testo che contiene la citazione..."
						rows="3"
						class="w-full p-2 bg-white rounded-lg border border-[#E7DFD5] focus:outline-none focus:border-[#7A2222]"
					></textarea>
				</div>
			</div>

			<div class="flex items-center justify-end gap-2 pt-2 border-t border-[#E7DFD5]">
				<Button variant="outline" size="sm" onclick={() => (showAddModal = false)}>Annulla</Button>
				<Button variant="primary" size="sm" onclick={submitAddRelation} disabled={!addSourceArticle || !addTargetText}>
					Salva Riferimento
				</Button>
			</div>
		</div>
	</div>
{/if}
