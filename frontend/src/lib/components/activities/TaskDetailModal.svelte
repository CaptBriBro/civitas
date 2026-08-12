<script lang="ts">
	import Badge from '$lib/components/ui/Badge.svelte';
	import Button from '$lib/components/ui/Button.svelte';
	import ArticleCard from './ArticleCard.svelte';
	import LinkedLawsTab from './LinkedLawsTab.svelte';
	import IncomingLinksTab from './IncomingLinksTab.svelte';
	import NormativeReferencesTab from './NormativeReferencesTab.svelte';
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
		Send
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
</script>

{#if show && task}
	<div class="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/50 backdrop-blur-xs animate-in fade-in">
		<div class="bg-white rounded-2xl max-w-4xl w-full max-h-[92vh] flex flex-col border border-[#E7DFD5] shadow-2xl overflow-hidden">
			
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

				<!-- Status & Progress Bar -->
				<div class="bg-[#FAF6F0] p-4 rounded-xl border border-[#E7DFD5] space-y-3">
					<div class="flex items-center justify-between">
						<span class="text-xs font-semibold text-[#1C1917] flex items-center gap-1.5">
							<Clock class="w-3.5 h-3.5 text-[#7A2222]" /> Stato Avanzamento:
							{#if task.status === 'IN_PROGRESS'}
								<RefreshCw class="w-3 h-3 animate-spin text-[#7A2222] ml-1" />
							{/if}
						</span>
						{#if task.status === 'SUBMITTED'}
							<Badge variant="green">SOTTOMESSO AL SERVER CIVITAS</Badge>
						{:else if task.status === 'COMPLETED'}
							<Badge variant="green">COMPLETATO LOCALE (100%)</Badge>
						{:else if task.status === 'STALE'}
							<Badge variant="amber">TASK BLOCCATO / INATTIVO ({task.progress}%)</Badge>
						{:else if task.status === 'IN_PROGRESS'}
							<Badge variant="amber">IN ESECUZIONE ({task.progress}%)</Badge>
						{:else}
							<Badge variant="amber">IN ATTESA (0%)</Badge>
						{/if}
					</div>

					<!-- Progress Bar Graphic -->
					<div class="w-full bg-[#E7DFD5] h-2.5 rounded-full overflow-hidden">
						<div
							class="bg-[#7A2222] h-full transition-all duration-300 rounded-full"
							style="width: {task.progress}%;"
						></div>
					</div>

					<!-- Modal Action Controls for Resumption / Restart -->
					{#if task.status !== 'COMPLETED' && task.status !== 'SUBMITTED' && task.status !== 'APPROVED'}
						{@const curId = task.id}
						<div class="flex items-center gap-2 pt-2 border-t border-[#E7DFD5]">
							{#if task.status === 'IN_PROGRESS' || runningId === curId}
								<div class="flex items-center gap-2 py-1.5 px-3 rounded-xl bg-amber-50 border border-amber-300 text-amber-900 text-xs font-semibold">
									<RefreshCw class="w-3.5 h-3.5 animate-spin text-amber-700" />
									<span>Acquisizione ed elaborazione in corso...</span>
								</div>
							{:else if task.status === 'STALE' || task.status === 'FAILED' || task.progress > 0}
								<Button
									variant="primary"
									size="sm"
									onclick={(e) => onexecute(curId, true, e)}
									disabled={runningId === curId}
								>
									<Play class="w-3.5 h-3.5" />
									{runningId === curId ? 'Avvio...' : `Riprendi da dove si è bloccato (${task.progress}%)`}
								</Button>

								<Button
									variant="outline"
									size="sm"
									onclick={(e) => onrequestexecute(curId, false, e)}
									disabled={runningId === curId}
								>
									<RefreshCw class="w-3.5 h-3.5 text-stone-600" />
									Ricomincia da 0%
								</Button>
							{:else}
								<Button
									variant="primary"
									size="sm"
									onclick={(e) => onexecute(curId, false, e)}
									disabled={runningId === curId}
								>
									<Play class="w-3.5 h-3.5" />
									{runningId === curId ? 'In corso...' : 'Avvia Esecuzione'}
								</Button>
							{/if}
						</div>
					{/if}
				</div>

				<!-- Real-time Terminal Execution Logs -->
				<div>
					<h4 class="text-xs font-bold text-[#7A2222] font-display mb-2 flex items-center gap-1.5">
						<Terminal class="w-3.5 h-3.5" /> Log di Esecuzione Task
					</h4>
					<div bind:this={logsContainer} onscroll={handleLogsScroll} class="bg-[#1C1917] text-emerald-400 p-3.5 rounded-xl font-mono text-[11px] leading-relaxed max-h-36 overflow-y-auto border border-stone-800">
						{#if task.logs}
							<pre class="whitespace-pre-wrap">{task.logs}</pre>
						{:else}
							<span class="text-stone-500 italic">Nessun log registrato. Clicca "Esegui Task" per avviare l'elaborazione.</span>
						{/if}
					</div>
				</div>

				<!-- Modal Sub-Tabs: Articles | Linked Laws | Versions | Changes -->
				<div class="flex items-center gap-2 border-b border-[#E7DFD5] pb-2 overflow-x-auto">
					<button
						onclick={() => (activeTab = 'articles')}
						class="px-3.5 py-1.5 text-xs font-bold rounded-xl transition-all flex items-center gap-1.5 shrink-0 {activeTab === 'articles' ? 'bg-[#7A2222] text-white shadow-2xs' : 'bg-[#FAF6F0] text-[#57534E] hover:bg-[#F5EBE6]'}"
					>
						<BookOpen class="w-3.5 h-3.5" /> Articoli Estratti ({modalArticles.length})
					</button>

					<button
						onclick={() => (activeTab = 'linked_laws')}
						class="px-3.5 py-1.5 text-xs font-bold rounded-xl transition-all flex items-center gap-1.5 shrink-0 {activeTab === 'linked_laws' ? 'bg-[#7A2222] text-white shadow-2xs' : 'bg-rose-100/70 text-rose-900 border border-rose-300/80 hover:bg-rose-200/80'}"
					>
						<Link2 class="w-3.5 h-3.5 text-rose-800" /> Leggi Abroganti ({linkedLawsList.length})
					</button>

					<button
						onclick={() => (activeTab = 'normative_references')}
						class="px-3.5 py-1.5 text-xs font-bold rounded-xl transition-all flex items-center gap-1.5 shrink-0 {activeTab === 'normative_references' ? 'bg-[#7A2222] text-white shadow-2xs' : 'bg-sky-100/70 text-sky-900 border border-sky-300/80 hover:bg-sky-200/80'}"
					>
						<Sparkles class="w-3.5 h-3.5 text-sky-800" /> Rinvii Normativi & Citazioni ({(task.result?.normative_references || []).length})
					</button>

					{#if articleVersionsList.length > 0}
						<button
							onclick={() => (activeTab = 'versions')}
							class="px-3.5 py-1.5 text-xs font-bold rounded-xl transition-all flex items-center gap-1.5 shrink-0 {activeTab === 'versions' ? 'bg-[#7A2222] text-white shadow-2xs' : 'bg-[#FAF6F0] text-[#57534E] hover:bg-[#F5EBE6]'}"
						>
							<FileText class="w-3.5 h-3.5" /> Versioni Storiche ({articleVersionsList.length})
						</button>
					{/if}

					{#if normativeChangesList.length > 0}
						<button
							onclick={() => (activeTab = 'changes')}
							class="px-3.5 py-1.5 text-xs font-bold rounded-xl transition-all flex items-center gap-1.5 shrink-0 {activeTab === 'changes' ? 'bg-[#7A2222] text-white shadow-2xs' : 'bg-[#FAF6F0] text-[#57534E] hover:bg-[#F5EBE6]'}"
						>
							<Sparkles class="w-3.5 h-3.5" /> Modifiche Normative ({normativeChangesList.length})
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

				{#if activeTab === 'incoming_links'}
					<IncomingLinksTab items={updatedIncomingLinksList} />
				{:else if activeTab === 'normative_references'}
					<NormativeReferencesTab
						taskId={task.id}
						articles={modalArticles}
						normativeReferences={task.result?.normative_references || []}
						normativeRelations={task.result?.normative_relations || []}
						{ollamaActive}
						onrefresh={() => onopendetail(task.id)}
					/>
				{:else if activeTab === 'linked_laws'}
					<LinkedLawsTab
						{linkedLawsList}
						{linkedLawsAudit}
						{downloadingLawsMap}
						{tasksStore}
						{handleArticleBadgeHover}
						{handleArticleBadgeLeave}
						{onexecutelaw}
						{onopendetail}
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
									{task.result.articles_count} articoli estratti complessivi
								</span>
							{/if}
						</div>
					</div>

					{#if task.status === 'IN_PROGRESS'}
						<div class="mb-4 p-3 bg-amber-50 rounded-xl border border-amber-200 text-xs text-amber-900 font-medium flex items-center justify-between animate-pulse shadow-2xs">
							<span class="flex items-center gap-2">
								<span class="inline-block w-2 h-2 rounded-full bg-amber-500 animate-ping"></span>
								⏳ Scaricamento in corso... ({modalArticles.length} articoli estratti finora)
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

			<!-- Modal Footer -->
			<div class="p-4 border-t border-[#E7DFD5] bg-[#FAF6F0] flex items-center justify-between gap-3">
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
{/if}
