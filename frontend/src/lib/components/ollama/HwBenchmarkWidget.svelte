<script lang="ts">
	import { hwBenchmarkStore, fetchHwBenchmark } from '$lib/stores/ollamaStore';
	import { onMount } from 'svelte';
	import Button from '$lib/components/ui/Button.svelte';
	import Badge from '$lib/components/ui/Badge.svelte';
	import { Activity } from 'lucide-svelte';

	onMount(() => {
		fetchHwBenchmark();
	});
</script>

<div class="bg-white rounded-2xl p-5 sm:p-6 border border-[#E7DFD5] shadow-xs">
	<div class="flex items-center justify-between mb-4">
		<div>
			<h3 class="text-base font-semibold font-display text-[#7A2222] flex items-center gap-2">
				<Activity class="w-4 h-4 text-[#7A2222]" /> Benchmark Hardware Computer
			</h3>
			<p class="text-xs text-[#78716C]">Analisi risorse per consigliarti i modelli LLM adeguati.</p>
		</div>
		<Button variant="outline" size="sm" on:click={fetchHwBenchmark}>Rianalizza</Button>
	</div>

	{#if $hwBenchmarkStore}
		<div class="grid grid-cols-2 sm:grid-cols-4 gap-3 mb-4">
			<div class="bg-[#FAF6F0] p-3 rounded-xl border border-[#E7DFD5]">
				<span class="text-[11px] text-[#78716C] block">RAM Totale</span>
				<span class="text-base font-bold text-[#7A2222] font-mono">{$hwBenchmarkStore.ram_total_gb} GB</span>
			</div>
			<div class="bg-[#FAF6F0] p-3 rounded-xl border border-[#E7DFD5]">
				<span class="text-[11px] text-[#78716C] block">RAM Disponibile</span>
				<span class="text-base font-bold text-emerald-700 font-mono">{$hwBenchmarkStore.ram_available_gb} GB</span>
			</div>
			<div class="bg-[#FAF6F0] p-3 rounded-xl border border-[#E7DFD5]">
				<span class="text-[11px] text-[#78716C] block">CPU Cores</span>
				<span class="text-base font-bold text-indigo-900 font-mono">{$hwBenchmarkStore.cpu_cores} Cores</span>
			</div>
			<div class="bg-[#FAF6F0] p-3 rounded-xl border border-[#E7DFD5]">
				<span class="text-[11px] text-[#78716C] block">Sistema Operativo</span>
				<span class="text-base font-bold text-[#1C1917] uppercase font-mono">{$hwBenchmarkStore.os}</span>
			</div>
		</div>

		<div class="p-3.5 rounded-xl bg-[#F5EBE6] border border-[#E7DFD5]">
			<div class="flex items-center gap-2 mb-1">
				<span class="font-bold text-xs text-[#7A2222]">Raccomandazione AI:</span>
			</div>
			<p class="text-xs text-[#57534E]">{$hwBenchmarkStore.recommendation}</p>
			<div class="flex items-center gap-2 mt-2">
				<span class="text-xs text-[#78716C]">Taglie Modello Adatte:</span>
				{#each $hwBenchmarkStore.recommended_sizes as size}
					<Badge variant="terracotta">{size}</Badge>
				{/each}
			</div>
		</div>
	{:else}
		<p class="text-xs text-[#78716C]">Analisi hardware in corso...</p>
	{/if}
</div>
