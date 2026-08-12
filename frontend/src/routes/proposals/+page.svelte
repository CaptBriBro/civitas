<script lang="ts">
	import { proposalsStore, fetchProposals } from '$lib/stores/proposalsStore';
	import { serverStatusStore, API_BASE, fetchServerStatus } from '$lib/stores/appState';
	import { onMount } from 'svelte';
	import { page } from '$app/stores';
	import Card from '$lib/components/ui/Card.svelte';
	import Badge from '$lib/components/ui/Badge.svelte';
	import Button from '$lib/components/ui/Button.svelte';
	import {
		PlusCircle,
		Send,
		FileText,
		CheckCircle2,
		Eye,
		X,
		Code,
		RefreshCw,
		User,
		FileCode,
		Copy,
		Check,
		Search,
		ChevronLeft,
		ChevronRight,
		BookOpen
	} from 'lucide-svelte';

	let activeFilter = $state('all'); // 'all' | 'draft' | 'submitted'
	let title = $state('');
	let targetType = $state('LEGAL_RULE');
	let targetId = $state('');
	let reason = $state('');
	let patchJson = $state('{\n  "operation": "MODIFY",\n  "fields": {}\n}');
	let saving = $state(false);
	let submitToken = $state('');
	let submitModalProposalId = $state('');
	let submitMessage = $state('');

	// Inspect Modal State
	let selectedProposal = $state<any>(null);
	let showDetailModal = $state(false);
	let modalTab = $state('human'); // 'human' | 'json'
	let copiedJson = $state(false);

	// Human Tab Articles Pagination & Search
	let modalArticlesSearch = $state('');
	let modalArticlesPage = $state(1);
	let articlesPerPage = $state(15);

	onMount(() => {
		fetchProposals();
		const filterParam = $page.url.searchParams.get('filter');
		if (filterParam === 'submitted') {
			activeFilter = 'submitted';
		}
	});

	let filteredProposals = $derived($proposalsStore.filter((p) => {
		if (activeFilter === 'draft') return p.status !== 'SUBMITTED';
		if (activeFilter === 'submitted') return p.status === 'SUBMITTED';
		return true;
	}));

	let draftCount = $derived($proposalsStore.filter((p) => p.status !== 'SUBMITTED').length);
	let submittedCount = $derived($proposalsStore.filter((p) => p.status === 'SUBMITTED').length);

	// Deep article extractor helper
	function extractArticlesDeep(obj: any): any[] {
		if (!obj) return [];
		if (typeof obj === 'string') {
			try {
				return extractArticlesDeep(JSON.parse(obj));
			} catch (e) {
				return [];
			}
		}
		if (Array.isArray(obj)) {
			if (obj.length > 0 && (obj[0].article || obj[0].rubrica)) {
				return obj;
			}
			for (const item of obj) {
				const res = extractArticlesDeep(item);
				if (res.length > 0) return res;
			}
		}
		if (typeof obj === 'object') {
			if (Array.isArray(obj.articles)) return obj.articles;
			if (obj.content) {
				const res = extractArticlesDeep(obj.content);
				if (res.length > 0) return res;
			}
			if (obj.value) {
				const res = extractArticlesDeep(obj.value);
				if (res.length > 0) return res;
			}
		}
		return [];
	}

	// Parse patch_json safely
	let parsedPatchData = $derived((() => {
		if (!selectedProposal || !selectedProposal.patch_json) return null;
		try {
			if (typeof selectedProposal.patch_json === 'object') {
				return selectedProposal.patch_json;
			}
			return JSON.parse(selectedProposal.patch_json);
		} catch (e) {
			return { raw: selectedProposal.patch_json };
		}
	})());

	let prettyJsonString = $derived((() => {
		if (!parsedPatchData) return selectedProposal?.patch_json || '';
		return JSON.stringify(parsedPatchData, null, 2);
	})());

	let extractedArticlesList = $derived(extractArticlesDeep(parsedPatchData));

	let filteredExtractedArticles = $derived(extractedArticlesList.filter((art: any) => {
		if (!modalArticlesSearch) return true;
		const q = modalArticlesSearch.toLowerCase();
		return (
			(art.article && art.article.toLowerCase().includes(q)) ||
			(art.rubrica && art.rubrica.toLowerCase().includes(q)) ||
			(art.text && art.text.toLowerCase().includes(q))
		);
	}));

	let totalArticlesPages = $derived(Math.ceil(filteredExtractedArticles.length / articlesPerPage) || 1);
	let paginatedExtractedArticles = $derived(filteredExtractedArticles.slice(
		(modalArticlesPage - 1) * articlesPerPage,
		modalArticlesPage * articlesPerPage
	));

	async function saveProposal() {
		if (!title.trim() || !reason.trim()) return;
		saving = true;
		try {
			const res = await fetch(`${API_BASE}/proposals`, {
				method: 'POST',
				headers: { 'Content-Type': 'application/json' },
				body: JSON.stringify({
					title,
					target_type: targetType,
					target_id: targetId || null,
					reason,
					patch_json: patchJson
				})
			});
			if (res.ok) {
				title = '';
				targetId = '';
				reason = '';
				await fetchProposals();
			}
		} catch (e) {
			console.error('Error saving proposal:', e);
		} finally {
			saving = false;
		}
	}

	function openSubmitModal(id: string) {
		submitModalProposalId = id;
		submitMessage = '';
	}

	function viewProposalDetail(prop: any) {
		selectedProposal = prop;
		modalTab = 'human';
		copiedJson = false;
		modalArticlesSearch = '';
		modalArticlesPage = 1;
		showDetailModal = true;
	}

	function copyJsonToClipboard() {
		if (prettyJsonString) {
			navigator.clipboard.writeText(prettyJsonString);
			copiedJson = true;
			setTimeout(() => (copiedJson = false), 2000);
		}
	}

	async function submitProposalToServer() {
		if (!submitModalProposalId) return;
		submitMessage = 'Invio in corso...';
		try {
			const res = await fetch(`${API_BASE}/proposals/${submitModalProposalId}/submit`, {
				method: 'POST',
				headers: { 'Content-Type': 'application/json' },
				body: JSON.stringify(submitToken ? { token: submitToken } : {})
			});
			const data = await res.json();
			if (res.ok) {
				submitMessage = 'Proposta inviata con successo al server Civitas!';
				await fetchProposals();
				await fetchServerStatus();
				setTimeout(() => (submitModalProposalId = ''), 1500);
			} else {
				submitMessage = `Errore: ${data.detail || 'Impossibile inviare'}`;
			}
		} catch (e) {
			submitMessage = `Errore: ${String(e)}`;
		}
	}
