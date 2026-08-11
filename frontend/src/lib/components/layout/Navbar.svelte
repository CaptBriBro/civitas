<script lang="ts">
	import { page } from '$app/stores';
	import { serverStatusStore } from '$lib/stores/appState';
	import Badge from '$lib/components/ui/Badge.svelte';

	$: currentPath = $page.url.pathname;

	const navItems = [
		{ href: '/', label: 'Dashboard' },
		{ href: '/activities', label: 'Attività Civitas' },
		{ href: '/ollama', label: 'Ollama & HW' },
		{ href: '/playground', label: 'Playground & Prompt' },
		{ href: '/proposals', label: 'Proposte' },
		{ href: '/settings', label: 'Impostazioni' }
	];
</script>

<header class="sticky top-0 z-40 bg-[#FAF6F0]/90 backdrop-blur-md border-b border-[#E7DFD5] px-4 lg:px-8 py-3 flex items-center justify-between transition-all">
	<!-- Logo NovaCivitas -->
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

	<!-- Status Badge & Mode -->
	<div class="flex items-center gap-3">
		{#if $serverStatusStore.mode === 'dev'}
			<Badge variant="amber">DEV Mode (Backend Locale)</Badge>
		{:else}
			<Badge variant="terracotta">REMOTE Mode</Badge>
		{/if}

		{#if $serverStatusStore.connected}
			<span class="w-2.5 h-2.5 rounded-full bg-emerald-500 animate-pulse" title="Server Civitas Connesso"></span>
		{:else}
			<span class="w-2.5 h-2.5 rounded-full bg-rose-500" title="Server Disconnesso"></span>
		{/if}
	</div>
</header>
