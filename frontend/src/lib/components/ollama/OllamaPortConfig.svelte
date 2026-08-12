<script lang="ts">
	import { settingsStore, fetchSettings, API_BASE } from '$lib/stores/appState';
	import { ollamaStatusStore, fetchOllamaStatus } from '$lib/stores/ollamaStore';
	import Button from '$lib/components/ui/Button.svelte';
	import Badge from '$lib/components/ui/Badge.svelte';
	import { Cpu, CheckCircle, AlertTriangle } from 'lucide-svelte';

	let customUrl = $state($settingsStore.ollama_url || 'http://localhost:11434');
	let saving = $state(false);
	let message = $state('');

	async function saveOllamaUrl() {
		saving = true;
		message = '';
		try {
			const res = await fetch(`${API_BASE}/settings`, {
				method: 'POST',
				headers: { 'Content-Type': 'application/json' },
				body: JSON.stringify({ ollama_url: customUrl })
			});
			if (res.ok) {
				await fetchSettings();
				await fetchOllamaStatus();
				message = 'Porta/Host Ollama aggiornata con successo!';
			}
		} catch (e) {
			message = "Errore durante l'aggiornamento.";
		} finally {
			saving = false;
		}
	}
</script>

<div class="bg-white rounded-2xl p-5 sm:p-6 border border-[#E7DFD5] shadow-xs">
	<div class="flex items-center justify-between mb-3">
		<h3 class="text-base font-semibold font-display text-[#7A2222] flex items-center gap-2">
			<Cpu class="w-4 h-4 text-[#7A2222]" /> Configurazione Porta & Host Ollama
		</h3>
		{#if $ollamaStatusStore.active}
			<Badge variant="green">Attivo su {$ollamaStatusStore.url}</Badge>
		{:else}
			<Badge variant="red">Non Rilevato</Badge>
		{/if}
	</div>

	<p class="text-xs text-[#78716C] mb-4">
		Puoi impostare una porta o un host personalizzato (es. <code>http://localhost:11435</code> o IP locale) se Ollama gira su un servizio o porta diversa.
	</p>

	<div class="flex items-center gap-3">
		<input
			type="text"
			bind:value={customUrl}
			placeholder="http://localhost:11434"
			class="flex-1 bg-[#FAF6F0] border border-[#E7DFD5] rounded-xl px-3 py-2 text-xs text-[#1C1917] focus:outline-none focus:ring-2 focus:ring-[#7A2222]/30 focus:border-[#7A2222] font-mono"
		/>
		<Button variant="primary" size="md" onclick={saveOllamaUrl} disabled={saving}>
			{saving ? 'Salvataggio...' : 'Applica & Testa'}
		</Button>
	</div>

	{#if message}
		<p class="text-xs mt-2 font-semibold text-emerald-700">{message}</p>
	{/if}

	{#if !$ollamaStatusStore.active}
		<div class="mt-4 p-3.5 rounded-xl bg-amber-50 border border-amber-200 text-xs text-amber-900">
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
