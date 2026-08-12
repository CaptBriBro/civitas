<script lang="ts">
	import Badge from '$lib/components/ui/Badge.svelte';
	import Button from '$lib/components/ui/Button.svelte';
	import { API_BASE } from '$lib/stores/appState';
	import { ollamaStatusStore } from '$lib/stores/ollamaStore';
	import { Link2, RefreshCw, Sparkles, CheckCircle2, AlertTriangle, ShieldCheck, HelpCircle } from 'lucide-svelte';

	interface Props {
		taskId: string;
		articles?: any[];
		normativeReferences?: any[];
		normativeRelations?: any[];
		ollamaActive: boolean;
		onrefresh: () => void;
	}

	let { taskId, articles = [], normativeReferences = [], normativeRelations = [], ollamaActive, onrefresh }: Props = $props();

	let selectedModel = $state($ollamaStatusStore?.models?.[0] || '');
	let loading = $state(false);
	let error = $state('');
	let successMsg = $state('');

	const models = $derived($ollamaStatusStore?.models || []);

	// Candidate relations identified by heuristic regex algorithm
	let candidateRelations = $derived(
		(articles || [])
			.filter((a: any) => a.candidate_score && a.candidate_score >= 0.50)
			.map((a: any) => ({
				source_article: a.article,
				family: 'REFERENCE',
				type: 'HEURISTIC_CANDIDATE',
				object_kind: 'CANDIDATE',
				source_evidence: (a.matched_snippets && a.matched_snippets.length > 0)
					? a.matched_snippets.join(' | ')
					: (a.matched_keywords && a.matched_keywords.length > 0)
					? `Parole chiave: ${a.matched_keywords.join(', ')}`
					: 'Dicitura o nota di rinvio normativo nel testo',
				target: {
					raw_text: 'Rinvio normativo rilevato (in attesa di estrazione formale Ollama)',
					provision: { article: null }
				},
				identification_method: 'REGEX_HEURISTIC',
				identification_label: `Algoritmo Euristico / Regex (Confidenza ${Math.round((a.candidate_score || 0.75) * 100)}%)`
			}))
	);

	// Combined list of relations, references, and candidate heuristics
	let allRelations = $derived([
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
		...candidateRelations
	]);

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
					model: selectedModel
				})
			});

			const resText = await res.text();
			let data: any = {};
			try {
				data = JSON.parse(resText);
			} catch (e) {
				data = { detail: `Risposta non valida: ${resText.substring(0, 100)}` };
			}

			if (res.ok && data.status === 'success') {
				successMsg = `Estratte ${data.relations?.length || 0} relazioni normativi con il modello ${selectedModel} (Prompt v1)!`;
				onrefresh();
			} else {
				error = data.detail || 'Errore durante l\'estrazione delle relazioni con Ollama.';
			}
		} catch (err: any) {
			error = `Impossibile raggiungere il backend: ${err.message}`;
		} finally {
			loading = false;
		}
	}

	function getFamilyBadgeVariant(family: string) {
		switch (family?.toUpperCase()) {
			case 'PRECEDENCE': return 'amber';
			case 'APPLICATION': return 'blue';
			case 'AMENDMENT': return 'green';
			case 'CONDITION': return 'amber';
			default: return 'outline';
		}
	}
</script>

