<script lang="ts">
	let {
		art,
		artVersions,
		taskId,
		ollamaActive,
		verifyingLlmMap,
		ondoublecheckllm,
		formatNormativeText
	} = $props();

	let lastVersion = $derived(artVersions[artVersions.length - 1]);
	let repealedByText = $derived(lastVersion?.text || art.text || '');
	let repealMatch = $derived(repealedByText.match(/(?:ABROGATO|ABROGATA|ABROGATI|ABROGATE)\s+(?:DAL|DALLA|DALL'|DAI|DAGLI|DALLE|DA)\s+([^\n\r\(\)]{5,80})/i));
	let repealLaw = $derived(repealMatch ? repealMatch[1].trim().replace(/\s+/g, ' ') : null);
	let detectedByNormattiva = $derived(art.status === 'REPEALED' && !repealLaw);
	let llmKey = $derived(`${art.id}-${art.article}`);

	// Check if article or any version has been verified via Ollama
	let llmVerification = $derived(
		art.llm_verification || lastVersion?.llm_verification || null
	);
	let isLlmVerified = $derived(
		art.identification_method === 'OLLAMA_LLM_VERIFIED' ||
		lastVersion?.identification_method === 'OLLAMA_LLM_VERIFIED' ||
		!!llmVerification
	);
	let llmLabel = $derived(
		art.identification_label || lastVersion?.identification_label || 'Verificato con LLM Ollama'
	);
</script>

<div class="p-4 rounded-xl {art.status === 'REPEALED' ? 'bg-rose-50/60 border-rose-300/60' : 'bg-[#FAF6F0] border-[#E7DFD5]'} border hover:border-[#7A2222]/40 transition-all">
	<div class="flex items-center justify-between mb-1.5">
		<div class="flex items-center gap-2 flex-wrap">
			<span class="font-mono text-xs font-bold text-[#7A2222]">{art.article}</span>
			{#if art.status === 'REPEALED'}
				<span class="px-1.5 py-0.5 text-[10px] font-bold bg-rose-200 text-rose-900 rounded-md uppercase tracking-wide">Abrogato</span>
			{:else}
				<span class="px-1.5 py-0.5 text-[10px] font-bold bg-emerald-200 text-emerald-900 rounded-md uppercase tracking-wide">Vigente</span>
			{/if}

			{#if isLlmVerified}
				<span class="px-1.5 py-0.5 text-[10px] font-bold bg-purple-100 text-purple-900 border border-purple-300 rounded-md uppercase tracking-wide flex items-center gap-1">
					🤖 LLM VERIFICATO
				</span>
			{/if}

			{#if art.text?.toUpperCase().includes('SONO ABROGATI') || art.rubrica?.toUpperCase().includes('ABROGAZIONE')}
				<span class="px-1.5 py-0.5 text-[10px] font-bold bg-amber-200 text-amber-950 rounded-md uppercase tracking-wide border border-amber-400">
					⚡ NORMA ABROGANTE
				</span>
			{/if}
			{#if artVersions.length > 0}
				<span class="px-1.5 py-0.5 text-[10px] font-semibold bg-indigo-100 text-indigo-800 rounded-md">{artVersions.length} {artVersions.length === 1 ? 'versione' : 'versioni'}</span>
			{/if}
		</div>
		<span class="text-[11px] font-serif font-semibold text-[#1C1917]">{art.rubrica}</span>
	</div>

	<div class="text-xs text-[#57534E] leading-relaxed font-serif space-y-2 whitespace-pre-wrap {art.status === 'REPEALED' ? 'line-through opacity-60' : ''}">
		{#each formatNormativeText(art.text).split('\n') as pLine}
			{#if pLine.trim()}
				<p class="leading-relaxed">{pLine.trim()}</p>
			{/if}
		{/each}
	</div>

	{#if art.status === 'REPEALED'}
		<!-- Abrogation detection info + Ollama button -->
		<div class="mt-3 pt-2.5 border-t border-rose-200/60">
			<div class="flex flex-wrap items-center justify-between gap-2">
				<div class="flex items-start gap-1.5 text-[10px] text-rose-800 max-w-[70%]">
					<span class="shrink-0 mt-0.5">{isLlmVerified ? '🤖' : '🔍'}</span>
					<div class="leading-relaxed">
						<span class="font-semibold">Come rilevato:</span>
						{#if isLlmVerified}
							<span class="ml-1 font-bold text-purple-900 bg-purple-100 px-1 py-0.5 rounded text-[9px] border border-purple-300">
								{llmLabel}
							</span>
							{#if llmVerification?.repealing_law_title || llmVerification?.repealing_law}
								<span class="ml-1 text-rose-900 font-mono">({llmVerification.repealing_law_title || llmVerification.repealing_law})</span>
							{/if}
						{:else if repealLaw}
							<span class="ml-1">Testo esplicito —</span>
							<span class="ml-1 font-mono font-bold text-rose-900 bg-rose-100 px-1 py-0.5 rounded text-[9px]">{repealLaw.substring(0, 80)}{repealLaw.length > 80 ? '…' : ''}</span>
						{:else if detectedByNormattiva}
							<span class="ml-1 italic text-rose-700">Scomparso dall'albero Normattiva — nessuna norma esplicita trovata nel testo</span>
						{:else}
							<span class="ml-1 italic text-rose-700">Rilevato dalla versione storica</span>
						{/if}
					</div>
				</div>

				{#if ollamaActive}
					<button
						onclick={(e) => ondoublecheckllm(taskId, art.id, art.article, e)}
						disabled={verifyingLlmMap[llmKey]}
						class="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-lg text-[10px] font-semibold transition-all border
							{verifyingLlmMap[llmKey]
								? 'bg-[#F5EBE6] text-[#7A2222]/50 border-[#E7DFD5] cursor-not-allowed opacity-70'
								: isLlmVerified
								? 'bg-purple-50 text-purple-900 border-purple-300 hover:bg-purple-100 active:scale-95 cursor-pointer shadow-2xs'
								: 'bg-[#FAF6F0] text-[#7A2222] border-[#E7DFD5] hover:bg-[#F5EBE6] hover:border-[#7A2222] active:scale-95 cursor-pointer shadow-2xs'}"
					>
						{#if verifyingLlmMap[llmKey]}
							<svg class="w-3 h-3 animate-spin" fill="none" viewBox="0 0 24 24"><circle class="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" stroke-width="4"/><path class="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8v4l3-3-3-3v4a8 8 0 00-8 8h4z"/></svg>
							Verifica in corso…
						{:else if isLlmVerified}
							✓ Verificato con Ollama (Rianalizza)
						{:else}
							🤖 Verifica con Ollama
						{/if}
					</button>
				{:else}
					<span class="text-[10px] text-stone-400 italic flex items-center gap-1">
						<span>🤖</span> Ollama non disponibile
					</span>
				{/if}
			</div>
		</div>
	{/if}

	{#if artVersions.length > 1}
		<details class="mt-3">
			<summary class="text-[11px] text-indigo-700 font-semibold cursor-pointer hover:underline">📜 Mostra {artVersions.length} versioni storiche</summary>
			<div class="mt-2 space-y-3 pl-3 border-l-2 border-indigo-200">
				{#each artVersions as ver, vIdx}
					<div class="bg-white/60 rounded-lg p-3 border border-[#E7DFD5]/60">
						<div class="flex items-center justify-between mb-1.5">
							<span class="font-semibold text-[11px] {ver.status === 'REPEALED' ? 'text-rose-700' : 'text-emerald-700'}">
								{ver.version_label}
							</span>
							<span class="text-[10px] text-[#78716C]">
								{ver.valid_from}{ver.valid_to ? ` → ${ver.valid_to}` : ' → oggi'}
							</span>
						</div>
						<div class="text-xs text-[#57534E] font-serif space-y-1.5 whitespace-pre-wrap">
							{#each formatNormativeText(ver.text).split('\n') as vLine}
								{#if vLine.trim()}
									<p class="leading-relaxed">{vLine.trim()}</p>
								{/if}
							{/each}
						</div>

						<!-- Diff with previous version -->
						{#if vIdx > 0}
							{@const prevVer = artVersions[vIdx - 1]}
							{@const prevText = (prevVer.text || '').trim()}
							{@const currText = (ver.text || '').trim()}
							{#if prevText !== currText}
								<details class="mt-2">
									<summary class="text-[10px] text-amber-700 font-semibold cursor-pointer hover:underline">
										🔄 Differenze rispetto a {prevVer.version_label}
									</summary>
									<div class="mt-1.5 bg-[#1C1917] rounded-lg p-2.5 font-mono text-[10px] leading-relaxed overflow-x-auto max-h-40 overflow-y-auto">
										{#if ver.status === 'REPEALED' && (currText.includes('ABROGATO') || currText.includes('ABROGATA'))}
											<div class="text-rose-400">- {prevText.substring(0, 200)}{prevText.length > 200 ? '...' : ''}</div>
											<div class="text-emerald-400 mt-1">+ {currText}</div>
										{:else}
											{#each currText.split('. ') as sentence, sIdx}
												{@const prevSentences = prevText.split('. ')}
												{#if sIdx < prevSentences.length && sentence.trim() !== prevSentences[sIdx]?.trim()}
													<div class="text-rose-400">- {prevSentences[sIdx]?.trim()}.</div>
													<div class="text-emerald-400">+ {sentence.trim()}.</div>
												{:else if sIdx >= prevSentences.length}
													<div class="text-emerald-400">+ {sentence.trim()}.</div>
												{:else}
													<div class="text-stone-500">  {sentence.trim()}.</div>
												{/if}
											{/each}
										{/if}
									</div>
								</details>
							{/if}
						{/if}
					</div>
				{/each}
			</div>
		</details>
	{/if}
</div>
