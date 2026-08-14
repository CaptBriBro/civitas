<script lang="ts">
	import Badge from '$lib/components/ui/Badge.svelte';
	import Button from '$lib/components/ui/Button.svelte';
	import { AlertTriangle, Link2, Eye, RefreshCw, Play, ShieldAlert, FileText, ChevronRight, Scale, LayoutGrid, List, Sparkles, CheckCircle2 } from 'lucide-svelte';
	import { settingsStore, API_BASE } from '$lib/stores/appState';
	import { ollamaStatusStore } from '$lib/stores/ollamaStore';

	let {
		taskId,
		taskResult,
		articles = [],
		normativeRelations = [],
		linkedLawsList = [],
		linkedLawsAudit,
		downloadingLawsMap = {},
		tasksStore,
		ollamaActive = false,
		onrefresh,
		handleArticleBadgeHover,
		handleArticleBadgeLeave,
		onexecutelaw,
		onopendetail
	} = $props();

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
	let loadingSingle = $state<Record<string, boolean>>({});
	let error = $state('');
	let successMsg = $state('');

	let abrogationScope = $state<'unresolved' | 'all'>('unresolved');

	async function reconcileSingleAbrogationWithOllama(law: any, targetArt?: string) {
		const key = targetArt ? `${law.id}-${targetArt}` : law.id;
		if (!selectedModel || !taskId) return;
		loadingSingle[key] = true;

		try {
			const res = await fetch(`${API_BASE}/verify-abrogation-llm`, {
				method: 'POST',
				headers: { 'Content-Type': 'application/json' },
				body: JSON.stringify({
					task_id: taskId,
					law_id: law.id,
					target_article: targetArt || law.target_article || (law.target_articles ? law.target_articles[0] : 'Art. 1'),
					model: selectedModel
				})
			});

			if (res.ok) {
				if (onrefresh) onrefresh();
			} else {
				console.error('Errore durante l\'analisi dell\'abrogazione singola');
			}
		} catch (e) {
			console.error(e);
		} finally {
			loadingSingle[key] = false;
		}
	}

	const models = $derived($ollamaStatusStore?.models || []);

	let totalAbrogationsCount = $derived(
		(linkedLawsList || []).reduce((acc: number, law: any) => acc + (law.target_articles?.length || 1), 0)
	);

	let unresolvedAbrogationsCount = $derived(
		(linkedLawsList || []).filter(
			(law: any) =>
				!law.source_law_article ||
				law.title?.toUpperCase().includes('LEGGE ABROGANTE') ||
				law.title?.toUpperCase().includes('ATTO ABROGANTE') ||
				law.title?.toUpperCase().includes('SPECIAL')
		).reduce((acc: number, law: any) => acc + (law.target_articles?.length || 1), 0) || totalAbrogationsCount
	);

	async function reconcileAbrogationsWithOllama() {
		if (!selectedModel || !taskId) return;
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
					only_regex: abrogationScope === 'unresolved'
				})
			});

			if (res.ok) {
				const label = abrogationScope === 'unresolved' ? 'sulle abrogazioni generiche' : 'su tutte le abrogazioni';
				successMsg = `Riconciliazione avviata in background ${label} con il modello ${selectedModel}!`;
				if (onrefresh) onrefresh();
			} else {
				error = 'Errore durante la riconciliazione con Ollama.';
			}
		} catch (e: any) {
			error = e.message || 'Errore di connessione.';
		} finally {
			loading = false;
		}
	}

	// Per-law view mode state: 'grid' (default) or 'detailed'
	let lawViewModes = $state<Record<string, 'grid' | 'detailed'>>({});
	// Expanded drawer state per article badge
	let expandedArtMap = $state<Record<string, boolean>>({});

	// Helper to extract numeric article number for sorting
	function extractArtNumber(str: string): number {
		const m = (str || '').match(/\d+/);
		return m ? parseInt(m[0], 10) : 999999;
	}

	function getOfficialTextForArticle(artTag: string, law: any): string {
		const matchedArt = (articles || []).find(
			(a: any) => a.article === artTag || a.numero == extractArtNumber(artTag)
		);
		const matchedVer = (law.target_versions || []).find(
			(v: any) => v.article === artTag || v.version_label === artTag || `${v.article} (${v.version_label})` === artTag
		);
		const matchedRel = (normativeRelations || []).find(
			(r: any) => r.source_article === artTag || r.target?.provision?.article === artTag
		);

		return (
			matchedVer?.text ||
			matchedArt?.text ||
			matchedRel?.source_evidence ||
			matchedVer?.notes ||
			matchedArt?.notes ||
			law.reason ||
			`Testo normativo per la disposizione ${artTag}.`
		);
	}

	function sortArticlesNumerically(list: string[]): string[] {
		return [...(list || [])].sort((a, b) => {
			const numA = extractArtNumber(a);
			const numB = extractArtNumber(b);
			if (numA !== numB) return numA - numB;
			return a.localeCompare(b, undefined, { numeric: true, sensitivity: 'base' });
		});
	}

	function cleanAndDeduplicateArticles(list: string[]): string[] {
		const uniqueArts = new Set<string>();
		for (const item of list || []) {
			if (!item) continue;
			const m = item.match(/(?:Art\.\s*\d+[\w\-]*|Articolo\s+\d+[\w\-]*)/i);
			if (m) {
				const cleanName = m[0].replace(/^Articolo/i, 'Art.');
				uniqueArts.add(cleanName);
			} else {
				const cleanItem = item.split('(')[0].trim();
				if (cleanItem) uniqueArts.add(cleanItem);
			}
		}
		return sortArticlesNumerically(Array.from(uniqueArts));
	}

	// Filter strictly for repealing laws only
	let repealingLawsOnly = $derived(
		(linkedLawsList || []).filter(
			(law: any) =>
				law.link_type === 'ABROGATION' ||
				law.reason?.toUpperCase().includes('ABROGAZIONE') ||
				(law.target_versions || []).some(
					(v: any) => v.link_type === 'ABROGATION' || v.version_label?.includes('Abrogat')
				)
		)
	);
