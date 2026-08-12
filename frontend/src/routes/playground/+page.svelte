<script lang="ts">
	import { ollamaStatusStore, fetchOllamaStatus } from '$lib/stores/ollamaStore';
	import { API_BASE } from '$lib/stores/appState';
	import { onMount } from 'svelte';
	import Card from '$lib/components/ui/Card.svelte';
	import Button from '$lib/components/ui/Button.svelte';
	import Badge from '$lib/components/ui/Badge.svelte';
	import { MessageSquare, Send, Sparkles, RefreshCw, AlertTriangle, Clock, Cpu, CheckCircle, Search } from 'lucide-svelte';

	interface PromptItem {
		id: string;
		name: string;
		raw_name?: string;
		description: string;
		template: string;
		system_prompt?: string;
		version: string;
	}

	let prompts = $state<PromptItem[]>([]);
	let selectedPrompt = $state<PromptItem | null>(null);
	let promptSearchQuery = $state('');
	let selectedModel = $state('');
	let userPromptInput = $state('');
	let chatResponse = $state('');
	let loading = $state(false);
	let responseMeta = $state<{ duration_ms?: number; eval_count?: number; model?: string } | null>(null);
	let chatError = $state('');

	let filteredPrompts = $derived(prompts.filter((p) => {
		if (!promptSearchQuery.trim()) return true;
		const q = promptSearchQuery.toLowerCase();
		return (
			p.name.toLowerCase().includes(q) ||
			(p.raw_name && p.raw_name.toLowerCase().includes(q)) ||
			p.description.toLowerCase().includes(q) ||
			p.id.toLowerCase().includes(q)
		);
	}));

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
			console.error('Error fetching official prompts from server:', e);
		}

		if ($ollamaStatusStore.models && $ollamaStatusStore.models.length > 0) {
			selectedModel = $ollamaStatusStore.models[0];
		}
	});

	$effect(() => {
		if (!selectedModel && $ollamaStatusStore.models && $ollamaStatusStore.models.length > 0) {
			selectedModel = $ollamaStatusStore.models[0];
		}
	});

	async function runChat() {
		if (!selectedModel || !userPromptInput.trim()) return;
		loading = true;
		chatResponse = '';
		chatError = '';
		responseMeta = null;

		const startTime = Date.now();

		try {
			const systemPromptText = selectedPrompt?.system_prompt || selectedPrompt?.template || '';
			const res = await fetch(`${API_BASE}/ollama/chat`, {
				method: 'POST',
				headers: { 'Content-Type': 'application/json' },
				body: JSON.stringify({
					model: selectedModel,
					prompt: userPromptInput,
					system_prompt: systemPromptText
				})
			});

			const data = await res.json();

			if (res.ok && data.status === 'success') {
				chatResponse = data.response;
				responseMeta = {
					duration_ms: data.duration_ms || Date.now() - startTime,
					eval_count: data.eval_count,
					model: data.model
				};
			} else {
				chatError = data.detail || data.message || 'Impossibile generare la risposta da Ollama.';
			}
		} catch (e) {
			chatError = `Errore di connessione: ${String(e)}`;
		} finally {
			loading = false;
		}
	}

	function handleKeydown(e: KeyboardEvent) {
		if ((e.metaKey || e.ctrlKey) && e.key === 'Enter') {
			e.preventDefault();
			runChat();
		}
	}
</script>

