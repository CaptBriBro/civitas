<script lang="ts">
	import { onMount } from 'svelte';
	import { serverStatusStore, fetchServerStatus } from '$lib/stores/appState';
	import { resetAllTasks } from '$lib/stores/activitiesStore';
	import { RefreshCw, Server, Key, User, RotateCcw, AlertTriangle, X } from 'lucide-svelte';
	import Badge from '$lib/components/ui/Badge.svelte';

	let loading = $state(false);
	let showResetModal = $state(false);
	let resetting = $state(false);

	async function refresh() {
		loading = true;
		await fetchServerStatus();
		loading = false;
	}

	async function confirmResetAll() {
		resetting = true;
		await resetAllTasks();
		resetting = false;
		showResetModal = false;
		window.location.reload();
	}

	onMount(() => {
		fetchServerStatus();
		const interval = setInterval(fetchServerStatus, 2000);
		return () => clearInterval(interval);
	});
</script>

<header class="sticky top-0 z-40 bg-[#FAF6F0]/90 backdrop-blur-md border-b border-[#E7DFD5] px-4 lg:px-8 py-3 flex items-center justify-between transition-all">
	
	<!-- Logo NovaCivitas Client -->
	<div class="flex items-center gap-6">
		<a href="/" class="flex items-center gap-3 group">
			<div class="w-10 h-10 rounded-lg bg-[#7A2222] text-white flex items-center justify-center font-display font-bold text-xl shadow-md group-hover:bg-[#631B1B] transition-colors">
				III
			</div>
			<div>
				<span class="font-display font-bold text-2xl tracking-tight text-[#7A2222] block leading-none">NovaCivitas</span>
				<span class="text-[10px] font-medium tracking-widest text-[#78716C] uppercase block mt-1">Client Workspace</span>
			</div>
		</a>
	</div>

	<!-- Connection Status Banner / Search -->
	<div class="hidden md:flex items-center gap-4 bg-white/80 border border-[#E7DFD5] rounded-xl px-4 py-2 text-xs">
		<div class="flex items-center gap-2">
			<Server class="w-4 h-4 text-[#7A2222]" />
			<span class="text-[#78716C]">Target Server:</span>
			<strong class="font-mono text-[#1C1917]">{$serverStatusStore.server_url}</strong>
		</div>

		<div class="h-4 w-px bg-[#E7DFD5]"></div>

		<div class="flex items-center gap-2">
			{#if $serverStatusStore.mode === 'dev'}
				<Badge variant="amber">DEV Mode (Backend Locale)</Badge>
			{:else}
				<Badge variant="terracotta">REMOTE Mode</Badge>
			{/if}

			{#if $serverStatusStore.connected}
				<span class="w-3 h-3 rounded-full bg-[#10B981] ring-4 ring-[#10B981]/20 animate-pulse" title="Server Backend Raggiungibile (ONLINE)"></span>
			{:else}
				<span class="w-3 h-3 rounded-full bg-[#EF4444] ring-4 ring-[#EF4444]/20" title="Server Backend Non Raggiungibile (OFFLINE)"></span>
			{/if}
		</div>

		<button onclick={refresh} class="p-1 text-[#78716C] hover:text-[#7A2222] transition-colors" title="Aggiorna Stato">
			<RefreshCw class="w-3.5 h-3.5 {loading ? 'animate-spin' : ''}" />
		</button>
	</div>

	<!-- User Auth Status & Reset Button -->
	<div class="flex items-center gap-3">
		<button
			type="button"
			onclick={() => (showResetModal = true)}
			class="px-3 py-1.5 text-xs font-bold rounded-xl bg-rose-100 text-rose-950 border border-rose-300 hover:bg-rose-200 transition-all inline-flex items-center gap-1.5 cursor-pointer shadow-2xs active:scale-95"
			title="Resetta l'intero database locale e ripristina le attività allo stato iniziale"
		>
			<RotateCcw class="w-3.5 h-3.5 text-rose-700" />
			<span>Resetta Tutto</span>
		</button>

		{#if $serverStatusStore.has_token}
			<Badge variant="green">
				<User class="w-3.5 h-3.5 mr-1 inline text-emerald-800" />
				{$serverStatusStore.user?.username || $serverStatusStore.user?.display_name || $serverStatusStore.user?.email || 'Token Autenticato'}
			</Badge>
		{:else}
			<Badge variant="stone">Modalità Guest</Badge>
		{/if}

		<a href="/settings" class="p-2 text-[#78716C] hover:text-[#7A2222] hover:bg-[#F5EBE6] rounded-xl transition-colors" title="Impostazioni Token">
			<Key class="w-5 h-5" />
		</a>
	</div>

</header>

<!-- SVELTE CONFIRMATION MODAL FOR RESET ALL -->
{#if showResetModal}
	<div class="fixed inset-0 z-50 bg-stone-900/60 backdrop-blur-xs flex items-center justify-center p-4 animate-in fade-in duration-200">
		<div class="bg-white rounded-2xl border border-stone-200 shadow-2xl max-w-md w-full p-6 space-y-5 animate-in zoom-in-95 duration-200 relative">
			<button
				type="button"
				onclick={() => (showResetModal = false)}
				class="absolute top-4 right-4 text-stone-400 hover:text-stone-700 transition-colors p-1 rounded-lg hover:bg-stone-100 cursor-pointer"
			>
				<X class="w-5 h-5" />
			</button>

			<div class="flex items-center gap-3 text-rose-700">
				<div class="p-3 bg-rose-100 rounded-xl border border-rose-200">
					<AlertTriangle class="w-6 h-6 text-rose-700" />
				</div>
				<div>
					<h3 class="font-bold text-stone-900 text-lg">Conferma Reset Completo</h3>
					<p class="text-xs text-stone-500 font-medium">Questa azione non può essere annullata</p>
				</div>
			</div>

			<p class="text-sm text-stone-600 leading-relaxed font-serif bg-rose-50/60 p-3.5 rounded-xl border border-rose-100">
				Sei sicuro di voler <strong>resettare l'intero database locale</strong> e cancellare tutte le analisi effettuate e i dati salvati?
				Tutte le attività torneranno allo stato iniziale (0%).
			</p>

			<div class="flex items-center justify-end gap-3 pt-2">
				<button
					type="button"
					onclick={() => (showResetModal = false)}
					disabled={resetting}
					class="px-4 py-2 text-xs font-bold text-stone-600 hover:text-stone-900 hover:bg-stone-100 rounded-xl transition-all cursor-pointer border border-stone-200"
				>
					Annulla
				</button>
				<button
					type="button"
					onclick={confirmResetAll}
					disabled={resetting}
					class="px-4 py-2 text-xs font-bold bg-rose-700 text-white hover:bg-rose-800 rounded-xl transition-all cursor-pointer shadow-md inline-flex items-center gap-2 active:scale-95 disabled:opacity-50"
				>
					{#if resetting}
						<RefreshCw class="w-3.5 h-3.5 animate-spin" />
						Resettando...
					{:else}
						<RotateCcw class="w-3.5 h-3.5" />
						Sì, Resetta Tutto
					{/if}
				</button>
			</div>
		</div>
	</div>
{/if}
