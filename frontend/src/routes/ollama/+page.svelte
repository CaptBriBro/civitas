<script lang="ts">
	import OllamaPortConfig from '$lib/components/ollama/OllamaPortConfig.svelte';
	import HwBenchmarkWidget from '$lib/components/ollama/HwBenchmarkWidget.svelte';
	import ModelList from '$lib/components/ollama/ModelList.svelte';
	import ModelCatalog from '$lib/components/ollama/ModelCatalog.svelte';
</script>

<div class="space-y-6 max-w-6xl mx-auto">
	<div>
		<h1 class="text-2xl font-bold font-display text-[#7A2222]">Gestore Ollama & Hardware Benchmark</h1>
		<p class="text-xs text-[#78716C] mt-1">
			Verifica lo stato di Ollama, configura la porta custom, scopri quali modelli LLM si adattano meglio alla potenza del tuo computer e scaricali in un click.
		</p>
	</div>

	<div class="grid grid-cols-1 lg:grid-cols-2 gap-6">
		<OllamaPortConfig />
		<HwBenchmarkWidget />
	</div>

	<ModelList />

	<ModelCatalog />
</div>
