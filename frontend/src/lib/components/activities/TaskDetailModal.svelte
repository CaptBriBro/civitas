<script lang="ts">
	import Badge from '$lib/components/ui/Badge.svelte';
	import Button from '$lib/components/ui/Button.svelte';
	import ArticleCard from './ArticleCard.svelte';
	import LinkedLawsTab from './LinkedLawsTab.svelte';
	import IncomingLinksTab from './IncomingLinksTab.svelte';
	import NormativeReferencesTab from './NormativeReferencesTab.svelte';
	import ReportTab from './ReportTab.svelte';
	import { settingsStore, API_BASE } from '$lib/stores/appState';
	import { ollamaStatusStore } from '$lib/stores/ollamaStore';
	import {
		ArrowLeft,
		X,
		CheckCircle2,
		Clock,
		RefreshCw,
		Play,
		Terminal,
		BookOpen,
		Link2,
		FileText,
		Sparkles,
		Search,
		ChevronLeft,
		ChevronRight,
		ChevronDown,
		ChevronUp,
		Send,
		BarChart3,
		MessageSquare
	} from 'lucide-svelte';

	let {
		show,
		task,
		activeTab = $bindable(),
		modalTaskHistory,
		isLoadingDetail,
		submitMessage,
		runningId,
		submittingId,
		logsContainer = $bindable(),
		userScrolledUp,
		modalArticles,
		paginatedArticles,
		filteredModalArticles,
		totalPages,
		articlesPage = $bindable(),
		articleSearchQuery = $bindable(),
		repealingArticle,
		linkedLawsList,
		linkedLawsAudit,
		articleVersionsList,
		normativeChangesList,
		updatedIncomingLinksList,
		downloadingLawsMap,
		verifyingLlmMap,
		ollamaActive,
		tasksStore,
		onclose,
		ongoback,
		onexecute,
		onrequestexecute,
		oninitsubmit,
		onopendetail,
		onexecutelaw,
		handleArticleBadgeHover,
		handleArticleBadgeLeave,
		handleLogsScroll,
		ondoublecheckllm,
		formatNormativeText
	} = $props();

	let showLogsFooter = $state(false);

	let taskResult = $derived((() => {
		if (task?.result && typeof task.result === 'object') return task.result;
		if (task?.result_data) {
			try {
				return typeof task.result_data === 'string' ? JSON.parse(task.result_data) : task.result_data;
			} catch (e) {
				return null;
			}
		}
		return null;
	})());
	let totalReferencesCount = $derived(() => {
		const refs = task?.result?.normative_references || [];
		const rels = task?.result?.normative_relations || [];
		const formalSourceArticles = new Set([
			...refs.map((r: any) => r.source_article),
			...rels.map((r: any) => r.source_article)
		]);
		const candidateCount = (modalArticles || []).filter(
			(a: any) => a.candidate_score && a.candidate_score >= 0.50 && !formalSourceArticles.has(a.article)
		).length;
		return Math.max(refs.length, rels.length) + candidateCount;
	});
	async function triggerAiBatchExtraction() {
		activeTab = 'normative_references';
		try {
			const prefModel =
				$settingsStore?.default_ollama_model ||
				$ollamaStatusStore?.models?.[0] ||
				'llama3.1:latest';
			await fetch(`${API_BASE}/extract-normative-relations-llm`, {
				method: 'POST',
				headers: { 'Content-Type': 'application/json' },
				body: JSON.stringify({
					task_id: task.id,
					model: prefModel,
					only_regex: false
				})
			});
			if (onopendetail) onopendetail(task.id);
		} catch (e) {
			console.error('Error starting AI batch extraction:', e);
		}
	}

	let showLiveChatDrawer = $state(false);
	let liveChatArticle = $state('');
	let liveChatArticleText = $state('');
	let liveChatActiveTab = $state<'chat' | 'prompt'>('chat');
	let promptCopied = $state(false);
	let selectedModel = $state('llama3.1:latest');

	const FULL_SYSTEM_PROMPT_TEXT = `Sei un componente di estrazione strutturata di un sistema di rappresentazione della normativa italiana.
Identifica ESCLUSIVAMENTE le relazioni esplicitamente espresse nel testo fornito dell'articolo. Non dedurre relazioni implicite. Non inventare riferimenti non presenti.`;

	function copySystemPrompt() {
		navigator.clipboard.writeText(FULL_SYSTEM_PROMPT_TEXT);
		promptCopied = true;
		setTimeout(() => (promptCopied = false), 2000);
	}
