<script lang="ts">
	import {
		tasksStore,
		fetchTasks,
		fetchTaskDetail,
		runTask,
		submitTaskToServer,
		type LocalTaskItem,
		type TaskResult
	} from '$lib/stores/activitiesStore';
	import { serverStatusStore, settingsStore, fetchServerStatus } from '$lib/stores/appState';


	import { onMount, onDestroy } from 'svelte';
	import Card from '$lib/components/ui/Card.svelte';
	import Badge from '$lib/components/ui/Badge.svelte';
	import Button from '$lib/components/ui/Button.svelte';
	import {
		CheckSquare,
		Play,
		Filter,
		RefreshCw,
		BookOpen,
		Terminal,
		Eye,
		EyeOff,
		X,
		FileText,
		CheckCircle2,
		Clock,
		Sparkles,
		Send,
		Search,
		ChevronLeft,
		ChevronRight,
		Lock,
		KeyRound,
		AlertTriangle
	} from 'lucide-svelte';


	let activeFilter = 'all'; // 'all' | 'pending' | 'completed' | 'submitted'
	let activeTypeFilter = 'all'; // 'all' | 'DOWNLOAD_ARTICLES' | 'GENERATE_MENTIONS' | 'CHECK_UPDATES'
	let taskSearchQuery = '';

	let runningId = '';
	let submittingId = '';
	let submitMessage = '';
	let submitMessageType: 'success' | 'error' = 'success';
	let selectedTaskDetail: LocalTaskItem | null = null;

	let showModal = false;
	let pollInterval: any = null;

	// Submit Auth Modal state
	let submitTokenModalTaskId = '';
	let submitTokenInput = '';
	let submitModalError = '';
	let showModalToken = false;


	// Modal Articles Pagination & Search
	let articleSearchQuery = '';
	let articlesPage = 1;
	const articlesPerPage = 15;

	onMount(() => {
		fetchTasks();
	});

	onDestroy(() => {
		if (pollInterval) clearInterval(pollInterval);
	});

	$: filteredTasks = $tasksStore.filter((t) => {
		if (activeFilter === 'pending' && (t.status === 'COMPLETED' || t.status === 'SUBMITTED')) return false;
		if (activeFilter === 'completed' && (t.status !== 'COMPLETED' && t.status !== 'SUBMITTED')) return false;
		if (activeFilter === 'submitted' && t.status !== 'SUBMITTED') return false;

		if (activeTypeFilter !== 'all' && t.task_type !== activeTypeFilter) return false;

		if (taskSearchQuery.trim()) {
			const q = taskSearchQuery.toLowerCase();
			return (
				t.title.toLowerCase().includes(q) ||
				t.description.toLowerCase().includes(q) ||
				t.task_type.toLowerCase().includes(q)
			);
		}
		return true;
	});

	$: pendingCount = $tasksStore.filter((t) => t.status !== 'COMPLETED' && t.status !== 'SUBMITTED').length;
	$: completedCount = $tasksStore.filter((t) => t.status === 'COMPLETED' || t.status === 'SUBMITTED').length;
	$: submittedCount = $tasksStore.filter((t) => t.status === 'SUBMITTED').length;

	$: downloadTypeCount = $tasksStore.filter((t) => t.task_type === 'DOWNLOAD_ARTICLES').length;
	$: mentionsTypeCount = $tasksStore.filter((t) => t.task_type === 'GENERATE_MENTIONS').length;
	$: updatesTypeCount = $tasksStore.filter((t) => t.task_type === 'CHECK_UPDATES').length;

	function formatTaskTypeLabel(type: string): string {
		if (type === 'DOWNLOAD_ARTICLES') return 'Scaricamento Articoli';
		if (type === 'GENERATE_MENTIONS') return 'Menzioni & Grafo';
		if (type === 'CHECK_UPDATES') return 'Verifica Fonti';
		return type;
	}



	$: modalArticles = (selectedTaskDetail?.result?.articles || []) as any[];
	$: filteredModalArticles = modalArticles.filter((a) => {
		if (!articleSearchQuery) return true;
		const q = articleSearchQuery.toLowerCase();
		return (
			a.article.toLowerCase().includes(q) ||
			a.rubrica.toLowerCase().includes(q) ||
			a.text.toLowerCase().includes(q)
		);
	});
	$: totalPages = Math.ceil(filteredModalArticles.length / articlesPerPage) || 1;
	$: paginatedArticles = filteredModalArticles.slice(
		(articlesPage - 1) * articlesPerPage,
		articlesPage * articlesPerPage
	);

	async function openTaskDetail(taskId: string) {
		submitMessage = '';
		articleSearchQuery = '';
		articlesPage = 1;
		const detail = await fetchTaskDetail(taskId);
		if (detail) {
			selectedTaskDetail = detail;
			showModal = true;

			if (detail.status === 'IN_PROGRESS') {
				startPollingDetail(taskId);
			}
		}
	}

	function closeModal() {
		showModal = false;
		selectedTaskDetail = null;
		submitMessage = '';
		articleSearchQuery = '';
		articlesPage = 1;
		if (pollInterval) clearInterval(pollInterval);
	}

	function startPollingDetail(taskId: string) {
		if (pollInterval) clearInterval(pollInterval);
		pollInterval = setInterval(async () => {
			const updated = await fetchTaskDetail(taskId);
			if (updated) {
				selectedTaskDetail = updated;
				await fetchTasks();
				if (updated.status === 'COMPLETED' || updated.status === 'SUBMITTED' || updated.status === 'FAILED') {
					clearInterval(pollInterval);
				}
			}
		}, 800);
	}

	async function executeTask(id: string, event?: Event) {
		if (event) event.stopPropagation();
		runningId = id;
		await runTask(id);
		await openTaskDetail(id);
		runningId = '';
	}

	function initiateSubmit(id: string, event?: Event) {
		if (event) event.stopPropagation();
		submitMessage = '';
		submitModalError = '';

		if ($serverStatusStore.has_token) {
			submitTask(id);
		} else {
			submitTokenModalTaskId = id;
			submitTokenInput = $settingsStore?.user_token || '';
			showModalToken = false;
		}
	}

	async function submitTask(id: string, tokenOverride?: string) {
		submittingId = id;
		submitMessage = '';
		try {
			const res = await submitTaskToServer(id, tokenOverride);

			if (res.success) {
				submitMessage = res.message;
				submitMessageType = 'success';
				await fetchTasks();
				if (selectedTaskDetail && selectedTaskDetail.id === id) {
					selectedTaskDetail = await fetchTaskDetail(id);
				}
			} else {
				submitMessage = res.message;
				submitMessageType = 'error';
				await fetchServerStatus();
				submitTokenModalTaskId = id;
				submitTokenInput = $settingsStore?.user_token || '';
				submitModalError = res.message;
				showModalToken = false;
			}
		} catch (err: any) {
			await fetchServerStatus();
			submitMessage = err?.message || 'Errore durante la sottomissione al server.';
			submitMessageType = 'error';
			submitModalError = submitMessage;
			submitTokenModalTaskId = id;
		} finally {
			submittingId = '';
		}
	}

	async function confirmSubmitWithToken() {
		if (!submitTokenInput.trim()) {
			submitModalError = 'Inserisci il token utente per autenticarti prima di sottomettere.';
			return;
		}
		const taskId = submitTokenModalTaskId;
		submitModalError = '';
		submittingId = taskId;

		try {
			const res = await submitTaskToServer(taskId, submitTokenInput.trim());

			if (res.success) {
				submitTokenModalTaskId = '';
				submitMessage = res.message;
				submitMessageType = 'success';
				await fetchTasks();
				if (selectedTaskDetail && selectedTaskDetail.id === taskId) {
					selectedTaskDetail = await fetchTaskDetail(taskId);
				}
			} else {
				await fetchServerStatus();
				submitModalError = res.message;
				submitMessage = res.message;
				submitMessageType = 'error';
			}
		} catch (err: any) {
			await fetchServerStatus();
			submitModalError = err?.message || 'Errore durante la sottomissione.';
			submitMessage = submitModalError;
			submitMessageType = 'error';
		} finally {
			submittingId = '';
		}
	}

