<script lang="ts">
	import '../app.css';
	import Header from '$lib/components/layout/Header.svelte';
	import Sidebar from '$lib/components/layout/Sidebar.svelte';
	import { onMount } from 'svelte';
	import { fetchSettings, fetchServerStatus } from '$lib/stores/appState';
	import { fetchOllamaStatus } from '$lib/stores/ollamaStore';

	interface Props {
		children?: any;
	}
	let { children }: Props = $props();

	onMount(() => {
		fetchSettings();
		fetchServerStatus();
		fetchOllamaStatus();
	});
</script>

<div class="min-h-screen flex flex-col bg-[#FAF6F0] text-[#1C1917] font-sans">
	<Header />

	<div class="flex-1 flex">
		<Sidebar />
		<main class="flex-1 min-w-0 p-4 lg:p-8">
			{@render children?.()}
		</main>
	</div>

	<footer class="border-t border-[#E7DFD5] py-4 text-center text-xs text-[#78716C] bg-[#FAF6F0]">
		NovaCivitas Client Workspace — Piattaforma Collaborativa di Conoscenza Giuridica
	</footer>
</div>