</script>

<div class="space-y-6 max-w-6xl mx-auto">
	<div class="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
		<div>
			<h1 class="text-2xl font-bold font-display text-[#7A2222]">Bozzario & Le Mie Sottomissioni</h1>
			<p class="text-xs text-[#78716C] mt-1">
				Visualizza tutte le proposte ed i contributi normativi sottomessi a Civitas Server o memorizzati in bozza locale.
			</p>
		</div>

		<button
			onclick={() => fetchProposals()}
			class="inline-flex items-center gap-1.5 px-3 py-1.5 text-xs text-[#57534E] hover:text-[#7A2222] bg-[#FAF6F0] hover:bg-[#F5EBE6] rounded-xl border border-[#E7DFD5] transition-all self-start sm:self-auto font-medium"
		>
			<RefreshCw class="w-3.5 h-3.5" />
			Ricarica Proposte
		</button>
	</div>

	<!-- Status Filter Tabs -->
	<div class="flex items-center gap-2 border-b border-[#E7DFD5] pb-3 overflow-x-auto">
		<span class="text-xs font-semibold text-[#1C1917] mr-1">Filtro:</span>
		<button
			onclick={() => (activeFilter = 'all')}
			class="px-3 py-1.5 rounded-xl text-xs font-semibold transition-all whitespace-nowrap {activeFilter === 'all' ? 'bg-[#7A2222] text-white shadow-xs' : 'bg-[#FAF6F0] text-[#57534E] hover:bg-[#F5EBE6] border border-[#E7DFD5]'}"
		>
			Tutte le Proposte ({$proposalsStore.length})
		</button>

		<button
			onclick={() => (activeFilter = 'submitted')}
			class="px-3 py-1.5 rounded-xl text-xs font-semibold transition-all whitespace-nowrap {activeFilter === 'submitted' ? 'bg-emerald-700 text-white shadow-xs' : 'bg-emerald-50 text-emerald-900 hover:bg-emerald-100 border border-emerald-300'}"
		>
			Sottomesse al Server ({submittedCount})
		</button>

		<button
			onclick={() => (activeFilter = 'draft')}
			class="px-3 py-1.5 rounded-xl text-xs font-semibold transition-all whitespace-nowrap {activeFilter === 'draft' ? 'bg-amber-700 text-white shadow-xs' : 'bg-amber-50 text-amber-900 hover:bg-amber-100 border border-amber-300'}"
		>
			Bozze Locali ({draftCount})
		</button>
	</div>

	<div class="grid grid-cols-1 lg:grid-cols-3 gap-6">
		
		<!-- Create Proposal Form -->
		<Card title="Nuova Proposta di Modifica" subtitle="Crea bozza locale">
			<form onsubmit={saveProposal} class="space-y-3 mt-2">
				<div>
					<label for="prop-title" class="text-xs text-[#1C1917] font-semibold block mb-1">Titolo Proposta:</label>
					<input
						id="prop-title"
						type="text"
						bind:value={title}
						required
						placeholder="es. Riforma Art. 1218 c.c."
						class="w-full bg-[#FAF6F0] border border-[#E7DFD5] rounded-xl px-3 py-2 text-xs text-[#1C1917] focus:outline-none focus:border-[#7A2222]"
					/>
				</div>

				<div>
					<label for="prop-type" class="text-xs text-[#1C1917] font-semibold block mb-1">Tipo Oggetto:</label>
					<select
						id="prop-type"
						bind:value={targetType}
						class="w-full bg-[#FAF6F0] border border-[#E7DFD5] rounded-xl px-3 py-2 text-xs text-[#1C1917] focus:outline-none focus:border-[#7A2222]"
					>
						<option value="LEGAL_RULE">Regola Giuridica (LEGAL_RULE)</option>
						<option value="FACT_PATTERN">Fattispecie (FACT_PATTERN)</option>
						<option value="PROVISION">Disposizione (PROVISION)</option>
						<option value="CONSTITUTIONAL_SOURCE">Fonte Costituzionale</option>
					</select>
				</div>

				<div>
					<label for="prop-reason" class="text-xs text-[#1C1917] font-semibold block mb-1">Motivazione:</label>
					<textarea
						id="prop-reason"
						bind:value={reason}
						required
						rows="2"
						placeholder="Spiega la ragione della proposta..."
						class="w-full bg-[#FAF6F0] border border-[#E7DFD5] rounded-xl p-2.5 text-xs text-[#1C1917] focus:outline-none focus:border-[#7A2222]"
					></textarea>
				</div>

				<div>
					<label for="prop-patch" class="text-xs text-[#1C1917] font-semibold block mb-1">Patch JSON:</label>
					<textarea
						id="prop-patch"
						bind:value={patchJson}
						rows="4"
						class="w-full bg-[#FAF6F0] border border-[#E7DFD5] rounded-xl p-2.5 text-xs text-[#7A2222] font-mono focus:outline-none focus:border-[#7A2222]"
					></textarea>
				</div>

				<Button type="submit" variant="primary" size="md" disabled={saving}>
					<PlusCircle class="w-3.5 h-3.5" />
					{saving ? 'Salvataggio...' : 'Salva Bozza in Locale'}
				</Button>
			</form>
		</Card>

		<!-- Local & Submitted Proposals List -->
		<div class="lg:col-span-2 space-y-4">
			<Card title="Proposte e Sottomissioni ({filteredProposals.length})">
				<div class="space-y-3.5 mt-2">
					{#each filteredProposals as prop}
						<div class="p-4 rounded-2xl bg-[#FAF6F0] border border-[#E7DFD5] hover:border-[#7A2222]/40 transition-all space-y-2.5">
							<div class="flex items-start justify-between gap-3">
								<div>
									<h4 class="text-sm font-bold font-display text-[#7A2222] leading-snug">{prop.title}</h4>
									<span class="text-[11px] font-mono text-[#78716C] block mt-0.5">ID Locale: {prop.id}</span>
								</div>
								{#if prop.status === 'SUBMITTED'}
									<Badge variant="green">SOTTOMESSO (ID: {prop.server_proposal_id})</Badge>
								{:else}
									<Badge variant="amber">BOZZA LOCALE</Badge>
								{/if}
							</div>
							
							<p class="text-xs text-[#57534E] font-serif italic leading-relaxed">{prop.reason}</p>
							
							<div class="flex items-center justify-between pt-2.5 border-t border-[#E7DFD5] text-xs">
								<span class="text-[#78716C] font-mono text-[11px]">Target: {prop.target_type} ({prop.target_id || 'Generico'})</span>
								
								<div class="flex items-center gap-2">
									<Button variant="outline" size="sm" onclick={() => viewProposalDetail(prop)}>
										<Eye class="w-3 h-3" /> Ispeziona Proposta
									</Button>

									{#if prop.status !== 'SUBMITTED'}
										<Button variant="primary" size="sm" onclick={() => openSubmitModal(prop.id)}>
											<Send class="w-3 h-3" /> Sottometti a Civitas
										</Button>
									{/if}
								</div>
							</div>
						</div>
					{/each}

					{#if filteredProposals.length === 0}
						<div class="p-6 text-center bg-[#FAF6F0] rounded-xl border border-[#E7DFD5] text-xs text-[#78716C] italic">
							Nessuna proposta presente per il filtro selezionato.
						</div>
					{/if}
				</div>
			</Card>
		</div>

	</div>
</div>

<!-- Submit Confirmation Modal -->
{#if submitModalProposalId}
	<div class="fixed inset-0 bg-[#1C1917]/50 backdrop-blur-xs z-50 flex items-center justify-center p-4">
		<div class="bg-white max-w-md w-full rounded-2xl p-6 border border-[#E7DFD5] shadow-2xl space-y-4">
			<h3 class="text-lg font-bold font-display text-[#7A2222]">Conferma Invio Proposta</h3>
			<p class="text-xs text-[#57534E]">
				Stai per inviare la proposta al server Civitas <strong>{$serverStatusStore.server_url}</strong>.
			</p>

			{#if !$serverStatusStore.has_token}
				<div>
					<label for="submit-token" class="text-xs text-[#1C1917] font-semibold block mb-1">Token Utente Civitas:</label>
					<input
						id="submit-token"
						type="password"
						bind:value={submitToken}
						placeholder="Inserisci il tuo token utente..."
						class="w-full bg-[#FAF6F0] border border-[#E7DFD5] rounded-xl px-3 py-2 text-xs text-[#1C1917] focus:outline-none focus:border-[#7A2222] font-mono"
					/>
				</div>
			{/if}

			{#if submitMessage}
				<p class="text-xs font-mono text-[#7A2222] bg-[#FAF6F0] p-2.5 rounded-xl border border-[#E7DFD5]">{submitMessage}</p>
			{/if}

			<div class="flex items-center justify-end gap-3 pt-2">
				<Button variant="outline" size="sm" onclick={() => (submitModalProposalId = '')}>Annulla</Button>
				<Button variant="primary" size="sm" onclick={submitProposalToServer}>Conferma ed Invia</Button>
			</div>
		</div>
	</div>
{/if}

<!-- Inspect Proposal Payload Modal (With Tabs: Human View & JSON View) -->
{#if showDetailModal && selectedProposal}
	<div class="fixed inset-0 bg-[#1C1917]/50 backdrop-blur-xs z-50 flex items-center justify-center p-4 animate-in fade-in">
		<div class="bg-white max-w-4xl w-full rounded-2xl border border-[#E7DFD5] shadow-2xl max-h-[92vh] flex flex-col overflow-hidden">
			
			<!-- Modal Header -->
			<div class="p-5 border-b border-[#E7DFD5] bg-[#FAF6F0] flex items-start justify-between gap-4">
				<div>
					<div class="flex items-center gap-2.5 mb-1">
						<h3 class="text-lg font-bold font-display text-[#7A2222]">{selectedProposal.title}</h3>
						{#if selectedProposal.status === 'SUBMITTED'}
							<Badge variant="green">SOTTOMESSO AL SERVER</Badge>
						{:else}
							<Badge variant="amber">BOZZA LOCALE</Badge>
						{/if}
					</div>
					<span class="text-xs font-mono text-[#78716C]">ID Locale: {selectedProposal.id}</span>
				</div>

				<button onclick={() => (showDetailModal = false)} class="p-1.5 rounded-xl text-[#78716C] hover:bg-[#E7DFD5]/50 transition-all">
					<X class="w-5 h-5" />
				</button>
			</div>

			<!-- Tab Navigation Controls -->
			<div class="flex items-center gap-3 px-6 pt-4 border-b border-[#E7DFD5] bg-white">
				<button
					onclick={() => (modalTab = 'human')}
					class="flex items-center gap-2 pb-2.5 text-xs font-bold transition-all border-b-2 {modalTab === 'human' ? 'border-[#7A2222] text-[#7A2222]' : 'border-transparent text-[#78716C] hover:text-[#1C1917]'}"
				>
					<User class="w-3.5 h-3.5" />
					Vista Umana & Struttura
				</button>

				<button
					onclick={() => (modalTab = 'json')}
					class="flex items-center gap-2 pb-2.5 text-xs font-bold transition-all border-b-2 {modalTab === 'json' ? 'border-[#7A2222] text-[#7A2222]' : 'border-transparent text-[#78716C] hover:text-[#1C1917]'}"
				>
					<FileCode class="w-3.5 h-3.5" />
					Payload JSON Sottomesso
				</button>
			</div>

			<!-- Modal Content Body -->
			<div class="p-6 space-y-5 overflow-y-auto flex-1 text-xs">

				{#if modalTab === 'human'}
					<!-- TAB 1: HUMAN STRUCTURED VIEW -->
					
					<!-- Metadata Card -->
					<div class="grid grid-cols-1 sm:grid-cols-3 gap-3 bg-[#FAF6F0] p-4 rounded-xl border border-[#E7DFD5]">
						<div>
							<strong class="text-[#7A2222] block font-semibold mb-0.5">Stato Proposta:</strong>
							<span class="font-mono text-xs">{selectedProposal.status}</span>
						</div>
						<div>
							<strong class="text-[#7A2222] block font-semibold mb-0.5">Server ID Civitas:</strong>
							<span class="font-mono text-xs font-bold text-emerald-800">{selectedProposal.server_proposal_id || 'Non ancora sottomesso'}</span>
						</div>
						<div>
							<strong class="text-[#7A2222] block font-semibold mb-0.5">Tipo Target:</strong>
							<span class="font-mono text-xs">{selectedProposal.target_type} ({selectedProposal.target_id || 'Generico'})</span>
						</div>
					</div>

					<!-- Motivazione Giuridica -->
					<div>
						<strong class="text-[#7A2222] block font-semibold mb-1.5">Motivazione Giuridica & Descrizione:</strong>
						<p class="text-[#57534E] font-serif italic bg-[#FAF6F0] p-4 rounded-xl border border-[#E7DFD5] leading-relaxed">
							{selectedProposal.reason}
						</p>
					</div>

					<!-- Extracted Articles List (If available) -->
					<div>
						<div class="flex flex-col sm:flex-row sm:items-center justify-between gap-3 mb-3">
							<h4 class="text-xs font-bold text-[#7A2222] font-display flex items-center gap-1.5">
								<BookOpen class="w-3.5 h-3.5" /> Articoli Normativi Inclusi nella Proposta
							</h4>
							{#if extractedArticlesList.length > 0}
								<span class="text-xs font-mono font-bold text-[#7A2222] bg-[#FAF6F0] px-2.5 py-1 rounded-xl border border-[#E7DFD5]">
									{extractedArticlesList.length} articoli complessivi
								</span>
							{/if}
						</div>

						{#if extractedArticlesList.length > 0}
							<!-- Search & Complete Pagination Controls -->
							<div class="flex flex-col sm:flex-row items-center justify-between gap-3 mb-3 bg-[#FAF6F0] p-3 rounded-xl border border-[#E7DFD5]">
								<div class="relative w-full sm:w-64">
									<Search class="w-3.5 h-3.5 text-[#78716C] absolute left-3 top-1/2 -translate-y-1/2" />
									<input
										type="text"
										placeholder="Filtra articolo (es. Art. 143)..."
										bind:value={modalArticlesSearch}
										oninput={() => (modalArticlesPage = 1)}
										class="w-full pl-8 pr-3 py-1.5 text-xs bg-white rounded-lg border border-[#E7DFD5] focus:outline-none focus:border-[#7A2222]"
									/>
								</div>

								<div class="flex items-center gap-3 text-xs text-[#57534E] w-full sm:w-auto justify-between sm:justify-end">
									<div class="flex items-center gap-1">
										<span class="text-[11px] text-[#78716C]">Per pagina:</span>
										<select
											bind:value={articlesPerPage}
											onchange={() => (modalArticlesPage = 1)}
											class="bg-white border border-[#E7DFD5] rounded-lg px-2 py-1 text-xs text-[#1C1917] focus:outline-none"
										>
											<option value={15}>15</option>
											<option value={30}>30</option>
											<option value={50}>50</option>
											<option value={100}>100</option>
										</select>
									</div>

									<span class="font-medium">
										Pagina {modalArticlesPage} di {totalArticlesPages} ({filteredExtractedArticles.length} articoli)
									</span>

									<div class="flex items-center gap-1">
										<button
											onclick={() => (modalArticlesPage = Math.max(1, modalArticlesPage - 1))}
											disabled={modalArticlesPage === 1}
											class="p-1.5 rounded-lg border border-[#E7DFD5] hover:bg-white disabled:opacity-40 transition-colors"
											title="Pagina precedente"
										>
											<ChevronLeft class="w-3.5 h-3.5" />
										</button>

										<button
											onclick={() => (modalArticlesPage = Math.min(totalArticlesPages, modalArticlesPage + 1))}
											disabled={modalArticlesPage === totalArticlesPages}
											class="p-1.5 rounded-lg border border-[#E7DFD5] hover:bg-white disabled:opacity-40 transition-colors"
											title="Pagina successiva"
										>
											<ChevronRight class="w-3.5 h-3.5" />
										</button>
									</div>
								</div>
							</div>

							<div class="space-y-3">
								{#each paginatedExtractedArticles as art}
									{@const isAbrogated = art.status === 'REPEALED' || art.status === 'ABROGATO' || (art.rubrica && art.rubrica.includes('ABROGATO')) || (art.text && art.text.includes('ABROGATO'))}
									{@const artVersions = (parsedPatchData?.article_versions || []).filter((v: any) => v.article_id === art.id)}
									<div class="p-3.5 rounded-xl border transition-all {isAbrogated ? 'bg-red-50/50 border-red-200' : 'bg-[#FAF6F0] border-[#E7DFD5]'}">
										<div class="flex items-center justify-between mb-1.5 gap-2">
											<div class="flex items-center gap-2">
												<span class="font-mono text-xs font-bold text-[#7A2222]">{art.article || 'Articolo'}</span>
												{#if isAbrogated}
													<span class="px-1.5 py-0.5 text-[10px] font-bold bg-rose-200 text-rose-900 rounded-md uppercase tracking-wide">Abrogato</span>
												{:else}
													<span class="px-1.5 py-0.5 text-[10px] font-bold bg-emerald-200 text-emerald-900 rounded-md uppercase tracking-wide">Vigente</span>
												{/if}
												{#if artVersions.length > 0}
													<span class="px-1.5 py-0.5 text-[10px] font-semibold bg-indigo-100 text-indigo-800 rounded-md">{artVersions.length} {artVersions.length === 1 ? 'versione' : 'versioni'}</span>
												{/if}
											</div>
											<span class="text-[11px] font-serif font-semibold text-[#1C1917]">{art.rubrica || ''}</span>
										</div>
										<p class="text-xs text-[#57534E] leading-relaxed font-serif whitespace-pre-line {isAbrogated ? 'line-through opacity-60' : ''}">{art.text || ''}</p>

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
															<p class="text-[11px] text-[#57534E] leading-relaxed font-serif {ver.status === 'REPEALED' ? 'italic opacity-70' : ''}">{ver.text}</p>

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
										{:else if artVersions.length === 1}
											<div class="mt-2 text-[10px] text-[#78716C]">
												📅 Validità: {artVersions[0].valid_from}{artVersions[0].valid_to ? ` → ${artVersions[0].valid_to}` : ' → oggi'}
											</div>
										{/if}
									</div>
								{/each}
							</div>

							<!-- Pagination Footer Bar for long lists -->
							{#if totalArticlesPages > 1}
								<div class="flex items-center justify-between pt-3 border-t border-[#E7DFD5] text-xs text-[#57534E]">
									<span class="text-[11px] text-[#78716C]">
										Mostrando {(modalArticlesPage - 1) * articlesPerPage + 1} - {Math.min(modalArticlesPage * articlesPerPage, filteredExtractedArticles.length)} di {filteredExtractedArticles.length} articoli
									</span>

									<div class="flex items-center gap-1.5">
										<button
											onclick={() => (modalArticlesPage = Math.max(1, modalArticlesPage - 1))}
											disabled={modalArticlesPage === 1}
											class="px-2.5 py-1 rounded-lg border border-[#E7DFD5] bg-[#FAF6F0] hover:bg-white disabled:opacity-40 text-xs"
										>
											« Precedente
										</button>

										<span class="px-2 font-mono font-bold text-[#7A2222]">{modalArticlesPage} / {totalArticlesPages}</span>

										<button
											onclick={() => (modalArticlesPage = Math.min(totalArticlesPages, modalArticlesPage + 1))}
											disabled={modalArticlesPage === totalArticlesPages}
											class="px-2.5 py-1 rounded-lg border border-[#E7DFD5] bg-[#FAF6F0] hover:bg-white disabled:opacity-40 text-xs"
										>
											Successiva »
										</button>
									</div>
								</div>
							{/if}
						{:else}
							<div class="p-4 bg-[#FAF6F0] rounded-xl border border-[#E7DFD5] text-xs text-[#57534E]">
								<span class="italic text-[#78716C]">Contenuto personalizzato della proposta sottomessa. Passa alla tab <strong>Payload JSON</strong> per il codice completo.</span>
							</div>
						{/if}
					</div>

				{:else}
					<!-- TAB 2: CLEAN ORDERED JSON VIEW -->
					<div>
						<div class="flex items-center justify-between mb-2">
							<span class="text-xs font-bold text-[#7A2222] font-display flex items-center gap-1.5">
								<Code class="w-3.5 h-3.5" /> Struttura Payload JSON Sottomesso (RFC 6902 / Civitas Spec)
							</span>

							<button
								onclick={copyJsonToClipboard}
								class="inline-flex items-center gap-1.5 px-3 py-1 text-xs bg-[#FAF6F0] hover:bg-[#F5EBE6] text-[#57534E] hover:text-[#7A2222] rounded-xl border border-[#E7DFD5] transition-all font-mono font-medium"
							>
								{#if copiedJson}
									<Check class="w-3.5 h-3.5 text-emerald-600" />
									<span class="text-emerald-700">Copiato!</span>
								{:else}
									<Copy class="w-3.5 h-3.5" />
									<span>Copia JSON</span>
								{/if}
							</button>
						</div>

						<pre class="bg-[#1C1917] text-emerald-400 p-4 rounded-xl font-mono text-[11px] leading-relaxed overflow-x-auto max-h-[50vh] border border-stone-800 shadow-inner">{prettyJsonString}</pre>
					</div>
				{/if}

			</div>

			<!-- Modal Footer -->
			<div class="p-4 border-t border-[#E7DFD5] bg-[#FAF6F0] flex items-center justify-between">
				<Button variant="outline" size="sm" onclick={() => (showDetailModal = false)}>Chiudi</Button>

				{#if selectedProposal.status !== 'SUBMITTED'}
					<Button variant="primary" size="sm" onclick={() => { showDetailModal = false; openSubmitModal(selectedProposal.id); }}>
						<Send class="w-3.5 h-3.5" /> Sottometti al Server Civitas
					</Button>
				{/if}
			</div>
		</div>
	</div>
{/if}
