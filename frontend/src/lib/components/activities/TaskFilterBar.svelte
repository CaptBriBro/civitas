<script lang="ts">
	import { Search, Filter, BookOpen, Sparkles, RefreshCw } from 'lucide-svelte';
	
	let {
		activeFilter = $bindable(),
		activeTypeFilter = $bindable(),
		taskSearchQuery = $bindable(),
		totalCount,
		filteredCount,
		pendingCount,
		completedCount,
		submittedCount,
		downloadTypeCount,
		mentionsTypeCount,
		updatesTypeCount
	} = $props();
</script>

<div class="bg-[#FAF6F0] p-4 rounded-2xl border border-[#E7DFD5] space-y-3">
	<!-- Top Row: Search & Counts Summary -->
	<div class="flex flex-col sm:flex-row items-center justify-between gap-3">
		<div class="relative w-full sm:w-80">
			<Search class="w-3.5 h-3.5 text-[#78716C] absolute left-3 top-1/2 -translate-y-1/2" />
			<input
				type="text"
				placeholder="Cerca attività per titolo o codice..."
				bind:value={taskSearchQuery}
				class="w-full pl-8 pr-3 py-1.5 text-xs bg-white rounded-xl border border-[#E7DFD5] focus:outline-none focus:border-[#7A2222]"
			/>
		</div>

		<div class="text-xs text-[#78716C] font-mono">
			Mostrando <strong class="text-[#7A2222] font-bold">{filteredCount}</strong> su {totalCount} attività
		</div>
	</div>

	<!-- Second Row: Type Filters & Status Filters -->
	<div class="flex flex-col lg:flex-row items-start lg:items-center justify-between gap-3 pt-3 border-t border-[#E7DFD5]/60">
		<!-- Task Type Filters (Scaricamento, Menzioni, Aggiornamenti) -->
		<div class="flex items-center gap-1.5 overflow-x-auto w-full lg:w-auto pb-1 lg:pb-0">
			<span class="text-xs font-bold text-[#7A2222] font-display mr-1 shrink-0 flex items-center gap-1">
				<Filter class="w-3 h-3" /> Tipologia:
			</span>

			<button
				onclick={() => (activeTypeFilter = 'all')}
				class="px-2.5 py-1 rounded-xl text-xs font-semibold transition-all whitespace-nowrap {activeTypeFilter === 'all' ? 'bg-[#7A2222] text-white shadow-xs' : 'bg-white text-[#57534E] hover:bg-[#F5EBE6] border border-[#E7DFD5]'}"
			>
				Tutte ({totalCount})
			</button>

			<button
				onclick={() => (activeTypeFilter = 'DOWNLOAD_ARTICLES')}
				class="px-2.5 py-1 rounded-xl text-xs font-semibold transition-all whitespace-nowrap flex items-center gap-1 {activeTypeFilter === 'DOWNLOAD_ARTICLES' ? 'bg-[#7A2222] text-white shadow-xs' : 'bg-white text-[#57534E] hover:bg-[#F5EBE6] border border-[#E7DFD5]'}"
			>
				<BookOpen class="w-3 h-3 text-amber-600" />
				Scaricamento Articoli ({downloadTypeCount})
			</button>

			<button
				onclick={() => (activeTypeFilter = 'GENERATE_MENTIONS')}
				class="px-2.5 py-1 rounded-xl text-xs font-semibold transition-all whitespace-nowrap flex items-center gap-1 {activeTypeFilter === 'GENERATE_MENTIONS' ? 'bg-indigo-700 text-white shadow-xs' : 'bg-white text-[#57534E] hover:bg-indigo-50 border border-[#E7DFD5]'}"
			>
				<Sparkles class="w-3 h-3 text-indigo-600" />
				Menzioni & Grafo ({mentionsTypeCount})
			</button>

			<button
				onclick={() => (activeTypeFilter = 'CHECK_UPDATES')}
				class="px-2.5 py-1 rounded-xl text-xs font-semibold transition-all whitespace-nowrap flex items-center gap-1 {activeTypeFilter === 'CHECK_UPDATES' ? 'bg-sky-700 text-white shadow-xs' : 'bg-white text-[#57534E] hover:bg-sky-50 border border-[#E7DFD5]'}"
			>
				<RefreshCw class="w-3 h-3 text-sky-600" />
				Verifica Fonti ({updatesTypeCount})
			</button>
		</div>

		<!-- Status Filters (In Attesa, Elaborate, Sottomesse) -->
		<div class="flex items-center gap-1.5 overflow-x-auto w-full lg:w-auto">
			<span class="text-xs font-semibold text-[#1C1917] mr-1 shrink-0">Stato:</span>

			<button
				onclick={() => (activeFilter = 'all')}
				class="px-2.5 py-1 rounded-xl text-xs font-semibold transition-all whitespace-nowrap {activeFilter === 'all' ? 'bg-[#1C1917] text-white shadow-xs' : 'bg-white text-[#57534E] hover:bg-[#F5EBE6] border border-[#E7DFD5]'}"
			>
				Tutti
			</button>

			<button
				onclick={() => (activeFilter = 'pending')}
				class="px-2.5 py-1 rounded-xl text-xs font-semibold transition-all whitespace-nowrap {activeFilter === 'pending' ? 'bg-amber-700 text-white shadow-xs' : 'bg-amber-50 text-amber-900 border border-amber-300'}"
			>
				In Attesa ({pendingCount})
			</button>

			<button
				onclick={() => (activeFilter = 'completed')}
				class="px-2.5 py-1 rounded-xl text-xs font-semibold transition-all whitespace-nowrap {activeFilter === 'completed' ? 'bg-emerald-700 text-white shadow-xs' : 'bg-emerald-50 text-emerald-900 border border-emerald-300'}"
			>
				Elaborate ({completedCount})
			</button>

			<button
				onclick={() => (activeFilter = 'submitted')}
				class="px-2.5 py-1 rounded-xl text-xs font-semibold transition-all whitespace-nowrap {activeFilter === 'submitted' ? 'bg-blue-700 text-white shadow-xs' : 'bg-blue-50 text-blue-900 border border-blue-300'}"
			>
				Sottomesse ({submittedCount})
			</button>
		</div>
	</div>
</div>