</script>

{#if show && task}
	<div class="fixed inset-0 z-50 flex items-center justify-center p-4 sm:p-6 bg-black/60 backdrop-blur-xs animate-in fade-in overflow-y-auto">
		<div class="w-full my-auto transition-all duration-300 max-h-[92vh] {showLiveChatDrawer ? 'max-w-7xl flex flex-row items-stretch justify-center gap-5' : 'max-w-4xl flex flex-col'}">
			
			<!-- Modale Principale Attiva (A Sinistra quando la Chat è aperta) -->
			<div class="bg-white rounded-2xl {showLiveChatDrawer ? 'w-1/2' : 'w-full'} max-h-[92vh] flex flex-col border border-[#E7DFD5] shadow-2xl overflow-hidden min-w-0 transition-all duration-300">
			
				<!-- Modal Header -->
				<div class="p-5 border-b border-[#E7DFD5] bg-[#FAF6F0] flex items-start justify-between gap-4">
					<div>
						{#if modalTaskHistory.length > 0}
							<button
								onclick={ongoback}
								class="inline-flex items-center gap-1.5 px-3 py-1 bg-white border border-[#E7DFD5] text-[#7A2222] text-xs font-bold rounded-xl hover:bg-[#FAF6F0] transition-colors mb-2 shadow-2xs cursor-pointer"
							>
								<ArrowLeft class="w-3.5 h-3.5" />
								Torna a {modalTaskHistory[modalTaskHistory.length - 1].title}
							</button>
						{/if}
						<div class="flex items-center gap-2 mb-1">
							<h2 class="text-lg font-bold font-display text-[#7A2222]">{task.title}</h2>
							<Badge variant="terracotta">{task.task_type}</Badge>
						</div>
						<p class="text-xs text-[#57534E] font-serif italic">{task.description}</p>
					</div>

					<button
						onclick={onclose}
						class="p-1.5 rounded-xl text-[#78716C] hover:text-[#1C1917] hover:bg-[#E7DFD5]/50 transition-all"
					>
						<X class="w-5 h-5" />
					</button>
				</div>

				<!-- Modal Body (Scrollable) -->
				<div class="p-6 space-y-6 overflow-y-auto flex-1">

					<!-- Submit Feedback Message Alert -->
					{#if submitMessage}
						<div class="p-3.5 rounded-xl bg-emerald-50 border border-emerald-300 text-emerald-900 text-xs flex items-start gap-2 animate-in fade-in">
							<CheckCircle2 class="w-4 h-4 text-emerald-600 shrink-0 mt-0.5" />
							<div>
								<strong class="font-bold block mb-0.5">Stato Sottomissione Server:</strong>
								<span>{submitMessage}</span>
							</div>
						</div>
					{/if}

					<!-- Modal Sub-Tabs: Report | Articles | References | Versions | Changes -->
					<div class="flex items-center gap-2 border-b border-[#E7DFD5] pb-2 overflow-x-auto">
						<button
							onclick={() => (activeTab = 'report')}
							class="px-3.5 py-1.5 text-xs font-bold rounded-xl transition-all flex items-center gap-1.5 shrink-0 {activeTab === 'report' ? 'bg-[#7A2222] text-white shadow-2xs' : 'bg-[#FAF6F0] text-[#57534E] hover:bg-[#F5EBE6]'}"
						>
							<BarChart3 class="w-3.5 h-3.5 text-amber-500" /> Report & Sintesi
						</button>

						<button
							onclick={() => (activeTab = 'articles')}
							class="px-3.5 py-1.5 text-xs font-bold rounded-xl transition-all flex items-center gap-1.5 shrink-0 {activeTab === 'articles' ? 'bg-[#7A2222] text-white shadow-2xs' : 'bg-[#FAF6F0] text-[#57534E] hover:bg-[#F5EBE6]'}"
						>
							<BookOpen class="w-3.5 h-3.5" /> Articoli Estratti ({modalArticles.length})
						</button>

						<button
							onclick={() => (activeTab = 'normative_references')}
							class="px-3.5 py-1.5 text-xs font-bold rounded-xl transition-all flex items-center gap-1.5 shrink-0 {activeTab === 'normative_references' ? 'bg-[#7A2222] text-white shadow-2xs' : 'bg-sky-100/70 text-sky-900 border border-sky-300/80 hover:bg-sky-200/80'}"
						>
							<Sparkles class="w-3.5 h-3.5 text-sky-800" /> Rinvii & Relazioni Normative ({totalReferencesCount()})
						</button>

						{#if normativeChangesList.length > 0}
							<button
								onclick={() => (activeTab = 'changes')}
								class="px-3.5 py-1.5 text-xs font-bold rounded-xl transition-all flex items-center gap-1.5 shrink-0 {activeTab === 'changes' ? 'bg-[#7A2222] text-white shadow-2xs' : 'bg-[#FAF6F0] text-[#57534E] hover:bg-[#F5EBE6]'}"
							>
								<Sparkles class="w-3.5 h-3.5" /> Modifiche Normative ({normativeChangesList.length})
							</button>
						{/if}

						{#if linkedLawsList && linkedLawsList.length > 0}
							<button
								onclick={() => (activeTab = 'linked_laws')}
								class="px-3.5 py-1.5 text-xs font-bold rounded-xl transition-all flex items-center gap-1.5 shrink-0 {activeTab === 'linked_laws' ? 'bg-[#7A2222] text-white shadow-2xs' : 'bg-amber-100/70 text-amber-950 border border-amber-300/80 hover:bg-amber-200/80'}"
							>
								<Link2 class="w-3.5 h-3.5 text-amber-800" /> Leggi & Riferimenti Connessi ({linkedLawsList.length})
							</button>
						{/if}

						{#if updatedIncomingLinksList && updatedIncomingLinksList.length > 0}
							<button
								onclick={() => (activeTab = 'incoming_links')}
								class="px-3.5 py-1.5 text-xs font-bold rounded-xl transition-all flex items-center gap-1.5 shrink-0 {activeTab === 'incoming_links' ? 'bg-amber-800 text-white shadow-2xs' : 'bg-amber-100/90 text-amber-950 border border-amber-300 hover:bg-amber-200'}"
							>
								<Sparkles class="w-3.5 h-3.5 text-amber-500" /> Link Aggiornati & Sanati ({updatedIncomingLinksList.length})
							</button>
						{/if}
					</div>

					{#if activeTab === 'report'}
						<ReportTab
							taskId={task.id}
							taskStatus={task.status}
							{taskResult}
							articles={modalArticles}
							{ollamaActive}
							onstartollama={triggerAiBatchExtraction}
							{ondoublecheckllm}
							onselecttab={(tab) => (activeTab = tab)}
						/>
					{:else if activeTab === 'linked_laws'}
						<LinkedLawsTab
							taskId={task.id}
							{taskResult}
							articles={modalArticles}
							normativeRelations={taskResult?.normative_relations || []}
							{ollamaActive}
							onrefresh={() => onopendetail(task.id)}
							{linkedLawsList}
							{linkedLawsAudit}
							{downloadingLawsMap}
							{tasksStore}
							{handleArticleBadgeHover}
							{handleArticleBadgeLeave}
							{onexecutelaw}
							{onopendetail}
						/>
					{:else if activeTab === 'incoming_links'}
						<IncomingLinksTab items={updatedIncomingLinksList} />
					{:else if activeTab === 'normative_references'}
						<NormativeReferencesTab
							taskId={task.id}
							{taskResult}
							articles={modalArticles}
							normativeReferences={taskResult?.normative_references || []}
							normativeRelations={taskResult?.normative_relations || []}
							{ollamaActive}
							onrefresh={() => onopendetail(task.id)}
							{ondoublecheckllm}
							bind:showLiveChatDrawer={showLiveChatDrawer}
							bind:liveChatArticle={liveChatArticle}
							bind:liveChatArticleText={liveChatArticleText}
						/>
				{:else if activeTab === 'articles'}
				<div>
					<div class="flex flex-col sm:flex-row sm:items-center justify-between gap-3 mb-3">
						<h4 class="text-xs font-bold text-[#7A2222] font-display flex items-center gap-1.5">
							<BookOpen class="w-3.5 h-3.5" /> Contenuto Scaricato & Articoli Strutturati
						</h4>
						<div class="flex items-center gap-2">
							{#if modalArticles.length > 0 && repealingArticle}
								<button
									type="button"
									onclick={() => (articleSearchQuery = repealingArticle.article?.replace('Art. ', '').trim() || '')}
									class="px-2.5 py-1 text-[11px] font-bold rounded-xl bg-amber-100 text-amber-950 border border-amber-300 hover:bg-amber-200 transition-colors inline-flex items-center gap-1"
								>
									⚡ Trova {repealingArticle.article} (Abrogante)
								</button>
							{/if}
							{#if task.result && task.result.articles_count}
								<span class="text-xs font-mono font-bold text-[#7A2222] bg-[#FAF6F0] px-2.5 py-1 rounded-xl border border-[#E7DFD5]">
									{#if task.result.total_articles}
										{task.result.articles_count} su {task.result.total_articles} articoli estratti complessivi
									{:else}
										{task.result.articles_count} articoli estratti complessivi
									{/if}
								</span>
							{/if}
						</div>
					</div>

					{#if task.status === 'IN_PROGRESS'}
						<div class="mb-4 p-3 bg-amber-50 rounded-xl border border-amber-200 text-xs text-amber-900 font-medium flex items-center justify-between animate-pulse shadow-2xs">
							<span class="flex items-center gap-2">
								<span class="inline-block w-2 h-2 rounded-full bg-amber-500 animate-ping"></span>
								{#if task.result && task.result.total_articles}
									⏳ Scaricamento in corso... ({modalArticles.length} su {task.result.total_articles} articoli estratti finora)
								{:else}
									⏳ Scaricamento in corso... ({modalArticles.length} articoli estratti finora)
								{/if}
							</span>
							<span class="font-mono font-bold">{task.progress}%</span>
						</div>
					{/if}

					{#if modalArticles.length > 0}
						<div class="flex flex-col sm:flex-row items-center justify-between gap-3 mb-4 bg-[#FAF6F0] p-3 rounded-xl border border-[#E7DFD5]">
							<div class="relative w-full sm:w-72">
								<Search class="w-3.5 h-3.5 text-[#78716C] absolute left-3 top-1/2 -translate-y-1/2" />
								<input
									type="text"
									placeholder="Filtra articolo (es. Art. 143, famiglia)..."
									bind:value={articleSearchQuery}
									oninput={() => (articlesPage = 1)}
									class="w-full pl-8 pr-3 py-1.5 text-xs bg-white rounded-lg border border-[#E7DFD5] focus:outline-none focus:border-[#7A2222]"
								/>
							</div>

							<div class="flex items-center gap-2 text-xs text-[#57534E]">
								<span>Pagina {articlesPage} di {totalPages}</span>
								<div class="flex items-center gap-1">
									<button
										onclick={() => (articlesPage = Math.max(1, articlesPage - 1))}
										disabled={articlesPage === 1}
										class="p-1 rounded-lg border border-[#E7DFD5] hover:bg-white disabled:opacity-40"
									>
										<ChevronLeft class="w-3.5 h-3.5" />
									</button>
									<button
										onclick={() => (articlesPage = Math.min(totalPages, articlesPage + 1))}
										disabled={articlesPage === totalPages}
										class="p-1 rounded-lg border border-[#E7DFD5] hover:bg-white disabled:opacity-40"
									>
										<ChevronRight class="w-3.5 h-3.5" />
									</button>
								</div>
							</div>
						</div>

						<div class="space-y-3">
							{#each paginatedArticles as art}
								<ArticleCard
									{art}
									artVersions={(task.result?.article_versions || []).filter((v: any) => v.article_id === art.id)}
									taskId={task.id}
									{ollamaActive}
									{verifyingLlmMap}
									{ondoublecheckllm}
									{formatNormativeText}
								/>
							{/each}
						</div>

					{:else if task.status === 'IN_PROGRESS'}
						<div class="p-6 text-center bg-[#FAF6F0] rounded-xl border border-[#E7DFD5] text-xs text-[#7A2222] font-semibold animate-pulse">
							⏳ Download ed estrazione articoli da Normattiva in corso... Gli articoli e le versioni storiche appariranno qui man mano che vengono scaricati.
						</div>
					{:else if task.status === 'COMPLETED' || task.status === 'SUBMITTED'}
						<div class="bg-[#FAF6F0] p-6 rounded-2xl border border-[#E7DFD5] text-center space-y-3">
							<strong class="text-[#7A2222] font-display text-sm block">Nessun articolo estratto nel vecchio tentativo</strong>
							<p class="text-xs text-[#57534E]">Fai clic sul pulsante sottostante per avviare lo scaricamento degli articoli della legge con il parser aggiornato.</p>
							<button
								onclick={() => onrequestexecute(task.id, false)}
								class="px-4 py-2 bg-[#7A2222] text-white text-xs font-bold rounded-xl hover:bg-[#631B1B] shadow-2xs inline-flex items-center gap-1.5 cursor-pointer"
							>
								<Play class="w-3.5 h-3.5" />
								Riesegui Scaricamento Articoli Ora
							</button>
						</div>
					{:else}
						<div class="p-6 text-center bg-[#FAF6F0] rounded-xl border border-[#E7DFD5] text-xs text-[#78716C] italic">
							Nessun contenuto scaricato ancora. Avvia il task per estrarre e strutturare gli articoli.
						</div>
					{/if}

				</div>

				{:else if activeTab === 'versions'}
					<div class="space-y-3">
						<h4 class="text-xs font-bold text-[#7A2222] font-display">Tutte le Versioni Storiche Estratte</h4>
						<div class="space-y-2 max-h-96 overflow-y-auto pr-1">
							{#each (task.result?.article_versions || []) as ver}
								<div class="p-3 bg-[#FAF6F0] border border-[#E7DFD5] rounded-xl text-xs space-y-1">
									<div class="flex items-center justify-between">
										<span class="font-bold text-[#7A2222]">{ver.source_article || ver.article_id} — {ver.version_label}</span>
										<span class="text-[10px] text-[#78716C]">{ver.valid_from} → {ver.valid_to || 'oggi'}</span>
									</div>
									<p class="text-[#57534E] font-serif text-[11px] whitespace-pre-wrap">{ver.text}</p>
								</div>
							{/each}
						</div>
					</div>

				{:else if activeTab === 'changes'}
					<div class="space-y-3">
						<h4 class="text-xs font-bold text-[#7A2222] font-display">Modifiche Normative & Abrogazioni Rilevate</h4>
						<div class="space-y-2 max-h-96 overflow-y-auto pr-1">
							{#each (task.result?.normative_changes || []) as chg}
								<div class="p-3 bg-amber-50/70 border border-amber-200/80 rounded-xl text-xs space-y-1">
									<div class="flex items-center justify-between font-bold text-[#7A2222]">
										<span>{chg.target_article} ({chg.change_type})</span>
										<span class="text-[10px] text-[#78716C]">{chg.effective_from}</span>
									</div>
									<p class="text-[#57534E] text-[11px]">{chg.notes || chg.source_act}</p>
								</div>
							{/each}
						</div>
					</div>
				{/if}

			</div>

			<!-- Modal Footer with Progress Bar & Collapsible Log Drawer -->
			<div class="border-t border-[#E7DFD5] bg-[#FAF6F0] p-4 space-y-3">
				<!-- Footer Bar: Status, Progress Bar & Collapsible Log Toggle -->
				<div class="space-y-2">
					<div class="flex items-center justify-between text-xs font-semibold text-[#57534E]">
						<div class="flex items-center gap-2">
							<span class="flex items-center gap-1.5 font-bold text-[#7A2222]">
								<Clock class="w-3.5 h-3.5 text-[#7A2222]" /> Stato Avanzamento:
								{#if task.status === 'IN_PROGRESS'}
									<RefreshCw class="w-3 h-3 animate-spin text-[#7A2222] ml-0.5" />
								{/if}
							</span>
							{#if task.status === 'SUBMITTED'}
								<Badge variant="green">SOTTOMESSO AL SERVER CIVITAS</Badge>
							{:else if task.status === 'COMPLETED'}
								<Badge variant="green">COMPLETATO LOCALE (100%)</Badge>
							{:else if task.status === 'STALE'}
								<Badge variant="amber">TASK BLOCCATO ({task.progress}%)</Badge>
							{:else if task.status === 'IN_PROGRESS'}
								<Badge variant="amber">IN ESECUZIONE ({task.progress}%)</Badge>
							{:else}
								<Badge variant="amber">IN ATTESA (0%)</Badge>
							{/if}
						</div>

						<button
							type="button"
							onclick={() => (showLogsFooter = !showLogsFooter)}
							class="px-2.5 py-1 rounded-lg bg-white border border-[#E7DFD5] text-[#7A2222] hover:bg-stone-50 transition-all flex items-center gap-1.5 cursor-pointer text-xs font-bold shadow-2xs"
						>
							<Terminal class="w-3.5 h-3.5 text-stone-600" />
							<span>Log di Esecuzione Task</span>
							{#if showLogsFooter}
								<ChevronUp class="w-3.5 h-3.5 text-[#7A2222]" />
							{:else}
								<ChevronDown class="w-3.5 h-3.5 text-[#7A2222]" />
							{/if}
						</button>
					</div>

					<!-- Visual Progress Bar Graphic -->
					<div class="w-full bg-[#E7DFD5] h-2 rounded-full overflow-hidden shadow-inner">
						<div
							class="bg-[#7A2222] h-full transition-all duration-300 rounded-full"
							style="width: {task.progress}%;"
						></div>
					</div>
				</div>

				<!-- Collapsible Terminal Log Drawer (Normally Closed) -->
				{#if showLogsFooter}
					<div bind:this={logsContainer} onscroll={handleLogsScroll} class="bg-[#1C1917] text-emerald-400 p-3.5 rounded-xl font-mono text-[11px] leading-relaxed max-h-48 overflow-y-auto border border-stone-800 shadow-inner animate-in fade-in">
						{#if task.logs}
							<pre class="whitespace-pre-wrap">{task.logs}</pre>
						{:else}
							<span class="text-stone-500 italic">Nessun log di esecuzione registrato per questa attività.</span>
						{/if}
					</div>
				{/if}

				<!-- Footer Actions Row -->
				<div class="flex items-center justify-between gap-3 pt-2 border-t border-[#E7DFD5]">
					<Button variant="outline" size="sm" onclick={onclose}>Chiudi</Button>

					<div class="flex items-center gap-2">
						<Button
							variant="outline"
							size="sm"
							onclick={() => onrequestexecute(task.id, false)}
							disabled={task.status === 'IN_PROGRESS'}
						>
							<Play class="w-3.5 h-3.5" />
							{task.status === 'COMPLETED' || task.status === 'SUBMITTED' ? 'Riesegui Task' : task.status === 'IN_PROGRESS' ? 'In corso...' : 'Esegui Ora'}
						</Button>

						{#if task.status === 'COMPLETED'}
							<Button
								variant="primary"
								size="sm"
								onclick={() => oninitsubmit(task.id)}
								disabled={submittingId === task.id}
							>
								<Send class="w-3.5 h-3.5" />
								{submittingId === task.id ? 'Invio...' : 'Sottometti al Server Civitas'}
							</Button>
						{:else if task.status === 'SUBMITTED'}
							<div class="inline-flex items-center gap-1.5 px-3 py-1.5 bg-emerald-100 text-emerald-800 rounded-xl text-xs font-bold border border-emerald-300">
								<CheckCircle2 class="w-3.5 h-3.5 text-emerald-600" />
								Sottomesso al Server
							</div>
						{/if}
					</div>
				</div>
			</div>
		</div>

		<!-- Modale Chat AI Live (A Destra della Modale Principale) -->
		{#if showLiveChatDrawer}
			<div class="bg-[#FAF6F0] rounded-2xl w-1/2 max-h-[92vh] flex flex-col border-2 border-purple-500 shadow-2xl overflow-hidden min-w-0 transition-all duration-300 animate-in zoom-in-95">
				<!-- Header Modale Destra (Vibrant Purple-Blue AI Gradient Banner) -->
				<div class="p-4 bg-gradient-to-r from-purple-700 via-purple-600 to-indigo-700 flex items-center justify-between text-white shrink-0 shadow-md border-b border-purple-400/40">
					<div class="flex items-center gap-3">
						<div class="w-9 h-9 rounded-xl bg-white/15 border border-white/30 flex items-center justify-center text-white shadow-xs backdrop-blur-xs">
							<MessageSquare class="w-5 h-5" />
						</div>
						<div class="space-y-0.5">
							<h3 class="font-display text-base font-bold text-white flex items-center gap-2">
								<span class="w-2.5 h-2.5 rounded-full bg-emerald-400 animate-ping"></span>
								💬 Modale Chat AI Live & Prompt Inspector
							</h3>
							<p class="text-xs text-purple-100 font-mono">
								Articolo: <strong class="text-white font-bold">{liveChatArticle || 'Articolo'}</strong> | Modello: <span class="px-2 py-0.5 bg-purple-900/60 text-purple-100 rounded-md font-bold text-[11px] border border-purple-300/40">{selectedModel}</span>
							</p>
						</div>
					</div>
					<button onclick={() => (showLiveChatDrawer = false)} class="p-1.5 rounded-xl text-purple-200 hover:text-white hover:bg-white/10 font-bold transition-all cursor-pointer">
						✕
					</button>
				</div>

					<!-- Tab Switcher Navigation Modale Destra -->
					<div class="px-4 py-2 bg-white border-b border-[#E7DFD5] flex items-center justify-between text-xs shrink-0 font-mono">
						<div class="flex items-center gap-2">
							<button
								onclick={() => (liveChatActiveTab = 'chat')}
								class="px-3 py-1.5 rounded-xl font-bold transition-all flex items-center gap-1.5 cursor-pointer
									{liveChatActiveTab === 'chat' ? 'bg-gradient-to-r from-purple-700 to-indigo-700 text-white shadow-xs' : 'text-[#57534E] hover:text-[#1C1917] hover:bg-[#FAF6F0]'}"
							>
								💬 Stream Chat AI Live
							</button>
							<button
								onclick={() => (liveChatActiveTab = 'prompt')}
								class="px-3 py-1.5 rounded-xl font-bold transition-all flex items-center gap-1.5 cursor-pointer
									{liveChatActiveTab === 'prompt' ? 'bg-gradient-to-r from-purple-700 to-indigo-700 text-white shadow-xs' : 'text-[#57534E] hover:text-[#1C1917] hover:bg-[#FAF6F0]'}"
							>
								📜 System Prompt (YAML)
							</button>
						</div>
						{#if liveChatActiveTab === 'prompt'}
							<button
								onclick={copySystemPrompt}
								class="px-2.5 py-1 bg-[#FAF6F0] hover:bg-[#F5EBE6] text-purple-900 rounded-xl text-[11px] font-bold transition-all border border-[#E7DFD5] shadow-2xs cursor-pointer"
							>
								{promptCopied ? '✓ Copiato!' : '📋 Copia Prompt'}
							</button>
						{/if}
					</div>

					<!-- Body Modale Destra -->
					<div class="p-4 flex-1 overflow-y-auto space-y-3 text-xs select-text">
						{#if liveChatActiveTab === 'chat'}
							<!-- User Prompt Card (Testo Disposizione Inviato ad Ollama) -->
							<div class="p-3.5 bg-white rounded-2xl border border-[#E7DFD5] text-[#1C1917] space-y-1.5 shadow-2xs">
								<div class="text-[11px] text-[#78716C] font-bold uppercase tracking-wider flex items-center justify-between font-mono border-b border-[#F5EBE6] pb-1.5">
									<span>📄 TESTO INVIATO AD OLLAMA (USER PROMPT)</span>
									<span class="font-bold text-purple-900">{liveChatArticle || 'Articolo'}</span>
								</div>
								<pre class="text-xs text-[#1C1917] whitespace-pre-wrap font-serif leading-relaxed bg-[#FAF6F0] p-3 rounded-xl border border-[#E7DFD5] max-h-36 overflow-y-auto select-text shadow-inner">
{liveChatArticleText}
								</pre>
							</div>

							<!-- System Prompt Summary Card -->
							<div class="p-3.5 bg-purple-50/90 rounded-2xl border border-purple-200 text-purple-950 space-y-1.5 shadow-2xs">
								<div class="text-[11px] text-purple-800 font-bold uppercase tracking-wider flex items-center justify-between font-mono">
									<span class="flex items-center gap-1 text-purple-900 font-bold">⚙️ SYSTEM PROMPT</span>
									<button onclick={() => (liveChatActiveTab = 'prompt')} class="text-purple-700 underline font-bold hover:text-purple-900 cursor-pointer">
										Integro →
									</button>
								</div>
								<p class="text-[11px] text-purple-950 leading-relaxed font-mono whitespace-pre-wrap line-clamp-2">
									Sei un componente di estrazione strutturata della normativa italiana. Identifica ESCLUSIVAMENTE le relazioni esplicitamente espresse nel testo dell'articolo {liveChatArticle || 'selezionato'}...
								</p>
							</div>

							<!-- AI Stream Log Feed Card -->
							<div class="p-4 bg-purple-50/80 rounded-2xl border border-purple-300 text-purple-950 space-y-3 shadow-md flex-1 flex flex-col justify-between">
								<div class="flex items-center justify-between text-xs text-purple-950 font-bold uppercase tracking-wider border-b border-purple-200 pb-2">
									<span class="flex items-center gap-2 font-display">
										<span class="w-2.5 h-2.5 rounded-full bg-purple-600 animate-ping"></span>
										🤖 STREAM LOG RISPOSTA AI
									</span>
									<span class="font-mono bg-purple-100 text-purple-950 px-2.5 py-0.5 rounded-lg border border-purple-300 text-xs font-bold">
										⏱️ Live Stream Log
									</span>
								</div>

								<div class="bg-white p-3.5 rounded-xl border border-purple-200 font-mono text-xs text-purple-950 leading-relaxed max-h-52 overflow-y-auto space-y-2 select-text shadow-inner flex-1">
									{#if taskResult?.logs}
										<pre class="whitespace-pre-wrap font-mono text-purple-950 text-xs leading-relaxed">{taskResult.logs}</pre>
									{/if}
									
									<div class="pt-2 border-t border-purple-200 text-purple-900 flex items-center gap-2 font-bold animate-pulse">
										<span>🤖 Ollama ({selectedModel}):</span>
										<span class="text-purple-950 font-normal">Generazione grafo rinvii in corso...</span>
									</div>

									<div class="text-purple-800 flex items-center gap-2 font-mono text-xs">
										<span class="w-2 h-2 rounded-full bg-purple-600 animate-ping"></span>
										<span>[${new Date().toLocaleTimeString()}] ⏱️ Elaborazione attiva...</span>
									</div>
								</div>
							</div>
						{:else}
							<!-- Full Untruncated System Prompt View -->
							<div class="p-4 bg-white rounded-2xl border border-[#E7DFD5] space-y-3 shadow-2xs">
								<div class="flex items-center justify-between text-xs text-purple-900 font-bold border-b border-[#E7DFD5] pb-2 font-mono">
									<span>📜 System Prompt Integro (normative-relation-extraction-v1.yaml)</span>
									<span class="font-mono text-[#78716C]">{FULL_SYSTEM_PROMPT_TEXT.length} caratteri</span>
								</div>
								<pre class="whitespace-pre-wrap font-mono text-xs text-[#1C1917] leading-relaxed bg-[#FAF6F0] p-4 rounded-xl border border-[#E7DFD5] overflow-x-auto max-h-[50vh] select-text">
{FULL_SYSTEM_PROMPT_TEXT}
								</pre>
							</div>
						{/if}
					</div>

					<!-- Footer Modale Destra -->
					<div class="p-4 bg-white border-t border-[#E7DFD5] flex items-center justify-between text-xs shrink-0 shadow-2xs">
						<span class="text-[#57534E] font-mono text-xs">
							💡 Ispezione Live AI Attiva
						</span>
						<Button variant="outline" size="sm" class="text-[#1C1917] border-[#E7DFD5] hover:bg-[#FAF6F0] font-bold" onclick={() => (showLiveChatDrawer = false)}>
							Chiudi Modale Chat
						</Button>
					</div>
				</div>
			{/if}
		</div>
	</div>
{/if}
