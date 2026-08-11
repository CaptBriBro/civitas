<script lang="ts">
	import { serverStatusStore } from '$lib/stores/appState';
	import { ollamaStatusStore } from '$lib/stores/ollamaStore';
	import { tasksStore, fetchTasks } from '$lib/stores/activitiesStore';
	import { proposalsStore, fetchProposals } from '$lib/stores/proposalsStore';
	import { onMount } from 'svelte';
	import Card from '$lib/components/ui/Card.svelte';
	import Badge from '$lib/components/ui/Badge.svelte';
	import Button from '$lib/components/ui/Button.svelte';
	import { Server, Cpu, FileText, CheckSquare, Sparkles } from 'lucide-svelte';

	onMount(() => {
		fetchTasks();
		fetchProposals();
	});
</script>

<div class="space-y-6 max-w-6xl mx-auto">
	
	<!-- Hero Welcome Banner NovaCivitas Style -->
	<div class="relative overflow-hidden rounded-2xl bg-white border border-[#E7DFD5] p-6 sm:p-8 shadow-xs">
		<div class="max-w-3xl">
			<Badge variant="terracotta">NovaCivitas Client Workspace v2.1</Badge>
			<h1 class="text-2xl sm:text-3xl font-bold font-display text-[#7A2222] mt-2">
				Piattaforma Collaborativa di Conoscenza Giuridica
			</h1>
			<p class="text-sm text-[#57534E] font-serif italic mt-2 leading-relaxed">
				"NovaCivitas trasforma le fonti giuridiche in una conoscenza strutturata, versionata ed immutabile."
			</p>
			<p class="text-xs text-[#78716C] mt-2 leading-relaxed">
				Lavora in locale su compiti, modelli LLM e bozze di proposte senza obbligo di autenticazione. Effettua l'invio formale delle proposte quando desideri.
			</p>
			<div class="mt-5 flex flex-wrap gap-3">
				<a href="/activities">
					<Button variant="primary" size="md">
						<CheckSquare class="w-4 h-4" /> Esplora Attività Civitas
					</Button>
				</a>
				<a href="/proposals">
					<Button variant="secondary" size="md">
						<FileText class="w-4 h-4" /> Bozzario Proposte
					</Button>
				</a>
			</div>
		</div>
	</div>

	<!-- Quick Status Grid -->
	<div class="grid grid-cols-1 md:grid-cols-3 gap-6">
		<Card title="Server Target Civitas" subtitle="Stato connessione al backend Civitas">
			<div class="mt-2 space-y-3 text-xs">
				<div class="flex items-center justify-between pb-2 border-b border-[#F5EBE6]">
					<span class="text-[#78716C]">Modalità Operativa:</span>
					<Badge variant={$serverStatusStore.mode === 'dev' ? 'amber' : 'terracotta'}>
						{$serverStatusStore.mode.toUpperCase()}
					</Badge>
				</div>
				<div class="flex items-center justify-between pb-2 border-b border-[#F5EBE6]">
					<span class="text-[#78716C]">URL Target Server:</span>
					<span class="font-mono text-[#1C1917] font-semibold text-[11px]">{$serverStatusStore.server_url}</span>
				</div>
				<div class="flex items-center justify-between">
					<span class="text-[#78716C]">Stato Connessione:</span>
					<Badge variant={$serverStatusStore.connected ? 'green' : 'red'}>
						{$serverStatusStore.connected ? 'ONLINE' : 'OFFLINE'}
					</Badge>
				</div>
			</div>
		</Card>

		<Card title="Daemon LLM Ollama" subtitle="Integrazione locale modelli IA">
			<div class="mt-2 space-y-3 text-xs">
				<div class="flex items-center justify-between pb-2 border-b border-[#F5EBE6]">
					<span class="text-[#78716C]">Stato Daemon Ollama:</span>
					<Badge variant={$ollamaStatusStore.active ? 'green' : 'red'}>
						{$ollamaStatusStore.active ? 'ATTIVO' : 'NON RILEVATO'}
					</Badge>
				</div>
				<div class="flex items-center justify-between pb-2 border-b border-[#F5EBE6]">
					<span class="text-[#78716C]">Porta/Host Configurato:</span>
					<span class="font-mono text-[#1C1917] font-semibold text-[11px]">{$ollamaStatusStore.url}</span>
				</div>
				<div class="flex items-center justify-between">
					<span class="text-[#78716C]">Modelli Installati:</span>
					<span class="font-bold text-[#7A2222]">{$ollamaStatusStore.model_count} Modelli</span>
				</div>
			</div>
		</Card>

		<Card title="Bozzario & Attività" subtitle="Riepilogo elementi in lavorazione">
			<div class="mt-2 space-y-3 text-xs">
				<div class="flex items-center justify-between pb-2 border-b border-[#F5EBE6]">
					<span class="text-[#78716C]">Bozze Salvate in Locale:</span>
					<span class="font-bold text-[#7A2222] font-mono">{$proposalsStore.length} Proposte</span>
				</div>
				<div class="flex items-center justify-between">
					<span class="text-[#78716C]">Attività Inserite:</span>
					<span class="font-bold text-emerald-800 font-mono">{$tasksStore.length} Compiti</span>
				</div>
			</div>
		</Card>
	</div>

</div>
