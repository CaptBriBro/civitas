<script lang="ts">
	import { ollamaStatusStore, fetchOllamaStatus, hwBenchmarkStore, fetchHwBenchmark } from '$lib/stores/ollamaStore';
	import { API_BASE } from '$lib/stores/appState';
	import { onMount } from 'svelte';
	import Button from '$lib/components/ui/Button.svelte';
	import Badge from '$lib/components/ui/Badge.svelte';
	import { Download, CheckCircle2, ShieldAlert } from 'lucide-svelte';

	let newModelName = $state('llama3.2:1b');
	let pulling = $state(false);
	let pullResult = $state('');

	onMount(() => {
		if (!$hwBenchmarkStore) {
			fetchHwBenchmark();
		}
	});

	function getHardwareCompatibility(modelName: string) {
		const totalRam = $hwBenchmarkStore?.ram_total_gb || 16;
		const lower = modelName.toLowerCase();

		let reqRam = 4;
		if (lower.includes('70b')) {
			reqRam = 40;
		} else if (lower.includes('32b') || lower.includes('27b') || lower.includes('24b')) {
			reqRam = 20;
		} else if (lower.includes('14b') || lower.includes('12b')) {
			reqRam = 12;
		} else if (lower.includes('7b') || lower.includes('8b')) {
			reqRam = 8;
		} else {
			reqRam = 4;
		}

		return totalRam >= reqRam;
	}

	async function pullModel() {
		if (!newModelName.trim()) return;
		pulling = true;
		pullResult = 'Download avviato in background...';
		try {
			const res = await fetch(`${API_BASE}/ollama/pull`, {
				method: 'POST',
				headers: { 'Content-Type': 'application/json' },
				body: JSON.stringify({ model_name: newModelName.trim() })
			});
			const data = await res.json();
			if (res.ok) {
				pullResult = data.message || 'Download completato!';
				await fetchOllamaStatus();
			} else {
				pullResult = `Errore: ${data.detail || 'Impossibile scaricare'}`;
			}
		} catch (e) {
			pullResult = `Errore: ${String(e)}`;
		} finally {
			pulling = false;
		}
	}
</script>

<div class="bg-white rounded-2xl p-5 sm:p-6 border border-[#E7DFD5] shadow-xs">
	<h3 class="text-base font-semibold font-display text-[#7A2222] mb-1">Modelli Ollama Installati Locale</h3>
	<p class="text-xs text-[#78716C] mb-4">I modelli attualmente presenti sul tuo computer pronti per essere eseguiti.</p>

	<!-- Model Pull Form -->
	<div class="flex items-center gap-2 mb-6 max-w-xl">
		<input
			type="text"
			bind:value={newModelName}
			placeholder="es. llama3.2:1b, qwen2.5:7b"
			class="flex-1 bg-[#FAF6F0] border border-[#E7DFD5] rounded-xl px-3 py-2 text-xs text-[#1C1917] focus:outline-none focus:ring-2 focus:ring-[#7A2222]/30 focus:border-[#7A2222] font-mono"
		/>
		<Button variant="primary" size="md" onclick={pullModel} disabled={pulling}>
			<Download class="w-3.5 h-3.5" />
			{pulling ? 'Download...' : 'Scarica Modello Custom'}
		</Button>
	</div>

	{#if pullResult}
		<p class="text-xs mb-4 text-[#7A2222] font-mono bg-[#FAF6F0] p-2.5 rounded-xl border border-[#E7DFD5]">{pullResult}</p>
	{/if}

	<!-- Models List -->
	{#if $ollamaStatusStore.models && $ollamaStatusStore.models.length > 0}
		<div class="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-3 gap-3">
			{#each $ollamaStatusStore.models as model}
				{@const compatible = getHardwareCompatibility(model)}
				<div class="flex items-center justify-between p-3 rounded-xl border {compatible ? 'bg-emerald-50/20 border-emerald-200' : 'bg-purple-50/30 border-purple-200'}">
					<span class="font-mono text-xs text-[#7A2222] font-semibold">{model}</span>

					<div class="flex items-center gap-1">
						{#if compatible}
							<Badge variant="green">
								<CheckCircle2 class="w-3 h-3 inline mr-1" /> Compatibile
							</Badge>
						{:else}
							<Badge variant="purple">
								<ShieldAlert class="w-3 h-3 inline mr-1" /> Risorse Insufficienti
							</Badge>
						{/if}
					</div>
				</div>
			{/each}
		</div>
	{:else}
		<p class="text-xs text-[#78716C] italic">Nessun modello trovato in Ollama. Prova a scaricarne uno dal catalogo o inserisci il nome sopra.</p>
	{/if}
</div>
