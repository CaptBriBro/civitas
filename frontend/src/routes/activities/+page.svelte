<script lang="ts">
	import {
		tasksStore,
		fetchTasks,
		fetchTaskDetail,
		runTask,
		resetTask,
		submitTaskToServer,
		type LocalTaskItem,
		type TaskResult
	} from '$lib/stores/activitiesStore';
	import { serverStatusStore, settingsStore, fetchServerStatus } from '$lib/stores/appState';
	import { ollamaStatusStore } from '$lib/stores/ollamaStore';


	import { onMount, onDestroy } from 'svelte';
	import ConfirmModal from '$lib/components/ui/ConfirmModal.svelte';
	import {
		RefreshCw,
		X,
		CheckCircle2,
		AlertTriangle,
		Search
	} from 'lucide-svelte';

	import TaskFilterBar from '$lib/components/activities/TaskFilterBar.svelte';
	import TaskCard from '$lib/components/activities/TaskCard.svelte';
	import TaskDetailModal from '$lib/components/activities/TaskDetailModal.svelte';
	import SubmitTokenModal from '$lib/components/activities/SubmitTokenModal.svelte';
	import AbrogationCheckModal from '$lib/components/activities/AbrogationCheckModal.svelte';

	let activeFilter = $state('all'); // 'all' | 'pending' | 'completed' | 'submitted'
	let activeTypeFilter = $state('all'); // 'all' | 'DOWNLOAD_ARTICLES' | 'GENERATE_MENTIONS' | 'CHECK_UPDATES'
	let taskSearchQuery = $state('');
	let activeModalTab = $state('articles'); // 'articles' | 'linked_laws' | 'versions' | 'changes'
	let selectedTaskDetail = $state<LocalTaskItem | null>(null);

	let linkedLawsList = $derived((() => {
		if (!selectedTaskDetail) return [];
		const currId = (selectedTaskDetail as any)?.task_id || selectedTaskDetail?.id;
		const currTitle = (selectedTaskDetail?.title || '').trim().toUpperCase();

		const rawLinked = (selectedTaskDetail?.result?.linked_laws || []).filter((law: any) => {
			const lawId = law.id || law.task_id;
			return lawId !== currId && law.title?.trim().toUpperCase() !== currTitle;
		});

		const extraLawsMap = new Map<string, any>();

		const relations = selectedTaskDetail?.result?.normative_relations || [];
		for (const r of relations) {
			if (r.family === 'AMENDMENT' || r.type === 'ABROGATION' || r.is_abrogated_transfer) {
				const repealingTitle = r.target?.raw_text || r.target_act_title || 'Legge Abrogante';
				const cleanKey = repealingTitle.trim().toUpperCase();
				if (!extraLawsMap.has(cleanKey)) {
					extraLawsMap.set(cleanKey, {
						id: `law-extra-${cleanKey.replace(/[^A-Z0-9]/g, '-')}`,
						title: repealingTitle,
						description: `Rilevato da estrazione normattiva / Ollama per l'articolo ${r.source_article}`,
						link_type: 'ABROGATION',
						reason: r.explanation || r.transfer_note || `Relazione di abrogazione rilevata per ${r.source_article}`,
						target_article: r.source_article,
						target_articles: [r.source_article],
						source_law_article: r.target?.provision?.article || null
					});
				} else {
					const existing = extraLawsMap.get(cleanKey);
					if (r.source_article && !existing.target_articles.includes(r.source_article)) {
						existing.target_articles.push(r.source_article);
					}
				}
			}
		}

		const articles = selectedTaskDetail?.result?.articles || [];
		for (const a of articles) {
			if (a.status === 'REPEALED' || a.is_repealed || a.llm_verification?.is_abrogated) {
				const artName = a.article || (a.numero ? `Art. ${a.numero}` : '');
				const repealingTitle = a.repealed_by || a.repealing_law || a.llm_verification?.repealing_law_title || 'Legge Abrogante';
				const cleanKey = repealingTitle.trim().toUpperCase();
				if (!extraLawsMap.has(cleanKey)) {
					extraLawsMap.set(cleanKey, {
						id: `law-extra-${cleanKey.replace(/[^A-Z0-9]/g, '-')}`,
						title: repealingTitle,
						description: `Articolo ${artName} in stato ABROGATO.`,
						link_type: 'ABROGATION',
						reason: `L'articolo ${artName} è stato espressamente abrogato o sostituito da ${repealingTitle}.`,
						target_article: artName,
						target_articles: [artName],
						source_law_article: a.repealing_article || null
					});
				} else {
					const existing = extraLawsMap.get(cleanKey);
					if (artName && !existing.target_articles.includes(artName)) {
						existing.target_articles.push(artName);
					}
				}
			}
		}

		// Strictly deduplicate rawLinked + extraLawsMap by normalized title & ID
		const resultMap = new Map<string, any>();
		const allItems = [...rawLinked, ...extraLawsMap.values()];

		for (const item of allItems) {
			const rawTitle = String(item.title || item.id || '').trim();
			const normKey = rawTitle.toUpperCase().replace(/[^A-Z0-9]/g, '');
			if (!normKey) continue;

			const tArts = item.target_articles || [item.target_article].filter(Boolean);

			if (!resultMap.has(normKey)) {
				resultMap.set(normKey, {
					...item,
					target_articles: [...tArts]
				});
			} else {
				const existing = resultMap.get(normKey);
				for (const ta of tArts) {
					if (!existing.target_articles.includes(ta)) {
						existing.target_articles.push(ta);
					}
				}
				if (item.downloaded) existing.downloaded = true;
				if (!existing.urn && item.urn) existing.urn = item.urn;
			}
		}

		return Array.from(resultMap.values());
	})());
	let articleVersionsList = $derived(selectedTaskDetail?.result?.article_versions || []);
	let normativeChangesList = $derived(selectedTaskDetail?.result?.normative_changes || []);
	let linkedLawsAudit = $derived(selectedTaskDetail?.result?.linked_laws_audit);

	let updatedIncomingLinksList = $derived((() => {
		if (!selectedTaskDetail) return [];
		const currTitle = (selectedTaskDetail.title || '').toUpperCase();
		const currId = selectedTaskDetail.id;
		const patchArticles = selectedTaskDetail.result?.articles || [];

		const localAbrogatingMap: Record<string, string> = {};
		for (const art of patchArticles) {
			const aNum = art.article || (art.numero ? `Art. ${art.numero}` : '');
			const aTxt = (art.text || '').toUpperCase();
			if (aTxt.includes('ABROGAT') || aTxt.includes('DISPOSIZION') || aTxt.includes('PRELEGGI') || aTxt.includes('CODICE CIVILE')) {
				for (let n = 1; n <= 31; n++) {
					const txtNoSp = aTxt.replace(/\\s+/g, '');
					if (txtNoSp.includes(`ARTICOLO${n}`) || txtNoSp.includes(`ART.${n}`) || txtNoSp.includes(`DA${n}`) || txtNoSp.includes(`ARTICOLIDA${n}`)) {
						localAbrogatingMap[`Art. ${n}`] = aNum;
					}
				}
			}
		}

		const results: any[] = [];
		const titleTokens = currTitle.split(/[\\s,\\.-]+/).filter((tok: string) => tok.length >= 3 && !['LEGGE', 'DECRETO', 'DEL', 'DELLA', 'N.'].includes(tok));

		for (const otherTask of ($tasksStore || [])) {
			if (otherTask.id === currId) continue;
			const oLinked = otherTask.result?.linked_laws || [];
			for (const law of oLinked) {
				const lTitle = (law.title || '').toUpperCase();
				if (titleTokens.length > 0 && titleTokens.every((tok: string) => lTitle.includes(tok))) {
					const tArts = law.target_articles || [law.target_article].filter(Boolean);
					for (const tArt of tArts) {
						const srcArt = localAbrogatingMap[tArt] || law.source_law_article;
						results.push({
							other_task_title: otherTask.title,
							target_article: tArt,
							source_law_article: srcArt,
							reason: srcArt 
								? `L'articolo ${tArt} del task '${otherTask.title}' viene sanato ed inserito il riferimento puntuale a ${srcArt}.`
								: `L'articolo ${tArt} del task '${otherTask.title}' viene collegato alla legge di questo task.`
						});
					}
				}
			}
		}
		return results;
	})());

	let hoverPreviewData = $state<any>(null);
	let hoverPreviewPos = $state({ x: 0, y: 0 });
	let isHoveringBadge = $state(false);

	function handleArticleBadgeHover(event: MouseEvent, sourceArtName: string, lawItem: any) {
		const lTitle = lawItem?.title || lawItem || '';
		let foundText = '';
		let foundRubrica = 'Disposizione abrogativa / di rinvio';

		const matchingTask = ($tasksStore || []).find((t: any) => 
			t.title?.toUpperCase() === lTitle.toUpperCase() || t.id === lawItem?.id
		);

		if (matchingTask && matchingTask.result?.articles) {
			const artObj = matchingTask.result.articles.find((a: any) => 
				a.article === sourceArtName || a.numero === sourceArtName.replace('Art.', '').trim()
			);
			if (artObj) {
				foundText = artObj.text || '';
				if (artObj.rubrica) foundRubrica = artObj.rubrica;
			}
		}

		if (!foundText) {
			foundText = `${sourceArtName}.\\nTesto della norma abrogante da acquisire o in fase di caricamento.`;
		}

		const rect = (event.currentTarget as HTMLElement).getBoundingClientRect();
		hoverPreviewPos = {
			x: rect.left + window.scrollX,
			y: rect.bottom + window.scrollY + 6
		};
		hoverPreviewData = {
			sourceArtName,
			lawTitle: lTitle,
			rubrica: foundRubrica,
			text: foundText
		};
		isHoveringBadge = true;
	}

	function handleArticleBadgeLeave() {
		isHoveringBadge = false;
	}

	function formatNormativeText(rawText: string | undefined): string {
		if (!rawText) return '';
		return rawText
			.replace(/\r\n/g, '\n')
			.replace(/\s*(-{3,})/g, '\n\n$1')
			.replace(/\s*(AGGIORNAMENTO)/gi, '\nAGGIORNAMENTO')
			.replace(/(\(\([^\)]+\)\))/g, '\n$1')
			.replace(/\n{3,}/g, '\n\n')
			.trim();
	}

	let runningId = $state('');
	let submittingId = $state('');
	let submitMessage = $state('');
	let submitMessageType = $state<'success' | 'error'>('success');
	let downloadingLawsMap = $state<Record<string, { status: string; progress: number }>>({});
	let verifyingLlmMap = $state<Record<string, boolean>>({});

	// Abrogation check modal state
	let abrogationModal = $state<{
		taskId: string;
		lawId: string;
		targetArticle: string;
		articleText: string;
		taskTitle: string;
		mode?: 'abrogation' | 'relations';
	} | null>(null);

	function doubleCheckAbrogationLlm(taskId: string, lawId: string, targetArticle: string, e?: Event, mode?: 'abrogation' | 'relations') {
		if (e) e.stopPropagation();
		// Prioritize source article label (lawId or targetArticle)
		const sourceArtLabel = lawId && lawId !== 'Articolo' ? lawId : targetArticle;
		const arts = selectedTaskDetail?.result?.articles || [];
		const artObj = arts.find((a: any) =>
			a.id === sourceArtLabel ||
			a.article === sourceArtLabel ||
			a.article === `Art. ${sourceArtLabel}` ||
			(a.article && sourceArtLabel && a.article.replace('Art. ', '').trim() === sourceArtLabel.replace('Art. ', '').trim())
		);
		const artVersions = (selectedTaskDetail?.result?.article_versions || []).filter(
			(v: any) => v.article_id === artObj?.id || v.source_article === sourceArtLabel || v.article_id === sourceArtLabel
		);
		const lastVer = artVersions[artVersions.length - 1];
		const articleText = lastVer?.text || artObj?.text || '';

		abrogationModal = {
			taskId,
			lawId: sourceArtLabel,
			targetArticle: sourceArtLabel,
			articleText,
			taskTitle: selectedTaskDetail?.title || '',
			mode: mode || 'relations'
		};
	}

	async function executeLinkedLawInline(lawId: string, e?: Event) {
		if (e) e.stopPropagation();
		downloadingLawsMap = { ...downloadingLawsMap, [lawId]: { status: 'RUNNING', progress: 20 } };

		try {
			await runTask(lawId);
			downloadingLawsMap = { ...downloadingLawsMap, [lawId]: { status: 'RUNNING', progress: 60 } };

			for (let attempt = 0; attempt < 8; attempt++) {
				await new Promise((r) => setTimeout(r, 450));
				const detail = await fetchTaskDetail(lawId);
				if (detail && (detail.status === 'COMPLETED' || detail.status === 'SUBMITTED')) {
					downloadingLawsMap = { ...downloadingLawsMap, [lawId]: { status: 'COMPLETED', progress: 100 } };
					break;
				}
			}
			downloadingLawsMap = { ...downloadingLawsMap, [lawId]: { status: 'COMPLETED', progress: 100 } };

			if (selectedTaskDetail) {
				const updatedDetail = await fetchTaskDetail(selectedTaskDetail.id);
				if (updatedDetail) selectedTaskDetail = updatedDetail;
			}
		} catch (err) {
			downloadingLawsMap = { ...downloadingLawsMap, [lawId]: { status: 'ERROR', progress: 0 } };
		}
	}

	let showModal = $state(false);
	let pollInterval: any = null;

	// Submit Auth Modal state
	let submitTokenModalTaskId = $state('');
	let submitTokenInput = $state('');
	let submitModalError = $state('');
	let showModalToken = $state(false);


	// Modal Articles Pagination & Search
	let articleSearchQuery = $state('');
	let articlesPage = $state(1);
	const articlesPerPage = 15;

	let globalPollInterval: any = null;
	let logsContainer = $state<HTMLElement | null>(null);
	let userScrolledUp = $state(false);

	function handleLogsScroll() {
		if (!logsContainer) return;
		const distanceFromBottom = logsContainer.scrollHeight - logsContainer.scrollTop - logsContainer.clientHeight;
		userScrolledUp = distanceFromBottom > 35;
	}

	$effect(() => {
		if (selectedTaskDetail?.logs && logsContainer && !userScrolledUp) {
			setTimeout(() => {
				if (logsContainer && !userScrolledUp) {
					logsContainer.scrollTop = logsContainer.scrollHeight;
				}
			}, 30);
		}
	});

	onMount(() => {
		fetchTasks();
		globalPollInterval = setInterval(() => {
			fetchTasks();
			if (selectedTaskDetail && selectedTaskDetail.status === 'IN_PROGRESS') {
				fetchTaskDetail(selectedTaskDetail.id).then((updated) => {
					if (updated) selectedTaskDetail = updated;
				});
			}
		}, 500);
	});

	onDestroy(() => {
		if (pollInterval) clearInterval(pollInterval);
		if (globalPollInterval) clearInterval(globalPollInterval);
	});

	let filteredTasks = $derived($tasksStore.filter((t) => {
		if (activeFilter === 'pending' && (t.status === 'COMPLETED' || t.status === 'SUBMITTED')) return false;
		if (activeFilter === 'completed' && (t.status !== 'COMPLETED' && t.status !== 'SUBMITTED' && t.status !== 'IN_PROGRESS')) return false;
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
	}));

	let pendingCount = $derived($tasksStore.filter((t) => t.status !== 'COMPLETED' && t.status !== 'SUBMITTED').length);
	let completedCount = $derived($tasksStore.filter((t) => t.status === 'COMPLETED' || t.status === 'SUBMITTED').length);
	let submittedCount = $derived($tasksStore.filter((t) => t.status === 'SUBMITTED').length);

	let downloadTypeCount = $derived($tasksStore.filter((t) => t.task_type === 'DOWNLOAD_ARTICLES').length);
	let mentionsTypeCount = $derived($tasksStore.filter((t) => t.task_type === 'GENERATE_MENTIONS').length);
	let updatesTypeCount = $derived($tasksStore.filter((t) => t.task_type === 'CHECK_UPDATES').length);

	let modalArticles = $derived((selectedTaskDetail?.result?.articles || []) as any[]);
	let repealingArticle = $derived(modalArticles.find((a: any) => 
		(a.text?.toUpperCase().includes('SONO ABROGATI') || 
		 a.text?.toUpperCase().includes('È ABROGATO') || 
		 a.rubrica?.toUpperCase().includes('ABROGAZIONE'))
	));
	let filteredModalArticles = $derived(modalArticles.filter((a) => {
		if (!articleSearchQuery) return true;
		const q = articleSearchQuery.toLowerCase();
		return (
			a.article.toLowerCase().includes(q) ||
			a.rubrica.toLowerCase().includes(q) ||
			a.text.toLowerCase().includes(q)
		);
	}));
	let totalPages = $derived(Math.ceil(filteredModalArticles.length / articlesPerPage) || 1);
	let paginatedArticles = $derived(filteredModalArticles.slice(
		(articlesPage - 1) * articlesPerPage,
		articlesPage * articlesPerPage
	));

	let modalTaskHistory = $state<LocalTaskItem[]>([]);
	let isLoadingDetail = $state(false);
	let loadingDetailTaskId = $state('');

	async function openTaskDetail(taskId: string, isBackNavigation: boolean = false) {
		submitMessage = '';
		articleSearchQuery = '';
		articlesPage = 1;
		if (!showModal || (selectedTaskDetail && selectedTaskDetail.id !== taskId)) {
			activeModalTab = 'articles';
		}
		userScrolledUp = false;

		if (selectedTaskDetail && !isBackNavigation && selectedTaskDetail.id !== taskId) {
			modalTaskHistory.push(selectedTaskDetail);
		}

		// Instant opening with store data if available
		const existingInStore = ($tasksStore || []).find((t) => t.id === taskId);
		if (existingInStore) {
			selectedTaskDetail = existingInStore;
		}

		showModal = true;
		isLoadingDetail = true;
		loadingDetailTaskId = taskId;

		try {
			const detail = await fetchTaskDetail(taskId);
			if (detail) {
				selectedTaskDetail = detail;
				if (detail.status === 'IN_PROGRESS' || detail.status === 'STALE') {
					startPollingDetail(taskId);
				}
			}
		} finally {
			isLoadingDetail = false;
			loadingDetailTaskId = '';
		}
	}

	function goBackModalHistory() {
		if (modalTaskHistory.length > 0) {
			const prevTask = modalTaskHistory.pop();
			if (prevTask) {
				openTaskDetail(prevTask.id, true);
			}
		}
	}

	function closeModal() {
		showModal = false;
		selectedTaskDetail = null;
		modalTaskHistory = [];
		submitMessage = '';
		articleSearchQuery = '';
		articlesPage = 1;
		isLoadingDetail = false;
		loadingDetailTaskId = '';
		if (pollInterval) clearInterval(pollInterval);
	}

	function startPollingDetail(taskId: string) {
		if (pollInterval) clearInterval(pollInterval);
		const startTime = Date.now();
		pollInterval = setInterval(async () => {
			const updated = await fetchTaskDetail(taskId);
			if (updated) {
				selectedTaskDetail = updated;
				await fetchTasks();
				const activeJobs = updated.result?.active_llm_jobs || {};
				const hasRunningLlmJob = Object.values(activeJobs).some((j: any) => j?.status === 'IN_PROGRESS');
				if (!hasRunningLlmJob && (updated.status === 'COMPLETED' || updated.status === 'SUBMITTED' || updated.status === 'FAILED') && (Date.now() - startTime > 1500)) {
					clearInterval(pollInterval);
				}
			}
		}, 600);
	}

	let showConfirmResetModal = $state(false);
	let confirmTaskId = $state('');
	let confirmTaskTitle = $state('');

	function requestTaskExecution(id: string, resume: boolean = true, event?: Event) {
		if (event) event.stopPropagation();
		const targetTask = ($tasksStore || []).find((t) => t.id === id) || (selectedTaskDetail?.id === id ? selectedTaskDetail : null);
		if (resume || !targetTask || (!targetTask.result && targetTask.progress === 0 && targetTask.status !== 'COMPLETED')) {
			executeTask(id, resume);
		} else {
			confirmTaskId = id;
			confirmTaskTitle = targetTask.title || 'Attività';
			showConfirmResetModal = true;
		}
	}

	async function handleConfirmResetExecution() {
		const taskId = confirmTaskId;
		showConfirmResetModal = false;
		if (taskId) {
			await executeTask(taskId, false);
		}
	}

	async function executeTask(id: string, resume: boolean = true, event?: Event) {
		if (event) event.stopPropagation();
		runningId = id;
		activeFilter = 'all';
		taskSearchQuery = '';
		if (selectedTaskDetail && selectedTaskDetail.id === id) {
			selectedTaskDetail = {
				...selectedTaskDetail,
				status: 'IN_PROGRESS',
				progress: resume ? selectedTaskDetail.progress : 0,
				logs: resume ? selectedTaskDetail.logs : '🚀 Avvio riesecuzione task...\\n',
				result: resume ? selectedTaskDetail.result : null
			};
		}
		try {
			await runTask(id, resume);
			startPollingDetail(id);
		} finally {
			runningId = '';
		}
	}

	async function handleResetTask(id: string, event?: Event) {
		if (event) event.stopPropagation();
		runningId = id;
		try {
			await resetTask(id);
			if (selectedTaskDetail && selectedTaskDetail.id === id) {
				selectedTaskDetail = await fetchTaskDetail(id);
			}
			await fetchTasks();
		} finally {
			runningId = '';
		}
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
			onclick={() => fetchTasks()}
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
			<button onclick={() => (submitMessage = '')} class="p-1 {submitMessageType === 'error' ? 'text-rose-700 hover:text-rose-950 hover:bg-rose-100' : 'text-emerald-700 hover:text-emerald-950 hover:bg-emerald-100'} rounded-lg transition-colors">
				<X class="w-4 h-4" />
			</button>
		</div>
	{/if}

	<TaskFilterBar
		bind:activeFilter
		bind:activeTypeFilter
		bind:taskSearchQuery
		totalCount={$tasksStore.length}
		filteredCount={filteredTasks.length}
		{pendingCount}
		{completedCount}
		{submittedCount}
		{downloadTypeCount}
		{mentionsTypeCount}
		{updatesTypeCount}
	/>

	<!-- Tasks Grid -->
	<div class="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-5">
		{#each filteredTasks as task}
			<TaskCard
				{task}
				{loadingDetailTaskId}
				{runningId}
				{submittingId}
				onopendetail={openTaskDetail}
				onexecute={executeTask}
				oninitsubmit={initiateSubmit}
				onreset={handleResetTask}
			/>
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
				onclick={() => { activeFilter = 'all'; activeTypeFilter = 'all'; taskSearchQuery = ''; }}
				class="inline-flex items-center gap-1.5 px-4 py-2 text-xs text-white font-semibold bg-[#7A2222] hover:bg-[#631B1B] rounded-xl shadow-xs transition-all"
			>
				<RefreshCw class="w-3.5 h-3.5" />
				Mostra Tutte le {$tasksStore.length} Attività
			</button>
		</div>
	{/if}
</div>

<TaskDetailModal
	show={showModal}
	task={selectedTaskDetail}
	bind:activeTab={activeModalTab}
	{modalTaskHistory}
	{isLoadingDetail}
	{submitMessage}
	{runningId}
	{submittingId}
	bind:logsContainer
	{userScrolledUp}
	{modalArticles}
	{paginatedArticles}
	{filteredModalArticles}
	{totalPages}
	bind:articlesPage
	bind:articleSearchQuery
	{repealingArticle}
	{linkedLawsList}
	{linkedLawsAudit}
	{articleVersionsList}
	{normativeChangesList}
	{updatedIncomingLinksList}
	{downloadingLawsMap}
	{verifyingLlmMap}
	ollamaActive={$ollamaStatusStore?.active || false}
	tasksStore={$tasksStore}
	onclose={closeModal}
	ongoback={goBackModalHistory}
	onexecute={executeTask}
	onrequestexecute={requestTaskExecution}
	oninitsubmit={initiateSubmit}
	onopendetail={openTaskDetail}
	onexecutelaw={executeLinkedLawInline}
	{handleArticleBadgeHover}
	{handleArticleBadgeLeave}
	{handleLogsScroll}
	ondoublecheckllm={doubleCheckAbrogationLlm}
	{formatNormativeText}
/>

{#if submitTokenModalTaskId}
	<SubmitTokenModal
		taskId={submitTokenModalTaskId}
		bind:tokenInput={submitTokenInput}
		bind:showToken={showModalToken}
		error={submitModalError}
		{submittingId}
		onconfirm={confirmSubmitWithToken}
		oncancel={() => (submitTokenModalTaskId = '')}
	/>
{/if}

{#if abrogationModal}
	<AbrogationCheckModal
		taskId={abrogationModal.taskId}
		lawId={abrogationModal.lawId}
		targetArticle={abrogationModal.targetArticle}
		articleText={abrogationModal.articleText}
		taskTitle={abrogationModal.taskTitle}
		mode={abrogationModal.mode}
		onclose={async () => {
			abrogationModal = null;
			if (selectedTaskDetail) {
				const fresh = await fetchTaskDetail(selectedTaskDetail.id);
				if (fresh) selectedTaskDetail = fresh;
				await fetchTasks();
			}
		}}
		onverified={async () => {
			if (selectedTaskDetail) {
				const fresh = await fetchTaskDetail(selectedTaskDetail.id);
				if (fresh) selectedTaskDetail = fresh;
				await fetchTasks();
			}
		}}
	/>
{/if}

{#if isHoveringBadge && hoverPreviewData}
	<div
		style="top: {hoverPreviewPos.y}px; left: {Math.min(hoverPreviewPos.x, window.innerWidth - 340)}px;"
		class="fixed z-[100] w-80 p-4 bg-[#1C1917] text-[#FAF6F0] border border-[#7A2222]/80 rounded-2xl shadow-2xl space-y-2 pointer-events-none transition-opacity duration-150 backdrop-blur-md"
	>
		<div class="flex items-center justify-between border-b border-[#78716C]/40 pb-1.5">
			<span class="text-[10px] font-bold font-mono text-emerald-400 uppercase tracking-wider">
				⚡ Anteprima {hoverPreviewData.article_name}
			</span>
			<span class="text-[10px] text-[#A8A29E] font-serif truncate max-w-[140px]">
				{hoverPreviewData.law_title}
			</span>
		</div>
		<div class="space-y-1">
			<span class="text-[11px] font-bold text-amber-200 block font-sans">
				{hoverPreviewData.rubrica}
			</span>
			<p class="text-xs font-serif leading-relaxed text-[#FAF6F0]/90 whitespace-pre-wrap italic">
				{hoverPreviewData.text}
			</p>
		</div>
	</div>
{/if}

<ConfirmModal
	open={showConfirmResetModal}
	title="Conferma Riesecuzione Task"
	message={`Sei sicuro di voler rieseguire l'attività "${confirmTaskTitle}"?`}
	warningNote="Questa operazione cancellerà tutti gli articoli acquisiti ed i log memorizzati in locale per quest'attività e riavvierà il download ex-novo da Normattiva."
	confirmText="Sì, Azzera e Riesegui"
	cancelText="Annulla"
	onconfirm={handleConfirmResetExecution}
	oncancel={() => { showConfirmResetModal = false; }}
/>
