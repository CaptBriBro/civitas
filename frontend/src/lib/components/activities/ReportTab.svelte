<script lang="ts">
	import Badge from '$lib/components/ui/Badge.svelte';
	import Button from '$lib/components/ui/Button.svelte';
	import {
		BarChart3,
		BookOpen,
		Sparkles,
		AlertTriangle,
		Link2,
		Cpu,
		Play,
		CheckCircle2,
		FileText,
		ExternalLink,
		HelpCircle,
		RefreshCw
	} from 'lucide-svelte';

	interface Props {
		taskId: string;
		taskStatus?: string;
		taskResult?: any;
		articles?: any[];
		ollamaActive: boolean;
		onstartollama?: () => void;
		ondoublecheckllm?: (taskId: string, lawId: string, targetArticle: string, e?: Event) => void;
		onselecttab?: (tab: string) => void;
	}

	let {
		taskId,
		taskStatus,
		taskResult,
		articles = [],
		ollamaActive,
		onstartollama,
		ondoublecheckllm,
		onselecttab
	}: Props = $props();

	// Summary statistics derived from Phase 1 heuristic result
	let totalArticlesCount = $derived((articles || []).length);
	let isDownloading = $derived(taskStatus === 'IN_PROGRESS');
	let isCompleted = $derived(taskStatus === 'COMPLETED');

	let existingSourceArticles = $derived(
		new Set([
			...(taskResult?.normative_relations || []).map((r: any) => r.source_article),
			...(taskResult?.normative_references || []).map((r: any) => r.source_article)
		])
	);

	let candidateRelations = $derived(
		(articles || [])
			.filter(
				(a: any) =>
					a.candidate_score &&
					a.candidate_score >= 0.50 &&
					!existingSourceArticles.has(a.article)
			)
			.flatMap((a: any) => {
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
					type: 'HEURISTIC_CANDIDATE',
					object_kind: 'CANDIDATE',
					source_evidence: snip,
					target: {
						raw_text: snip,
						provision: { article: null }
					},
					identification_method: 'REGEX_HEURISTIC',
					identification_label: 'Scansione Testuale Automatica',
					confidence_score: Math.round((a.candidate_score || 0.75) * 100)
				}));
			})
	);

	let allRelations = $derived([
		...(taskResult?.normative_relations || []),
		...(taskResult?.normative_references || []).map((r: any) => ({
			source_article: r.source_article,
			family: r.family || 'REFERENCE',
			type: r.reference_type || r.type || 'GENERIC',
			target: { raw_text: r.target_act_title || r.target_article || r.target?.raw_text, provision: { article: r.target_article } },
			identification_method: r.identification_method
		})),
		...candidateRelations
	]);

	let totalReferencesCount = $derived(allRelations.length);

	let abrogationCount = $derived(
		allRelations.filter(
			(r: any) =>
				r.family === 'AMENDMENT' ||
				r.type === 'ABROGATION' ||
				r.type === 'REPEAL' ||
				(r.target?.raw_text && r.target.raw_text.toLowerCase().includes('abrogat'))
		).length
	);

	let referenceCount = $derived(
		allRelations.filter((r: any) => r.family === 'REFERENCE' || r.type === 'GENERIC' || r.type === 'HEURISTIC_CANDIDATE').length
	);

	let precedenceCount = $derived(
		allRelations.filter((r: any) => r.family === 'PRECEDENCE' || r.type === 'DEROGATION' || r.type === 'EXCEPTION').length
	);

	let applicationCount = $derived(
		allRelations.filter((r: any) => r.family === 'APPLICATION' || r.type === 'DIRECT' || r.type === 'COMPATIBLE').length
	);

	let amendmentCount = $derived(
		allRelations.filter((r: any) => (r.family === 'AMENDMENT' && r.type !== 'ABROGATION') || r.type === 'REPLACEMENT' || r.type === 'MODIFICATION').length
	);

	let rawLinkedLaws = $derived(taskResult?.linked_laws || []);

	// Strictly deduplicate linked laws by title/ID
	let linkedLaws = $derived.by(() => {
		const seen = new Set<string>();
		const unique: any[] = [];
		for (const item of rawLinkedLaws) {
			const key = String(item.title || item.id || '').toUpperCase().replace(/[^A-Z0-9]/g, '');
			if (key && !seen.has(key)) {
				seen.add(key);
				unique.push(item);
			}
		}
		return unique;
	});

	// Detect broken links / external connected laws
	let localArticleNames = $derived(new Set(articles.map((a: any) => a.article)));

	let brokenLinks = $derived(
		linkedLaws.length > 0
			? linkedLaws
			: allRelations.filter((r: any) => {
					const targetArt = r.target?.provision?.article;
					if (!targetArt) return false;
					return !localArticleNames.has(targetArt);
				})
	);

	let healedLinksCount = $derived(
		(taskResult?.updated_incoming_links || taskResult?.healed_broken_links || []).length
	);

	let isLlmVerified = $derived(
		allRelations.some(
			(r: any) =>
				r.identification_method === 'OLLAMA_LLM_AUTO' ||
				r.identification_method === 'OLLAMA_LLM_EXTRACTED' ||
				(r.identification_label && r.identification_label.toLowerCase().includes('ollama'))
		)
	);
