<script lang="ts">
	import { onMount } from 'svelte';
	import {
		modelCatalogStore,
		fetchModelCatalog,
		fetchOllamaStatus,
		hwBenchmarkStore,
		fetchHwBenchmark,
		type CatalogModel
	} from '$lib/stores/ollamaStore';
	import { API_BASE } from '$lib/stores/appState';
	import Button from '$lib/components/ui/Button.svelte';
	import Badge from '$lib/components/ui/Badge.svelte';
	import { Download, Check, Filter, Sparkles, RefreshCw, CheckCircle2, ShieldAlert } from 'lucide-svelte';

	let activeCategory = $state('Tutti');
	let categories = ['Tutti', 'Generale', 'Ragionamento', 'Codice', 'Embedding'];
	let activeCompatFilter = $state<'all' | 'compatible' | 'incompatible'>('all');

	let downloadingModel = $state<string | null>(null);
	let pullResult = $state('');
	let pullSuccess = $state(false);

	onMount(() => {
		fetchModelCatalog();
		if (!$hwBenchmarkStore) {
			fetchHwBenchmark();
		}
	});

	function getHardwareCompatibility(paramsStr: string, nameStr: string) {
		const totalRam = $hwBenchmarkStore?.ram_total_gb || 16;
		const lower = (nameStr + ' ' + paramsStr).toLowerCase();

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

		const compatible = totalRam >= reqRam;
		return { compatible, reqRam, totalRam };
	}

	let filteredModels = $derived($modelCatalogStore.filter((m) => {
		const matchesCategory = activeCategory === 'Tutti' || m.category === activeCategory;
		const hw = getHardwareCompatibility(m.params, m.name);

		let matchesCompat = true;
		if (activeCompatFilter === 'compatible') {
			matchesCompat = hw.compatible;
		} else if (activeCompatFilter === 'incompatible') {
			matchesCompat = !hw.compatible;
		}

		return matchesCategory && matchesCompat;
	}));

	let compatibleCount = $derived($modelCatalogStore.filter(m => getHardwareCompatibility(m.params, m.name).compatible).length);
	let incompatibleCount = $derived($modelCatalogStore.filter(m => !getHardwareCompatibility(m.params, m.name).compatible).length);

	async function pullCatalogModel(modelName: string) {
		downloadingModel = modelName;
		pullResult = `Avvio del download di '${modelName}'... Questa operazione può richiedere diversi minuti.`;
		pullSuccess = false;

		try {
			const res = await fetch(`${API_BASE}/ollama/pull`, {
				method: 'POST',
				headers: { 'Content-Type': 'application/json' },
				body: JSON.stringify({ model_name: modelName })
			});
			const data = await res.json();
			if (res.ok) {
				pullResult = data.message || `Modello '${modelName}' scaricato con successo!`;
				pullSuccess = true;
				await fetchOllamaStatus();
				await fetchModelCatalog();
			} else {
				pullResult = `Errore: ${data.detail || 'Impossibile completare il download'}`;
				pullSuccess = false;
			}
		} catch (e) {
			pullResult = `Errore di connessione: ${String(e)}`;
			pullSuccess = false;
		} finally {
			downloadingModel = null;
		}
	}
</script>

