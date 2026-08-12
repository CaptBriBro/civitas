<script lang="ts">
	import { ollamaStatusStore } from '$lib/stores/ollamaStore';
	import { API_BASE } from '$lib/stores/appState';
	import { X, Bot, Send, ChevronDown, CheckCircle2, AlertTriangle, RefreshCw } from 'lucide-svelte';

	interface Props {
		taskId: string;
		lawId: string;
		targetArticle: string;
		articleText?: string;
		taskTitle?: string;
		onclose: () => void;
		onverified?: () => void;
	}
	let { taskId, lawId, targetArticle, articleText = '', taskTitle = '', onclose, onverified }: Props = $props();

	// State
	let selectedModel = $state($ollamaStatusStore?.models?.[0] || '');
	let loading = $state(false);
	let response = $state<{
		model: string;
		verification: any;
		raw_response: string;
	} | null>(null);
	let error = $state('');
	let sent = $state(false);

	const models = $derived($ollamaStatusStore?.models || []);

	// Official prompt from civitas_engine/init/prompts/law-abrogation-verification-v1.yaml
	const systemPromptPreview = `Sei un sistema di analisi automatizzata delle abrogazioni normative per Civitas.

Il tuo compito e' analizzare il testo di un articolo normativo o una nota di vigenza per determinare se l'articolo e' stato abrogato, identificando la legge abrogante, l'articolo di origine e l'URN NIR corrispondente.

CAMPI DA ESTRARRE:
- is_abrogated: boolean
- repealing_law_title: string (es. "Legge 31 maggio 1995, n. 218")
- repealing_law_urn: string (es. "urn:nir:stato:legge:1995-05-31;218")
- repealing_source_article: string (es. "Art. 73")
- abrogation_type: string ("ESPRESSA", "TACITA", "PARZIALE", "IMPLICITA")
- confidence: float (0.0 - 1.0)
- explanation: string (spiegazione sintetica)

REGOLE:
1. Basati esclusivamente sul testo e sulla nota di vigenza fornita.
2. Restituisci ESCLUSIVAMENTE un oggetto JSON valido.`;
	const userPromptPreview = $derived(
		`Testo / Nota di Vigenza:\n"${(articleText || '').substring(0, 300)}${(articleText || '').length > 300 ? '...' : ''}"\n\nArticolo in esame: ${targetArticle}\nTitolo dell'Atto: ${taskTitle}`
	);

	async function sendVerification() {
		if (!selectedModel) return;
		loading = true;
		error = '';
		sent = true;

		try {
			const res = await fetch(`${API_BASE}/verify-abrogation-llm`, {
				method: 'POST',
				headers: { 'Content-Type': 'application/json' },
				body: JSON.stringify({
					task_id: taskId,
					law_id: lawId,
					target_article: targetArticle,
					model: selectedModel
				})
			});

			const resText = await res.text();
			let data: any = {};
			try {
				data = JSON.parse(resText);
			} catch (e) {
				data = { detail: `Risposta backend non valida (HTTP ${res.status}): ${resText.substring(0, 150)}` };
			}

			if (res.ok && data.status === 'success') {
				response = data;
				onverified?.();
			} else {
				error = data.detail || data.message || 'Errore durante la verifica con Ollama.';
			}
		} catch (err: any) {
			error = `Impossibile raggiungere il backend: ${err.message}`;
		} finally {
			loading = false;
		}
	}

	function getConfidenceColor(confidence: string) {
		if (confidence === 'HIGH') return 'text-emerald-800 bg-emerald-50 border-emerald-300';
		if (confidence === 'MEDIUM') return 'text-amber-900 bg-amber-50 border-amber-300';
		return 'text-rose-900 bg-rose-50 border-rose-300';
	}
</script>

