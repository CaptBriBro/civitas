<script lang="ts">
	import { settingsStore, fetchSettings, fetchServerStatus, API_BASE } from '$lib/stores/appState';
	import Card from '$lib/components/ui/Card.svelte';
	import Button from '$lib/components/ui/Button.svelte';
	import { Save, Settings, Eye, EyeOff, CheckCircle2, LogOut } from 'lucide-svelte';
	import { onMount } from 'svelte';

	let mode = $state('dev');
	let devUrl = $state('http://localhost:8030/api/v1');
	let remoteUrl = $state('https://api.civitas.org/api/v1');
	let ollamaUrl = $state('http://localhost:11434');
	let token = $state('');

	let showToken = $state(false);
	let saving = $state(false);
	let message = $state('');

	onMount(async () => {
		await fetchSettings();
		await fetchServerStatus();
	});

	$effect(() => {
		if ($settingsStore) {
			mode = $settingsStore.civitas_mode || 'dev';
			devUrl = $settingsStore.civitas_dev_url || 'http://localhost:8030/api/v1';
			remoteUrl = $settingsStore.civitas_remote_url || 'https://api.civitas.org/api/v1';
			ollamaUrl = $settingsStore.ollama_url || 'http://localhost:11434';
			token = $settingsStore.user_token || '';
		}
	});

	async function saveSettings() {
		saving = true;
		message = '';
		try {
			const res = await fetch(`${API_BASE}/settings`, {
				method: 'POST',
				headers: { 'Content-Type': 'application/json' },
				body: JSON.stringify({
					civitas_mode: mode,
					civitas_dev_url: devUrl,
					civitas_remote_url: remoteUrl,
					ollama_url: ollamaUrl,
					user_token: token || null
				})
			});
			if (res.ok) {
				await fetchSettings();
				await fetchServerStatus();
				message = 'Impostazioni salvate con successo!';
			}
		} catch (e) {
			message = 'Errore durante il salvataggio.';
		} finally {
			saving = false;
		}
	}

	async function logoutUser() {
		saving = true;
		message = '';
		try {
			const res = await fetch(`${API_BASE}/settings`, {
				method: 'POST',
				headers: { 'Content-Type': 'application/json' },
				body: JSON.stringify({
					civitas_mode: mode,
					civitas_dev_url: devUrl,
					civitas_remote_url: remoteUrl,
					ollama_url: ollamaUrl,
					user_token: null
				})
			});
			if (res.ok) {
				token = '';
				await fetchSettings();
				await fetchServerStatus();
				message = 'Logout effettuato con successo. Token utente rimosso.';
			}
		} catch (e) {
			message = 'Errore durante il logout.';
		} finally {
			saving = false;
		}
	}

</script>

<div class="space-y-6 max-w-3xl mx-auto">
	<div>
		<h1 class="text-2xl font-bold font-display text-[#7A2222]">Impostazioni Workspace</h1>
		<p class="text-xs text-[#78716C] mt-1">
			Gestisci le connessioni al server Civitas (DEV o REMOTE), l'indirizzo di Ollama ed il tuo token utente.
		</p>
	</div>

	<Card title="Configurazione Server & Autenticazione">
		<form onsubmit={saveSettings} class="space-y-4 mt-2">
			
			<!-- Mode Selector -->
			<div>
				<label for="mode-select" class="text-xs text-[#1C1917] font-semibold block mb-1">Modalità Operativa Target:</label>
				<select
					id="mode-select"
					bind:value={mode}
					class="w-full bg-[#FAF6F0] border border-[#E7DFD5] rounded-xl px-3 py-2 text-xs text-[#1C1917] focus:outline-none focus:border-[#7A2222]"
				>
					<option value="dev">DEV Mode (Usa civitas_backend locale su port 8030)</option>
					<option value="remote">REMOTE Mode (Usa Server Civitas Remoto)</option>
				</select>
			</div>

			<!-- Dev URL -->
			<div>
				<label for="dev-url" class="text-xs text-[#1C1917] font-semibold block mb-1">URL Backend DEV Locale:</label>
				<input
					id="dev-url"
					type="text"
					bind:value={devUrl}
					class="w-full bg-[#FAF6F0] border border-[#E7DFD5] rounded-xl px-3 py-2 text-xs text-[#1C1917] font-mono focus:outline-none focus:border-[#7A2222]"
				/>
			</div>

			<!-- Remote URL -->
			<div>
				<label for="remote-url" class="text-xs text-[#1C1917] font-semibold block mb-1">URL Server REMOTE Produzione:</label>
				<input
					id="remote-url"
					type="text"
					bind:value={remoteUrl}
					class="w-full bg-[#FAF6F0] border border-[#E7DFD5] rounded-xl px-3 py-2 text-xs text-[#1C1917] font-mono focus:outline-none focus:border-[#7A2222]"
				/>
			</div>

			<!-- Ollama URL -->
			<div>
				<label for="ollama-url" class="text-xs text-[#1C1917] font-semibold block mb-1">URL Service Ollama:</label>
				<input
					id="ollama-url"
					type="text"
					bind:value={ollamaUrl}
					class="w-full bg-[#FAF6F0] border border-[#E7DFD5] rounded-xl px-3 py-2 text-xs text-[#1C1917] font-mono focus:outline-none focus:border-[#7A2222]"
				/>
			</div>

			<!-- User Token -->
			<div>
				<label for="user-token" class="text-xs text-[#1C1917] font-semibold block mb-1">Token Utente Civitas (richiesto per invio proposte):</label>
				<div class="relative">
					<input
						id="user-token"
						type={showToken ? 'text' : 'password'}
						bind:value={token}
						placeholder="es. li_live_... oppure dev-token-123"
						class="w-full bg-[#FAF6F0] border border-[#E7DFD5] rounded-xl pl-3 pr-10 py-2 text-xs text-[#1C1917] font-mono focus:outline-none focus:border-[#7A2222]"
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
			</div>

			{#if message}
				<div class="p-3 rounded-xl bg-emerald-50 border border-emerald-300 text-emerald-900 text-xs flex items-center gap-2">
					<CheckCircle2 class="w-4 h-4 text-emerald-600 shrink-0" />
					<span>{message}</span>
				</div>
			{/if}

			<div class="flex items-center gap-3 pt-2">
				<Button type="submit" variant="primary" size="md" disabled={saving}>
					<Save class="w-3.5 h-3.5" />
					{saving ? 'Salvataggio...' : 'Salva Impostazioni'}
				</Button>

				{#if $settingsStore?.user_token}
					<Button type="button" variant="outline" size="md" onclick={logoutUser} disabled={saving}>
						<LogOut class="w-3.5 h-3.5 text-rose-700" />
						Disconnetti (Logout)
					</Button>
				{/if}
			</div>


		</form>
	</Card>
</div>

