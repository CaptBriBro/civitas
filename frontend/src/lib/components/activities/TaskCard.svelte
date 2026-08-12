<script lang="ts">
	import Badge from '$lib/components/ui/Badge.svelte';
	import Button from '$lib/components/ui/Button.svelte';
	import { Eye, Send, RefreshCw, Play } from 'lucide-svelte';

	let {
		task,
		loadingDetailTaskId,
		runningId,
		submittingId,
		onopendetail,
		onexecute,
		oninitsubmit,
		onreset
	} = $props();

	function formatTaskTypeLabel(type: string): string {
		if (type === 'DOWNLOAD_ARTICLES') return 'Scaricamento Articoli';
		if (type === 'GENERATE_MENTIONS') return 'Menzioni & Grafo';
		if (type === 'CHECK_UPDATES') return 'Verifica Fonti';
		return type;
	}
</script>

<div
	onclick={() => onopendetail(task.id)}
	onkeydown={(e) => (e.key === 'Enter' || e.key === ' ') && onopendetail(task.id)}
	role="button"
	tabindex="0"
	class="bg-white rounded-2xl p-5 border border-[#E7DFD5] shadow-xs flex flex-col justify-between hover:border-[#7A2222] cursor-pointer transition-all hover:shadow-md group text-left"
>
	<div>
		<div class="flex items-start justify-between gap-2 mb-2">
			<h3 class="font-bold text-sm text-[#7A2222] font-display leading-snug group-hover:underline">{task.title}</h3>
			<Badge variant="terracotta">{formatTaskTypeLabel(task.task_type)}</Badge>

		</div>

		<p class="text-xs text-[#57534E] mb-4 font-serif italic leading-relaxed">{task.description}</p>
	</div>

	<div class="flex items-center justify-between pt-3 border-t border-[#E7DFD5]/70">
		<div>
			{#if task.status === 'APPROVED'}
				<Badge variant="green">APPROVATA DAL SERVER</Badge>
			{:else if task.status === 'REJECTED'}
				<Badge variant="red">RESPINTA DAL SERVER</Badge>
			{:else if task.status === 'SUBMITTED'}
				<Badge variant="terracotta">SOTTOMESSO (IN REVISIONE)</Badge>
			{:else if task.status === 'COMPLETED'}
				<Badge variant="green">COMPLETATO (100%)</Badge>
			{:else if task.status === 'STALE'}
				<Badge variant="amber">BLOCCATO / INATTIVO ({task.progress}%)</Badge>
			{:else if task.status === 'IN_PROGRESS'}
				<Badge variant="amber">IN ESECUZIONE ({task.progress}%)</Badge>
			{:else}
				<Badge variant="amber">IN ATTESA (0%)</Badge>
			{/if}
		</div>

		<div class="flex items-center gap-1.5">
			<Button variant="outline" size="sm" onclick={(e) => { e.stopPropagation(); onopendetail(task.id); }}>
				{#if loadingDetailTaskId === task.id}
					<RefreshCw class="w-3 h-3 animate-spin text-[#7A2222]" />
				{:else}
					<Eye class="w-3 h-3" />
				{/if}
				Dettaglio
			</Button>

			{#if task.status === 'COMPLETED'}
				<Button
					variant="primary"
					size="sm"
					onclick={(e) => oninitsubmit(task.id, e)}
					disabled={submittingId === task.id}
				>
					<Send class="w-3 h-3" />
					{submittingId === task.id ? 'Invio...' : 'Sottometti'}
				</Button>
			{:else if task.status === 'REJECTED'}
				<Button
					variant="primary"
					size="sm"
					onclick={(e) => oninitsubmit(task.id, e)}
					disabled={submittingId === task.id}
				>
					<RefreshCw class="w-3 h-3" />
					{submittingId === task.id ? 'Invio...' : 'Risottometti'}
				</Button>

			{:else if task.status === 'IN_PROGRESS' || runningId === task.id}
				<Button
					variant="primary"
					size="sm"
					disabled={true}
				>
					<RefreshCw class="w-3 h-3 animate-spin" />
					In corso...
				</Button>
			{:else if task.status === 'STALE' || task.status === 'FAILED' || (task.progress > 0 && task.status !== 'IN_PROGRESS')}
				<Button
					variant="primary"
					size="sm"
					onclick={(e) => onexecute(task.id, true, e)}
					disabled={runningId === task.id}
				>
					<Play class="w-3 h-3" />
					{runningId === task.id ? 'Avvio...' : `Riprendi (${task.progress}%)`}
				</Button>

				<span title="Resetta il task e riparti da 0%">
					<Button
						variant="outline"
						size="sm"
						onclick={(e) => onreset(task.id, e)}
						disabled={runningId === task.id}
					>
						<RefreshCw class="w-3 h-3 text-stone-500" />
					</Button>
				</span>
			{:else if task.status !== 'SUBMITTED' && task.status !== 'APPROVED'}
				<Button
					variant="primary"
					size="sm"
					onclick={(e) => onexecute(task.id, false, e)}
					disabled={runningId === task.id}
				>
					<Play class="w-3 h-3" />
					{runningId === task.id ? 'In corso...' : 'Esegui'}
				</Button>
			{/if}
		</div>

	</div>
</div>