<div class="space-y-4">
	<!-- Info Box + Ollama Launcher -->
	<div class="p-4 rounded-2xl bg-[#FAF6F0] border border-[#E7DFD5] space-y-3">
		<div class="flex flex-col sm:flex-row items-start sm:items-center justify-between gap-3">
			<div>
				<div class="flex items-center gap-2 text-[#7A2222] font-bold text-xs font-display">
					<Link2 class="w-4 h-4 text-[#7A2222] shrink-0" />
					<span>Relazioni Normative & Grafo dei Rinvii (Tassonomia a 5 Famiglie)</span>
				</div>
				<p class="text-xs text-[#57534E] leading-relaxed font-serif mt-1">
					Rappresentazione formale dei rinvii: <strong>REFERENCE</strong> (rinvii), <strong>APPLICATION</strong> (applicazione), <strong>PRECEDENCE</strong> (deroghe/eccezioni), <strong>CONDITION</strong> (condizioni) ed <strong>AMENDMENT</strong> (modifiche).
				</p>
			</div>

			{#if ollamaActive}
				<div class="flex items-center gap-2 shrink-0">
					{#if models.length > 0}
						<select
							bind:value={selectedModel}
							class="bg-white border border-[#E7DFD5] rounded-xl px-2.5 py-1.5 text-xs font-mono text-[#1C1917] focus:outline-none focus:border-[#7A2222]"
						>
							{#each models as m}
								<option value={m}>{m}</option>
							{/each}
						</select>
					{/if}
					<button
						onclick={extractRelationsWithOllama}
						disabled={loading || models.length === 0}
						class="inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-bold rounded-xl transition-all
							{loading || models.length === 0
								? 'bg-[#E7DFD5] text-[#78716C] cursor-not-allowed'
								: 'bg-[#7A2222] text-white hover:bg-[#631B1B] shadow-2xs active:scale-95 cursor-pointer'}"
					>
						{#if loading}
							<RefreshCw class="w-3.5 h-3.5 animate-spin" />
							Analisi in corso...
						{:else}
							<Sparkles class="w-3.5 h-3.5" />
							🤖 Estrai Relazioni con Ollama (Prompt v1)
						{/if}
					</button>
				</div>
			{/if}
		</div>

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

	<!-- Relations List -->
	{#if allRelations.length === 0}
		<div class="p-6 bg-[#FAF6F0] rounded-2xl border border-[#E7DFD5] text-center space-y-4">
			<div class="inline-flex items-center justify-center w-10 h-10 rounded-xl bg-amber-100 text-amber-900 border border-amber-300">
				<Sparkles class="w-5 h-5 text-amber-800" />
			</div>
			<div class="space-y-1">
				<h4 class="text-xs font-bold text-[#1C1917]">Estrazione Rinvii Normativi non ancora eseguita</h4>
				<p class="text-xs text-[#57534E] max-w-md mx-auto leading-relaxed">
					L'algoritmo euristico ha identificato le disposizioni con probabilità di rinvii (es. <strong>Art. 17 al 100%</strong>).
					{#if ollamaActive}
						Fai clic sul pulsante in basso per eseguire l'estrazione automatica delle relazioni con il prompt ufficiale di Ollama.
					{:else}
						Configura un servizio Ollama attivo nelle impostazioni workspace per estrarre automaticamente il grafo dei rinvii.
					{/if}
				</p>
			</div>

			{#if ollamaActive}
				<button
					onclick={extractRelationsWithOllama}
					disabled={loading || models.length === 0}
					class="px-4 py-2 bg-[#7A2222] text-white text-xs font-bold rounded-xl hover:bg-[#631B1B] shadow-2xs inline-flex items-center gap-2 cursor-pointer transition-all active:scale-95 disabled:opacity-50"
				>
					{#if loading}
						<RefreshCw class="w-3.5 h-3.5 animate-spin" />
						Estrazione in corso...
					{:else}
						<Sparkles class="w-3.5 h-3.5" />
						🤖 Esegui Estrazione Rinvii con Ollama Ora
					{/if}
				</button>
			{/if}
		</div>
	{:else}
		<div class="space-y-3">
			{#each allRelations as rel}
				{@const isLlm = rel.identification_method === 'OLLAMA_LLM_EXTRACTED' || rel.identification_method === 'OLLAMA_LLM_AUTO'}

				<div class="p-4 rounded-2xl bg-white border border-[#E7DFD5] shadow-2xs space-y-2.5">
					<div class="flex items-center justify-between gap-3 flex-wrap">
						<div class="flex items-center gap-2 flex-wrap">
							<span class="px-2 py-0.5 text-[10px] font-bold rounded-md bg-[#FAF6F0] text-[#7A2222] border border-[#E7DFD5] font-mono">
								{rel.source_article || 'Disposizione'}
							</span>

							<Badge variant={getFamilyBadgeVariant(rel.family)}>
								{rel.family || 'REFERENCE'} / {rel.type || 'GENERIC'}
							</Badge>

							{#if rel.object_kind === 'EFFECT'}
								<span class="px-2 py-0.5 text-[10px] font-bold rounded-md bg-rose-100 text-rose-900 border border-rose-300">
									⚡ NORMATIVE EFFECT
								</span>
							{/if}
						</div>

						<!-- Metodo di Riconoscimento Badge -->
						<div class="flex items-center gap-1.5 text-[10px] font-mono">
							<span class="text-[#78716C]">Metodo:</span>
							{#if isLlm}
								<span class="px-2 py-0.5 font-bold bg-purple-100 text-purple-900 border border-purple-300 rounded-md">
									🤖 {rel.identification_label || 'Estratto con Ollama (Prompt v1)'}
								</span>
							{:else if rel.identification_method === 'REGEX_HEURISTIC'}
								<span class="px-2 py-0.5 font-bold bg-amber-100 text-amber-950 border border-amber-300 rounded-md">
									⚡ {rel.identification_label}
								</span>
							{:else}
								<span class="px-2 py-0.5 font-bold bg-sky-100 text-sky-900 border border-sky-300 rounded-md">
									🔍 {rel.identification_label || 'Estrazione da Testo (Normattiva)'}
								</span>
							{/if}
						</div>
					</div>

					<!-- Target Information -->
					<div class="flex items-center gap-2 text-xs font-bold text-[#1C1917]">
						<span class="text-[#78716C] font-normal">Target Normativo:</span>
						<span class="font-display text-[#7A2222]">{rel.target?.raw_text || rel.target_article || 'Target specificato'}</span>
					</div>

					<!-- Evidence Quote -->
					{#if rel.source_evidence}
						<div class="bg-[#FAF6F0] rounded-xl p-2.5 border border-[#E7DFD5] text-xs text-[#57534E] font-serif italic">
							"{rel.source_evidence}"
						</div>
					{/if}

					<!-- Qualifiers if any -->
					{#if rel.qualifiers}
						<div class="flex items-center gap-2 flex-wrap text-[10px] font-mono text-[#78716C] pt-1">
							<span>Qualificatori:</span>
							{#if rel.qualifiers.residual}
								<span class="px-1.5 py-0.5 bg-amber-50 text-amber-900 border border-amber-200 rounded">residual: true</span>
							{/if}
							{#if rel.qualifiers.compatibility_required}
								<span class="px-1.5 py-0.5 bg-sky-50 text-sky-900 border border-sky-200 rounded">compatibility_required: true</span>
							{/if}
							{#if rel.qualifiers.exception}
								<span class="px-1.5 py-0.5 bg-rose-50 text-rose-900 border border-rose-200 rounded">exception: true</span>
							{/if}
						</div>
					{/if}
				</div>
			{/each}
		</div>
	{/if}
</div>
