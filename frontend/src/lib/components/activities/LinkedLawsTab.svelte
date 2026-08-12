<script lang="ts">
	import Badge from '$lib/components/ui/Badge.svelte';
	import Button from '$lib/components/ui/Button.svelte';
	import { AlertTriangle, Link2, Eye, RefreshCw, Play } from 'lucide-svelte';

	let {
		linkedLawsList,
		linkedLawsAudit,
		downloadingLawsMap,
		tasksStore,
		handleArticleBadgeHover,
		handleArticleBadgeLeave,
		onexecutelaw,
		onopendetail
	} = $props();
</script>

<div class="space-y-4">
	{#if linkedLawsAudit && linkedLawsAudit.has_mismatch}
		<div class="p-4 rounded-2xl bg-amber-50 border border-amber-300 text-amber-950 space-y-1.5 shadow-2xs">
			<div class="flex items-start gap-2 font-bold text-xs text-amber-900">
				<AlertTriangle class="w-4 h-4 text-amber-700 shrink-0 mt-0.5" />
				<span>{linkedLawsAudit.warning_message}</span>
			</div>
			<p class="text-[11px] text-amber-800 leading-relaxed font-serif pl-6">
				<strong>Audit Informativo:</strong> Più articoli abrogati possono fare riferimento alla medesima legge speciale (es. <em>Legge 19 maggio 1975, n. 151</em> che abroga contemporaneamente più articoli delle Preleggi o del Codice Civile).
			</p>
		</div>
	{/if}

	<div class="p-4 rounded-2xl bg-[#FAF6F0] border border-[#E7DFD5] space-y-2">
		<div class="flex items-center gap-2 text-[#7A2222] font-bold text-xs">
			<Link2 class="w-4 h-4 text-[#7A2222] shrink-0" />
			<span>Gestione Leggi Collegate & Collegamenti Pendenti</span>
		</div>
		<p class="text-xs text-amber-800 leading-relaxed font-serif">
			Queste leggi esterne sono state identificate dal sistema durante il parsing del codice normativo (es. leggi che abrogano o modificano singoli articoli).
			Puoi scegliere di <strong>scaricarle subito</strong> in locale oppure <strong>sottomettere la proposta subito</strong>: al momento dell'approvazione sul server backend verrà generato un task ufficiale per scaricare ciascuna legge e riempire il collegamento pendente.
		</p>
	</div>

	{#if linkedLawsList.length === 0}
		<div class="p-8 text-center text-xs text-[#78716C] bg-[#FAF6F0] rounded-2xl border border-[#E7DFD5]">
			Nessuna legge speciale esterna o abrogazione aggiuntiva rilevata per questo task.
		</div>
	{:else}
		<div class="space-y-3">
			{#each linkedLawsList as law}
				{@const targetVersionLabels = law.target_version_labels && law.target_version_labels.length > 0 ? law.target_version_labels : null}
				{@const targetList = targetVersionLabels || (law.target_articles && law.target_articles.length > 0 ? law.target_articles : [law.target_article].filter(Boolean))}
				{@const lawState = downloadingLawsMap[law.id]}
				{@const isDownloaded = lawState?.status === 'COMPLETED' || (tasksStore || []).some((t: any) => (t.id === law.id || t.title?.toUpperCase() === law.title?.toUpperCase()) && t.status === 'COMPLETED')}

				<div class="p-5 rounded-2xl bg-white border border-[#E7DFD5] shadow-2xs flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4">
					<div class="space-y-2 max-w-xl">
						<div class="flex items-center gap-2 flex-wrap">
							<span class="text-xs font-bold text-[#7A2222] font-display">{law.title}</span>
							{#if isDownloaded}
								<Badge variant="green">LEGGE SCARICATA LOCALE (100%)</Badge>
							{:else}
								<Badge variant="amber">COLLEGAMENTO PENDENTE</Badge>
							{/if}
							<span class="text-[10px] font-mono font-bold bg-[#FAF6F0] px-2 py-0.5 rounded-md text-[#78716C] border border-[#E7DFD5]">
								{targetList.length} {targetList.length === 1 ? 'articolo/versione interessata' : 'articoli/versioni interessate'}
							</span>
						</div>

						<div class="text-xs text-[#57534E] space-y-1">
							<span class="font-bold text-[#1C1917] block">Articoli e Versioni storiche abrogate / correlate dall'atto:</span>
							<div class="flex flex-wrap items-center gap-1.5 pt-0.5">
								{#each targetList as artTag}
									{@const matchedVer = law.target_versions?.find((v: any) => v.article === artTag || v.version_label === artTag || `${v.article} (${v.version_label})` === artTag)}
									{@const sourceArt = matchedVer?.source_law_article || law.source_law_article}
									<span class="px-2.5 py-1 text-[11px] font-mono font-bold bg-amber-100/90 text-amber-950 border border-amber-300/90 rounded-lg shadow-2xs inline-flex items-center gap-1.5">
										<span>{artTag}</span>
										{#if sourceArt}
											<button
												type="button"
												onmouseenter={(e) => handleArticleBadgeHover(e, sourceArt, law)}
												onmouseleave={handleArticleBadgeLeave}
												onclick={(e) => handleArticleBadgeHover(e, sourceArt, law)}
												class="px-1.5 py-0.5 bg-emerald-200 text-emerald-950 rounded text-[10px] font-sans border border-emerald-400 hover:bg-emerald-300 transition-colors cursor-pointer inline-flex items-center gap-1 font-bold shadow-2xs"
											>
												← disposto da {sourceArt}
											</button>
										{:else}
											<span class="px-1.5 py-0.5 bg-orange-100 text-orange-950 rounded text-[10px] font-sans border border-orange-300 font-normal">
												(Articolo sorgente non specificato)
											</span>
										{/if}
									</span>
								{/each}
							</div>
						</div>
					</div>

					<div class="flex items-center gap-2 shrink-0">
						{#if isDownloaded}
							<Button
								variant="outline"
								size="sm"
								onclick={(e) => { e.stopPropagation(); onopendetail(law.id); }}
							>
								<Eye class="w-3 h-3 text-[#7A2222]" />
								Apri Dettaglio Legge
							</Button>
						{:else if lawState?.status === 'RUNNING'}
							<Button variant="secondary" size="sm" disabled>
								<RefreshCw class="w-3 h-3 animate-spin text-[#7A2222]" />
								Scaricamento...
							</Button>
						{:else}
							<Button
								variant="secondary"
								size="sm"
								onclick={(e) => onexecutelaw(law.id, e)}
							>
								<Play class="w-3 h-3" />
								Scarica Legge Ora
							</Button>
						{/if}
					</div>
				</div>
			{/each}
		</div>
	{/if}
</div>