<div class="bg-white rounded-2xl p-5 sm:p-6 border border-[#E7DFD5] shadow-xs">
	<div class="flex flex-col sm:flex-row sm:items-center justify-between gap-4 mb-4">
		<div>
			<div class="flex items-center gap-2">
				<Sparkles class="w-4 h-4 text-[#7A2222]" />
				<h3 class="text-base font-semibold font-display text-[#7A2222]">Catalogo Modelli Raccomandati</h3>
			</div>
			<p class="text-xs text-[#78716C] mt-0.5">
				Filtra e scarica i modelli LLM. RAM di sistema rilevata: <strong class="text-[#7A2222]">{$hwBenchmarkStore?.ram_total_gb || 16} GB</strong>.
			</p>
		</div>

		<button
			onclick={() => {
				fetchModelCatalog();
				fetchHwBenchmark();
			}}
			class="inline-flex items-center gap-1.5 px-3 py-1.5 text-xs text-[#57534E] hover:text-[#7A2222] bg-[#FAF6F0] hover:bg-[#F5EBE6] rounded-xl border border-[#E7DFD5] transition-all self-start sm:self-auto font-medium"
		>
			<RefreshCw class="w-3.5 h-3.5" />
			Aggiorna Stato
		</button>
	</div>

	<!-- Filters Row: Hardware & Category -->
	<div class="space-y-3 mb-5 pb-4 border-b border-[#E7DFD5]/60">
		
		<!-- Hardware Compatibility Filter -->
		<div class="flex items-center gap-2 flex-wrap">
			<span class="text-xs font-semibold text-[#1C1917] shrink-0">Filtra per Requisiti PC:</span>
			<button
				onclick={() => (activeCompatFilter = 'all')}
				class="px-3 py-1 rounded-xl text-xs font-semibold transition-all {activeCompatFilter === 'all' ? 'bg-[#7A2222] text-white shadow-xs' : 'bg-[#FAF6F0] text-[#57534E] hover:bg-[#F5EBE6] border border-[#E7DFD5]'}"
			>
				Tutti ({$modelCatalogStore.length})
			</button>

			<button
				onclick={() => (activeCompatFilter = 'compatible')}
				class="px-3 py-1 rounded-xl text-xs font-semibold transition-all flex items-center gap-1.5 {activeCompatFilter === 'compatible' ? 'bg-emerald-700 text-white shadow-xs' : 'bg-emerald-50 text-emerald-800 hover:bg-emerald-100 border border-emerald-300'}"
			>
				<CheckCircle2 class="w-3 h-3" />
				🟢 Compatibili ({compatibleCount})
			</button>

			<button
				onclick={() => (activeCompatFilter = 'incompatible')}
				class="px-3 py-1 rounded-xl text-xs font-semibold transition-all flex items-center gap-1.5 {activeCompatFilter === 'incompatible' ? 'bg-purple-800 text-white shadow-xs' : 'bg-purple-50 text-purple-900 hover:bg-purple-100 border border-purple-300'}"
			>
				<ShieldAlert class="w-3 h-3" />
				🟣 Risorse Insufficienti ({incompatibleCount})
			</button>
		</div>

		<!-- Category Filters -->
		<div class="flex flex-wrap items-center gap-1.5 pt-1">
			<span class="text-xs font-semibold text-[#1C1917] shrink-0 mr-1">Categoria:</span>
			{#each categories as cat}
				<button
					onclick={() => (activeCategory = cat)}
					class="px-2.5 py-1 rounded-lg text-xs font-semibold transition-all flex items-center gap-1 {activeCategory === cat ? 'bg-[#57534E] text-white shadow-xs' : 'bg-[#FAF6F0] text-[#57534E] hover:bg-[#F5EBE6] hover:text-[#7A2222] border border-[#E7DFD5]'}"
				>
					{#if activeCategory === cat}
						<Filter class="w-3 h-3" />
					{/if}
					{cat}
				</button>
			{/each}
		</div>

	</div>

	<!-- Status / Feedback Banner -->
	{#if pullResult}
		<div
			class="text-xs mb-5 p-3 rounded-xl border font-mono flex items-start justify-between gap-3 {pullSuccess ? 'bg-emerald-50 text-emerald-800 border-emerald-200' : downloadingModel ? 'bg-amber-50 text-amber-900 border-amber-200' : 'bg-rose-50 text-rose-800 border-rose-200'}"
		>
			<div class="flex items-center gap-2">
				{#if downloadingModel}
					<RefreshCw class="w-3.5 h-3.5 animate-spin shrink-0 text-amber-700" />
				{:else if pullSuccess}
					<Check class="w-3.5 h-3.5 shrink-0 text-emerald-600" />
				{/if}
				<span>{pullResult}</span>
			</div>
			<button onclick={() => (pullResult = '')} class="text-xs opacity-60 hover:opacity-100 font-sans">✕</button>
		</div>
	{/if}

	<!-- Models Catalog Grid -->
	{#if filteredModels.length > 0}
		<div class="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
			{#each filteredModels as m}
				{@const hw = getHardwareCompatibility(m.params, m.name)}
				<div
					class="p-4 rounded-xl border transition-all flex flex-col justify-between {m.installed ? 'bg-emerald-50/30 border-emerald-200' : hw.compatible ? 'bg-[#FAF6F0] border-[#E7DFD5] hover:bg-white hover:border-[#7A2222]/40 shadow-xs' : 'bg-purple-50/30 border-purple-200 hover:bg-purple-50/60 shadow-xs'}"
				>
					<div>
						<div class="flex items-start justify-between gap-2 mb-2">
							<div>
								<span class="font-mono text-xs font-bold text-[#7A2222] block">{m.name}</span>
								<div class="flex items-center gap-1.5 mt-1">
									<span class="text-[10px] font-semibold px-2 py-0.5 rounded-md bg-[#F5EBE6] text-[#7A2222] border border-[#E7DFD5]">{m.params}</span>
									<span class="text-[10px] text-[#78716C] font-mono">{m.size}</span>
								</div>
							</div>

							<!-- Badges for Status & Compatibility -->
							<div class="flex flex-col items-end gap-1">
								{#if m.installed}
									<Badge variant="green">
										<CheckCircle2 class="w-3 h-3 inline mr-1" /> Installato
									</Badge>
								{/if}

								{#if hw.compatible}
									<Badge variant="green">
										<Check class="w-3 h-3 inline mr-1" /> Compatibile
									</Badge>
								{:else}
									<Badge variant="purple">
										<ShieldAlert class="w-3 h-3 inline mr-1" /> Risorse Insufficienti
									</Badge>
								{/if}
							</div>
						</div>

						<p class="text-xs text-[#57534E] leading-relaxed mb-3">{m.description}</p>
					</div>

					<div class="pt-2.5 border-t border-[#E7DFD5]/60 flex items-center justify-between">
						{#if m.installed}
							<span class="text-[11px] text-emerald-700 font-semibold flex items-center gap-1">
								<CheckCircle2 class="w-3.5 h-3.5 text-emerald-600" /> Pronto all'uso
							</span>
						{:else}
							<Button
								variant={hw.compatible ? 'primary' : 'outline'}
								size="sm"
								onclick={() => pullCatalogModel(m.name)}
								disabled={downloadingModel !== null}
							>
								{#if downloadingModel === m.name}
									<RefreshCw class="w-3 h-3 animate-spin" />
									Scarico...
								{:else}
									<Download class="w-3 h-3" />
									{hw.compatible ? 'Scarica Modello' : 'Scarica Comunque'}
								{/if}
							</Button>
						{/if}

						<span class="text-[10px] font-mono text-[#78716C]">RAM: ~{hw.reqRam}GB</span>
					</div>
				</div>
			{/each}
		</div>
	{:else}
		<p class="text-xs text-[#78716C] italic text-center py-8 bg-[#FAF6F0] rounded-xl border border-[#E7DFD5]">Nessun modello trovato con i filtri selezionati.</p>
	{/if}
</div>
