<script lang="ts">
	import Button from '$lib/components/ui/Button.svelte';
	import { KeyRound, X, Eye, EyeOff, Send } from 'lucide-svelte';

	let {
		taskId,
		tokenInput = $bindable(),
		showToken = $bindable(),
		error,
		submittingId,
		onconfirm,
		oncancel
	} = $props();
</script>

<div class="fixed inset-0 z-50 bg-[#1C1917]/50 backdrop-blur-xs flex items-center justify-center p-4">
	<div class="bg-white max-w-md w-full rounded-2xl p-6 border border-[#E7DFD5] shadow-2xl space-y-4">
		<div class="flex items-start justify-between">
			<div class="flex items-center gap-2">
				<div class="p-2 rounded-xl bg-[#FAF6F0] text-[#7A2222] border border-[#E7DFD5]">
					<KeyRound class="w-5 h-5" />
				</div>
				<div>
					<h3 class="text-base font-bold font-display text-[#7A2222]">Autenticazione Sottomissione</h3>
					<p class="text-[11px] text-[#78716C]">Sottomissione proposta al server Civitas</p>
				</div>
			</div>

			<button onclick={oncancel} class="p-1.5 rounded-xl hover:bg-[#FAF6F0]">
				<X class="w-5 h-5 text-[#78716C]" />
			</button>
		</div>

		<p class="text-xs text-[#57534E] leading-relaxed">
			Per inviare ed accreditare ufficialmente la tua proposta normativa sul server Civitas è necessario inserire il tuo <strong>Token Utente</strong>.
		</p>

		<div>
			<label for="submit-auth-token" class="text-xs text-[#1C1917] font-semibold block mb-1">Inserisci Token Utente Civitas:</label>
			<div class="relative">
				<input
					id="submit-auth-token"
					type={showToken ? 'text' : 'password'}
					bind:value={tokenInput}
					placeholder="es. li_live_... oppure dev-token-123"
					class="w-full bg-[#FAF6F0] border border-[#E7DFD5] rounded-xl pl-3 pr-10 py-2.5 text-xs text-[#1C1917] focus:outline-none focus:border-[#7A2222] font-mono"
				/>
				<button
					type="button"
					onclick={() => (showToken = !showToken)}
					class="absolute right-2.5 top-1/2 -translate-y-1/2 text-[#78716C] hover:text-[#1C1917] p-1 rounded-lg hover:bg-[#E7DFD5]/50 transition-colors"
					title={showToken ? 'Nascondi token' : 'Mostra token'}
				>
					{#if showToken}
						<EyeOff class="w-4 h-4" />
					{:else}
						<Eye class="w-4 h-4" />
					{/if}
				</button>
			</div>
			<span class="text-[11px] text-[#78716C] mt-1 block">
				Puoi anche memorizzare permanentemente il token nella pagina <a href="/settings" class="underline text-[#7A2222]">Impostazioni Client</a>.
			</span>
		</div>

		{#if error}
			<div class="p-3 rounded-xl bg-amber-50 border border-amber-300 text-amber-900 text-xs font-mono">
				{error}
			</div>
		{/if}

		<div class="flex items-center justify-end gap-3 pt-2">
			<Button variant="outline" size="sm" onclick={oncancel}>Annulla</Button>
			<Button
				variant="primary"
				size="sm"
				onclick={onconfirm}
				disabled={submittingId === taskId}
			>
				<Send class="w-3.5 h-3.5" />
				{submittingId === taskId ? 'Autenticazione & Invio...' : 'Autentica e Sottometti'}
			</Button>
		</div>
	</div>
</div>
