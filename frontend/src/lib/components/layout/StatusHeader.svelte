<script lang="ts">
	import { serverStatusStore, fetchServerStatus } from '$lib/stores/appState';
	import Badge from '$lib/components/ui/Badge.svelte';
	import Button from '$lib/components/ui/Button.svelte';

	let loading = $state(false);

	async function refresh() {
		loading = true;
		await fetchServerStatus();
		loading = false;
	}
</script>

<div class="bg-[#FAF6F0] border-b border-[#E7DFD5] px-4 lg:px-8 py-2 text-xs flex flex-wrap items-center justify-between gap-3">
	<div class="flex items-center gap-4 text-[#78716C]">
		<span>
			Server Target: <strong class="text-[#1C1917] font-mono">{$serverStatusStore.server_url}</strong>
		</span>
		<span>
			Stato Auth:
			{#if $serverStatusStore.has_token}
				<Badge variant="green">Autenticato (Token Presente)</Badge>
			{:else}
				<Badge variant="stone">Modalità Guest (Token non inserito)</Badge>
			{/if}
		</span>
	</div>

	<div class="flex items-center gap-2">
		<Button variant="outline" size="sm" onclick={refresh} disabled={loading}>
			{#if loading}
				<span>Aggiornamento...</span>
			{:else}
				<span>Verifica Connessione</span>
			{/if}
		</Button>
	</div>
</div>
