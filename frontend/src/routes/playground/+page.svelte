<script lang="ts">
	import { ollamaStatusStore, fetchOllamaStatus } from '$lib/stores/ollamaStore';
	import { API_BASE } from '$lib/stores/appState';
	import { onMount } from 'svelte';
	import Card from '$lib/components/ui/Card.svelte';
	import Button from '$lib/components/ui/Button.svelte';
	import Badge from '$lib/components/ui/Badge.svelte';
	import { MessageSquare, Send, Sparkles, RefreshCw, AlertTriangle, Clock, Cpu, CheckCircle } from 'lucide-svelte';

	interface PromptItem {
		id: string;
		name: string;
		description: string;
		template: string;
		version: string;
	}

	const DEFAULT_PROMPTS: PromptItem[] = [
		{
			id: 'legal_rule_extraction',
			name: 'Estrattore Regole Giuridiche',
			description: 'Converti testi normativi in strutture formali LEGAL_RULE con condizioni ed effetti.',
			template: 'Sei un assistente esperto in modellazione giuridica formale per Civitas.\nIl tuo compito è analizzare il seguente testo normativo e convertirlo in una regola giuridica formale:\n\nTesto Normativo:\n"{legal_text}"\n\nGenera esclusivamente un array JSON Patch RFC 6902 valido con /data/name, /data/conditions, /data/effects.',
			version: '1.0.0'
		},
		{
			id: 'json_patch_generator',
			name: 'Generatore JSON Patch RFC 6902',
			description: 'Genera operazioni JSON Patch RFC 6902 pulite ed essenziali.',
			template: 'Sei un generatore deterministico di patch JSON RFC 6902 per Civitas.\nAnalizza l\'oggetto base e le modifiche richieste, poi produci esclusivamente le operazioni necessarie.',
			version: '1.0.0'
		},
		{
			id: 'proposal_review_summary',
			name: 'Sintesi Revisione Proposta per Reviewer',
			description: 'Genera una sintesi chiara di 3 frasi con raccomandazione finale per il reviewer.',
			template: 'Analizza la proposta di modifica per l\'oggetto {target_type} ({target_id}).\nPatch: {patch_json}\nMotivazioni: {reasons}\n\nGenera una sintesi di 3 frasi evidenziando: 1. Impatto semantico. 2. Rischi. 3. Raccomandazione finale (APPROVE/REJECT).',
			version: '1.0.0'
		},
		{
			id: 'batch_article_parser',
			name: 'Parser Articoli di Codice Normativo',
			description: 'Estrae il numero articolo, la rubrica ed il testo da blocchi di testo normativo.',
			template: 'Analizza il seguente testo estratto da un codice normativo ed estrai articolo per articolo:\nRestituisci un JSON con una lista di oggetti: article_num, rubrica, text.',
			version: '1.0.0'
		}
	];


	let prompts: PromptItem[] = DEFAULT_PROMPTS;
	let selectedPrompt: PromptItem | null = DEFAULT_PROMPTS[0];
	let selectedModel = '';
	let userPromptInput = '';
	let chatResponse = '';
	let loading = false;
	let responseMeta: { duration_ms?: number; eval_count?: number; model?: string } | null = null;
	let chatError = '';

	onMount(async () => {
		await fetchOllamaStatus();

		try {
			const res = await fetch(`${API_BASE}/prompts`);
			if (res.ok) {
				const fetched = await res.json();
				if (Array.isArray(fetched) && fetched.length > 0) {
					prompts = fetched;
					selectedPrompt = prompts[0];
				}
			}
		} catch (e) {
			console.error('Error fetching prompts from server, using defaults:', e);
		}

		if ($ollamaStatusStore.models && $ollamaStatusStore.models.length > 0) {
			selectedModel = $ollamaStatusStore.models[0];
		}
	});

	$: if (!selectedModel && $ollamaStatusStore.models && $ollamaStatusStore.models.length > 0) {
		selectedModel = $ollamaStatusStore.models[0];
	}

	async function runChat() {
		if (!selectedModel || !userPromptInput.trim()) return;
		loading = true;
		chatResponse = '';
		chatError = '';
		responseMeta = null;

		try {
			const res = await fetch(`${API_BASE}/ollama/chat`, {
				method: 'POST',
				headers: { 'Content-Type': 'application/json' },
				body: JSON.stringify({
					model: selectedModel,
					prompt: userPromptInput,
					system_prompt: selectedPrompt ? selectedPrompt.template : undefined
				})
			});
			const data = await res.json();
			if (res.ok && data.status === 'success') {
				chatResponse = data.response || 'Nessuna risposta dal modello.';
				responseMeta = {
					duration_ms: data.total_duration_ms,
					eval_count: data.eval_count,
					model: data.model || selectedModel
				};
			} else {
				chatError = data.detail || data.message || 'Impossibile completare la risposta';
			}
		} catch (e) {
			chatError = `Errore di comunicazione: ${String(e)}`;
		} finally {
			loading = false;
		}
	}

	function handleKeydown(e: KeyboardEvent) {
		if ((e.ctrlKey || e.metaKey) && e.key === 'Enter') {
			e.preventDefault();
			runChat();
		}
	}
