<script lang="ts">
	import { settingsStore, fetchSettings, API_BASE } from '$lib/stores/appState';
	import { ollamaStatusStore, fetchOllamaStatus } from '$lib/stores/ollamaStore';
	import Button from '$lib/components/ui/Button.svelte';
	import Badge from '$lib/components/ui/Badge.svelte';
	import { Cpu, CheckCircle, AlertTriangle, Bot, ChevronDown } from 'lucide-svelte';

	let customUrl = $state($settingsStore.ollama_url || 'http://localhost:11434');
	let defaultModel = $state($settingsStore.default_ollama_model || 'llama3.1:latest');
	let saving = $state(false);
	let message = $state('');

	const models = $derived($ollamaStatusStore?.models || []);

	async function saveOllamaConfig() {
		saving = true;
		message = '';
		try {
			const res = await fetch(`${API_BASE}/settings`, {
				method: 'POST',
				headers: { 'Content-Type': 'application/json' },
				body: JSON.stringify({
					ollama_url: customUrl,
					default_ollama_model: defaultModel
				})
			});
			if (res.ok) {
				await fetchSettings();
				await fetchOllamaStatus();
				message = 'Impostazioni Ollama salvate con successo!';
			}
		} catch (e) {
			message = "Errore durante l'aggiornamento.";
		} finally {
			saving = false;
		}
	}
</script>

<div class="bg-white rounded-2xl p-5 sm:p-6 border border-[#E7DFD5] shadow-xs space-y-4">
	<div class="flex items-center justify-between">
		<h3 class="text-base font-semibold font-display text-[#7A2222] flex items-center gap-2">
			<Cpu class="w-4 h-4 text-[#7A2222]" /> Configurazione Ollama & Modello Predefinito
		</h3>
		{#if $ollamaStatusStore.active}
			<Badge variant="green">Attivo su {$ollamaStatusStore.url}</Badge>
		{:else}
			<Badge variant="red">Non Rilevato</Badge>
		{/if}
	</div>

	<div class="space-y-3">
		<!-- Host URL -->
		<div>
			<label class="text-xs font-bold text-[#1C1917] block mb-1">
				Porta / Host Ollama:
			</label>
			<input
				type="text"
				bind:value={customUrl}
				placeholder="http://localhost:11434"
				class="w-full bg-[#FAF6F0] border border-[#E7DFD5] rounded-xl px-3 py-2 text-xs text-[#1C1917] focus:outline-none focus:ring-2 focus:ring-[#7A2222]/30 focus:border-[#7A2222] font-mono"
			/>
		</div>

		<!-- Default Model Selector -->
		<div>
			<label class="text-xs font-bold text-[#1C1917] block mb-1 flex items-center gap-1.5">
				<Bot class="w-3.5 h-3.5 text-[#7A2222]" /> Modello Ollama Predefinito:
			</label>
			{#if models.length === 0}
				<p class="text-xs text-rose-700 italic">Nessun modello installato su Ollama.</p>
			{:else}
				<div class="relative">
					<select
						bind:value={defaultModel}
						class="w-full appearance-none bg-[#FAF6F0] border border-[#E7DFD5] rounded-xl px-3 py-2 text-xs text-[#1C1917] font-mono font-bold focus:outline-none focus:ring-2 focus:ring-[#7A2222]/30 focus:border-[#7A2222] pr-8 cursor-pointer"
					>
						{#each models as m}
							<option value={m}>{m}</option>
						{/each}
					</select>
					<ChevronDown class="w-3.5 h-3.5 text-[#78716C] absolute right-2.5 top-1/2 -translate-y-1/2 pointer-events-none" />
				</div>
			{/if}
			<p class="text-[11px] text-[#78716C] mt-1">
				Questo modello verrà selezionato automaticamente come prima scelta in tutte le analisi e verifiche.
			</p>
		</div>

		<!-- Submit Button -->
		<div class="pt-2 flex items-center justify-between">
			<Button variant="primary" size="md" onclick={saveOllamaConfig} disabled={saving}>
				{saving ? 'Salvataggio...' : 'Salva Impostazioni Ollama'}
			</Button>
			{#if message}
				<p class="text-xs font-semibold text-emerald-700 flex items-center gap-1">
					<CheckCircle class="w-3.5 h-3.5 text-emerald-600" /> {message}
				</p>
			{/if}
		</div>
	</div>

	{#if !$ollamaStatusStore.active}
		<div class="mt-2 p-3.5 rounded-xl bg-amber-50 border border-amber-200 text-xs text-amber-900">
			<strong class="font-bold flex items-center gap-1.5 mb-1 text-amber-950">
				<AlertTriangle class="w-4 h-4 text-amber-700" /> Guida Installazione Ollama:
			</strong>
			<ul class="list-disc list-inside space-y-1 text-amber-800">
				<li>macOS: <code>brew install ollama</code> oppure scarica da <a href="https://ollama.com" target="_blank" class="underline font-semibold">ollama.com</a></li>
				<li>Linux: <code>curl -fsSL https://ollama.com/install.sh | sh</code></li>
				<li>Windows: Scarica l'installer ufficiale da <a href="https://ollama.com/download/windows" target="_blank" class="underline font-semibold">ollama.com/download/windows</a></li>
			</ul>
		</div>
	{/if}
</div>