</script>

<div class="space-y-5 py-2">
	<!-- Top Banner - Phase 1 Report Overview -->
	<div class="bg-gradient-to-r from-[#FAF6F0] via-stone-50 to-[#F5EBE6] p-5 rounded-2xl border border-[#E7DFD5] shadow-2xs">
		<div class="flex flex-col sm:flex-row sm:items-center justify-between gap-4 mb-4">
			<div>
				<div class="flex items-center gap-2">
					{#if isDownloading}
						<span class="px-2.5 py-1 text-[10px] font-bold uppercase tracking-wider rounded-lg bg-amber-600 text-white flex items-center gap-1.5 animate-pulse">
							<RefreshCw class="w-3 h-3 animate-spin text-amber-200" /> Scaricamento in Corso ({totalArticlesCount} articoli letti)
						</span>
					{:else if isCompleted}
						<span class="px-2.5 py-1 text-[10px] font-bold uppercase tracking-wider rounded-lg bg-[#7A2222] text-white">
							Fase 1: Parsing Euristico Completato
						</span>
					{:else}
						<span class="px-2.5 py-1 text-[10px] font-bold uppercase tracking-wider rounded-lg bg-[#78716C] text-white">
							Attività in Attesa di Avvio
						</span>
					{/if}

					{#if isLlmVerified}
						<span class="px-2.5 py-1 text-[10px] font-bold uppercase tracking-wider rounded-lg bg-emerald-800 text-white flex items-center gap-1">
							<Sparkles class="w-3 h-3 text-emerald-300" /> Categorizzato con AI
						</span>
					{/if}
				</div>
				<h3 class="text-base font-bold text-[#1C1917] font-display mt-2 flex items-center gap-2">
					<BarChart3 class="w-5 h-5 text-[#7A2222]" /> Report Sintetico Acquisizione Normativa
				</h3>
				<p class="text-xs text-[#57534E] mt-0.5">
					Risultato dell'estrazione testuale e stima preliminare delle relazioni e dei riferimenti legali.
				</p>
			</div>

			<!-- Main Action Button: AI Analysis Trigger (Only if Task is COMPLETED) -->
			{#if ollamaActive && isCompleted}
				<Button
					onclick={onstartollama}
					class="bg-gradient-to-r from-purple-800 to-indigo-800 hover:from-purple-900 hover:to-indigo-900 text-white shadow-xs px-4 py-2.5 text-xs font-bold rounded-xl flex items-center gap-2 shrink-0 border border-purple-600/40 cursor-pointer active:scale-95 transition-all"
				>
					<span class="text-base">🤖</span>
					<span>Categorizza con AI</span>
				</Button>
			{/if}
		</div>

		{#if totalArticlesCount === 0}
			<div class="mb-4 p-3.5 rounded-xl bg-amber-50 border border-amber-300 text-xs text-amber-950 font-medium flex items-center gap-2 shadow-2xs">
				<AlertTriangle class="w-4 h-4 text-amber-800 shrink-0" />
				<span>Nessun articolo o dato estratto finora. Fai clic sul pulsante <strong>"Esegui"</strong> in basso a sinistra della scheda del task per scaricare gli articoli ed elaborare il report analitico.</span>
			</div>
		{/if}

		<!-- Key Metrics Cards Grid (6 Columns) -->
		<div class="grid grid-cols-2 sm:grid-cols-3 md:grid-cols-6 gap-3">
			<div class="bg-white p-3.5 rounded-xl border border-[#E7DFD5] shadow-2xs">
				<div class="flex items-center gap-2 text-stone-500 mb-1">
					<BookOpen class="w-4 h-4 text-[#7A2222]" />
					<span class="text-[11px] font-bold">Articoli Estratti</span>
				</div>
				<div class="text-xl font-bold font-mono text-[#1C1917]">{totalArticlesCount}</div>
				<div class="text-[10px] text-stone-500 mt-0.5">Disposizioni lette</div>
			</div>

			<div class="bg-white p-3.5 rounded-xl border border-[#E7DFD5] shadow-2xs">
				<div class="flex items-center gap-2 text-stone-500 mb-1">
					<Sparkles class="w-4 h-4 text-sky-700" />
					<span class="text-[11px] font-bold">Riferimenti Rilevati</span>
				</div>
				<div class="text-xl font-bold font-mono text-[#1C1917]">{totalReferencesCount}</div>
				<div class="text-[10px] text-stone-500 mt-0.5">Stima euristica iniziale</div>
			</div>

			<div class="bg-white p-3.5 rounded-xl border border-[#E7DFD5] shadow-2xs">
				<div class="flex items-center gap-2 text-stone-500 mb-1">
					<Link2 class="w-4 h-4 text-rose-700" />
					<span class="text-[11px] font-bold">Abrogazioni Stimate</span>
				</div>
				<div class="text-xl font-bold font-mono text-rose-800">{abrogationCount}</div>
				<div class="text-[10px] text-stone-500 mt-0.5">Clausole o note abrogative</div>
			</div>

			<button
				type="button"
				onclick={() => brokenLinks.length > 0 && onselecttab && onselecttab('linked_laws')}
				class="bg-white p-3.5 rounded-xl border border-[#E7DFD5] shadow-2xs text-left w-full {brokenLinks.length > 0 ? 'cursor-pointer hover:border-amber-500 hover:bg-amber-50/40 transition-all' : ''}"
			>
				<div class="flex items-center gap-2 text-stone-500 mb-1">
					<AlertTriangle class="w-4 h-4 text-amber-700" />
					<span class="text-[11px] font-bold">Broken Links / Esterni</span>
				</div>
				<div class="text-xl font-bold font-mono text-amber-800">{brokenLinks.length}</div>
				<div class="text-[10px] text-stone-500 mt-0.5">{brokenLinks.length > 0 ? 'Fai clic per aprire la tab &rarr;' : 'Riferimenti non in memoria'}</div>
			</button>

			<button
				type="button"
				onclick={() => healedLinksCount > 0 && onselecttab && onselecttab('incoming_links')}
				class="bg-white p-3.5 rounded-xl border border-[#E7DFD5] shadow-2xs text-left w-full {healedLinksCount > 0 ? 'cursor-pointer hover:border-emerald-500 hover:bg-emerald-50/40 transition-all' : ''}"
			>
				<div class="flex items-center gap-2 text-stone-500 mb-1">
					<CheckCircle2 class="w-4 h-4 text-emerald-700" />
					<span class="text-[11px] font-bold">Broken Links Sanati</span>
				</div>
				<div class="text-xl font-bold font-mono text-emerald-800">{healedLinksCount}</div>
				<div class="text-[10px] text-stone-500 mt-0.5">{healedLinksCount > 0 ? 'Fai clic per aprire la tab &rarr;' : 'Riferimenti risolti'}</div>
			</button>

			<div class="bg-white p-3.5 rounded-xl border border-[#E7DFD5] shadow-2xs">
				<div class="flex items-center gap-2 text-stone-500 mb-1">
					<FileText class="w-4 h-4 text-purple-700" />
					<span class="text-[11px] font-bold">Versioni Storiche</span>
				</div>
				<div class="text-xl font-bold font-mono text-purple-800 font-bold">{(taskResult?.article_versions || []).length}</div>
				<div class="text-[10px] text-stone-500 mt-0.5">Testi storici estratto</div>
			</div>
		</div>
	</div>

	<!-- Category Breakdown & Distribution Card -->
	<div class="bg-white p-4 rounded-xl border border-[#E7DFD5] shadow-2xs">
		<h4 class="text-xs font-bold text-[#7A2222] uppercase tracking-wider mb-3 flex items-center justify-between">
			<span class="flex items-center gap-1.5"><FileText class="w-4 h-4" /> Distribuzione Tipologie Riferimenti</span>
			{#if onselecttab}
				<button onclick={() => onselecttab('normative_references')} class="text-[11px] text-[#7A2222] font-semibold hover:underline">
					Vedi tutti nella scheda Rinvii &rarr;
				</button>
			{/if}
		</h4>

		<div class="grid grid-cols-2 sm:grid-cols-5 gap-2.5">
			<div class="bg-rose-50/70 p-2.5 rounded-xl border border-rose-200">
				<div class="text-[10px] font-bold text-rose-900 uppercase">Abrogazioni</div>
				<div class="text-lg font-bold font-mono text-rose-950">{abrogationCount}</div>
			</div>

			<div class="bg-sky-50/70 p-2.5 rounded-xl border border-sky-200">
				<div class="text-[10px] font-bold text-sky-900 uppercase">Rinvii Generici</div>
				<div class="text-lg font-bold font-mono text-sky-950">{referenceCount}</div>
			</div>

			<div class="bg-amber-50/70 p-2.5 rounded-xl border border-amber-200">
				<div class="text-[10px] font-bold text-amber-900 uppercase">Deroghe / Precedenza</div>
				<div class="text-lg font-bold font-mono text-amber-950">{precedenceCount}</div>
			</div>

			<div class="bg-emerald-50/70 p-2.5 rounded-xl border border-emerald-200">
				<div class="text-[10px] font-bold text-emerald-900 uppercase">Applicazioni</div>
				<div class="text-lg font-bold font-mono text-emerald-950">{applicationCount}</div>
			</div>

			<div class="bg-purple-50/70 p-2.5 rounded-xl border border-purple-200">
				<div class="text-[10px] font-bold text-purple-900 uppercase">Modifiche & Testi</div>
				<div class="text-lg font-bold font-mono text-purple-950">{amendmentCount}</div>
			</div>
		</div>
	</div>

	<!-- Fonti Esterne & Leggi Connesse Rilevate Box -->
	{#if linkedLaws.length > 0}
		<div class="bg-white p-4 rounded-xl border border-[#E7DFD5] shadow-2xs space-y-3">
			<div class="flex items-center justify-between">
				<h4 class="text-xs font-bold uppercase tracking-wider text-[#7A2222] font-display flex items-center gap-1.5">
					<Link2 class="w-4 h-4 text-amber-800" /> Fonti Esterne & Leggi Connesse Rilevate ({linkedLaws.length})
				</h4>
				{#if onselecttab}
					<button
						onclick={() => onselecttab('linked_laws')}
						class="text-[11px] font-bold text-[#7A2222] hover:underline cursor-pointer"
					>
						Apri scheda Connessioni &rarr;
					</button>
				{/if}
			</div>

			<div class="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-3 gap-2.5">
				{#each linkedLaws.slice(0, 6) as law}
					<div class="p-3 rounded-xl bg-[#FAF6F0] border border-[#E7DFD5] text-xs space-y-1.5 flex flex-col justify-between">
						<div>
							<div class="font-bold text-[#1C1917] line-clamp-2" title={law.title || law.id}>
								{law.title || law.id}
							</div>
							{#if law.urn}
								<div class="text-[10px] text-stone-500 font-mono truncate">{law.urn}</div>
							{/if}
						</div>

						<div class="flex items-center justify-between pt-1 border-t border-[#E7DFD5]">
							<span class="px-2 py-0.5 text-[9px] font-bold rounded-md {law.downloaded ? 'bg-emerald-100 text-emerald-900 border border-emerald-300' : 'bg-amber-100 text-amber-900 border border-amber-300'}">
								{law.downloaded ? '✓ Presente in DB' : '⚠️ Da Scaricare'}
							</span>
							{#if onselecttab}
								<button
									onclick={() => onselecttab('linked_laws')}
									class="text-[10px] font-bold text-[#7A2222] hover:underline"
								>
									Vedi &rarr;
								</button>
							{/if}
						</div>
					</div>
				{/each}
			</div>
		</div>
	{/if}
</div>
