<script lang="ts">
	import { onMount } from 'svelte';
	import { serverStatusStore, fetchServerStatus } from '$lib/stores/appState';
	import { RefreshCw, Server, Key, User } from 'lucide-svelte';
	import Badge from '$lib/components/ui/Badge.svelte';

	let loading = $state(false);

	async function refresh() {
		loading = true;
		await fetchServerStatus();
		loading = false;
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