</script>

<div class="space-y-6 max-w-6xl mx-auto">
	<div>
		<h1 class="text-2xl font-bold font-display text-[#7A2222]">Playground & Prompt Ufficiali Civitas</h1>
		<p class="text-xs text-[#78716C] mt-1">
			Ispeziona i prompt ufficiali di sistema di Civitas e provali con i modelli LLM locali in esecuzione su Ollama.
		</p>
	</div>

	<!-- Ollama Connection Status Warning -->
	{#if !$ollamaStatusStore.active}
		<div class="bg-amber-50 border border-amber-200 rounded-2xl p-4 flex items-start gap-3 text-amber-900 text-xs">
			<AlertTriangle class="w-4 h-4 text-amber-600 shrink-0 mt-0.5" />
			<div class="flex-1">
				<strong class="font-semibold block mb-0.5">Ollama non risulta attivo su {$ollamaStatusStore.url}</strong>
				<span>Assicurati che Ollama sia in esecuzione sul computer. Puoi verificare o modificare l'host/porta nella sezione </span>
				<a href="/ollama" class="underline font-semibold text-[#7A2222] hover:text-[#631B1B]">Gestore Ollama</a>.
			</div>
			<button on:click={() => fetchOllamaStatus()} class="p-1 hover:bg-amber-100 rounded-lg transition-all" title="Riprova connessione">
				<RefreshCw class="w-3.5 h-3.5 text-amber-700" />
			</button>
		</div>
	{/if}

	<div class="grid grid-cols-1 lg:grid-cols-3 gap-6">
		
		<!-- Left Sidebar: Prompts List -->
		<Card title="Prompt Ufficiali Civitas" subtitle="Seleziona un prompt di sistema">
			<div class="space-y-2 mt-2">
				{#each prompts as p}
					<button
						class="w-full text-left p-3 rounded-xl border transition-all text-xs {selectedPrompt?.id === p.id ? 'bg-[#F5EBE6] border-[#7A2222] text-[#7A2222]' : 'bg-[#FAF6F0] border-[#E7DFD5] text-[#1C1917] hover:bg-white'}"
						on:click={() => (selectedPrompt = p)}
					>
						<div class="flex items-center justify-between mb-1">
							<strong class="font-semibold">{p.name}</strong>
							<Badge variant="terracotta">v{p.version}</Badge>
						</div>
						<p class="text-[#78716C] text-[11px] line-clamp-2">{p.description}</p>
					</button>
				{/each}
			</div>
		</Card>

		<!-- Main Playground Chat -->
		<div class="lg:col-span-2 space-y-4">
			<Card title="Esecuzione Playground LLM">
				<div class="space-y-4 mt-2">
					
					<!-- Model Selector -->
					<div class="flex flex-wrap items-center justify-between gap-3 bg-[#FAF6F0] p-3 rounded-xl border border-[#E7DFD5]">
						<div class="flex items-center gap-2">
							<Cpu class="w-4 h-4 text-[#7A2222]" />
							<label for="model-select" class="text-xs text-[#1C1917] font-semibold">Modello Ollama:</label>
						</div>

						{#if $ollamaStatusStore.models && $ollamaStatusStore.models.length > 0}
							<select
								id="model-select"
								bind:value={selectedModel}
								class="bg-white border border-[#E7DFD5] rounded-xl px-3 py-1.5 text-xs text-[#7A2222] font-mono font-bold focus:outline-none focus:border-[#7A2222]"
							>
								{#each $ollamaStatusStore.models as m}
									<option value={m}>{m}</option>
								{/each}
							</select>
						{:else}
							<div class="flex items-center gap-2">
								<span class="text-xs text-amber-700 font-semibold">Nessun modello disponibile.</span>
								<a href="/ollama" class="text-xs text-[#7A2222] underline font-semibold">Scarica un modello</a>
							</div>
						{/if}
					</div>

					<!-- System Prompt Preview -->
					{#if selectedPrompt}
						<div class="bg-[#FAF6F0] p-3.5 rounded-xl border border-[#E7DFD5]">
							<div class="flex items-center justify-between mb-1">
								<span class="text-[11px] font-bold text-[#7A2222] flex items-center gap-1.5">
									<Sparkles class="w-3.5 h-3.5" /> System Prompt: {selectedPrompt.name}
								</span>
								<span class="text-[10px] text-[#78716C] font-mono">v{selectedPrompt.version}</span>
							</div>
							<p class="text-xs text-[#57534E] font-serif italic leading-relaxed">{selectedPrompt.template}</p>
						</div>
					{/if}

					<!-- Input Prompt -->
					<div>
						<div class="flex items-center justify-between mb-1.5">
							<label for="prompt-input" class="text-xs text-[#1C1917] font-semibold">Testo / Input Utente:</label>
							<span class="text-[10px] text-[#78716C]">Premi <kbd class="px-1 py-0.5 bg-[#FAF6F0] border border-[#E7DFD5] rounded text-[9px] font-mono">Cmd/Ctrl + Enter</kbd> per inviare</span>
						</div>
						<textarea
							id="prompt-input"
							bind:value={userPromptInput}
							on:keydown={handleKeydown}
							rows="4"
							placeholder="Inserisci il testo giuridico da estrarre o analizzare... (es. Art. 2043 c.c. Qualunque fatto doloso o colposo...)"
							class="w-full bg-[#FAF6F0] border border-[#E7DFD5] rounded-xl p-3 text-xs text-[#1C1917] focus:outline-none focus:ring-2 focus:ring-[#7A2222]/30 focus:border-[#7A2222] font-mono"
						></textarea>
					</div>

					<div class="flex items-center justify-between">
						<Button variant="primary" size="md" on:click={runChat} disabled={loading || !selectedModel || !userPromptInput.trim()}>
							{#if loading}
								<RefreshCw class="w-3.5 h-3.5 animate-spin" />
								Generazione in corso...
							{:else}
								<Send class="w-3.5 h-3.5" />
								Invia al Modello LLM
							{/if}
						</Button>

						{#if loading}
							<span class="text-xs text-[#78716C] italic animate-pulse">L'elaborazione locale richiede qualche secondo...</span>
						{/if}
					</div>

					<!-- Error Output -->
					{#if chatError}
						<div class="bg-rose-50 p-4 rounded-xl border border-rose-200 text-rose-900 text-xs">
							<strong class="font-semibold block mb-1">Errore durante la generazione:</strong>
							<p class="font-mono text-[11px]">{chatError}</p>
						</div>
					{/if}

					<!-- Response Output -->
					{#if chatResponse}
						<div class="bg-white p-4 rounded-xl border border-[#E7DFD5] shadow-xs">
							<div class="flex items-center justify-between mb-3 pb-2 border-b border-[#E7DFD5]">
								<span class="text-xs font-bold text-[#7A2222] font-display flex items-center gap-1.5">
									<CheckCircle class="w-4 h-4 text-emerald-600" /> Risposta dal Modello
								</span>
								{#if responseMeta}
									<div class="flex items-center gap-3 text-[11px] text-[#78716C]">
										{#if responseMeta.duration_ms}
											<span class="flex items-center gap-1 font-mono">
												<Clock class="w-3 h-3 text-[#7A2222]" /> {(responseMeta.duration_ms / 1000).toFixed(2)}s
											</span>
										{/if}
										{#if responseMeta.eval_count}
											<span class="font-mono bg-[#FAF6F0] px-2 py-0.5 rounded border border-[#E7DFD5]">
												{responseMeta.eval_count} token
											</span>
										{/if}
									</div>
								{/if}
							</div>
							<pre class="text-xs text-[#1C1917] font-mono whitespace-pre-wrap leading-relaxed bg-[#FAF6F0] p-3.5 rounded-xl border border-[#E7DFD5] overflow-x-auto">{chatResponse}</pre>
						</div>
					{/if}

				</div>
			</Card>
		</div>

	</div>
</div>
