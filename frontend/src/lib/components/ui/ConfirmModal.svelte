<script lang="ts">
	import { AlertTriangle, Trash2, X, RefreshCw } from 'lucide-svelte';
	import Button from './Button.svelte';

	interface Props {
		open?: boolean;
		title?: string;
		message?: string;
		warningNote?: string;
		confirmText?: string;
		cancelText?: string;
		loading?: boolean;
		onconfirm?: () => void;
		oncancel?: () => void;
	}

	let {
		open = false,
		title = 'Conferma Riesecuzione Task',
		message = "La riesecuzione del task cancellerà tutti gli articoli acquisiti ed i log precedenti e riavvierà il download da zero.",
		warningNote = "Questa operazione azzera i dati memorizzati in locale per l'attività selezionata.",
		confirmText = 'Sì, Azzera e Riesegui',
		cancelText = 'Annulla',
		loading = false,
		onconfirm,
		oncancel
	}: Props = $props();
</script>

{#if open}
	<!-- Backdrop -->
	<div
		class="fixed inset-0 bg-stone-900/60 backdrop-blur-sm z-50 flex items-center justify-center p-4 transition-all duration-200"
		onclick={(e) => { if (e.target === e.currentTarget) oncancel?.(); }}
		onkeydown={(e) => e.key === 'Escape' && oncancel?.()}
		role="dialog"
		aria-modal="true"
		tabindex="-1"
	>
		<!-- Modal Card -->
		<div
			class="bg-white rounded-3xl border border-[#E7DFD5] shadow-2xl max-w-md w-full overflow-hidden transform transition-all duration-200 scale-100 animate-in fade-in zoom-in-95"
		>
			<!-- Header -->
			<div class="p-6 pb-4 border-b border-[#E7DFD5] bg-[#FAF6F0] flex items-start justify-between gap-4">
				<div class="flex items-center gap-3">
					<div class="p-2.5 bg-rose-100 text-rose-700 rounded-2xl border border-rose-200 shadow-2xs">
						<AlertTriangle class="w-5 h-5 text-rose-700" />
					</div>
					<div>
						<h3 class="font-bold text-base text-[#1C1917] font-display leading-snug">{title}</h3>
						<p class="text-xs text-[#78716C]">Azione irreversibile sui dati locali</p>
					</div>
				</div>
				<button
					onclick={oncancel}
					class="text-[#78716C] hover:text-[#1C1917] p-1 rounded-xl hover:bg-stone-200/50 transition-colors cursor-pointer"
					aria-label="Chiudi"
				>
					<X class="w-4 h-4" />
				</button>
			</div>

			<!-- Body -->
			<div class="p-6 space-y-4 text-xs leading-relaxed text-[#57534E]">
				<p class="text-[#1C1917] font-medium text-sm">
					{message}
				</p>

				{#if warningNote}
					<div class="p-3.5 bg-amber-50 border border-amber-200/80 rounded-2xl text-amber-900 flex items-start gap-2.5 shadow-2xs">
						<Trash2 class="w-4 h-4 text-amber-700 shrink-0 mt-0.5" />
						<div class="space-y-0.5">
							<strong class="font-bold block text-amber-950">Attenzione alla perdita dati:</strong>
							<span>{warningNote}</span>
						</div>
					</div>
				{/if}
			</div>

			<!-- Footer -->
			<div class="p-4 border-t border-[#E7DFD5] bg-[#FAF6F0] flex items-center justify-end gap-2.5">
				<Button variant="outline" size="sm" onclick={oncancel} disabled={loading}>
					{cancelText}
				</Button>
				<Button variant="danger" size="sm" onclick={onconfirm} disabled={loading}>
					{#if loading}
						<RefreshCw class="w-3.5 h-3.5 animate-spin" />
						In corso...
					{:else}
						<RefreshCw class="w-3.5 h-3.5" />
						{confirmText}
					{/if}
				</Button>
			</div>
		</div>
	</div>
{/if}