</script>

<div class="space-y-6 max-w-6xl mx-auto">
	<div class="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
		<div>
			<h1 class="text-2xl font-bold font-display text-[#7A2222]">Attività Civitas</h1>
			<p class="text-xs text-[#78716C] mt-1">
				Elenco dei codici normativi italiani ed attività da elaborare. Esegui i compiti locali ed estrai l'intero corpus di articoli da sottomettere al server Civitas.
			</p>
		</div>

		<button
			on:click={() => fetchTasks()}
			class="inline-flex items-center gap-1.5 px-3 py-1.5 text-xs text-[#57534E] hover:text-[#7A2222] bg-[#FAF6F0] hover:bg-[#F5EBE6] rounded-xl border border-[#E7DFD5] transition-all self-start sm:self-auto font-medium"
		>
			<RefreshCw class="w-3.5 h-3.5" />
			Ricarica Attività
		</button>
	</div>

	<!-- Success / Error Banner Notification -->
	{#if submitMessage}
		<div class="{submitMessageType === 'error' ? 'bg-rose-50 border-rose-300 text-rose-900' : 'bg-emerald-50 border-emerald-300 text-emerald-900'} border rounded-2xl p-4 flex items-center justify-between text-xs shadow-xs">
			<div class="flex items-center gap-2">
				{#if submitMessageType === 'error'}
					<AlertTriangle class="w-4 h-4 text-rose-600 shrink-0" />
				{:else}
					<CheckCircle2 class="w-4 h-4 text-emerald-600 shrink-0" />
				{/if}
				<span class="font-medium">{submitMessage}</span>
			</div>
			<button on:click={() => (submitMessage = '')} class="p-1 {submitMessageType === 'error' ? 'text-rose-700 hover:text-rose-950 hover:bg-rose-100' : 'text-emerald-700 hover:text-emerald-950 hover:bg-emerald-100'} rounded-lg transition-colors">
				<X class="w-4 h-4" />
			</button>
		</div>
	{/if}


	<!-- Filter Controls Bar -->
	<div class="bg-[#FAF6F0] p-4 rounded-2xl border border-[#E7DFD5] space-y-3">
		<!-- Top Row: Search & Counts Summary -->
		<div class="flex flex-col sm:flex-row items-center justify-between gap-3">
			<div class="relative w-full sm:w-80">
				<Search class="w-3.5 h-3.5 text-[#78716C] absolute left-3 top-1/2 -translate-y-1/2" />
				<input
					type="text"
					placeholder="Cerca attività per titolo o codice..."
					bind:value={taskSearchQuery}
					class="w-full pl-8 pr-3 py-1.5 text-xs bg-white rounded-xl border border-[#E7DFD5] focus:outline-none focus:border-[#7A2222]"
				/>
			</div>

			<div class="text-xs text-[#78716C] font-mono">
				Mostrando <strong class="text-[#7A2222] font-bold">{filteredTasks.length}</strong> su {$tasksStore.length} attività
			</div>
		</div>

		<!-- Second Row: Type Filters & Status Filters -->
		<div class="flex flex-col lg:flex-row items-start lg:items-center justify-between gap-3 pt-3 border-t border-[#E7DFD5]/60">
			<!-- Task Type Filters (Scaricamento, Menzioni, Aggiornamenti) -->
			<div class="flex items-center gap-1.5 overflow-x-auto w-full lg:w-auto pb-1 lg:pb-0">
				<span class="text-xs font-bold text-[#7A2222] font-display mr-1 shrink-0 flex items-center gap-1">
					<Filter class="w-3 h-3" /> Tipologia:
				</span>

				<button
					on:click={() => (activeTypeFilter = 'all')}
					class="px-2.5 py-1 rounded-xl text-xs font-semibold transition-all whitespace-nowrap {activeTypeFilter === 'all' ? 'bg-[#7A2222] text-white shadow-xs' : 'bg-white text-[#57534E] hover:bg-[#F5EBE6] border border-[#E7DFD5]'}"
				>
					Tutte ({$tasksStore.length})
				</button>

				<button
					on:click={() => (activeTypeFilter = 'DOWNLOAD_ARTICLES')}
					class="px-2.5 py-1 rounded-xl text-xs font-semibold transition-all whitespace-nowrap flex items-center gap-1 {activeTypeFilter === 'DOWNLOAD_ARTICLES' ? 'bg-[#7A2222] text-white shadow-xs' : 'bg-white text-[#57534E] hover:bg-[#F5EBE6] border border-[#E7DFD5]'}"
				>
					<BookOpen class="w-3 h-3 text-amber-600" />
					Scaricamento Articoli ({downloadTypeCount})
				</button>

				<button
					on:click={() => (activeTypeFilter = 'GENERATE_MENTIONS')}
					class="px-2.5 py-1 rounded-xl text-xs font-semibold transition-all whitespace-nowrap flex items-center gap-1 {activeTypeFilter === 'GENERATE_MENTIONS' ? 'bg-indigo-700 text-white shadow-xs' : 'bg-white text-[#57534E] hover:bg-indigo-50 border border-[#E7DFD5]'}"
				>
					<Sparkles class="w-3 h-3 text-indigo-600" />
					Menzioni & Grafo ({mentionsTypeCount})
				</button>

				<button
					on:click={() => (activeTypeFilter = 'CHECK_UPDATES')}
					class="px-2.5 py-1 rounded-xl text-xs font-semibold transition-all whitespace-nowrap flex items-center gap-1 {activeTypeFilter === 'CHECK_UPDATES' ? 'bg-sky-700 text-white shadow-xs' : 'bg-white text-[#57534E] hover:bg-sky-50 border border-[#E7DFD5]'}"
				>
					<RefreshCw class="w-3 h-3 text-sky-600" />
					Verifica Fonti ({updatesTypeCount})
				</button>
			</div>

			<!-- Status Filters (In Attesa, Elaborate, Sottomesse) -->
			<div class="flex items-center gap-1.5 overflow-x-auto w-full lg:w-auto">
				<span class="text-xs font-semibold text-[#1C1917] mr-1 shrink-0">Stato:</span>

				<button
					on:click={() => (activeFilter = 'all')}
					class="px-2.5 py-1 rounded-xl text-xs font-semibold transition-all whitespace-nowrap {activeFilter === 'all' ? 'bg-[#1C1917] text-white shadow-xs' : 'bg-white text-[#57534E] hover:bg-[#F5EBE6] border border-[#E7DFD5]'}"
				>
					Tutti
				</button>

				<button
					on:click={() => (activeFilter = 'pending')}
					class="px-2.5 py-1 rounded-xl text-xs font-semibold transition-all whitespace-nowrap {activeFilter === 'pending' ? 'bg-amber-700 text-white shadow-xs' : 'bg-amber-50 text-amber-900 border border-amber-300'}"
				>
					In Attesa ({pendingCount})
				</button>

				<button
					on:click={() => (activeFilter = 'completed')}
					class="px-2.5 py-1 rounded-xl text-xs font-semibold transition-all whitespace-nowrap {activeFilter === 'completed' ? 'bg-emerald-700 text-white shadow-xs' : 'bg-emerald-50 text-emerald-900 border border-emerald-300'}"
				>
					Elaborate ({completedCount})
				</button>

				<button
					on:click={() => (activeFilter = 'submitted')}
					class="px-2.5 py-1 rounded-xl text-xs font-semibold transition-all whitespace-nowrap {activeFilter === 'submitted' ? 'bg-blue-700 text-white shadow-xs' : 'bg-blue-50 text-blue-900 border border-blue-300'}"
				>
					Sottomesse ({submittedCount})
				</button>
			</div>
		</div>
	</div>


	<!-- Tasks Grid -->
	<div class="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-5">
		{#each filteredTasks as task}
			<div
				on:click={() => openTaskDetail(task.id)}
				on:keydown={(e) => (e.key === 'Enter' || e.key === ' ') && openTaskDetail(task.id)}
				role="button"
				tabindex="0"
				class="bg-white rounded-2xl p-5 border border-[#E7DFD5] shadow-xs flex flex-col justify-between hover:border-[#7A2222] cursor-pointer transition-all hover:shadow-md group text-left"
			>
				<div>
					<div class="flex items-start justify-between gap-2 mb-2">
						<h3 class="font-bold text-sm text-[#7A2222] font-display leading-snug group-hover:underline">{task.title}</h3>
						<Badge variant="terracotta">{formatTaskTypeLabel(task.task_type)}</Badge>

					</div>

					<p class="text-xs text-[#57534E] mb-4 font-serif italic leading-relaxed">{task.description}</p>
				</div>

				<div class="flex items-center justify-between pt-3 border-t border-[#E7DFD5]/70">
					<div>
						{#if task.status === 'APPROVED'}
							<Badge variant="green">APPROVATA DAL SERVER</Badge>
						{:else if task.status === 'REJECTED'}
							<Badge variant="red">RESPINTA DAL SERVER</Badge>
						{:else if task.status === 'SUBMITTED'}
							<Badge variant="terracotta">SOTTOMESSO (IN REVISIONE)</Badge>
						{:else if task.status === 'COMPLETED'}
							<Badge variant="green">COMPLETATO (100%)</Badge>
						{:else if task.status === 'IN_PROGRESS'}
							<Badge variant="amber">IN ESECUZIONE ({task.progress}%)</Badge>
						{:else}
							<Badge variant="amber">IN ATTESA (0%)</Badge>
						{/if}
					</div>

					<div class="flex items-center gap-1.5">
						<Button variant="outline" size="sm" on:click={(e) => { e.stopPropagation(); openTaskDetail(task.id); }}>
							<Eye class="w-3 h-3" />
							Dettaglio
						</Button>

						{#if task.status === 'COMPLETED'}
							<Button
								variant="primary"
								size="sm"
								on:click={(e) => initiateSubmit(task.id, e)}
								disabled={submittingId === task.id}
							>
								<Send class="w-3 h-3" />
								{submittingId === task.id ? 'Invio...' : 'Sottometti'}
							</Button>
						{:else if task.status === 'REJECTED'}
							<Button
								variant="primary"
								size="sm"
								on:click={(e) => initiateSubmit(task.id, e)}
								disabled={submittingId === task.id}
							>
								<RefreshCw class="w-3 h-3" />
								{submittingId === task.id ? 'Invio...' : 'Risottometti'}
							</Button>

						{:else if task.status !== 'SUBMITTED' && task.status !== 'APPROVED'}
							<Button
								variant="primary"
								size="sm"
								on:click={(e) => executeTask(task.id, e)}
								disabled={runningId === task.id || task.status === 'IN_PROGRESS'}
							>
								<Play class="w-3 h-3" />
								{task.status === 'IN_PROGRESS' ? 'In corso...' : 'Esegui'}
							</Button>
						{/if}
					</div>

				</div>
			</div>
		{/each}
	</div>

	{#if filteredTasks.length === 0}
		<div class="bg-white rounded-2xl p-12 border border-[#E7DFD5] text-center space-y-3 shadow-xs">
			<div class="p-3 bg-[#FAF6F0] rounded-2xl w-12 h-12 flex items-center justify-center mx-auto text-[#78716C] border border-[#E7DFD5]">
				<Search class="w-6 h-6 text-[#7A2222]" />
			</div>
			<h3 class="font-bold text-sm text-[#1C1917] font-display">Nessuna attività corrisponde al filtro attuale</h3>
			<p class="text-xs text-[#78716C] max-w-md mx-auto leading-relaxed">
				Non ci sono attività locali che soddisfano i criteri di ricerca o lo stato selezionato.
			</p>
			<button
				on:click={() => { activeFilter = 'all'; activeTypeFilter = 'all'; taskSearchQuery = ''; }}
				class="inline-flex items-center gap-1.5 px-4 py-2 text-xs text-white font-semibold bg-[#7A2222] hover:bg-[#631B1B] rounded-xl shadow-xs transition-all"
			>
				<RefreshCw class="w-3.5 h-3.5" />
				Mostra Tutte le {$tasksStore.length} Attività
			</button>
		</div>
	{/if}
</div>


<!-- Task Detail Modal -->
{#if showModal && selectedTaskDetail}
	<div class="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/50 backdrop-blur-xs animate-in fade-in">
		<div class="bg-white rounded-2xl max-w-4xl w-full max-h-[92vh] flex flex-col border border-[#E7DFD5] shadow-2xl overflow-hidden">
			
			<!-- Modal Header -->
			<div class="p-5 border-b border-[#E7DFD5] bg-[#FAF6F0] flex items-start justify-between gap-4">
				<div>
					<div class="flex items-center gap-2 mb-1">
						<h2 class="text-lg font-bold font-display text-[#7A2222]">{selectedTaskDetail.title}</h2>
						<Badge variant="terracotta">{selectedTaskDetail.task_type}</Badge>
					</div>
					<p class="text-xs text-[#57534E] font-serif italic">{selectedTaskDetail.description}</p>
				</div>

				<button
					on:click={closeModal}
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
				<div class="bg-[#FAF6F0] p-4 rounded-xl border border-[#E7DFD5]">
					<div class="flex items-center justify-between mb-2">
						<span class="text-xs font-semibold text-[#1C1917] flex items-center gap-1.5">
							<Clock class="w-3.5 h-3.5 text-[#7A2222]" /> Stato Avanzamento:
						</span>
						{#if selectedTaskDetail.status === 'SUBMITTED'}
							<Badge variant="green">SOTTOMESSO AL SERVER CIVITAS</Badge>
						{:else if selectedTaskDetail.status === 'COMPLETED'}
							<Badge variant="green">COMPLETATO LOCALE (100%)</Badge>
						{:else if selectedTaskDetail.status === 'IN_PROGRESS'}
							<Badge variant="amber">IN ESECUZIONE ({selectedTaskDetail.progress}%)</Badge>
						{:else}
							<Badge variant="amber">IN ATTESA (0%)</Badge>
						{/if}
					</div>

					<!-- Progress Bar Graphic -->
					<div class="w-full bg-[#E7DFD5] h-2.5 rounded-full overflow-hidden">
						<div
							class="bg-[#7A2222] h-full transition-all duration-300 rounded-full"
							style="width: {selectedTaskDetail.progress}%;"
						></div>
					</div>
				</div>

				<!-- Real-time Terminal Execution Logs -->
				<div>
					<h4 class="text-xs font-bold text-[#7A2222] font-display mb-2 flex items-center gap-1.5">
						<Terminal class="w-3.5 h-3.5" /> Log di Esecuzione Task
					</h4>
					<div class="bg-[#1C1917] text-emerald-400 p-3.5 rounded-xl font-mono text-[11px] leading-relaxed max-h-36 overflow-y-auto border border-stone-800">
						{#if selectedTaskDetail.logs}
							<pre class="whitespace-pre-wrap">{selectedTaskDetail.logs}</pre>
						{:else}
							<span class="text-stone-500 italic">Nessun log registrato. Clicca "Esegui Task" per avviare l'elaborazione.</span>
						{/if}
					</div>
				</div>

				<!-- Downloaded Articles / Extracted Data -->
				<div>
					<div class="flex flex-col sm:flex-row sm:items-center justify-between gap-3 mb-3">
						<h4 class="text-xs font-bold text-[#7A2222] font-display flex items-center gap-1.5">
							<BookOpen class="w-3.5 h-3.5" /> Contenuto Scaricato & Articoli Strutturati
						</h4>
						{#if selectedTaskDetail.result && selectedTaskDetail.result.articles_count}
							<span class="text-xs font-mono font-bold text-[#7A2222] bg-[#FAF6F0] px-2.5 py-1 rounded-xl border border-[#E7DFD5]">
								{selectedTaskDetail.result.articles_count} articoli estratti complessivi
							</span>
						{/if}
					</div>

					{#if modalArticles.length > 0}
						<!-- Search Filter & Pagination Controls -->
						<div class="flex flex-col sm:flex-row items-center justify-between gap-3 mb-4 bg-[#FAF6F0] p-3 rounded-xl border border-[#E7DFD5]">
							<div class="relative w-full sm:w-72">
								<Search class="w-3.5 h-3.5 text-[#78716C] absolute left-3 top-1/2 -translate-y-1/2" />
								<input
									type="text"
									placeholder="Filtra articolo (es. Art. 143, famiglia)..."
									bind:value={articleSearchQuery}
									on:input={() => (articlesPage = 1)}
									class="w-full pl-8 pr-3 py-1.5 text-xs bg-white rounded-lg border border-[#E7DFD5] focus:outline-none focus:border-[#7A2222]"
								/>
							</div>

							<div class="flex items-center gap-2 text-xs text-[#57534E]">
								<span>Pagina {articlesPage} di {totalPages}</span>
								<div class="flex items-center gap-1">
									<button
										on:click={() => (articlesPage = Math.max(1, articlesPage - 1))}
										disabled={articlesPage === 1}
										class="p-1 rounded-lg border border-[#E7DFD5] hover:bg-white disabled:opacity-40"
									>
										<ChevronLeft class="w-3.5 h-3.5" />
									</button>
									<button
										on:click={() => (articlesPage = Math.min(totalPages, articlesPage + 1))}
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
							{@const artVersions = (selectedTaskDetail?.result?.article_versions || []).filter((v: any) => v.article_id === art.id)}
							<div class="p-4 rounded-xl {art.status === 'REPEALED' ? 'bg-rose-50/60 border-rose-300/60' : 'bg-[#FAF6F0] border-[#E7DFD5]'} border hover:border-[#7A2222]/40 transition-all">
								<div class="flex items-center justify-between mb-1.5">
									<div class="flex items-center gap-2">
										<span class="font-mono text-xs font-bold text-[#7A2222]">{art.article}</span>
										{#if art.status === 'REPEALED'}
											<span class="px-1.5 py-0.5 text-[10px] font-bold bg-rose-200 text-rose-900 rounded-md uppercase tracking-wide">Abrogato</span>
										{:else}
											<span class="px-1.5 py-0.5 text-[10px] font-bold bg-emerald-200 text-emerald-900 rounded-md uppercase tracking-wide">Vigente</span>
										{/if}
										{#if artVersions.length > 0}
											<span class="px-1.5 py-0.5 text-[10px] font-semibold bg-indigo-100 text-indigo-800 rounded-md">{artVersions.length} {artVersions.length === 1 ? 'versione' : 'versioni'}</span>
										{/if}
									</div>
									<span class="text-[11px] font-serif font-semibold text-[#1C1917]">{art.rubrica}</span>
								</div>
								<p class="text-xs text-[#57534E] leading-relaxed font-serif {art.status === 'REPEALED' ? 'line-through opacity-60' : ''}">{art.text}</p>

								{#if artVersions.length > 1}
									<details class="mt-3">
										<summary class="text-[11px] text-indigo-700 font-semibold cursor-pointer hover:underline">📜 Mostra {artVersions.length} versioni storiche</summary>
										<div class="mt-2 space-y-3 pl-3 border-l-2 border-indigo-200">
											{#each artVersions as ver, vIdx}
												<div class="bg-white/60 rounded-lg p-3 border border-[#E7DFD5]/60">
													<div class="flex items-center justify-between mb-1.5">
														<span class="font-semibold text-[11px] {ver.status === 'REPEALED' ? 'text-rose-700' : 'text-emerald-700'}">
															{ver.version_label}
														</span>
														<span class="text-[10px] text-[#78716C]">
															{ver.valid_from}{ver.valid_to ? ` → ${ver.valid_to}` : ' → oggi'}
														</span>
													</div>
													<!-- Full version text -->
													<p class="text-[11px] text-[#57534E] leading-relaxed font-serif {ver.status === 'REPEALED' ? 'italic opacity-70' : ''}">{ver.text}</p>

													<!-- Diff with previous version -->
													{#if vIdx > 0}
														{@const prevVer = artVersions[vIdx - 1]}
														{@const prevText = (prevVer.text || '').trim()}
														{@const currText = (ver.text || '').trim()}
														{#if prevText !== currText}
															<details class="mt-2">
																<summary class="text-[10px] text-amber-700 font-semibold cursor-pointer hover:underline">
																	🔄 Differenze rispetto a {prevVer.version_label}
																</summary>
																<div class="mt-1.5 bg-[#1C1917] rounded-lg p-2.5 font-mono text-[10px] leading-relaxed overflow-x-auto max-h-40 overflow-y-auto">
																	{#if ver.status === 'REPEALED' && (currText.includes('ABROGATO') || currText.includes('ABROGATA'))}
																		<div class="text-rose-400">- {prevText.substring(0, 200)}{prevText.length > 200 ? '...' : ''}</div>
																		<div class="text-emerald-400 mt-1">+ {currText}</div>
																	{:else}
																		{#each currText.split('. ') as sentence, sIdx}
																			{@const prevSentences = prevText.split('. ')}
																			{#if sIdx < prevSentences.length && sentence.trim() !== prevSentences[sIdx]?.trim()}
																				<div class="text-rose-400">- {prevSentences[sIdx]?.trim()}.</div>
																				<div class="text-emerald-400">+ {sentence.trim()}.</div>
																			{:else if sIdx >= prevSentences.length}
																				<div class="text-emerald-400">+ {sentence.trim()}.</div>
																			{:else}
																				<div class="text-stone-500">  {sentence.trim()}.</div>
																			{/if}
																		{/each}
																	{/if}
																</div>
															</details>
														{/if}
													{/if}
												</div>
											{/each}
										</div>
									</details>
								{/if}
							</div>
						{/each}
					</div>

					{:else if selectedTaskDetail.status === 'IN_PROGRESS'}
						<div class="p-6 text-center bg-[#FAF6F0] rounded-xl border border-[#E7DFD5] text-xs text-[#7A2222] font-semibold animate-pulse">
							⏳ Download ed estrazione articoli da Normattiva in corso... Gli articoli e le versioni storiche appariranno qui man mano che vengono scaricati.
						</div>
					{:else if selectedTaskDetail.status === 'COMPLETED' || selectedTaskDetail.status === 'SUBMITTED'}
						<div class="bg-[#FAF6F0] p-4 rounded-xl border border-[#E7DFD5] text-xs text-[#57534E]">
							<strong class="text-[#7A2222] block mb-1">Risultato Elaborazione:</strong>
							<pre class="font-mono text-[11px] whitespace-pre-wrap">{JSON.stringify(selectedTaskDetail.result || 'Task completato con successo.', null, 2)}</pre>
						</div>
					{:else}
						<div class="p-6 text-center bg-[#FAF6F0] rounded-xl border border-[#E7DFD5] text-xs text-[#78716C] italic">
							Nessun contenuto scaricato ancora. Avvia il task per estrarre e strutturare gli articoli.
						</div>
					{/if}

				</div>

			</div>

			<!-- Modal Footer -->
			<div class="p-4 border-t border-[#E7DFD5] bg-[#FAF6F0] flex items-center justify-between gap-3">
				<Button variant="outline" size="sm" on:click={closeModal}>Chiudi</Button>

				<div class="flex items-center gap-2">
					<Button
						variant="outline"
						size="sm"
						on:click={() => selectedTaskDetail && executeTask(selectedTaskDetail.id)}
						disabled={!selectedTaskDetail || selectedTaskDetail.status === 'IN_PROGRESS'}
					>
						<Play class="w-3.5 h-3.5" />
						{selectedTaskDetail?.status === 'COMPLETED' || selectedTaskDetail?.status === 'SUBMITTED' ? 'Riesegui Task' : selectedTaskDetail?.status === 'IN_PROGRESS' ? 'In corso...' : 'Esegui Ora'}
					</Button>

					{#if selectedTaskDetail?.status === 'COMPLETED'}
						<Button
							variant="primary"
							size="sm"
							on:click={() => selectedTaskDetail && initiateSubmit(selectedTaskDetail.id)}
							disabled={!selectedTaskDetail || submittingId === selectedTaskDetail.id}
						>
							<Send class="w-3.5 h-3.5" />
							{submittingId === selectedTaskDetail.id ? 'Invio...' : 'Sottometti al Server Civitas'}
						</Button>
					{:else if selectedTaskDetail?.status === 'SUBMITTED'}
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

<!-- Submit Auth Token Modal -->
{#if submitTokenModalTaskId}
	<div class="fixed inset-0 z-50 bg-[#1C1917]/50 backdrop-blur-xs flex items-center justify-center p-4">
		<div class="bg-white max-w-md w-full rounded-2xl p-6 border border-[#E7DFD5] shadow-2xl space-y-4">
			<div class="flex items-start justify-between">
				<div class="flex items-center gap-2">
					<div class="p-2 rounded-xl bg-[#FAF6F0] text-[#7A2222] border border-[#E7DFD5]">
						<KeyRound class="w-5 h-5" />
					</div>
					<div>
						<h3 class="text-base font-bold font-display text-[#7A2222]">Autenticazione Sottomissione</h3>
						<p class="text-[11px] text-[#78716C]">Sottomissione proposta al server Civitas</p>
					</div>
				</div>

				<button on:click={() => (submitTokenModalTaskId = '')} class="p-1.5 rounded-xl hover:bg-[#FAF6F0]">
					<X class="w-5 h-5 text-[#78716C]" />
				</button>
			</div>

			<p class="text-xs text-[#57534E] leading-relaxed">
				Per inviare ed accreditare ufficialmente la tua proposta normativa sul server Civitas è necessario inserire il tuo <strong>Token Utente</strong>.
			</p>

			<div>
				<label for="submit-auth-token" class="text-xs text-[#1C1917] font-semibold block mb-1">Inserisci Token Utente Civitas:</label>
				<div class="relative">
					<input
						id="submit-auth-token"
						type={showModalToken ? 'text' : 'password'}
						bind:value={submitTokenInput}
						placeholder="es. li_live_... oppure dev-token-123"
						class="w-full bg-[#FAF6F0] border border-[#E7DFD5] rounded-xl pl-3 pr-10 py-2.5 text-xs text-[#1C1917] focus:outline-none focus:border-[#7A2222] font-mono"
					/>
					<button
						type="button"
						on:click={() => (showModalToken = !showModalToken)}
						class="absolute right-2.5 top-1/2 -translate-y-1/2 text-[#78716C] hover:text-[#1C1917] p-1 rounded-lg hover:bg-[#E7DFD5]/50 transition-colors"
						title={showModalToken ? 'Nascondi token' : 'Mostra token'}
					>
						{#if showModalToken}
							<EyeOff class="w-4 h-4" />
						{:else}
							<Eye class="w-4 h-4" />
						{/if}
					</button>
				</div>
				<span class="text-[11px] text-[#78716C] mt-1 block">
					Puoi anche memorizzare permanentemente il token nella pagina <a href="/settings" class="underline text-[#7A2222]">Impostazioni Client</a>.
				</span>
			</div>


			{#if submitModalError}
				<div class="p-3 rounded-xl bg-amber-50 border border-amber-300 text-amber-900 text-xs font-mono">
					{submitModalError}
				</div>
			{/if}

			<div class="flex items-center justify-end gap-3 pt-2">
				<Button variant="outline" size="sm" on:click={() => (submitTokenModalTaskId = '')}>Annulla</Button>
				<Button
					variant="primary"
					size="sm"
					on:click={confirmSubmitWithToken}
					disabled={submittingId === submitTokenModalTaskId}
				>
					<Send class="w-3.5 h-3.5" />
					{submittingId === submitTokenModalTaskId ? 'Autenticazione & Invio...' : 'Autentica e Sottometti'}
				</Button>
			</div>
		</div>
	</div>
{/if}
