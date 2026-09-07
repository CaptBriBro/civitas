<script lang="ts">
	import {
		proposalsStore,
		fetchProposals,
		remoteProposalsStore,
		fetchRemoteProposals,
		compareProposals,
		type ProposalComparisonResult
	} from '$lib/stores/proposalsStore';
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
		BookOpen,
		GitCompare,
		Users,
		AlertTriangle,
		Sparkles,
		Layers
	} from 'lucide-svelte';

	let activeFilter = $state('all'); // 'all' | 'draft' | 'submitted' | 'consensus'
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
	let modalTab = $state('human'); // 'human' | 'json' | 'compare'
	let copiedJson = $state(false);

	// Multi-User Comparison State
	let compareTargetProposalId = $state('');
	let comparisonResult = $state<ProposalComparisonResult | null>(null);
	let comparisonLoading = $state(false);

	// Human Tab Articles Pagination & Search
	let modalArticlesSearch = $state('');
	let modalArticlesPage = $state(1);
	let articlesPerPage = $state(15);

	onMount(() => {
		fetchProposals();
		fetchRemoteProposals();
		const filterParam = $page.url.searchParams.get('filter');
		if (filterParam === 'submitted') {
			activeFilter = 'submitted';
		}
	});

	let filteredProposals = $derived($proposalsStore.filter((p) => {
		if (activeFilter === 'draft') return p.status !== 'SUBMITTED' && p.status !== 'APPROVED' && p.status !== 'SUPERSEDED';
		if (activeFilter === 'submitted') return p.status === 'SUBMITTED' || p.status === 'APPROVED' || p.status === 'SUPERSEDED';
		if (activeFilter === 'consensus') return (p.supporters || 1) > 1;
		return true;
	}));

	let draftCount = $derived($proposalsStore.filter((p) => p.status !== 'SUBMITTED' && p.status !== 'APPROVED' && p.status !== 'SUPERSEDED').length);
	let submittedCount = $derived($proposalsStore.filter((p) => p.status === 'SUBMITTED' || p.status === 'APPROVED' || p.status === 'SUPERSEDED').length);
	let consensusCount = $derived($proposalsStore.filter((p) => (p.supporters || 1) > 1).length);

	// Helpers for JSON parsing & relation extraction
	function safeParseJson(val: any): any {
		if (!val) return null;
		if (typeof val === 'object') return val;
		try {
			return JSON.parse(val);
		} catch (e) {
			return null;
		}
	}

	function extractRelationsFromPatch(obj: any): any[] {
		if (!obj) return [];
		const parsed = safeParseJson(obj) || obj;
		const rels: any[] = [];

		function traverse(node: any) {
			if (!node) return;
			if (Array.isArray(node)) {
				for (const item of node) {
					if (item && typeof item === 'object') {
						if (item.path && (item.path === '/relations' || item.path === '/normative_relations') && Array.isArray(item.value)) {
							rels.push(...item.value);
						} else if (item.source_article || item.target_article || item.source_act || item.target_act || item.link_status) {
							rels.push(item);
						} else {
							traverse(item);
						}
					}
				}
			} else if (typeof node === 'object') {
				for (const key of ['relations', 'normative_relations', 'linked_laws']) {
					if (Array.isArray(node[key])) {
						rels.push(...node[key]);
					}
				}
				for (const k of Object.keys(node)) {
					if (k !== 'relations' && k !== 'normative_relations' && k !== 'linked_laws') {
						traverse(node[k]);
					}
				}
			}
		}

		traverse(parsed);
		return rels;
	}

	function getBrokenLinks(prop: any): any[] {
		const rels = extractRelationsFromPatch(prop?.patch_json || prop?.canonical_patch);
		return rels.filter((r: any) => r.is_broken || r.link_status === 'BROKEN_LINK' || r.broken_reason);
	}

	function getHealedLinks(prop: any): any[] {
		const rels = extractRelationsFromPatch(prop?.patch_json || prop?.canonical_patch);
		return rels.filter((r: any) => r.link_status === 'RESOLVED_LINK' || r.healed === true);
	}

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

		// Default comparison target to another proposal with matching target_id or first other proposal
		const others = $proposalsStore.filter((p) => p.id !== prop.id);
		const sameTarget = others.find((p) => p.target_id && p.target_id === prop.target_id);
		if (sameTarget) {
			compareTargetProposalId = sameTarget.id;
		} else if (others.length > 0) {
			compareTargetProposalId = others[0].id;
		} else {
			compareTargetProposalId = '';
		}
		comparisonResult = null;
	}

	function openCompareModal(prop: any) {
		viewProposalDetail(prop);
		modalTab = 'compare';
		executeCompare();
	}

	async function executeCompare() {
		if (!selectedProposal || !compareTargetProposalId) return;
		comparisonLoading = true;
		try {
			comparisonResult = await compareProposals(selectedProposal.id, compareTargetProposalId);
		} catch (e) {
			console.error('Comparison error:', e);
		} finally {
			comparisonLoading = false;
		}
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
				await fetchRemoteProposals();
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
				Visualizza tutte le proposte ed i contributi normativi sottomessi a Civitas Server o memorizzati in bozza locale, con supporto al consenso multi-utente e auto-healing dei broken links.
			</p>
		</div>

		<button
			onclick={() => { fetchProposals(); fetchRemoteProposals(); }}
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

		{#if consensusCount > 0}
			<button
				onclick={() => (activeFilter = 'consensus')}
				class="px-3 py-1.5 rounded-xl text-xs font-semibold transition-all whitespace-nowrap {activeFilter === 'consensus' ? 'bg-indigo-700 text-white shadow-xs' : 'bg-indigo-50 text-indigo-900 hover:bg-indigo-100 border border-indigo-300'}"
			>
				👥 Consenso Multi-Utente ({consensusCount})
			</button>
		{/if}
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
						{@const brokenList = getBrokenLinks(prop)}
						{@const healedList = getHealedLinks(prop)}
						<div class="p-4 rounded-2xl bg-[#FAF6F0] border border-[#E7DFD5] hover:border-[#7A2222]/40 transition-all space-y-2.5">
							<div class="flex items-start justify-between gap-3">
								<div>
									<h4 class="text-sm font-bold font-display text-[#7A2222] leading-snug">{prop.title}</h4>
									<span class="text-[11px] font-mono text-[#78716C] block mt-0.5">ID: {prop.id}</span>
								</div>

								<!-- Multi-State & Consensus Badges -->
								<div class="flex items-center gap-1.5 flex-wrap justify-end">
									{#if prop.status === 'APPROVED'}
										<span class="px-2 py-0.5 text-[10px] font-bold bg-emerald-100 text-emerald-800 border border-emerald-300 rounded-md">✓ APPROVATO</span>
									{:else if prop.status === 'SUPERSEDED'}
										<span class="px-2 py-0.5 text-[10px] font-bold bg-stone-200 text-stone-700 border border-stone-300 rounded-md">⚡ SUPERATO</span>
									{:else if prop.status === 'REJECTED'}
										<span class="px-2 py-0.5 text-[10px] font-bold bg-rose-100 text-rose-800 border border-rose-300 rounded-md">✕ RESPINTO</span>
									{:else if prop.status === 'SUBMITTED'}
										<span class="px-2 py-0.5 text-[10px] font-bold bg-blue-100 text-blue-800 border border-blue-300 rounded-md">⏳ SOTTOMESSO</span>
									{:else}
										<span class="px-2 py-0.5 text-[10px] font-bold bg-amber-100 text-amber-800 border border-amber-300 rounded-md">📝 BOZZA LOCALE</span>
									{/if}

									<!-- Supporters / Consensus Indicator -->
									{#if (prop.supporters || 1) > 1}
										<span class="px-2 py-0.5 text-[10px] font-bold bg-indigo-100 text-indigo-800 border border-indigo-300 rounded-md flex items-center gap-1">
											<Users class="w-3 h-3" /> {prop.supporters} Sostenitori
										</span>
									{:else if prop.status === 'SUBMITTED' || prop.status === 'APPROVED'}
										<span class="px-2 py-0.5 text-[10px] font-medium bg-stone-100 text-stone-600 border border-stone-200 rounded-md flex items-center gap-1">
											<User class="w-3 h-3" /> 1 Sostenitore
										</span>
									{/if}

									<!-- Broken Links Badge -->
									{#if brokenList.length > 0}
										<span class="px-2 py-0.5 text-[10px] font-bold bg-amber-100 text-amber-800 border border-amber-300 rounded-md flex items-center gap-1" title="{brokenList.length} collegamenti a leggi esterne non risolti">
											<AlertTriangle class="w-3 h-3 text-amber-600" /> {brokenList.length} Broken Link
										</span>
									{/if}

									<!-- Auto-Healing Badge -->
									{#if healedList.length > 0}
										<span class="px-2 py-0.5 text-[10px] font-bold bg-teal-100 text-teal-800 border border-teal-300 rounded-md flex items-center gap-1" title="{healedList.length} collegamenti sanati all'importazione">
											<Sparkles class="w-3 h-3 text-teal-600" /> {healedList.length} Sanati
										</span>
									{/if}
								</div>
							</div>
							
							<p class="text-xs text-[#57534E] font-serif italic leading-relaxed">{prop.reason}</p>
							
							<div class="flex items-center justify-between pt-2.5 border-t border-[#E7DFD5] text-xs">
								<span class="text-[#78716C] font-mono text-[11px]">Target: {prop.target_type} ({prop.target_id || 'Generico'})</span>
								
								<div class="flex items-center gap-2">
									<!-- Quick Compare Trigger -->
									{#if $proposalsStore.length > 1}
										<Button variant="outline" size="sm" onclick={() => openCompareModal(prop)}>
											<GitCompare class="w-3 h-3" /> Confronta
										</Button>
									{/if}

									<Button variant="outline" size="sm" onclick={() => viewProposalDetail(prop)}>
										<Eye class="w-3 h-3" /> Dettagli
									</Button>

									{#if prop.status !== 'SUBMITTED' && prop.status !== 'APPROVED' && prop.status !== 'SUPERSEDED'}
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

<!-- Inspect Proposal Payload Modal (With Tabs: Human View, JSON View & Multi-User Compare) -->
{#if showDetailModal && selectedProposal}
	<div class="fixed inset-0 bg-[#1C1917]/50 backdrop-blur-xs z-50 flex items-center justify-center p-4 animate-in fade-in">
		<div class="bg-white max-w-4xl w-full rounded-2xl border border-[#E7DFD5] shadow-2xl max-h-[92vh] flex flex-col overflow-hidden">
			
			<!-- Modal Header -->
			<div class="p-5 border-b border-[#E7DFD5] bg-[#FAF6F0] flex items-start justify-between gap-4">
				<div>
					<div class="flex items-center gap-2.5 mb-1">
						<h3 class="text-lg font-bold font-display text-[#7A2222]">{selectedProposal.title}</h3>
						{#if selectedProposal.status === 'APPROVED'}
							<Badge variant="green">APPROVATO</Badge>
						{:else if selectedProposal.status === 'SUPERSEDED'}
							<span class="px-2 py-0.5 text-[10px] font-bold bg-stone-200 text-stone-700 border border-stone-300 rounded-md">SUPERATO</span>
						{:else if selectedProposal.status === 'SUBMITTED'}
							<Badge variant="green">SOTTOMESSO AL SERVER</Badge>
						{:else}
							<Badge variant="amber">BOZZA LOCALE</Badge>
						{/if}

						{#if (selectedProposal.supporters || 1) > 1}
							<span class="px-2 py-0.5 text-[10px] font-bold bg-indigo-100 text-indigo-800 border border-indigo-300 rounded-md flex items-center gap-1">
								<Users class="w-3 h-3" /> {selectedProposal.supporters} Sostenitori
							</span>
						{/if}
					</div>
					<span class="text-xs font-mono text-[#78716C]">ID: {selectedProposal.id}</span>
				</div>

				<button onclick={() => (showDetailModal = false)} class="p-1.5 rounded-xl text-[#78716C] hover:bg-[#E7DFD5]/50 transition-all">
					<X class="w-5 h-5" />
				</button>
			</div>

			<!-- Tab Navigation Controls -->
			<div class="flex items-center gap-3 px-6 pt-4 border-b border-[#E7DFD5] bg-white overflow-x-auto">
				<button
					onclick={() => (modalTab = 'human')}
					class="flex items-center gap-2 pb-2.5 text-xs font-bold transition-all border-b-2 whitespace-nowrap {modalTab === 'human' ? 'border-[#7A2222] text-[#7A2222]' : 'border-transparent text-[#78716C] hover:text-[#1C1917]'}"
				>
					<User class="w-3.5 h-3.5" />
					Vista Umana & Struttura
				</button>

				<button
					onclick={() => (modalTab = 'json')}
					class="flex items-center gap-2 pb-2.5 text-xs font-bold transition-all border-b-2 whitespace-nowrap {modalTab === 'json' ? 'border-[#7A2222] text-[#7A2222]' : 'border-transparent text-[#78716C] hover:text-[#1C1917]'}"
				>
					<FileCode class="w-3.5 h-3.5" />
					Payload JSON Sottomesso
				</button>

				<button
					onclick={() => { modalTab = 'compare'; executeCompare(); }}
					class="flex items-center gap-2 pb-2.5 text-xs font-bold transition-all border-b-2 whitespace-nowrap {modalTab === 'compare' ? 'border-[#7A2222] text-[#7A2222]' : 'border-transparent text-[#78716C] hover:text-[#1C1917]'}"
				>
					<GitCompare class="w-3.5 h-3.5" />
					Confronta & Differenze Multi-Utente
				</button>
			</div>

			<!-- Modal Content Body -->
			<div class="p-6 space-y-5 overflow-y-auto flex-1 text-xs">

				{#if modalTab === 'human'}
					<!-- TAB 1: HUMAN STRUCTURED VIEW -->
					
					<!-- Metadata Card -->
					<div class="grid grid-cols-1 sm:grid-cols-4 gap-3 bg-[#FAF6F0] p-4 rounded-xl border border-[#E7DFD5]">
						<div>
							<strong class="text-[#7A2222] block font-semibold mb-0.5">Stato Proposta:</strong>
							<span class="font-mono text-xs font-bold">{selectedProposal.status}</span>
						</div>
						<div>
							<strong class="text-[#7A2222] block font-semibold mb-0.5">Sostenitori:</strong>
							<span class="font-mono text-xs font-bold text-indigo-700">{selectedProposal.supporters || 1} utente/i</span>
						</div>
						<div>
							<strong class="text-[#7A2222] block font-semibold mb-0.5">Server ID Civitas:</strong>
							<span class="font-mono text-xs font-bold text-emerald-800">{selectedProposal.server_proposal_id || 'Bozza'}</span>
						</div>
						<div>
							<strong class="text-[#7A2222] block font-semibold mb-0.5">Target Normativo:</strong>
							<span class="font-mono text-xs">{selectedProposal.target_type} ({selectedProposal.target_id || 'Generico'})</span>
						</div>
					</div>

					<!-- Broken Links & Healing Alert within Human View -->
					{@const propBroken = getBrokenLinks(selectedProposal)}
					{@const propHealed = getHealedLinks(selectedProposal)}
					{#if propBroken.length > 0 || propHealed.length > 0}
						<div class="space-y-2">
							{#if propBroken.length > 0}
								<div class="p-3 bg-amber-50 rounded-xl border border-amber-200 text-amber-900 space-y-1.5">
									<div class="flex items-center gap-1.5 font-bold text-xs">
										<AlertTriangle class="w-4 h-4 text-amber-600" />
										<span>{propBroken.length} Collegamenti Esterni Non Risolti (Broken Links)</span>
									</div>
									<p class="text-[11px] text-amber-800">
										Le seguenti norme citate non sono state trovate nel catalogo locale al momento dell'estrazione:
									</p>
									<ul class="list-disc pl-5 text-[11px] space-y-0.5 font-mono">
										{#each propBroken as br}
											<li>
												Art. {br.source_article || br.source_id} ➔ {br.target_act || br.target_article || 'Norma esterna'}: 
												<span class="italic text-amber-700">{br.broken_reason || 'Riferimento non censito'}</span>
											</li>
										{/each}
									</ul>
								</div>
							{/if}

							{#if propHealed.length > 0}
								<div class="p-3 bg-teal-50 rounded-xl border border-teal-200 text-teal-900 space-y-1">
									<div class="flex items-center gap-1.5 font-bold text-xs">
										<Sparkles class="w-4 h-4 text-teal-600" />
										<span>{propHealed.length} Collegamenti Sanati Tramite Auto-Healing</span>
									</div>
									<p class="text-[11px] text-teal-800">
										I riferimenti esterni precedentemente non identificati sono stati automaticamente risolti all'importazione dell'atto collegato.
									</p>
								</div>
							{/if}
						</div>
					{/if}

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

				{:else if modalTab === 'compare'}
					<!-- TAB 3: MULTI-USER CONSENSUS & DIFFERENCES COMPARE -->
					<div class="space-y-4">
						
						<!-- Target Proposal Selector Bar -->
						<div class="bg-[#FAF6F0] p-4 rounded-xl border border-[#E7DFD5] space-y-2">
							<div class="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
								<div>
									<span class="text-xs font-bold text-[#7A2222] block">Confronta con un'altra proposta per lo stesso obiettivo:</span>
									<span class="text-[11px] text-[#78716C]">Analizza elementi condivisi (consenso) e divergenze normative tra utenti o versioni.</span>
								</div>

								<div class="flex items-center gap-2">
									<select
										bind:value={compareTargetProposalId}
										onchange={executeCompare}
										class="bg-white border border-[#E7DFD5] rounded-xl px-3 py-1.5 text-xs text-[#1C1917] focus:outline-none focus:border-[#7A2222] max-w-xs"
									>
										<option value="" disabled>Seleziona proposta da confrontare...</option>
										{#each $proposalsStore.filter((p) => p.id !== selectedProposal.id) as p}
											{@const isSameTarget = p.target_id && p.target_id === selectedProposal.target_id}
											<option value={p.id}>
												{isSameTarget ? '⭐ [Stesso Task] ' : ''}{p.title} ({p.status})
											</option>
										{/each}
									</select>

									<button
										onclick={executeCompare}
										disabled={!compareTargetProposalId || comparisonLoading}
										class="px-3 py-1.5 text-xs font-semibold bg-[#7A2222] text-white rounded-xl hover:bg-[#5E1A1A] disabled:opacity-40 transition-colors"
									>
										{comparisonLoading ? 'Confronto...' : 'Aggiorna Diff'}
									</button>
								</div>
							</div>
						</div>

						<!-- Comparison Result Presentation -->
						{#if comparisonLoading}
							<div class="p-8 text-center bg-[#FAF6F0] rounded-xl border border-[#E7DFD5]">
								<RefreshCw class="w-6 h-6 animate-spin text-[#7A2222] mx-auto mb-2" />
								<p class="text-xs text-[#57534E]">Calcolo delle comunanze e differenze in corso...</p>
							</div>
						{:else if comparisonResult}
							<!-- Top Consensus Stats Banner -->
							<div class="p-4 rounded-xl border transition-all {comparisonResult.consensus_score >= 0.8 ? 'bg-emerald-50 border-emerald-300' : 'bg-amber-50 border-amber-300'} space-y-3">
								<div class="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
									<div class="flex items-center gap-2">
										{#if comparisonResult.relationship === 'DUPLICATE' || comparisonResult.consensus_score === 1.0}
											<span class="px-2.5 py-1 text-xs font-bold rounded-lg bg-emerald-700 text-white flex items-center gap-1.5">
												<Users class="w-3.5 h-3.5" /> Consenso Totale (Proposte Concordanti)
											</span>
										{:else if comparisonResult.relationship === 'SUPERSEDED'}
											<span class="px-2.5 py-1 text-xs font-bold rounded-lg bg-stone-700 text-white flex items-center gap-1.5">
												⚡ Superamento Normativo (Una proposta è stata già approvata)
											</span>
										{:else}
											<span class="px-2.5 py-1 text-xs font-bold rounded-lg bg-amber-700 text-white flex items-center gap-1.5">
												⚡ Proposte Concorrenti (Divergenze da Risolvere)
											</span>
										{/if}
									</div>

									<div class="text-right">
										<span class="text-xs font-bold {comparisonResult.consensus_score >= 0.8 ? 'text-emerald-800' : 'text-amber-800'}">
											Indice di Consenso: {Math.round((comparisonResult.consensus_score || 0) * 100)}%
										</span>
									</div>
								</div>

								<!-- Consensus Progress Bar -->
								<div class="w-full bg-stone-200 rounded-full h-2 overflow-hidden">
									<div
										class="h-full transition-all duration-500 {comparisonResult.consensus_score >= 0.8 ? 'bg-emerald-600' : 'bg-amber-600'}"
										style="width: {Math.round((comparisonResult.consensus_score || 0) * 100)}%"
									></div>
								</div>

								<div class="flex items-center justify-between text-[11px] text-[#57534E] pt-1">
									<span>✓ {comparisonResult.common_operations_count || comparisonResult.common_relations?.length || 0} elementi concordanti</span>
									<span>⚡ {comparisonResult.differences_count || (comparisonResult.exclusive_to_a?.length + comparisonResult.exclusive_to_b?.length) || 0} divergenze esclusive</span>
								</div>
							</div>

							<!-- 3 Columns Breakdown: Common, Exclusive A, Exclusive B -->
							<div class="grid grid-cols-1 md:grid-cols-3 gap-4">
								
								<!-- Column 1: Common / Consensual Items -->
								<div class="p-4 rounded-xl bg-[#FAF6F0] border border-[#E7DFD5] space-y-2.5">
									<div class="flex items-center justify-between border-b border-[#E7DFD5] pb-2">
										<span class="font-bold text-emerald-800 text-xs flex items-center gap-1.5">
											<CheckCircle2 class="w-3.5 h-3.5 text-emerald-600" />
											In Comune (Consenso)
										</span>
										<span class="px-2 py-0.5 rounded-full bg-emerald-100 text-emerald-800 text-[10px] font-bold">
											{comparisonResult.common_relations?.length || comparisonResult.common_operations_count || 0}
										</span>
									</div>

									{#if comparisonResult.common_relations && comparisonResult.common_relations.length > 0}
										<div class="space-y-2 max-h-80 overflow-y-auto pr-1">
											{#each comparisonResult.common_relations as rel}
												<div class="p-2.5 bg-white rounded-lg border border-emerald-200 text-[11px] space-y-1">
													<div class="flex items-center justify-between">
														<span class="font-mono font-bold text-emerald-900">{rel.family || rel.relation_type || 'RELAZIONE'}</span>
														{#if rel.link_status === 'RESOLVED_LINK' || rel.healed}
															<span class="text-[9px] px-1.5 py-0.5 rounded bg-teal-100 text-teal-800 font-semibold">✨ Healed</span>
														{/if}
													</div>
													<div class="text-[#57534E] font-mono">
														Art. {rel.source_article || rel.source_id || '?'} ➔ Art. {rel.target_article || rel.target_id || rel.title || '?'}
													</div>
												</div>
											{/each}
										</div>
									{:else}
										<p class="text-xs text-[#78716C] italic p-3 text-center">Nessun elemento in comune diretto individuato tra le due sottomissioni.</p>
									{/if}
								</div>

								<!-- Column 2: Exclusive to Selected Proposal (A) -->
								<div class="p-4 rounded-xl bg-[#FAF6F0] border border-[#E7DFD5] space-y-2.5">
									<div class="flex items-center justify-between border-b border-[#E7DFD5] pb-2">
										<span class="font-bold text-[#7A2222] text-xs flex items-center gap-1.5">
											<FileText class="w-3.5 h-3.5 text-[#7A2222]" />
											Solo in Questa Proposta
										</span>
										<span class="px-2 py-0.5 rounded-full bg-red-100 text-[#7A2222] text-[10px] font-bold">
											{comparisonResult.exclusive_to_a?.length || 0}
										</span>
									</div>

									{#if comparisonResult.exclusive_to_a && comparisonResult.exclusive_to_a.length > 0}
										<div class="space-y-2 max-h-80 overflow-y-auto pr-1">
											{#each comparisonResult.exclusive_to_a as rel}
												<div class="p-2.5 bg-white rounded-lg border border-red-200 text-[11px] space-y-1">
													<div class="flex items-center justify-between">
														<span class="font-mono font-bold text-[#7A2222]">{rel.family || rel.relation_type || rel.op || 'ELEMENTO'}</span>
														{#if rel.is_broken || rel.link_status === 'BROKEN_LINK'}
															<span class="text-[9px] px-1.5 py-0.5 rounded bg-amber-100 text-amber-800 font-semibold">⚠️ Broken</span>
														{/if}
													</div>
													<div class="text-[#57534E] font-mono">
														{#if rel.source_article || rel.target_article}
															Art. {rel.source_article || '?'} ➔ Art. {rel.target_article || rel.title || '?'}
														{:else}
															{rel.path || JSON.stringify(rel).slice(0, 50)}
														{/if}
													</div>
													{#if rel.broken_reason}
														<div class="text-[10px] text-amber-700 italic">{rel.broken_reason}</div>
													{/if}
												</div>
											{/each}
										</div>
									{:else}
										<p class="text-xs text-[#78716C] italic p-3 text-center">Nessuna divergenza esclusiva in questa proposta.</p>
									{/if}
								</div>

								<!-- Column 3: Exclusive to Compared Proposal (B) -->
								<div class="p-4 rounded-xl bg-[#FAF6F0] border border-[#E7DFD5] space-y-2.5">
									<div class="flex items-center justify-between border-b border-[#E7DFD5] pb-2">
										<span class="font-bold text-indigo-900 text-xs flex items-center gap-1.5">
											<Users class="w-3.5 h-3.5 text-indigo-700" />
											Solo nell'Altra Proposta
										</span>
										<span class="px-2 py-0.5 rounded-full bg-indigo-100 text-indigo-900 text-[10px] font-bold">
											{comparisonResult.exclusive_to_b?.length || 0}
										</span>
									</div>

									{#if comparisonResult.exclusive_to_b && comparisonResult.exclusive_to_b.length > 0}
										<div class="space-y-2 max-h-80 overflow-y-auto pr-1">
											{#each comparisonResult.exclusive_to_b as rel}
												<div class="p-2.5 bg-white rounded-lg border border-indigo-200 text-[11px] space-y-1">
													<div class="flex items-center justify-between">
														<span class="font-mono font-bold text-indigo-900">{rel.family || rel.relation_type || rel.op || 'ELEMENTO'}</span>
														{#if rel.link_status === 'RESOLVED_LINK' || rel.healed}
															<span class="text-[9px] px-1.5 py-0.5 rounded bg-teal-100 text-teal-800 font-semibold">✨ Healed</span>
														{/if}
													</div>
													<div class="text-[#57534E] font-mono">
														{#if rel.source_article || rel.target_article}
															Art. {rel.source_article || '?'} ➔ Art. {rel.target_article || rel.title || '?'}
														{:else}
															{rel.path || JSON.stringify(rel).slice(0, 50)}
														{/if}
													</div>
												</div>
											{/each}
										</div>
									{:else}
										<p class="text-xs text-[#78716C] italic p-3 text-center">Nessuna divergenza esclusiva nell'altra proposta.</p>
									{/if}
								</div>

							</div>
						{:else}
							<div class="p-8 text-center bg-[#FAF6F0] rounded-xl border border-[#E7DFD5] text-xs text-[#78716C] italic">
								Seleziona un'altra proposta dal menu in alto per visualizzare il confronto analitico del consenso.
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

				{#if selectedProposal.status !== 'SUBMITTED' && selectedProposal.status !== 'APPROVED' && selectedProposal.status !== 'SUPERSEDED'}
					<Button variant="primary" size="sm" onclick={() => { showDetailModal = false; openSubmitModal(selectedProposal.id); }}>
						<Send class="w-3.5 h-3.5" /> Sottometti al Server Civitas
					</Button>
				{/if}
			</div>
		</div>
	</div>
{/if}
