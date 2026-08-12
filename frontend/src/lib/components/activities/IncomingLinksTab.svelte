<script lang="ts">
	let { items } = $props();
</script>

<div class="space-y-4">
	<div class="p-4 bg-amber-50 rounded-2xl border border-amber-300 text-xs text-amber-950 space-y-1">
		<span class="font-bold block">⚡ Impatto di questo Task sui Collegamenti del Sistema:</span>
		<p>Questo task scaricato aggiorna e sana i seguenti <strong>{items.length} collegamenti</strong> in attesa presenti in altri atti normativi del tuo workspace:</p>
	</div>

	<div class="space-y-2">
		{#each items as item}
			<div class="p-4 rounded-2xl bg-white border border-[#E7DFD5] shadow-2xs flex items-center justify-between gap-4 text-xs">
				<div class="space-y-1">
					<div class="flex items-center gap-2">
						<span class="font-bold text-[#7A2222] font-display">{item.target_article}</span>
						<span class="text-[#78716C] font-mono">({item.other_task_title})</span>
						{#if item.source_law_article}
							<span class="px-2 py-0.5 text-[10px] font-bold rounded-md bg-emerald-100 text-emerald-950 border border-emerald-300">
								← disposto da {item.source_law_article}
							</span>
						{:else}
							<span class="px-2 py-0.5 text-[10px] font-bold rounded-md bg-amber-100 text-amber-950 border border-amber-300">
								Collegato alla Legge
							</span>
						{/if}
					</div>
					<p class="text-[#57534E] font-serif">{item.reason}</p>
				</div>
				<span class="text-[10px] font-mono font-bold bg-emerald-100 text-emerald-950 px-2.5 py-1 rounded-lg border border-emerald-300 shrink-0">
					⚡ Sanato
				</span>
			</div>
		{/each}
	</div>
</div>