</script>

<div class="space-y-4">
	{#if linkedLawsAudit && linkedLawsAudit.has_mismatch}
		<div class="p-4 rounded-2xl bg-amber-50 border border-amber-300 text-amber-950 space-y-1.5 shadow-2xs">
			<div class="flex items-start gap-2 font-bold text-xs text-amber-900">
				<AlertTriangle class="w-4 h-4 text-amber-700 shrink-0 mt-0.5" />
				<span>{linkedLawsAudit.warning_message}</span>
			</div>
			<p class="text-[11px] text-amber-800 leading-relaxed font-serif pl-6">
				<strong>Audit Informativo:</strong> Più articoli abrogati possono fare riferimento alla medesima legge speciale (es. <em>Legge 19 maggio 1975, n. 151</em> che abroga contemporaneamente più articoli delle Preleggi o del Codice Civile).
			</p>
		</div>
	{/if}

	<div class="p-4 rounded-2xl bg-[#FAF6F0] border border-[#E7DFD5] space-y-3">
		<div class="flex flex-col sm:flex-row items-start sm:items-center justify-between gap-3">
			<div>
				<div class="flex items-center gap-2 text-[#7A2222] font-bold text-xs font-display">
					<ShieldAlert class="w-4 h-4 text-[#7A2222] shrink-0" />
					<span>Leggi ed Atti Abroganti la Normativa ({repealingLawsOnly.length})</span>
				</div>
				<p class="text-xs text-[#57534E] leading-relaxed font-serif mt-1">
					Sintesi di tutte le disposizioni e le leggi speciali che hanno abrogato o sostituito articoli di questo atto.
				</p>
			</div>

			{#if ollamaActive}
				<div class="flex items-center gap-2 flex-wrap shrink-0">
					<select
						bind:value={selectedModel}
						class="bg-white border border-[#E7DFD5] rounded-xl px-3 py-1.5 text-xs text-[#1C1917] font-mono font-bold focus:outline-none focus:border-[#7A2222] shadow-2xs cursor-pointer"
					>
						{#each models as m}
							<option value={m}>{m}</option>
						{/each}
					</select>

					<select
						bind:value={abrogationScope}
						class="bg-white border border-[#E7DFD5] rounded-xl px-3 py-1.5 text-xs text-[#7A2222] font-bold focus:outline-none focus:border-[#7A2222] shadow-2xs cursor-pointer"
					>
						<option value="unresolved">⚡ Solo Abrogazioni Generiche ({unresolvedAbrogationsCount})</option>
						<option value="all">🔄 Tutte le Abrogazioni ({totalAbrogationsCount})</option>
					</select>

					<button
						type="button"
						onclick={reconcileAbrogationsWithOllama}
						disabled={loading || isBulkJobRunning || !selectedModel}
						class="px-4 py-1.5 bg-[#7A2222] text-white text-xs font-bold rounded-xl hover:bg-[#631B1B] disabled:opacity-50 transition-colors shadow-2xs inline-flex items-center gap-1.5 cursor-pointer"
					>
						{#if loading || isBulkJobRunning}
							<RefreshCw class="w-3.5 h-3.5 animate-spin text-amber-300" />
							Analisi in corso...
						{:else}
							<Sparkles class="w-3.5 h-3.5 text-amber-300" />
							🤖 Riconcilia con Ollama
						{/if}
					</button>
				</div>
			{/if}
		</div>

		<!-- Visual Progress Bar & Terminal Logs Streaming -->
		{#if isBulkJobRunning || isBulkJobStale || isBulkJobStopped}
			{@const currentIdx = bulkJobInfo?.current || 1}
			{@const totalCount = bulkJobInfo?.total || totalAbrogationsCount || 1}
			{@const percentProgress = Math.min(100, Math.max(0, Math.round((currentIdx / totalCount) * 100)))}

			<div class="p-4 rounded-2xl bg-amber-50/70 border border-amber-200 space-y-3 shadow-2xs">
				<div class="flex items-center justify-between gap-3 text-xs font-bold">
					<div class="flex items-center gap-2 text-[#7A2222]">
						<span class="inline-block w-2.5 h-2.5 rounded-full bg-[#7A2222] {isBulkJobRunning ? 'animate-ping' : ''}"></span>
						<span>🤖 Riconciliazione Abrogazioni Ollama ({selectedModel})</span>
					</div>
					<div class="flex items-center gap-2 font-mono text-[#78716C]">
						<span>{currentIdx} / {totalCount} Disposizioni</span>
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
						<span>Terminal Log in Tempo Reale (Ollama CLI)</span>
						<span>In elaborazione: {bulkJobInfo?.current_article || 'Analisi'}</span>
					</div>
					<pre class="whitespace-pre-wrap font-mono text-[11px] text-emerald-400">{taskResult?.logs || `[${new Date().toLocaleTimeString()}] 🤖 Ollama (${selectedModel}): Riconciliazione in corso per ${bulkJobInfo?.current_article || 'Articolo'}...`}</pre>
				</div>
			</div>
		{/if}

		{#if loading || isBulkJobRunning}
			<div class="p-3.5 bg-amber-50 border border-amber-300 rounded-xl text-xs text-amber-950 flex items-center justify-between shadow-2xs">
				<span class="flex items-center gap-2 font-medium">
					<span class="inline-block w-2.5 h-2.5 rounded-full bg-amber-600 animate-ping shrink-0"></span>
					🤖 Riconciliazione abrogazioni Ollama in corso ({bulkJobInfo?.current || 1}/{bulkJobInfo?.total || totalAbrogationsCount})...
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
					onclick={reconcileAbrogationsWithOllama}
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

	{#if repealingLawsOnly.length === 0}
		<div class="p-8 text-center text-xs text-[#78716C] bg-[#FAF6F0] rounded-2xl border border-[#E7DFD5]">
			Nessuna legge speciale abrogante aggiuntiva rilevata per questo task.
		</div>
	{:else}
		<div class="space-y-6">
			{#each repealingLawsOnly as law}
				{@const rawTargetLabels = law.target_version_labels && law.target_version_labels.length > 0 ? law.target_version_labels : (law.target_articles || [law.target_article].filter(Boolean))}
				{@const abrogatedTargetList = rawTargetLabels.filter((label: string) => !label.includes('Vigente'))}
				{@const finalTargetList = abrogatedTargetList.length > 0 ? abrogatedTargetList : [law.target_article || 'Articolo Abrogato']}
				{@const sortedCleanList = cleanAndDeduplicateArticles(finalTargetList)}
				{@const lawState = downloadingLawsMap[law.id]}
				{@const isDownloaded = lawState?.status === 'COMPLETED' || (tasksStore || []).some((t: any) => (t.id === law.id || t.title?.toUpperCase() === law.title?.toUpperCase()) && t.status === 'COMPLETED')}
				{@const currentMode = lawViewModes[law.id] || 'grid'}

				<div class="p-5 sm:p-6 rounded-2xl bg-white border border-[#E7DFD5] shadow-xs space-y-5">
					
					<!-- Header Law Section with Per-Law View Switcher Icons -->
					<div class="flex flex-col sm:flex-row items-start sm:items-center justify-between gap-3 pb-4 border-b border-[#E7DFD5]">
						<div class="space-y-1">
							<div class="flex items-center gap-2 flex-wrap">
								<span class="text-base font-bold text-[#7A2222] font-display">{law.title}</span>
								
								<span class="px-2.5 py-0.5 text-[10px] font-bold rounded-md bg-rose-100 text-rose-900 border border-rose-300">
									⚡ ATTO ABROGANTE
								</span>

								{#if isDownloaded}
									<Badge variant="green">SCARICATA LOCALE (100%)</Badge>
								{:else}
									<Badge variant="amber">COLLEGAMENTO PENDENTE</Badge>
								{/if}
							</div>
							<p class="text-xs text-[#78716C] font-serif italic">
								{law.description || `Scaricamento e parsing strutturato degli Artt. collegati.`}
							</p>
						</div>

						<div class="flex items-center gap-2.5 shrink-0 self-end sm:self-center">

							<!-- Icon-Only Per-Law View Switcher with Tooltips -->
							<div class="inline-flex p-1 bg-[#FAF6F0] rounded-xl border border-[#E7DFD5] shadow-2xs">
								<button
									onclick={() => lawViewModes[law.id] = 'grid'}
									title="Visualizza Griglia Compatta"
									class="p-1.5 rounded-lg transition-all cursor-pointer {currentMode === 'grid' ? 'bg-[#7A2222] text-white shadow-2xs' : 'text-[#78716C] hover:text-[#1C1917] hover:bg-[#F5EBE6]'}"
								>
									<LayoutGrid class="w-4 h-4" />
								</button>
								<button
									onclick={() => lawViewModes[law.id] = 'detailed'}
									title="Visualizza Lista Dettagliata Abrogazioni"
									class="p-1.5 rounded-lg transition-all cursor-pointer {currentMode === 'detailed' ? 'bg-[#7A2222] text-white shadow-2xs' : 'text-[#78716C] hover:text-[#1C1917] hover:bg-[#F5EBE6]'}"
								>
									<List class="w-4 h-4" />
								</button>
							</div>

							{#if ollamaActive}
								<button
									type="button"
									onclick={() => reconcileSingleAbrogationWithOllama(law)}
									disabled={loadingSingle[law.id] || !selectedModel}
									title="Analizza e riconcilia questo atto abrogante con Ollama"
									class="px-3.5 py-1.5 bg-[#7A2222] text-white hover:bg-[#631B1B] rounded-xl text-xs font-bold transition-all shadow-2xs cursor-pointer inline-flex items-center gap-1.5 active:scale-95 disabled:opacity-50"
								>
									{#if loadingSingle[law.id]}
										<RefreshCw class="w-3.5 h-3.5 animate-spin text-amber-300" />
										Analisi...
									{:else}
										<Sparkles class="w-3.5 h-3.5 text-amber-300" />
										🤖 Analizza con Ollama
									{/if}
								</button>
							{/if}

							{#if isDownloaded}
								<Button
									variant="outline"
									size="sm"
									onclick={(e) => { e.stopPropagation(); onopendetail(law.id); }}
								>
									<Eye class="w-3.5 h-3.5 text-[#7A2222]" />
									Apri Dettaglio Legge
								</Button>
							{:else if lawState?.status === 'RUNNING'}
								<Button variant="secondary" size="sm" disabled>
									<RefreshCw class="w-3.5 h-3.5 animate-spin text-[#7A2222]" />
									Scaricamento...
								</Button>
							{:else}
								<Button
									variant="secondary"
									size="sm"
									onclick={(e) => onexecutelaw(law.id, e)}
								>
									<Play class="w-3.5 h-3.5" />
									Scarica Legge Ora
								</Button>
							{/if}
						</div>
					</div>

					<!-- DEFAULT VISTA COMPATTA PER LA LEGGE (Se currentMode === 'grid') -->
					{#if currentMode === 'grid'}
						<div class="bg-[#FAF6F0] rounded-xl p-4 border border-[#E7DFD5] space-y-3 animate-in fade-in">
							<p class="text-xs font-bold text-[#1C1917]">
								Articoli e Versioni storiche abrogate dall'atto ({sortedCleanList.length}):
							</p>

							<div class="grid grid-cols-2 sm:grid-cols-3 md:grid-cols-4 lg:grid-cols-5 gap-2.5">
								{#each sortedCleanList as artTag}
									{@const matchedVer = law.target_versions?.find((v: any) => v.article === artTag || v.version_label === artTag || `${v.article} (${v.version_label})` === artTag)}
									{@const sourceArt = matchedVer?.source_law_article || law.source_law_article}
									{@const expKey = `${law.id}-${artTag}`}
									{@const isExpanded = expandedArtMap[expKey]}
									{@const officialText = getOfficialTextForArticle(artTag, law)}

									<div class="{isExpanded ? 'col-span-2 sm:col-span-3 md:col-span-4 lg:col-span-5' : ''} space-y-2 transition-all">
										<button
											type="button"
											class="w-full bg-white border border-[#E7DFD5] rounded-xl px-3.5 py-2.5 text-xs flex items-center justify-between gap-1.5 shadow-2xs hover:border-[#7A2222] transition-colors cursor-pointer group text-left {isExpanded ? 'border-[#7A2222] bg-[#FAF6F0]' : ''}"
											onmouseenter={(e) => sourceArt && handleArticleBadgeHover(e, sourceArt, law)}
											onmouseleave={handleArticleBadgeLeave}
											onclick={() => { expandedArtMap[expKey] = !expandedArtMap[expKey]; }}
										>
											<div class="flex items-center gap-1.5 text-[#7A2222] font-mono font-bold">
												<FileText class="w-3.5 h-3.5 text-[#7A2222]" />
												<span>{artTag}</span>
											</div>
											<ChevronRight class="w-3.5 h-3.5 text-[#78716C] group-hover:text-[#7A2222] transition-transform {isExpanded ? 'rotate-90 text-[#7A2222]' : ''}" />
										</button>

										{#if isExpanded}
											<div class="p-4 bg-rose-50/90 rounded-2xl border border-rose-300 space-y-3 text-xs animate-in fade-in shadow-md">
												<div class="flex items-center justify-between font-bold text-rose-950 flex-wrap gap-2 pb-2 border-b border-rose-200">
													<span class="flex items-center gap-2 font-display text-rose-900 text-sm">
														🚫 Disposizione Abrogata: <span class="font-mono bg-white px-2.5 py-1 rounded-lg border border-rose-300 text-rose-950 shadow-2xs">{artTag}</span>
													</span>
													{#if sourceArt}
														<span class="text-xs font-mono text-rose-900 font-bold bg-rose-200/80 px-2.5 py-1 rounded-lg border border-rose-300 shadow-2xs">
															Disposto da {sourceArt}
														</span>
													{/if}
												</div>

												<div class="p-3 bg-white rounded-xl border border-rose-200 text-rose-950 space-y-1 shadow-2xs">
													<strong class="font-sans block text-[10px] uppercase text-rose-900 font-bold tracking-wider mb-1">
														📜 Testo Ufficiale della Disposizione Abrogata:
													</strong>
													<p class="text-xs text-[#1C1917] font-serif leading-relaxed italic bg-[#FAF6F0] p-2.5 rounded-lg border border-[#E7DFD5]">
														"{officialText}"
													</p>
												</div>

												<div class="flex items-center justify-between pt-1 flex-wrap gap-3">
													<div class="flex items-center gap-2 flex-wrap">
														<span class="text-xs text-rose-900 font-semibold italic">
															Atto Abrogante: <strong>{law.title}</strong>
														</span>
														{#if ollamaActive}
															<button
																type="button"
																onclick={() => reconcileSingleAbrogationWithOllama(law, artTag)}
																disabled={loadingSingle[`${law.id}-${artTag}`] || !selectedModel}
																class="px-3 py-1 text-xs font-bold rounded-xl bg-purple-900 text-purple-100 hover:bg-purple-950 transition-colors shadow-2xs cursor-pointer active:scale-95 disabled:opacity-50 inline-flex items-center gap-1.5"
															>
																{#if loadingSingle[`${law.id}-${artTag}`]}
																	<RefreshCw class="w-3.5 h-3.5 animate-spin text-amber-300" />
																	Analisi...
																{:else}
																	<Sparkles class="w-3.5 h-3.5 text-amber-300" />
																	🤖 Analizza {artTag} con Ollama
																{/if}
															</button>
														{/if}
													</div>
													{#if isDownloaded}
														<button
															type="button"
															onclick={() => onopendetail(law.id)}
															class="px-3.5 py-1.5 text-xs font-bold rounded-xl bg-rose-700 text-white hover:bg-rose-800 transition-colors shadow-2xs cursor-pointer active:scale-95"
														>
															Apri Dettaglio Legge Abrogante →
														</button>
													{:else}
														<button
															type="button"
															onclick={(e) => onexecutelaw(law.id, e)}
															class="px-3.5 py-1.5 text-xs font-bold rounded-xl bg-amber-600 text-white hover:bg-amber-700 transition-colors shadow-2xs cursor-pointer active:scale-95"
														>
															Scarica Legge Abrogante Ora →
														</button>
													{/if}
												</div>
											</div>
										{/if}
									</div>
								{/each}
							</div>
						</div>
					{/if}

					<!-- VISTA DETTAGLIATA PER LA LEGGE (Se currentMode === 'detailed') -->
					{#if currentMode === 'detailed'}
						<div class="space-y-2.5 animate-in fade-in">
							<p class="text-xs font-bold text-[#1C1917] mb-1">
								Elenco Dettagliato Articoli Abrogati dall'atto ({sortedCleanList.length}):
							</p>

							{#each sortedCleanList as artTag}
								{@const matchedVer = law.target_versions?.find((v: any) => v.article === artTag || v.version_label === artTag || `${v.article} (${v.version_label})` === artTag)}
								{@const sourceArt = matchedVer?.source_law_article || law.source_law_article}
								{@const expKeyDet = `${law.id}-${artTag}-det`}
								{@const isDetExpanded = expandedArtMap[expKeyDet]}

								<div class="space-y-2">
									<div class="bg-[#FAF6F0] rounded-xl p-3.5 border border-[#E7DFD5] flex items-center justify-between gap-3 text-xs shadow-2xs hover:border-[#7A2222] transition-all">
										<div class="flex items-center gap-3">
											<div class="p-2 rounded-lg bg-rose-100 border border-rose-300 text-rose-900 shrink-0">
												<FileText class="w-4 h-4 text-rose-700" />
											</div>
											<div>
												<div class="flex items-center gap-2">
													<span class="font-bold text-[#1C1917] font-mono text-xs">{artTag}</span>
													<span class="text-[11px] text-[#78716C] italic font-serif">Abrogato</span>
												</div>
												<p class="text-[11px] text-[#57534E] font-serif mt-0.5">
													Abrogato da <strong>{law.title}</strong>
												</p>
											</div>
										</div>

										<div class="flex items-center gap-2 shrink-0">
											<button
												type="button"
												onclick={() => { expandedArtMap[expKeyDet] = !expandedArtMap[expKeyDet]; }}
												class="px-3 py-1.5 bg-rose-100 text-rose-900 border border-rose-300 hover:bg-rose-200 rounded-xl text-xs font-bold transition-all cursor-pointer inline-flex items-center gap-1 shadow-2xs active:scale-95"
											>
												{sourceArt ? `(disposto da ${sourceArt})` : 'Mostra Dettaglio Abrogazione'} <ChevronRight class="w-3.5 h-3.5 transition-transform {isDetExpanded ? 'rotate-90' : ''}" />
											</button>
										</div>
									</div>

									{#if isDetExpanded}
										{@const officialTextDet = getOfficialTextForArticle(artTag, law)}
										<div class="p-3.5 bg-rose-50/90 rounded-xl border border-rose-300 space-y-2 text-xs animate-in fade-in shadow-2xs ml-4">
											<strong class="font-sans block text-[10px] uppercase text-rose-900 font-bold tracking-wide">📜 Testo Ufficiale della Disposizione Abrogata:</strong>
											<p class="text-xs text-[#1C1917] font-serif italic bg-white p-2.5 rounded-lg border border-rose-200 leading-relaxed">
												"{officialTextDet}"
											</p>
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