<!-- Modal Overlay -->
<div class="fixed inset-0 z-[60] flex items-end sm:items-center justify-center p-4 bg-black/50 backdrop-blur-xs animate-in fade-in">
	<div class="bg-white rounded-2xl w-full max-w-2xl max-h-[90vh] flex flex-col border border-[#E7DFD5] shadow-2xl overflow-hidden">

		<!-- Header (Civitas Palette) -->
		<div class="px-5 py-4 border-b border-[#E7DFD5] bg-[#FAF6F0] flex items-center justify-between gap-3 shrink-0">
			<div class="flex items-center gap-2.5">
				<div class="p-2 rounded-xl bg-[#F5EBE6] border border-[#E7DFD5] text-[#7A2222]">
					<Bot class="w-4 h-4" />
				</div>
				<div>
					<h3 class="text-sm font-bold font-display text-[#7A2222]">Verifica Abrogazione con Ollama</h3>
					<p class="text-[11px] text-[#78716C] font-mono">{targetArticle} — {taskTitle}</p>
				</div>
			</div>
			<button
				onclick={onclose}
				class="p-1.5 rounded-xl text-[#78716C] hover:text-[#1C1917] hover:bg-[#E7DFD5]/60 transition-all"
			>
				<X class="w-4 h-4" />
			</button>
		</div>

		<!-- Chat Body -->
		<div class="flex-1 overflow-y-auto p-5 space-y-4 min-h-0">

			<!-- Model Selector -->
			{#if !sent}
				<div class="bg-[#FAF6F0] rounded-xl border border-[#E7DFD5] p-4 space-y-3">
					<div>
						<label class="text-xs font-semibold text-[#1C1917] block mb-1.5" for="ollama-model-select">
							🤖 Seleziona modello Ollama da usare:
						</label>
						{#if models.length === 0}
							<p class="text-xs text-rose-700 font-medium">Nessun modello Ollama installato. Vai nella scheda Ollama per scaricarne uno.</p>
						{:else}
							<div class="relative">
								<select
									id="ollama-model-select"
									bind:value={selectedModel}
									class="w-full appearance-none bg-white border border-[#E7DFD5] rounded-xl px-3 py-2 text-xs text-[#1C1917] font-mono focus:outline-none focus:border-[#7A2222] focus:ring-1 focus:ring-[#7A2222]/30 pr-8"
								>
									{#each models as m}
										<option value={m}>{m}</option>
									{/each}
								</select>
								<ChevronDown class="w-3.5 h-3.5 text-[#78716C] absolute right-2.5 top-1/2 -translate-y-1/2 pointer-events-none" />
							</div>
						{/if}
					</div>
				</div>
			{:else}
				<!-- Already sent: show selected model as badge -->
				<div class="flex items-center gap-2 text-xs">
					<span class="text-[#78716C]">Modello selezionato:</span>
					<span class="font-mono font-bold bg-[#F5EBE6] text-[#7A2222] px-2 py-0.5 rounded-md border border-[#E7DFD5]">{selectedModel}</span>
				</div>
			{/if}

			<!-- User Bubble: Prompt Preview (Civitas Terracotta Brand Color) -->
			{#if !sent || loading || response || error}
				<div class="flex justify-end">
					<div class="max-w-[85%] space-y-1">
						<p class="text-[10px] text-[#78716C] text-right font-semibold pr-1">Tu (messaggio predefinito)</p>
						<div class="bg-[#7A2222] text-white rounded-2xl rounded-tr-xs px-4 py-3 text-xs leading-relaxed shadow-xs space-y-2">
							<div class="bg-[#631B1B]/80 rounded-xl p-2.5 border border-amber-200/20 text-[11px]">
								<p class="font-bold text-amber-200 text-[10px] uppercase tracking-wide mb-0.5">Istruzione di Sistema:</p>
								<p class="text-[#FAF6F0] italic">{systemPromptPreview}</p>
							</div>

							<div>
								<p class="font-bold text-[#F5EBE6] text-[10px] uppercase tracking-wide mb-1">Prompt Normativo:</p>
								<pre class="whitespace-pre-wrap font-sans text-[11px] leading-relaxed text-[#FAF6F0]">{userPromptPreview}</pre>
							</div>
						</div>
					</div>
				</div>
			{/if}

			<!-- Loading indicator -->
			{#if loading}
				<div class="flex justify-start">
					<div class="max-w-[85%]">
						<p class="text-[10px] text-[#78716C] font-semibold pl-1 mb-1">{selectedModel}</p>
						<div class="bg-[#FAF6F0] border border-[#E7DFD5] rounded-2xl rounded-tl-xs px-4 py-3 flex items-center gap-2 text-xs text-[#78716C]">
							<RefreshCw class="w-3.5 h-3.5 animate-spin text-[#7A2222] shrink-0" />
							<span class="italic text-[#57534E]">Il modello sta analizzando il testo normativo...</span>
						</div>
					</div>
				</div>
			{/if}

			<!-- Error Bubble -->
			{#if error}
				<div class="flex justify-start">
					<div class="max-w-[85%]">
						<p class="text-[10px] text-[#78716C] font-semibold pl-1 mb-1">Ollama</p>
						<div class="bg-rose-50 border border-rose-200 rounded-2xl rounded-tl-xs px-4 py-3 space-y-1">
							<div class="flex items-center gap-1.5 text-xs font-bold text-rose-800">
								<AlertTriangle class="w-3.5 h-3.5 text-rose-600 shrink-0" />
								Errore di Connessione Backend
							</div>
							<p class="text-xs text-rose-700 font-mono leading-relaxed">{error}</p>
						</div>
					</div>
				</div>
			{/if}

			<!-- Response Bubble -->
			{#if response}
				{@const v = response.verification}
				{@const confidence = v?.confidence || 'MEDIUM'}
				<div class="flex justify-start">
					<div class="max-w-[90%] space-y-1">
						<p class="text-[10px] text-[#78716C] font-semibold pl-1">{response.model}</p>
						<div class="bg-[#FAF6F0] border border-[#E7DFD5] rounded-2xl rounded-tl-xs px-4 py-3 space-y-3 shadow-xs">

							<!-- Confidence Badge -->
							<div class="flex items-center gap-2 flex-wrap">
								<span class="text-[10px] font-bold uppercase tracking-wide text-[#78716C]">Confidenza LLM:</span>
								<span class="px-2 py-0.5 text-[10px] font-bold rounded-md border {getConfidenceColor(confidence)}">
									{confidence}
								</span>
								{#if v?.is_repealed !== undefined}
									<span class="px-2 py-0.5 text-[10px] font-bold rounded-md border {v.is_repealed ? 'bg-rose-100 text-rose-900 border-rose-300' : 'bg-emerald-100 text-emerald-900 border-emerald-300'}">
										{v.is_repealed ? '✓ Confermato Abrogato' : '✗ Non Confermato Abrogato'}
									</span>
								{/if}
							</div>

							<!-- Explanation -->
							{#if v?.explanation}
								<div>
									<p class="text-[10px] font-semibold text-[#7A2222] mb-1 uppercase tracking-wide">Spiegazione Giuridica:</p>
									<p class="text-xs text-[#57534E] leading-relaxed font-serif">{v.explanation}</p>
								</div>
							{/if}

							<!-- Repealing Law -->
							{#if v?.repealing_law || v?.source_act}
								<div class="bg-white rounded-xl border border-[#E7DFD5] px-3 py-2">
									<p class="text-[10px] font-semibold text-[#7A2222] mb-0.5 uppercase tracking-wide">Atto Abrogante Identificato:</p>
									<p class="text-xs font-mono text-[#1C1917] font-bold">{v.repealing_law || v.source_act}</p>
								</div>
							{/if}

							<!-- Raw response collapsible -->
							<details class="mt-1">
								<summary class="text-[10px] text-[#78716C] cursor-pointer hover:text-[#7A2222] font-semibold">Risposta grezza JSON</summary>
								<pre class="mt-2 bg-[#1C1917] text-emerald-400 rounded-xl p-3 text-[10px] font-mono overflow-x-auto whitespace-pre-wrap max-h-40 overflow-y-auto">{JSON.stringify(v, null, 2)}</pre>
							</details>

							<!-- Success note -->
							<div class="flex items-center gap-1.5 text-[10px] text-emerald-800 font-semibold pt-1 border-t border-[#E7DFD5]">
								<CheckCircle2 class="w-3 h-3 text-emerald-600 shrink-0" />
								Verifica salvata nel task. Puoi chiudere questa finestra.
							</div>
						</div>
					</div>
				</div>
			{/if}

		</div>

		<!-- Footer: Action (Civitas Brand Palette) -->
		<div class="px-5 py-4 border-t border-[#E7DFD5] bg-[#FAF6F0] shrink-0">
			{#if !sent || error}
				<div class="flex items-center justify-between gap-3">
					<p class="text-[11px] text-[#78716C] leading-relaxed flex-1">
						Il messaggio predefinito verrà inviato al modello selezionato.
					</p>
					<div class="flex items-center gap-2 shrink-0">
						<button
							onclick={onclose}
							class="px-3 py-1.5 text-xs font-semibold text-[#57534E] bg-white border border-[#E7DFD5] rounded-xl hover:bg-[#F5EBE6] transition-all cursor-pointer"
						>
							Annulla
						</button>
						<button
							onclick={sendVerification}
							disabled={!selectedModel || loading || models.length === 0}
							class="inline-flex items-center gap-1.5 px-4 py-1.5 text-xs font-bold rounded-xl transition-all
								{(!selectedModel || loading || models.length === 0)
									? 'bg-[#E7DFD5] text-[#78716C] cursor-not-allowed'
									: 'bg-[#7A2222] hover:bg-[#631B1B] text-white shadow-2xs active:scale-95 cursor-pointer'}"
						>
							{#if loading}
								<RefreshCw class="w-3 h-3 animate-spin" />
								In attesa...
							{:else if error}
								<RefreshCw class="w-3 h-3" />
								Riprova
							{:else}
								<Send class="w-3 h-3" />
								Invia Verifica
							{/if}
						</button>
					</div>
				</div>
			{:else if response}
				<div class="flex items-center justify-end">
					<button
						onclick={onclose}
						class="px-4 py-1.5 text-xs font-bold rounded-xl bg-[#7A2222] text-white hover:bg-[#631B1B] transition-all shadow-2xs cursor-pointer"
					>
						Chiudi
					</button>
				</div>
			{/if}
		</div>

	</div>
</div>
