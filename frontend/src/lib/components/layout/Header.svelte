<script lang="ts">
	import { serverStatusStore, fetchServerStatus } from '$lib/stores/appState';
	import { Search, Server, Cpu, Key, RefreshCw, User } from 'lucide-svelte';
	import Badge from '$lib/components/ui/Badge.svelte';

	let loading = false;

	async function refresh() {
		loading = true;
		await fetchServerStatus();
		loading = false;
	}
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
				<span class="w-2.5 h-2.5 rounded-full bg-emerald-500 animate-pulse" title="Server Connesso"></span>
			{:else}
				<span class="w-2.5 h-2.5 rounded-full bg-rose-500" title="Server Disconnesso"></span>
			{/if}
		</div>

		<button on:click={refresh} class="p-1 text-[#78716C] hover:text-[#7A2222] transition-colors" title="Aggiorna Stato">
			<RefreshCw class="w-3.5 h-3.5 {loading ? 'animate-spin' : ''}" />
		</button>
	</div>

	<!-- User Auth Status -->
	<div class="flex items-center gap-3">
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
