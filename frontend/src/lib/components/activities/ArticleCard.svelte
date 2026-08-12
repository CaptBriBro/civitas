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

	function extractRepealLaw(mainText: string, versions: any[]): string | null {
		const allTexts: string[] = [mainText || ''];
		for (const v of (versions || [])) {
			if (v.text) allTexts.push(v.text);
		}

		for (const raw of allTexts) {
			if (!raw) continue;
			const clean = raw.replace(/\(\(/g, ' ').replace(/\)\)/g, ' ').replace(/\s+/g, ' ');

			// Pattern 1: Target structured law citation (Legge/L./D.Lgs./D.P.R./R.D. n. XYZ)
			const mLaw = clean.match(/(?:dall['’]|dalla\s+|dal\s+|da\s+)?(?:art\.\s*\d+[\w\-]*\s+(?:della\s+|del\s+|del\s+d\.p\.r\.\s+)?)?((?:l\.|legge|d\.lgs\.|decreto legislativo|d\.p\.r\.|r\.d\.|decreto-legge|d\.l\.)\s+(?:\d+\s+[\w\s,]+?\s+)?n\.\s*\d+)/i);
			if (mLaw && mLaw[1]) {
				return mLaw[1].trim();
			}

			// Pattern 2: Generic "abrogato da..."
			const m1 = clean.match(/(?:abrogat[oa]|soppress[oa])\s+(?:dal|dalla|dall'|da|con|in forza del)\s+([^\.\;\(\)]{3,100})/i);
			if (m1 && m1[1]) {
				const res = m1[1].trim();
				if (res.length >= 3 && !res.toLowerCase().includes('legge in generale')) return res;
			}
		}

		return null;
	}

	let repealLaw = $derived(extractRepealLaw(art.text, artVersions));
	let lastVersion = $derived(artVersions[artVersions.length - 1]);
	let hasText = $derived(
		!!(art.text && art.text.trim()) || (artVersions || []).some((v: any) => v.text && v.text.trim())
	);
	let detectedByNormattiva = $derived(art.status === 'REPEALED' && !repealLaw && !hasText);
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

			{#if art.candidate_score && art.candidate_score >= 0.85}
				<span class="px-1.5 py-0.5 text-[10px] font-bold bg-amber-100 text-amber-950 border border-amber-300 rounded-md flex items-center gap-1">
					🔥 PROBABILITÀ RINVII ({Math.round(art.candidate_score * 100)}%)
				</span>
			{:else if art.candidate_score && art.candidate_score >= 0.50}
				<span class="px-1.5 py-0.5 text-[10px] font-bold bg-sky-100 text-sky-950 border border-sky-300 rounded-md flex items-center gap-1">
					⚡ RINVII CANDIDATI ({Math.round(art.candidate_score * 100)}%)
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

	{#if art.status === 'REPEALED' && repealLaw}
		<div class="mb-2.5 p-2 px-3 rounded-lg bg-rose-100 border border-rose-300 flex items-center justify-between gap-2">
			<div class="flex items-center gap-2">
				<span class="text-rose-900 font-bold text-xs uppercase tracking-wide">🚫 Disposizione Abrogata da:</span>
				<span class="font-mono font-bold text-xs text-rose-950 bg-white/80 px-2 py-0.5 rounded border border-rose-200">{repealLaw}</span>
			</div>
		</div>
	{/if}

	<div class="text-xs text-[#57534E] leading-relaxed font-serif space-y-2 whitespace-pre-wrap {art.status === 'REPEALED' ? 'line-through opacity-60' : ''}">
		{#each formatNormativeText(art.text).split('\n') as pLine}
			{#if pLine.trim()}
				<p class="leading-relaxed">{pLine.trim()}</p>
			{/if}
		{/each}
	</div>

	{#if (art.matched_snippets && art.matched_snippets.length > 0) || (art.candidate_score && art.candidate_score >= 0.50)}
		<div class="mt-2.5 p-3 rounded-xl bg-amber-50/90 border border-amber-300 space-y-2">
			<div class="flex items-center justify-between">
				<span class="text-xs font-bold text-amber-950 flex items-center gap-1.5 font-display">
					⚡ Rinvii & Citazioni Rilevati dall'Algoritmo Euristico (Regex):
				</span>
				<span class="text-[10px] font-mono font-bold bg-amber-200 text-amber-950 px-2 py-0.5 rounded-full border border-amber-300">
					Confidenza: {Math.round((art.candidate_score || 0.75) * 100)}%
				</span>
			</div>
			{#if art.matched_snippets && art.matched_snippets.length > 0}
				<div class="space-y-1.5">
					{#each art.matched_snippets as snip}
						<div class="flex items-start gap-1.5 text-xs text-amber-900 bg-white/80 p-2 rounded-lg border border-amber-200/80 font-serif">
							<span class="shrink-0 text-amber-700 font-bold">🔗</span>
							<span class="italic font-medium">"{snip}"</span>
						</div>
					{/each}
				</div>
			{:else if art.matched_keywords && art.matched_keywords.length > 0}
				<div class="text-xs text-amber-900 font-serif italic">
					Rilevate espressioni normative chiave: <strong class="font-mono text-amber-950 font-bold bg-amber-200/70 px-1.5 py-0.5 rounded">{art.matched_keywords.join(', ')}</strong>
				</div>
			{/if}
		</div>
	{/if}

	<!-- Footer Info & Ollama Action for EVERY Article -->
	<div class="mt-3 pt-2.5 border-t {art.status === 'REPEALED' ? 'border-rose-200/60' : 'border-[#E7DFD5]'}">
		<div class="flex flex-wrap items-center justify-between gap-2">
			<div class="flex items-start gap-1.5 text-[10px] {art.status === 'REPEALED' ? 'text-rose-800' : 'text-[#57534E]'} max-w-[70%]">
				<span class="shrink-0 mt-0.5">{isLlmVerified ? '🤖' : '🔍'}</span>
				<div class="leading-relaxed">
					<span class="font-semibold">Stato Rilevamento:</span>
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
					{:else if art.candidate_score && art.candidate_score >= 0.50}
						<span class="ml-1 font-semibold text-amber-900">
							Candidato Rinvii (Probabilità {Math.round(art.candidate_score * 100)}%) —
							{#if art.matched_keywords && art.matched_keywords.length > 0}
								parole chiave: <code class="bg-amber-100 px-1 rounded text-amber-950 font-bold">{art.matched_keywords.join(', ')}</code>
							{:else}
								contiene diciture o note di rinvio normativo
							{/if}
						</span>
					{:else if hasText}
						<span class="ml-1 text-stone-600 italic">Disposizione vigente standard</span>
					{:else if detectedByNormattiva}
						<span class="ml-1 italic text-rose-700">Scomparso dall'albero Normattiva</span>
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
							: art.candidate_score && art.candidate_score >= 0.50
							? 'bg-amber-100 text-amber-950 border-amber-300 hover:bg-amber-200 font-bold active:scale-95 cursor-pointer shadow-2xs'
							: 'bg-[#FAF6F0] text-[#7A2222] border-[#E7DFD5] hover:bg-[#F5EBE6] hover:border-[#7A2222] active:scale-95 cursor-pointer shadow-2xs'}"
				>
					{#if verifyingLlmMap[llmKey]}
						<svg class="w-3 h-3 animate-spin" fill="none" viewBox="0 0 24 24"><circle class="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" stroke-width="4"/><path class="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8v4l3-3-3-3v4a8 8 0 00-8 8h4z"/></svg>
						Estrazione in corso…
					{:else if isLlmVerified}
						✓ Verificato con Ollama (Rianalizza)
					{:else if art.candidate_score && art.candidate_score >= 0.50}
						🤖 Estrai Rinvii con Ollama
					{:else}
						🤖 Analizza Rinvii con Ollama
					{/if}
				</button>
			{:else}
				<span class="text-[10px] text-stone-400 italic flex items-center gap-1">
					<span>🤖</span> Ollama non disponibile
				</span>
			{/if}
		</div>
	</div>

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