<div class="space-y-6 max-w-6xl mx-auto">
	<div>
		<h1 class="text-2xl font-bold font-display text-[#7A2222]">Playground & Prompt Ufficiali Civitas</h1>
		<p class="text-xs text-[#78716C] mt-1">
			Ispeziona i {prompts.length} prompt ufficiali di sistema di Civitas e provali con i modelli LLM locali in esecuzione su Ollama.
		</p>
	</div>

	{#if !$ollamaStatusStore.active}
		<div class="bg-amber-50 border border-amber-200 rounded-2xl p-4 flex items-start justify-between gap-3 text-xs text-amber-900 shadow-2xs">
			<AlertTriangle class="w-4 h-4 text-amber-600 shrink-0 mt-0.5" />
			<div class="flex-1">
				<strong class="font-semibold block mb-0.5">Ollama non risulta attivo su {$ollamaStatusStore.url}</strong>
				<span>Assicurati che Ollama sia in esecuzione sul computer. Puoi verificare o modificare l'host/porta nella sezione </span>
				<a href="/ollama" class="underline font-semibold text-[#7A2222] hover:text-[#631B1B]">Gestore Ollama</a>.
			</div>
			<button onclick={() => fetchOllamaStatus()} class="p-1 hover:bg-amber-100 rounded-lg transition-all" title="Riprova connessione">
				<RefreshCw class="w-3.5 h-3.5 text-amber-700" />
			</button>
		</div>
	{/if}

	<div class="grid grid-cols-1 lg:grid-cols-3 gap-6">
		
		<!-- Left Sidebar: Prompts List -->
		<Card title="Prompt Ufficiali Civitas ({filteredPrompts.length})" subtitle="Seleziona un prompt di sistema per esaminarne il testo completo">
			<!-- Search filter for prompts -->
			<div class="relative my-3">
				<Search class="w-3.5 h-3.5 text-[#78716C] absolute left-3 top-1/2 -translate-y-1/2" />
				<input
					type="text"
					placeholder="Cerca tra i prompt ufficiali..."
					bind:value={promptSearchQuery}
					class="w-full pl-8 pr-3 py-1.5 text-xs bg-[#FAF6F0] rounded-xl border border-[#E7DFD5] focus:outline-none focus:border-[#7A2222]"
				/>
			</div>

			<div class="space-y-2 max-h-[650px] overflow-y-auto pr-1">
				{#each filteredPrompts as p}
					<button
						class="w-full text-left p-3 rounded-xl border transition-all text-xs {selectedPrompt?.id === p.id ? 'bg-[#F5EBE6] border-[#7A2222] text-[#7A2222] shadow-2xs' : 'bg-[#FAF6F0] border-[#E7DFD5] text-[#1C1917] hover:bg-white'}"
						onclick={() => (selectedPrompt = p)}
					>
						<div class="flex items-center justify-between mb-1">
							<strong class="font-semibold text-xs leading-snug">{p.name}</strong>
							<Badge variant="terracotta">{p.version}</Badge>
						</div>
						<p class="text-[#78716C] text-[11px] line-clamp-2 leading-relaxed">{p.description}</p>
					</button>
				{:else}
					<p class="text-xs text-[#78716C] italic text-center py-6">Nessun prompt trovato con i criteri inseriti.</p>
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

					<!-- System Prompt Preview (Full YAML System Prompt text) -->
					{#if selectedPrompt}
						<div class="bg-[#FAF6F0] p-4 rounded-xl border border-[#E7DFD5] space-y-2">
							<div class="flex items-center justify-between pb-2 border-b border-[#E7DFD5]">
								<span class="text-xs font-bold text-[#7A2222] flex items-center gap-1.5 font-display">
									<Sparkles class="w-4 h-4 text-[#7A2222]" /> System Prompt Ufficiale: {selectedPrompt.name}
								</span>
								<span class="text-[10px] text-[#78716C] font-mono font-bold bg-[#F5EBE6] px-2 py-0.5 rounded border border-[#E7DFD5]">
									{selectedPrompt.version}
								</span>
							</div>
							{#if selectedPrompt.description}
								<p class="text-xs text-[#57534E] font-serif italic">{selectedPrompt.description}</p>
							{/if}
							
							<div class="mt-2 bg-white rounded-xl p-3.5 border border-[#E7DFD5] max-h-80 overflow-y-auto">
								<pre class="text-[11px] text-[#1C1917] font-mono whitespace-pre-wrap leading-relaxed">{selectedPrompt.system_prompt || selectedPrompt.template}</pre>
							</div>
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
							onkeydown={handleKeydown}
							rows="4"
							placeholder="Inserisci il testo normativo o l'articolo su cui testare il prompt... (es. Art. 2043 c.c. Qualunque fatto doloso o colposo...)"
							class="w-full bg-[#FAF6F0] border border-[#E7DFD5] rounded-xl p-3 text-xs text-[#1C1917] focus:outline-none focus:ring-2 focus:ring-[#7A2222]/30 focus:border-[#7A2222] font-mono"
						></textarea>
					</div>

					<div class="flex items-center justify-between">
						<Button variant="primary" size="md" onclick={runChat} disabled={loading || !selectedModel || !userPromptInput.trim()}>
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
						<div class="bg-white p-4 rounded-xl border border-[#E7DFD5] shadow-xs space-y-2">
							<div class="flex items-center justify-between pb-2 border-b border-[#E7DFD5]">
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
							<pre class="text-xs text-[#1C1917] font-mono whitespace-pre-wrap leading-relaxed bg-[#FAF6F0] p-3.5 rounded-xl border border-[#E7DFD5] overflow-x-auto max-h-96 overflow-y-auto">{chatResponse}</pre>
						</div>
					{/if}

				</div>
			</Card>
		</div>

	</div>
</div>
